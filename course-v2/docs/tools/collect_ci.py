"""记录一次实际成功的CI/CD，并核对本机所部署的相同候选。"""
from pathlib import Path
import json
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
runtime = root / '.runtime'
run_id = sys.argv[1]
result = json.loads(subprocess.check_output(['gh', 'run', 'view', run_id, '--json', 'status,conclusion,headSha,createdAt,updatedAt,jobs,url'], cwd=root))
assert result['status'] == 'completed' and result['conclusion'] == 'success', 'CI/CD is not successful yet'
record = dict(status='PASSED', runId=int(run_id), url=result['url'], sha=result['headSha'], createdAt=result['createdAt'], updatedAt=result['updatedAt'], jobs=[dict(name=job['name'], conclusion=job['conclusion']) for job in result['jobs']])
assert {job['name'] for job in record['jobs']} == {'quality-images', 'deploy-local'}
for name in ['deployment-result.json', 'deployed-manifest.json', 'release.env', 'deployed-release.env']:
    data = subprocess.check_output(['wsl.exe', '-d', 'Ubuntu', '-u', 'david', '--exec', 'cat', '/home/david/.local/share/yueji-course-runtime/' + name])
    (runtime / name).write_bytes(data)
artifact = json.loads((runtime / 'ci-release-final' / 'release-manifest.json').read_text())
deployed = json.loads((runtime / 'deployed-manifest.json').read_text())
deployment = json.loads((runtime / 'deployment-result.json').read_text())
assert artifact == deployed and deployed['sha'] == record['sha']
assert deployment['status'] == 'PASSED' and deployment['sha'] == record['sha']
assert deployment['immutableImages'] == artifact['images']
(runtime / 'ci-result.json').write_text(json.dumps(record, indent=2), encoding='utf8')
print(json.dumps(record))
