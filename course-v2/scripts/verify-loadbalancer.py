"""通过 Gateway 请求书目，依据实际响应头确认两个实例都收到请求。"""
from collections import Counter
from pathlib import Path
import json
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
counts = Counter()
deadline = time.monotonic() + 120
while time.monotonic() < deadline:
    with urllib.request.urlopen('http://127.0.0.1:18080/api/v1/books', timeout=10) as response:
        rows = json.load(response)
        assert response.status == 200 and len(rows) == 20
        instance = response.headers.get('X-Service-Instance')
        assert instance, 'Missing actual instance response header'
        counts[instance] += 1
    if len(counts) == 2:
        break
    time.sleep(1)
assert len(counts) == 2, dict(counts)
counts.clear()
for _ in range(20):
    with urllib.request.urlopen('http://127.0.0.1:18080/api/v1/books', timeout=10) as response:
        assert response.status == 200
        counts[response.headers['X-Service-Instance']] += 1
assert len(counts) == 2 and min(counts.values()) >= 5, dict(counts)
result = dict(status='PASSED',instances=dict(counts),path='/api/v1/books',throughGateway=True)
(root/'.runtime/loadbalancer-result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
