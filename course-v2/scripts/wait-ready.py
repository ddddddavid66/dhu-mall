"""只读检查网关入站及交易服务出站发现均已就绪，不重放任何业务写请求。"""
from pathlib import Path
import json
import time
import urllib.request

root=Path(__file__).resolve().parents[1]
key=json.loads((root/'.runtime/credentials.json').read_text())['SERVICE_KEY']
probes=[
    urllib.request.Request('http://127.0.0.1:18080/api/v1/books'),
    urllib.request.Request('http://127.0.0.1:18083/internal/readiness',headers={'X-Service-Key':key}),
]
for _ in range(180):
    try:
        for probe in probes:
            with urllib.request.urlopen(probe,timeout=3) as response:
                assert response.status==200
        break
    except OSError:
        time.sleep(1)
else:raise RuntimeError('Gateway or trade-to-catalog discovery readiness timed out')
