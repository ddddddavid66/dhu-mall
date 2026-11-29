"""真实HTTP验证买卖、幂等、越权及库存；结果不含凭据。"""
from pathlib import Path
import urllib.request
import urllib.error
import json
import uuid
import time

root=Path(__file__).resolve().parents[1]
credentials=json.loads((root/'.runtime/credentials.json').read_text())
base='http://127.0.0.1:18080/api/v1'
checks=[]
def call(path,method='GET',body=None,token=None,status=200,key=None):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    if key:headers['Idempotency-Key']=key
    request=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else (b'' if method=='POST' else None),headers=headers,method=method)
    try:response=urllib.request.urlopen(request,timeout=15)
    except urllib.error.HTTPError as error:response=error
    value=json.loads(response.read())
    assert response.status==status,(method,path,response.status,value)
    checks.append(dict(method=method,path=path,status=status))
    return value
def login(name,password):return call('/auth/login','POST',dict(username=name,password=password))['accessToken']
def main():
    buyer=login('reader_a',credentials['BUYER_PASSWORD'])
    seller=login('merchant_a',credentials['SELLER_PASSWORD'])
    other=login('merchant_b',credentials['SELLER_PASSWORD'])
    # 每次使用本次创建的库存，避免历史并发测试耗尽的商品干扰恢复检查。
    offer=call('/seller/offers','POST',dict(bookId='1',price='29.90',stock=10),seller,201)
    assert any(item['id']==offer['id'] for item in call('/seller/offers',token=seller))
    body=dict(offerId=offer['id'],quantity=1,expectedPrice=offer['price']);key=str(uuid.uuid4())
    order=call('/orders','POST',body,buyer,201,key)
    assert call('/orders','POST',body,buyer,201,key)==order
    call('/orders','POST',dict(body,quantity=2),buyer,409,key)
    call('/seller/offers/'+offer['id'],'PATCH',dict(version=offer['version'],status='OFF_SHELF'),other,404)
    call('/orders/'+order['id'],token=other,status=404)
    paid=call('/orders/'+order['id']+'/mock-payment','POST',{},buyer)
    assert paid['status']=='PAID'
    assert call('/orders/'+order['id']+'/mock-payment','POST',{},buyer)['amount']==paid['amount']
    call('/orders/'+order['id']+'/cancel','POST',{},buyer,409)
    call('/seller/orders/'+order['id']+'/shipment','POST',dict(carrier='课程虚构物流',trackingNo='DEMO-'+order['id']),seller)
    completed=call('/orders/'+order['id']+'/receipt','POST',{},buyer)
    assert completed['status']=='COMPLETED'
    for attempt in range(20):
        result=call('/search?q=')
        if result['items']:break
        time.sleep(1)
    assert result['items']
    (root/'.runtime/core-result.json').write_text(json.dumps(dict(status='PASSED',checks=checks,orderId=order['id'],offerId=offer['id']),indent=2))
    print('Core checks passed:',len(checks))
if __name__=='__main__':main()
