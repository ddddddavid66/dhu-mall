"""核对Fn冷启动、真实缩略图、空闲回收和重复调用结果。"""
from pathlib import Path
import io,json,time,hashlib,subprocess,urllib.request
from PIL import Image
root=Path(__file__).resolve().parents[1]
runtime=root/'.runtime'
function=json.loads((runtime/'fn-function.json').read_text(encoding='utf-8-sig'))
function=json.load(urllib.request.urlopen('http://127.0.0.1:18081/v2/fns/'+function['id'],timeout=10))
payload=io.BytesIO();Image.new('RGB',(1200,800),'#275d50').save(payload,'PNG')
def containers():
    return subprocess.check_output(['docker','ps','--filter','ancestor='+function['image'],'--format','{{.ID}}'],text=True).split()
def invoke():
    request=urllib.request.Request('http://127.0.0.1:18081/invoke/'+function['id'],data=payload.getvalue(),headers={'Content-Type':'image/png'})
    result=urllib.request.urlopen(request,timeout=40).read();assert Image.open(io.BytesIO(result)).size==(320,213)
    return result
first=invoke();first_ids=containers();assert first_ids
assert invoke()==first
deadline=time.monotonic()+50
while containers() and time.monotonic()<deadline:time.sleep(2)
assert not containers(),'函数实例未在空闲期限内回收'
second=invoke();second_ids=containers()
assert second==first and second_ids and not set(first_ids)&set(second_ids)
record=dict(status='PASSED',size=[320,213],sha256=hashlib.sha256(first).hexdigest(),coldContainers=first_ids,nextContainers=second_ids,idleRecycle=True,repeatedResultIdentical=True)
(runtime/'faas-result.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
