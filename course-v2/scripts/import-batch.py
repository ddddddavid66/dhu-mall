"""仅在真实Hadoop结果校验通过后，以内部凭据导入来源隔离的报表。"""
from pathlib import Path
import json,urllib.request,urllib.error,time,argparse
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--source',choices=['SIMULATED','LIVE_DEMO'],default='SIMULATED')
source=parser.parse_args().source
prefix='' if source=='SIMULATED' else 'live-'
result=json.loads((root/('.runtime/batch/'+prefix+'result.json')).read_text())
assert result['status']=='PASSED'
assert result['source']==source
credentials=json.loads((root/'.runtime/credentials.json').read_text())
payload=(root/('.runtime/batch/'+prefix+'import.json')).read_bytes()
for i in range(60):
    try:
        urllib.request.urlopen('http://127.0.0.1:18083/actuator/health',timeout=3)
        break
    except OSError:time.sleep(2)
else:raise RuntimeError('Trade service not ready')
def send():
    request=urllib.request.Request('http://127.0.0.1:18083/internal/analytics/results',data=payload,headers={'Content-Type':'application/json','X-Service-Key':credentials['SERVICE_KEY']})
    return json.load(urllib.request.urlopen(request,timeout=15))
first=send();second=send();assert first==second
(root/('.runtime/batch/'+prefix+'import-result.json')).write_text(json.dumps(dict(status='PASSED',source=source,runId=result['runId'],idempotent=True),indent=2))
print('Verified Hadoop report imported twice without accumulating quantities.')
