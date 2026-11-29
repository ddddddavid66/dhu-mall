"""真实基础设施上的协议、安全、并发和边界回归；不降低应用限流。"""
from pathlib import Path
import urllib.request,urllib.error,json,time,uuid,base64,hmac,hashlib,concurrent.futures
root=Path(__file__).resolve().parents[1]
secret=json.loads((root/'.runtime/credentials.json').read_text())
base='http://127.0.0.1:18080/api/v1'
checks=[];windows={}
def request(path,method='GET',body=None,token=None,status=200,headers=None,raw=None):
    h={'Content-Type':'application/json',**(headers or {})}
    if token:h['Authorization']='Bearer '+token
    if token and method!='GET':
        start,count=windows.get(token,(time.monotonic(),0))
        if time.monotonic()-start>=61:start,count=time.monotonic(),0
        if count>=24:time.sleep(max(1,61-(time.monotonic()-start)));start,count=time.monotonic(),0
        windows[token]=(start,count+1)
    url=path if path.startswith('http') else base+path
    payload=raw if raw is not None else json.dumps(body).encode() if body is not None else b'' if method=='POST' else None
    try:r=urllib.request.urlopen(urllib.request.Request(url,data=payload,headers=h,method=method),timeout=20)
    except urllib.error.HTTPError as e:r=e
    data=r.read();value=json.loads(data) if data else None
    assert r.status==status,(method,path,r.status,value,status)
    checks.append(dict(method=method,path=path.split('?')[0],status=status))
    return value,r.headers.get('Set-Cookie','').split(';')[0]
def login(name,password):return request('/auth/login','POST',dict(username=name,password=password))
def rpc(body,status=200,raw=None):return request('http://127.0.0.1:18082/rpc','POST',body,status=status,headers={'X-Service-Key':secret['SERVICE_KEY']},raw=raw)[0]
request('/me',status=401)
request('/me',token='not-a-jwt',status=401)
request('/auth/login','POST',dict(username='missing',password='incorrect'),status=401)
request('/auth/login','POST',dict(username='reader_a',password='incorrect'),status=401)
buyer,_=login('reader_a',secret['BUYER_PASSWORD']);buyer_token=buyer['accessToken']
seller,_=login('merchant_a',secret['SELLER_PASSWORD']);seller_token=seller['accessToken']
other,_=login('merchant_b',secret['SELLER_PASSWORD']);other_token=other['accessToken']
request('/me',token=buyer_token)
request('/seller/offers',token=buyer_token,status=403)
request('/seller/offers','POST',dict(bookId='1',price='20.00',stock=1),buyer_token,status=403)
request('/orders','POST',dict(offerId='missing',quantity=1,expectedPrice='20.00'),seller_token,status=403,headers={'Idempotency-Key':str(uuid.uuid4())})
def b64(value):return base64.urlsafe_b64encode(json.dumps(value,separators=(',',':')).encode()).rstrip(b'=').decode()
claims=json.loads(base64.urlsafe_b64decode(buyer_token.split('.')[1]+'=='))
for change in ({'iss':'other'},{'exp':1}):
    changed=dict(claims,**change);unsigned=b64({'alg':'HS256','typ':'JWT'})+'.'+b64(changed)
    signature=base64.urlsafe_b64encode(hmac.new(secret['JWT_KEY'].encode(),unsigned.encode(),hashlib.sha256).digest()).rstrip(b'=').decode()
    request('/me',token=unsigned+'.'+signature,status=401)
request('/me',token=buyer_token[:-5]+'abcde',status=401)
assert rpc(None,raw=b'{')['error']['code']==-32700
for body in ({},[],42,{'jsonrpc':'1.0','method':'book.getMetadata','id':1},{'jsonrpc':'2.0','method':'book.getMetadata','id':[]}):assert rpc(body)['error']['code']==-32600
assert rpc({'jsonrpc':'2.0','method':'unknown','params':{},'id':1})['error']['code']==-32601
assert rpc({'jsonrpc':'2.0','method':'book.getMetadata','params':{},'id':1})['error']['code']==-32602
assert rpc({'jsonrpc':'2.0','method':'book.getMetadata','params':{'bookId':'missing'},'id':1})['error']['code']==-32004
assert rpc({'jsonrpc':'2.0','method':'book.getMetadata','params':{'bookId':'1'},'id':None})['result']['id']=='1'
rpc({'jsonrpc':'2.0','method':'book.getMetadata','params':{'bookId':'1'}},204)
rpc({'jsonrpc':'2.0','method':'unknown'},204)
result=rpc([{'jsonrpc':'2.0','id':'a','method':'book.getMetadata','params':{'bookId':'1'}},{'jsonrpc':'2.0','method':'book.getMetadata','params':{'bookId':'2'}},42])
assert len(result)==2 and result[0]['id']=='a'
request('http://127.0.0.1:18082/rpc','POST',{},status=403)
for price in ('0','-1','1.001','bad'):
    request('/seller/offers','POST',dict(bookId='1',price=price,stock=1),seller_token,400)
request('/seller/offers','POST',dict(bookId='missing',price='20.00',stock=1),seller_token,409)
request('/seller/offers','POST',dict(bookId='1',price='20.00',stock=-1),seller_token,400)
offer,_=request('/seller/offers','POST',dict(bookId='1',price='20.00',stock=1),seller_token,201)
id=offer['id']
request('/seller/offers/'+id,'PATCH',dict(version=1,status='OFF_SHELF'),other_token,404)
request('/seller/offers/'+id,'PATCH',dict(version=999,status='OFF_SHELF'),seller_token,409)
request('/seller/offers/'+id,'PATCH',dict(version=1,status='INVALID'),seller_token,400)
offer,_=request('/seller/offers/'+id,'PATCH',dict(version=1,status='OFF_SHELF'),seller_token)
order_body=dict(offerId=id,quantity=1,expectedPrice='20.00')
request('/orders','POST',order_body,buyer_token,409,headers={'Idempotency-Key':str(uuid.uuid4())})
offer,_=request('/seller/offers/'+id,'PATCH',dict(version=offer['version'],status='ON_SALE'),seller_token)
request('/seller/offers/'+id+'/stock-adjustments','POST',dict(version=offer['version'],delta=1),seller_token,400)
request('/seller/offers/'+id+'/stock-adjustments','POST',dict(version=999,delta=1,reason='test'),seller_token,409)
request('/seller/offers/'+id+'/stock-adjustments','POST',dict(version=offer['version'],delta=-2,reason='test'),seller_token,409)
offer,_=request('/seller/offers/'+id+'/stock-adjustments','POST',dict(version=offer['version'],delta=1,reason='test'),seller_token)
offer,_=request('/seller/offers/'+id+'/stock-adjustments','POST',dict(version=offer['version'],delta=-1,reason='test'),seller_token)
for quantity in (0,100,1.5,'bad'):
    request('/orders','POST',dict(order_body,quantity=quantity),buyer_token,400,headers={'Idempotency-Key':str(uuid.uuid4())})
request('/orders','POST',dict(order_body,expectedPrice='19.99'),buyer_token,409,headers={'Idempotency-Key':str(uuid.uuid4())})
request('/orders','POST',order_body,buyer_token,400,headers={'Idempotency-Key':''})
request('/orders','POST',order_body,buyer_token,400,headers={'Idempotency-Key':'x'*101})
# 先等待一个完整窗口，避免把默认限流拒绝当成库存冲突。
time.sleep(61);windows.clear()
def race(_):
    h={'Content-Type':'application/json','Authorization':'Bearer '+buyer_token,'Idempotency-Key':str(uuid.uuid4())}
    req=urllib.request.Request(base+'/orders',data=json.dumps(order_body).encode(),headers=h)
    try:r=urllib.request.urlopen(req,timeout=20)
    except urllib.error.HTTPError as e:r=e
    return r.status,json.loads(r.read())
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(race,range(12)))
assert [status for status,_ in results].count(201)==1 and [status for status,_ in results].count(409)==11,results
winner=next(value for status,value in results if status==201)
request('/orders/'+winner['id']+'/receipt','POST',{},buyer_token,409)
request('/orders/'+winner['id']+'/cancel','POST',{},buyer_token)
request('/orders/'+winner['id']+'/cancel','POST',{},buyer_token)
request('/orders/'+winner['id']+'/mock-payment','POST',{},buyer_token,409)
fresh,_=request('/offers/'+id);assert fresh['reserved']==0 and fresh['stock']==1
key=str(uuid.uuid4());o,_=request('/orders','POST',order_body,buyer_token,201,headers={'Idempotency-Key':key})
same,_=request('/orders','POST',order_body,buyer_token,201,headers={'Idempotency-Key':key});assert same==o
request('/orders','POST',dict(order_body,quantity=2),buyer_token,409,headers={'Idempotency-Key':key})
request('/orders/'+o['id'],token=other_token,status=404)
request('/seller/orders/'+o['id']+'/shipment','POST',dict(carrier='test',trackingNo='test'),other_token,404)
request('/seller/orders/'+o['id']+'/shipment','POST',dict(carrier='test',trackingNo='test'),seller_token,409)
request('/seller/orders/'+o['id']+'/shipment','POST',dict(carrier='',trackingNo='test'),seller_token,400)
request('/orders/'+o['id']+'/mock-payment','POST',{},buyer_token)
request('/orders/'+o['id']+'/mock-payment','POST',{},buyer_token)
request('/orders/'+o['id']+'/cancel','POST',{},buyer_token,409)
request('/seller/orders/'+o['id']+'/shipment','POST',dict(carrier='test',trackingNo='test'),seller_token)
request('/seller/orders/'+o['id']+'/shipment','POST',dict(carrier='test',trackingNo='test'),seller_token)
request('/orders/'+o['id']+'/receipt','POST',{},buyer_token)
request('/orders/'+o['id']+'/receipt','POST',{},buyer_token)
request('/orders/missing',token=buyer_token,status=404)
request('/offers/missing',status=404)
request('/orders',token=buyer_token);request('/seller/orders',token=seller_token)
request('/search?q='+'x'*201,status=400)
request('/search?q=isbn');request('/search?q=isbn')
assets=rpc({'jsonrpc':'2.0','method':'media.getMetadata','params':{'assetId':'missing'},'id':1});assert 'error' in assets
auth,cookie=login('reader_a',secret['BUYER_PASSWORD'])
headers={'Cookie':cookie,'Origin':'https://localhost:18443','X-CSRF-Token':auth['csrfToken']}
request('/auth/refresh','POST',{},status=403,headers=dict(headers,Origin='https://invalid.example'))
request('/auth/refresh','POST',{},status=401,headers=dict(headers,**{'X-CSRF-Token':'bad'}))
rotated,new_cookie=request('/auth/refresh','POST',{},headers=headers)
request('/me',token=auth['accessToken'],status=401)
request('/auth/refresh','POST',{},status=401,headers=headers)
request('/me',token=rotated['accessToken'],status=401)
auth,cookie=login('reader_a',secret['BUYER_PASSWORD'])
request('/auth/logout','POST',{},headers={'Cookie':cookie,'Origin':'https://localhost:18443','X-CSRF-Token':auth['csrfToken']})
request('/me',token=auth['accessToken'],status=401)
result=dict(status='PASSED',httpChecks=len(checks),race=dict(requests=12,created=1,stockConflicts=11),refreshReplayRevokesFamily=True)
(root/'.runtime/contracts-result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
