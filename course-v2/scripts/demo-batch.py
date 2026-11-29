"""16 GB 本机维护窗口：导出交易、依次跑两种 Hadoop 数据源、恢复并导入。"""
from pathlib import Path
import json
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
core=['docker','compose','--env-file','.runtime/secrets.env','--env-file','.runtime/release.env','-f','infra/compose.yml','-f','infra/compose.observe.yml']
faas=['docker','compose','-f','infra/compose.faas.yml']
batch=['docker','compose','-f','infra/compose.batch.yml']


def run(command):
    subprocess.run(command,cwd=root,check=True)


run([sys.executable,'scripts/wait-ready.py'])
run([sys.executable,'scripts/snapshot-live.py'])
failure=None
restore_errors=[]
try:
    run([*core,'stop'])
    run([*faas,'stop'])
    for source in ('SIMULATED','LIVE_DEMO'):
        run([sys.executable,'scripts/run-batch.py','--source',source])
except Exception as error:
    failure=error
finally:
    # 一个恢复步骤失败时仍继续恢复其他组；绝不删除命名卷。
    for command in ([*batch,'stop'],[*faas,'up','-d'],[*core,'up','-d']):
        try:run(command)
        except Exception as error:restore_errors.append(type(error).__name__)
if restore_errors:raise RuntimeError('Service restoration failed: '+','.join(restore_errors))
run([sys.executable,'scripts/wait-ready.py'])
if failure:raise failure
for source in ('SIMULATED','LIVE_DEMO'):
    run([sys.executable,'scripts/import-batch.py','--source',source])
record=dict(status='PASSED',sources=['SIMULATED','LIVE_DEMO'],servicesRestored=True,volumesDeleted=False)
(root/'.runtime/batch/demo-result.json').write_text(json.dumps(record,indent=2),encoding='utf8')
print(json.dumps(record))
