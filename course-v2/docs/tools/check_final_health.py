"""最终候选镜像、健康地址及数据保留核验，不导出配置环境或凭据。"""
from pathlib import Path
import json
import ssl
import subprocess
import urllib.request
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[2]
runtime = root / '.runtime'
release = json.loads((runtime / 'deployed-manifest.json').read_text())
rows = []
for role, image in [('identity', 'service'), ('catalog', 'service'), ('trade', 'service'), ('registry', 'registry'), ('gateway', 'gateway'), ('web', 'web')]:
    container = json.loads(subprocess.check_output(['docker', 'inspect', 'yueji-v2-' + role + '-1']))[0]
    assert container['State']['Running'], role
    assert container['Config']['Image'] == release['images'][image], role + ' differs from release manifest'
    rows.append(dict(service=role, image=container['Config']['Image'], running=True, restartCount=container['RestartCount']))
urls = [
    'https://localhost:18443', 'http://127.0.0.1:18080/api/v1/books',
    'http://127.0.0.1:18082/actuator/health', 'http://127.0.0.1:18083/actuator/health',
    'http://127.0.0.1:18761', 'http://127.0.0.1:18090', 'http://127.0.0.1:19090/-/ready',
    'http://127.0.0.1:13000/api/health',
]
for url in urls:
    response = urllib.request.urlopen(url, timeout=20, context=ssl._create_unverified_context() if url.startswith('https://localhost:') else None)
    assert response.status == 200, url
targets = json.load(urllib.request.urlopen('http://127.0.0.1:19090/api/v1/targets'))['data']['activeTargets']
assert len(targets) == 4 and all(target['health'] == 'up' for target in targets)
function = json.loads((runtime / 'fn-function.json').read_text(encoding='utf-8-sig'))
actual = json.load(urllib.request.urlopen('http://127.0.0.1:18081/v2/fns/' + function['id']))
assert actual['image'] == release['images']['thumbnail']
record = dict(status='PASSED', checkedAt=datetime.now(timezone.utc).isoformat(), sha=release['sha'], containers=rows, urls=urls, prometheusTargets=4, functionImage=actual['image'])
(runtime / 'final-health-result.json').write_text(json.dumps(record, indent=2), encoding='utf8')
print(json.dumps(dict(status='PASSED', sha=release['sha'], containers=len(rows), urls=len(urls), prometheusTargets=4)))
