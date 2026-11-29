"""对已部署候选再次运行同一Ansible配置，要求没有配置变化。"""
from pathlib import Path
import json
import re
import subprocess

root = Path(__file__).resolve().parents[2]
result = subprocess.run([
    'wsl.exe', '-d', 'Ubuntu', '-u', 'david',
    '--cd', '/home/david/.local/share/yueji-runner/_work/dhu-mall/dhu-mall/course-v2',
    '--exec', '/home/david/.local/share/yueji-ansible/bin/ansible-playbook', 'ops/deploy.yml',
], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240)
output = result.stdout.decode('utf8', errors='replace')
(root / '.runtime' / 'ansible-idempotency.log').write_text(output, encoding='utf8')
assert result.returncode == 0, 'Ansible failed; see ignored local log'
recap = re.search(r'localhost\s*:\s*ok=(\d+)\s+changed=(\d+)\s+unreachable=(\d+)\s+failed=(\d+)', output)
assert recap and recap.group(2, 3, 4) == ('0', '0', '0'), 'Ansible was not idempotent'
record = dict(status='PASSED', ok=int(recap.group(1)), changed=0, unreachable=0, failed=0)
(root / '.runtime' / 'ansible-idempotency-result.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
