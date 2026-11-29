"""只部署当前可信提交的候选digest，失败回退上一镜像清单。"""
from pathlib import Path
import json,subprocess,os,re,shutil,urllib.request
from fn_probe import probe
root=Path(__file__).resolve().parents[1]
manifest=json.loads(Path(__import__('sys').argv[1]).read_text())
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
assert manifest['sha']==commit==os.environ['GITHUB_SHA']
assert os.environ['GITHUB_REPOSITORY']=='ddddddavid66/dhu-mall' and os.environ['GITHUB_REF']=='refs/heads/course/v2-17'
runtime=Path.home()/'.local/share/yueji-course-runtime'
assert (runtime/'credentials.json').exists(),'Persistent runtime must be provisioned before deployment'
link=root/'.runtime'
if not link.exists():link.symlink_to(runtime,target_is_directory=True)
images=manifest['images']
assert set(images)=={'service','registry','gateway','web','thumbnail'},'Incomplete image manifest'
for key,value in images.items():
    assert re.fullmatch(r'ghcr\.io/ddddddavid66/dhu-mall/course-v2-[a-z]+@sha256:[0-9a-f]{64}',value),(key,'invalid image reference')
    subprocess.run(['docker','pull',value],check=True)
release=runtime/'release.env';previous=release.read_bytes() if release.exists() else None
lines=''.join(key+'='+images[name]+'\n' for key,name in [('SERVICE_IMAGE','service'),('REGISTRY_IMAGE','registry'),('GATEWAY_IMAGE','gateway'),('WEB_IMAGE','web')])
ansible=str(Path.home()/'.local/share/yueji-ansible/bin/ansible-playbook')
function=json.loads((runtime/'fn-function.json').read_text(encoding='utf-8-sig'))
function_url='http://127.0.0.1:18081/v2/fns/'+function['id']
previous_function=json.load(urllib.request.urlopen(function_url,timeout=15))

def set_function_image(image):
    request=urllib.request.Request(function_url,method='PUT',data=json.dumps({'image':image}).encode(),headers={'Content-Type':'application/json'})
    urllib.request.urlopen(request,timeout=15).read()

try:
    release.write_text(lines)
    subprocess.run([ansible,'ops/deploy.yml'],cwd=root,check=True)
    set_function_image(images['thumbnail'])
    function_probe=probe(function['id'])
    (runtime/'deployed-manifest.json').write_text(json.dumps(manifest,indent=2))
    (runtime/'deployment-result.json').write_text(json.dumps(dict(status='PASSED',sha=commit,immutableImages=images,functionProbe=function_probe),indent=2))
except Exception:
    shutil.copyfile(release,runtime/'failed-candidate.env')
    try:
        if previous is not None:
            release.write_bytes(previous);subprocess.run([ansible,'ops/deploy.yml'],cwd=root,check=True)
    finally:
        set_function_image(previous_function['image'])
    raise
