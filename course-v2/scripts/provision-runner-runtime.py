"""在已注册的 WSL runner 上预置持久配置，不覆盖另一套数据库凭据。"""
from pathlib import Path
import json
import os
import shutil

assert os.name=='posix','Run this bootstrap inside the configured WSL distribution'
root=Path(__file__).resolve().parents[1]
source=root/'.runtime'
target=Path.home()/'.local/share/yueji-course-runtime'
runner=Path.home()/'.local/share/yueji-runner'
assert (runner/'.runner').exists(),'Register the repository runner first'
assert source.resolve()!=target.resolve(),'Bootstrap from the original project checkout'
target.mkdir(mode=0o700,parents=True,exist_ok=True)
original=json.loads((source/'credentials.json').read_text())
existing=target/'credentials.json'
assert not existing.exists() or json.loads(existing.read_text())==original,'Existing persistent credentials differ; refusing overwrite'
for name in ['credentials.json','secrets.env','init.sql','release.env','fn-app.json','fn-function.json']:
    if not (target/name).exists():shutil.copyfile(source/name,target/name)
    (target/name).chmod(0o600)
(target/'tls').mkdir(mode=0o700,exist_ok=True)
for file in (source/'tls').iterdir():
    if not (target/'tls'/file.name).exists():shutil.copyfile(file,target/'tls'/file.name)
    (target/'tls'/file.name).chmod(0o600)
if not (target/'skywalking-agent').exists():shutil.copytree(source/'skywalking-agent',target/'skywalking-agent')
certificate=str(runner/'ca-bundle.pem')
assert Path(certificate).exists(),'Provision trusted public CA bundle first'
listener='#!/usr/bin/env bash\nset -euo pipefail\ncd '+str(runner)+'\n'
for variable in ['SSL_CERT_FILE','REQUESTS_CA_BUNDLE','NODE_EXTRA_CA_CERTS','GIT_SSL_CAINFO']:
    listener+='export '+variable+'='+certificate+'\n'
listener+='exec ./run.sh\n'
(runner/'listen-course.sh').write_text(listener)
(runner/'listen-course.sh').chmod(0o700)
record=dict(status='PASSED',credentialsMatch=True,existingCredentialsPreserved=True,persistentRuntime=str(target))
(source/'runner-runtime-result.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
