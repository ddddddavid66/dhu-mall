"""从实际运行服务导出接口快照，不读取运行凭据。"""
from pathlib import Path
import json
import subprocess

root = Path(__file__).resolve().parents[2]
output = root / 'docs' / 'openapi'
output.mkdir(exist_ok=True)
for role in ('identity', 'catalog', 'trade'):
    request = "import urllib.request;print(urllib.request.urlopen('http://" + role + ":8080/v3/api-docs',timeout=20).read().decode())"
    raw = subprocess.check_output([
        'docker', 'run', '--rm', '--network', 'yueji-v2', '--memory', '128m',
        '--entrypoint', 'python3', 'yueji-thumbnail:0.1', '-c', request
    ], cwd=root, text=True, encoding='utf8')
    schema = json.loads(raw)
    assert schema.get('openapi') and schema.get('paths'), role
    (output / (role + '.json')).write_text(json.dumps(schema, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(role, len(schema['paths']), 'paths')
