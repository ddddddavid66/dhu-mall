"""使用专用未来日期验证分区替换、批次幂等、输入边界及店铺隔离。"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import copy
import json
import urllib.request
import urllib.error
import uuid

root=Path(__file__).resolve().parents[1]
credentials=json.loads((root/'.runtime/credentials.json').read_text())
day='2099-12-30'
checks=[]


def call(path,body=None,token=None,status=200,internal=False):
    base='http://127.0.0.1:18083' if internal else 'http://127.0.0.1:18080'
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    if internal:headers['X-Service-Key']=credentials['SERVICE_KEY']
    request=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    try:response=urllib.request.urlopen(request,timeout=20)
    except urllib.error.HTTPError as error:response=error
    value=json.load(response)
    assert response.status==status,(path,response.status,value,status)
    checks.append({'path':path.split('?')[0],'status':status})
    return value


def login(name,password):
    return call('/api/v1/auth/login',dict(username=name,password=password))['accessToken']


seller=login('merchant_a',credentials['SELLER_PASSWORD'])
other=login('merchant_b',credentials['SELLER_PASSWORD'])
buyer=login('reader_a',credentials['BUYER_PASSWORD'])


def reports(source='SIMULATED',token=seller):
    return call('/api/v1/seller/reports/daily?date='+day+'&source='+source,token=token)


def imported(payload,status=200):
    return call('/internal/analytics/results',payload,status=status,internal=True)


def snapshot(rows):
    return dict(source='SIMULATED',runId='verify-'+uuid.uuid4().hex,dates=[day],rows=rows)


line=dict(date=day,shopId='shop1',bookId='1',quantity=2,cents=3980)
baseline=snapshot([line]);live_before=reports('LIVE_DEMO')
first=imported(baseline)
assert imported(baseline)==first
assert reports()[0]['quantity']==2 and reports()[0]['cents']==3980
assert reports(token=other)==[]
call('/api/v1/seller/reports/daily?date='+day,token=buyer,status=403)
call('/api/v1/seller/reports/daily?date=bad',token=seller,status=400)
call('/api/v1/seller/reports/daily?date='+day+'&source=UNKNOWN',token=seller,status=400)
call('/internal/analytics/results',baseline,status=404)

bad_inputs=[dict(baseline,source='UNKNOWN'),dict(baseline,runId=''),dict(baseline,runId='invalid!'),dict(baseline,dates=None),dict(baseline,dates=[]),dict(baseline,dates=[day]*32),dict(baseline,dates=[day,day]),dict(baseline,dates=['bad']),dict(baseline,rows=None),dict(baseline,rows=['bad']),dict(baseline,rows=[line,line])]
for field,value in [('date','bad'),('date','2099-12-29'),('shopId',''),('bookId','bad/identifier'),('quantity',0),('quantity',-1),('quantity','1.5'),('quantity','9223372036854775808'),('cents',0),('cents',-1),('cents','bad')]:
    bad_inputs.append(dict(baseline,rows=[dict(line,**{field:value})]))
for payload in bad_inputs:imported(payload,400)
assert reports()[0]['quantity']==2,'Invalid snapshot changed the partition'

replacement=snapshot([dict(line,bookId='2',quantity=3,cents=8970)])
imported(replacement)
assert [row['bookId'] for row in reports()]==['2']
assert imported(baseline)==first
assert [row['bookId'] for row in reports()]==['2'],'Old retry restored an obsolete partition'
imported(dict(replacement,rows=[line]),409)

bad_atomic=snapshot([dict(line,bookId='3'),dict(line,bookId='4',quantity=-1)])
imported(bad_atomic,400)
assert [row['bookId'] for row in reports()]==['2']
concurrent=[snapshot([dict(line,bookId=book)]) for book in ('3','4')]
with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(imported,concurrent))
current=reports();assert len(current)==1 and current[0]['bookId'] in ('3','4')
empty=snapshot([]);assert imported(empty)==imported(empty)
assert reports()==[] and reports('LIVE_DEMO')==live_before

today=datetime.now(timezone(timedelta(hours=8))).date().isoformat()
export=call('/internal/analytics/order-lines?date='+today,internal=True)
assert all(isinstance(row['quantity'],int) and isinstance(row['paidCents'],int) and row['quantity']>0 and row['paidCents']>0 for row in export)
call('/internal/analytics/order-lines?date=bad',internal=True,status=400)
result=dict(status='PASSED',httpChecks=len(checks),partitionReplacement=True,oldRetryDoesNotRevert=True,emptySnapshotClears=True,concurrentImportAtomic=True,sourceIsolation=True,sellerOwnership=True)
(root/'.runtime/reports-result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
