from pathlib import Path
import hashlib,json,urllib.request,argparse,tarfile,shutil
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--observe',action='store_true')
args=parser.parse_args()
for name,artifact in json.loads((root/'infra/tool-lock.json').read_text()).items():
    if artifact.get('group')=='observe' and not args.observe:continue
    target=root/'.runtime'/name;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        with urllib.request.urlopen(artifact['url'],timeout=60) as response:target.write_bytes(response.read())
    assert hashlib.sha256(target.read_bytes()).hexdigest()==artifact['sha256'],name+' checksum mismatch'
if args.observe:
    runtime=root/'.runtime'
    if not (runtime/'skywalking-agent/skywalking-agent.jar').exists():
        with tarfile.open(runtime/'skywalking.tgz') as archive:
            assert all(Path(member.name).parts[0]=='skywalking-agent' for member in archive.getmembers())
            archive.extractall(runtime,filter='data')
    agent=runtime/'skywalking-agent'
    for plugin in ('apm-spring-cloud-gateway-4.x-plugin-9.8.0.jar','apm-springmvc-annotation-6.x-plugin-9.8.0.jar'):
        shutil.copyfile(agent/'optional-plugins'/plugin,agent/'plugins'/plugin)
print('Pinned coverage tools verified'+('; observation agent prepared' if args.observe else ''))
