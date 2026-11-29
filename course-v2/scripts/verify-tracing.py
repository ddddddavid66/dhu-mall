"""真实卖家发布请求应产生 Gateway → trade → catalog 的同一条调用链。"""
from pathlib import Path
import base64
import json
import time
import urllib.request
import uuid

root = Path(__file__).resolve().parents[1]
credentials = json.loads((root/'.runtime/credentials.json').read_text())


def post(url, body, headers=None):
    request = urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json',**(headers or {})})
    return json.load(urllib.request.urlopen(request,timeout=20))


token = post('http://127.0.0.1:18080/api/v1/auth/login',{'username':'merchant_a','password':credentials['SELLER_PASSWORD']})['accessToken']
trace_id = uuid.uuid4().hex
encode = lambda value:base64.b64encode(value.encode()).decode()
sw8 = '-'.join(['1',encode(trace_id),encode(uuid.uuid4().hex),'0',encode('course-verifier'),encode('local'),encode('/demo/sell'),encode('localhost:18080')])
post('http://127.0.0.1:18080/api/v1/seller/offers',dict(bookId='1',price='29.90',stock=5),{'Authorization':'Bearer '+token,'sw8':sw8})
query = 'query($id:ID!){queryTrace(traceId:$id){spans{serviceCode endpointName segmentId spanId parentSpanId refs{parentSegmentId parentSpanId}}}}'
deadline = time.monotonic()+100
while time.monotonic()<deadline:
    try:result = post('http://127.0.0.1:18090/graphql',dict(query=query,variables={'id':trace_id}))
    except OSError:
        time.sleep(2)
        continue
    assert 'errors' not in result,result
    spans = result['data']['queryTrace']['spans']
    services = {span['serviceCode'] for span in spans}
    if {'gateway','trade','catalog'}<=services:
        break
    time.sleep(2)
else:raise AssertionError('Cross-service trace incomplete: '+str(sorted(services)))
segment_services = {span['segmentId']:span['serviceCode'] for span in spans}
edges = {(segment_services.get(ref['parentSegmentId']),span['serviceCode']) for span in spans for ref in span['refs']}
assert {('gateway','trade'),('trade','catalog')}<=edges,'Missing cross-service parent links'
# 保存可复查的链路结构，不保存认证头或请求正文。
record = dict(status='PASSED',traceId=trace_id,services=sorted(services),spans=spans)
(root/'.runtime/tracing-result.json').write_text(json.dumps(record,indent=2))
print(json.dumps(dict(status='PASSED',traceId=trace_id,services=sorted(services),spanCount=len(spans))))
