from pathlib import Path
import os,subprocess,json,re
sha=os.environ['GITHUB_SHA'];prefix='ghcr.io/ddddddavid66/dhu-mall/course-v2-'
images={}
for name,local in [('service','yueji-v2-service:0.1'),('registry','yueji-v2-registry:0.1'),('gateway','yueji-v2-gateway:0.1'),('web','yueji-v2-web:0.1'),('thumbnail','yueji-thumbnail:0.1')]:
    remote=prefix+name+':'+sha
    subprocess.run(['docker','tag',local,remote],check=True)
    subprocess.run(['docker','push',remote],check=True)
    refs=json.loads(subprocess.check_output(['docker','image','inspect',remote,'--format','{{json .RepoDigests}}'],text=True))
    images[name]=next(ref for ref in refs if ref.startswith(prefix+name+'@sha256:'))
Path('.runtime/release-manifest.json').write_text(json.dumps(dict(sha=sha,images=images),indent=2))
