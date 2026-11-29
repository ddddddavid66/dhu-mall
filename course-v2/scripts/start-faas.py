"""创建或复用本机Fn应用与函数，不覆盖已有平台数据卷。"""
from pathlib import Path
import subprocess,time,json,urllib.request,urllib.error
root=Path(__file__).resolve().parents[1]
runtime=root/'.runtime';runtime.mkdir(exist_ok=True)
network=subprocess.run(['docker','network','inspect','yueji-v2'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
if network.returncode:subprocess.run(['docker','network','create','yueji-v2'],check=True)
subprocess.run(['docker','compose','-f','infra/compose.faas.yml','up','-d'],cwd=root,check=True)
base='http://127.0.0.1:18081/v2'
def request(path,body=None):
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=10))
for i in range(30):
    try:request('/apps');break
    except (OSError,ValueError):time.sleep(2)
else:raise RuntimeError('Fn did not become ready')
app_file=runtime/'fn-app.json'
if app_file.exists():app=json.loads(app_file.read_text(encoding='utf-8-sig'))
else:
    apps=request('/apps').get('items',[])
    app=next((a for a in apps if a['name']=='yueji'),None) or request('/apps',{'name':'yueji'})
    app_file.write_text(json.dumps(app))
function_file=runtime/'fn-function.json'
if function_file.exists():function=json.loads(function_file.read_text(encoding='utf-8-sig'))
else:
    functions=request('/fns?app_id='+app['id']).get('items',[])
    function=next((f for f in functions if f['name']=='thumbnail'),None) or request('/fns',{'name':'thumbnail','app_id':app['id'],'image':'yueji-thumbnail:0.1','format':'http-stream','memory':256,'timeout':30,'idle_timeout':30})
    function_file.write_text(json.dumps(function))
print('Fn application and thumbnail function ready:',function['id'])
