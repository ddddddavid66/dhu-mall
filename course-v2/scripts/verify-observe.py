"""核对真实指标、Grafana 看板，并短暂停止交易服务验证告警触发和恢复。"""
from pathlib import Path
import base64
import json
import subprocess
import time
import urllib.parse
import urllib.request

root = Path(__file__).resolve().parents[1]
prometheus = 'http://127.0.0.1:19090'
credentials = json.loads((root/'.runtime/credentials.json').read_text())


def read(url, headers=None):
    return json.load(urllib.request.urlopen(urllib.request.Request(url,headers=headers or {}),timeout=15))


def query(expression):
    result = read(prometheus+'/api/v1/query?'+urllib.parse.urlencode({'query':expression}))
    assert result['status']=='success'
    return result['data']['result']


def wait(check, timeout=150):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            if value := check(): return value
        except (OSError,ValueError):
            pass
        time.sleep(2)
    raise AssertionError('Monitoring verification timed out')


def firing():
    return [alert for alert in read(prometheus+'/api/v1/alerts')['data']['alerts']
            if alert['labels'].get('alertname')=='CourseServiceDown' and alert['labels'].get('job')=='trade' and alert['state']=='firing']


wait(lambda:read('http://127.0.0.1:13000/api/health').get('database')=='ok')
targets = read(prometheus+'/api/v1/targets')['data']['activeTargets']
assert {target['labels']['job'] for target in targets if target['health']=='up'}>={'identity','catalog','trade','rabbitmq'}
metrics = {}
for name,expression in {
    'http':'sum(http_server_requests_seconds_count)',
    'jvmHeap':'sum(jvm_memory_used_bytes{area="heap"})',
    'redisCommands':'sum(lettuce_command_completion_seconds_count)',
    'databaseConnections':'sum(hikaricp_connections)',
    'rabbitmq':'rabbitmq_identity_info',
    'messagePublication':'sum(course_outbox_total)',
    'functionCalls':'sum(course_fn_calls_total)',
    'processCpu':'sum(process_cpu_usage)',
}.items():
    values = query(expression)
    assert values and float(values[0]['value'][1])>=0,(name,values)
    metrics[name] = float(values[0]['value'][1])

basic = base64.b64encode(('course:'+credentials['GRAFANA_PASSWORD']).encode()).decode()
dashboard = read('http://127.0.0.1:13000/api/dashboards/uid/yueji-course',{'Authorization':'Basic '+basic})['dashboard']
assert len(dashboard['panels'])==8
try:
    subprocess.run(['docker','stop','--time','10','yueji-v2-trade-1'],check=True,capture_output=True)
    alert = wait(firing)[0]
finally:
    subprocess.run(['docker','start','yueji-v2-trade-1'],check=True,capture_output=True)
wait(lambda:query('up{job="trade"}') and query('up{job="trade"}')[0]['value'][1]=='1')
wait(lambda:not firing())
record = dict(status='PASSED',targets={target['labels']['job']:target['health'] for target in targets},metrics=metrics,dashboardPanels=len(dashboard['panels']),alertFired=True,alertRecovered=True,alertName=alert['labels']['alertname'])
(root/'.runtime/observe-result.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
