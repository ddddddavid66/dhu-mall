"""真实HDFS/YARN批处理，记录快照、任务计数与独立校验结果。"""
from pathlib import Path
import subprocess,json,re,urllib.request,argparse
from batch_inputs import prepare_input
root=Path(__file__).resolve().parents[1]
r=root/'.runtime/batch';r.mkdir(parents=True,exist_ok=True)
parser=argparse.ArgumentParser()
parser.add_argument('--source',choices=['SIMULATED','LIVE_DEMO'],default='SIMULATED')
batch=prepare_input(r,parser.parse_args().source)
run=batch.run_id
def docker(*args,output=None):
    cmd=['docker','compose','-f','infra/compose.batch.yml',*args]
    result=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    if output:output.write_text(result.stdout,encoding='utf8')
    if result.returncode:raise RuntimeError(result.stdout[-5000:])
    return result.stdout
expected=batch.expected
docker('up','-d')
import time
for i in range(30):
    try:
        response=json.load(urllib.request.urlopen('http://127.0.0.1:18088/ws/v1/cluster/nodes',timeout=5))
        if response.get('nodes',{}).get('node'):break
    except (OSError,ValueError):pass
    time.sleep(2)
else:raise RuntimeError('YARN node did not become ready')
(r/'DailySales.java').write_bytes((root/'batch/DailySales.java').read_bytes())
path=f'/sales/{batch.source}/{run}'
output=r/(batch.prefix+'result.tsv')
script=f'''mkdir -p /work/classes; javac -cp "$(hadoop classpath)" -d /work/classes /work/DailySales.java; jar cf /work/daily-sales.jar -C /work/classes .; hdfs dfsadmin -safemode wait; hdfs dfs -mkdir -p {path}/input; hdfs dfs -put /work/{batch.input_dir.name}/part0.tsv /work/{batch.input_dir.name}/part1.tsv {path}/input/; hadoop jar /work/daily-sales.jar DailySales {path}/input {path}/output; hdfs dfs -test -e {path}/output/_SUCCESS; hdfs dfs -cat {path}/output/part-r-00000 > /work/{output.name}; hdfs dfsadmin -report'''
log=docker('run','--rm','client','bash','-ec',script,output=r/(batch.prefix+'job.log'))
actual={}
rows=[]
for line in output.read_text(encoding='utf8').splitlines():
    date,shop,book,quantity,cents=line.split('\t');actual['\t'.join((date,shop,book))]=[int(quantity),int(cents)]
    rows.append(dict(date=date,shopId=shop,bookId=book,quantity=int(quantity),cents=int(cents)))
assert actual==expected,'MapReduce output differs from independent aggregation'
assert re.search(r'Launched map tasks\s*=\s*2',log) and re.search(r'Launched reduce tasks\s*=\s*1',log)
application=re.search(r'application_\d+_\d+',log).group()
record=dict(status='PASSED',applicationId=application,source=batch.source,runId=run,inputRows=batch.input_rows,groups=len(actual),mapTasks=2,reduceTasks=1,exactTotals=True,hdfsPath=path)
(r/(batch.prefix+'result.json')).write_text(json.dumps(record,indent=2),encoding='utf8')
(r/(batch.prefix+'import.json')).write_text(json.dumps(dict(source=batch.source,runId=run,dates=sorted({row['date'] for row in rows}),rows=rows)),encoding='utf8')
print(json.dumps(record))
