"""验证真实卖家上传→RabbitMQ→Fn→资产就绪→商品引用闭环。"""
from pathlib import Path
import json,io,time,uuid,urllib.request,urllib.error
from PIL import Image
from importlib.machinery import SourceFileLoader
root=Path(__file__).resolve().parents[1]
smoke=SourceFileLoader('smoke',str(root/'scripts/smoke-core.py')).load_module()
credentials=json.loads((root/'.runtime/credentials.json').read_text())
token=smoke.login('merchant_a',credentials['SELLER_PASSWORD'])
fixture=smoke.call('/seller/offers','POST',dict(bookId='1',price='29.90',stock=3),token,201)
image=io.BytesIO();Image.new('RGB',(1200,800),'#275d50').save(image,'PNG')
boundary='course'+uuid.uuid4().hex
body=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="cover.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+image.getvalue()+f'\r\n--{boundary}--\r\n'.encode())
request=urllib.request.Request(smoke.base+'/media/covers',data=body,headers={'Authorization':'Bearer '+token,'Content-Type':'multipart/form-data; boundary='+boundary})
response=urllib.request.urlopen(request,timeout=10);assert response.status==202
asset=json.load(response)
for i in range(70):
    state=smoke.call('/media/covers/'+asset['assetId'],token=token)
    if state['status'] in ('READY','FAILED'):break
    time.sleep(1)
assert state['status']=='READY',state
offer=smoke.call('/offers/'+fixture['id'])
updated=smoke.call('/seller/offers/'+offer['id'],'PATCH',dict(version=offer['version'],coverAssetId=asset['assetId']),token)
assert updated['coverAssetId']==asset['assetId']
data=urllib.request.urlopen(smoke.base+'/media/files/'+asset['assetId']).read()
assert Image.open(io.BytesIO(data)).size==(320,213)
record=dict(status='PASSED',assetId=asset['assetId'],offerId=offer['id'],size=[320,213],attempts=state['attempts'])
(root/'.runtime/cover-result.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
