"""收集三个独立进程真实执行数据，按业务服务及认证支持类检查分支覆盖。"""
from pathlib import Path
import subprocess,xml.etree.ElementTree as ET,json,hashlib
root=Path(__file__).resolve().parents[1];r=root/'.runtime/coverage';r.mkdir(exist_ok=True)
cli=root/'.runtime/tools/jacoco-cli.jar'
for role,port in [('identity',16301),('catalog',16302),('trade',16303)]:
    subprocess.run(['java','-jar',str(cli),'dump','--address','127.0.0.1','--port',str(port),'--destfile',str(r/(role+'.exec'))],check=True)
subprocess.run(['java','-jar',str(cli),'merge',*(str(r/(role+'.exec')) for role in ('identity','catalog','trade')),'--destfile',str(r/'all.exec')],check=True)
subprocess.run(['java','-jar',str(cli),'report',str(r/'all.exec'),'--classfiles',str(root/'backend/target/classes'),'--sourcefiles',str(root/'backend/src/main/java'),'--xml',str(r/'jacoco.xml'),'--html',str(r/'html')],check=True)
report=ET.parse(r/'jacoco.xml').getroot();covered=missed=0;classes=[]
for c in report.findall('package/class'):
    if not (c.get('name').endswith('Service') or c.get('name').endswith('/Support') or c.get('name').endswith('/EventWorker')):continue
    counter=next((x for x in c.findall('counter') if x.get('type')=='BRANCH'),None)
    if counter is None:continue
    a,b=int(counter.get('covered')),int(counter.get('missed'));covered+=a;missed+=b
    classes.append(dict(name=c.get('name'),covered=a,missed=b))
ratio=covered/(covered+missed)
class_hash=hashlib.sha256()
for file in sorted((root/'backend/target/classes').rglob('*.class')):
    class_hash.update(file.relative_to(root/'backend/target/classes').as_posix().encode());class_hash.update(file.read_bytes())
result=dict(status='PASSED' if ratio>=.8 else 'FAILED',covered=covered,missed=missed,ratio=ratio,classes=classes,classFilesSha256=class_hash.hexdigest(),scope=['*Service','Support','EventWorker'])
(root/'.runtime/coverage-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
assert ratio>=.8,'Business branch coverage below 80%'
