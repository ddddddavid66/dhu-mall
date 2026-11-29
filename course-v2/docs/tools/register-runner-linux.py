"""从标准输入读取短期注册令牌，不在异常或日志中回显。"""
from pathlib import Path
import os
import subprocess
import sys

runner=Path.home()/'.local/share/yueji-runner'
assert not (runner/'.runner').exists(),'Runner already configured; refusing to replace it'
token=sys.stdin.read().strip()
assert token
environment=dict(os.environ,SSL_CERT_FILE=str(runner/'ca-bundle.pem'))
result=subprocess.run([str(runner/'config.sh'),'--unattended','--url','https://github.com/ddddddavid66/dhu-mall','--token',token,'--name','yueji-course-local','--labels','yueji-course','--work','_work','--disableupdate','--replace'],cwd=runner,env=environment,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
output=result.stdout.replace(token,'<REDACTED>')
(runner/'registration.log').write_text(output)
if result.returncode:raise RuntimeError('Runner registration failed; redacted log retained locally')
print('Persistent runner registered for the trusted repository')
