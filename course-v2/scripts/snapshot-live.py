"""在维护窗口停服务前导出已付款明细，快照不混入批量模拟数据。"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import argparse
import json
import urllib.request
from batch_inputs import canonical_hash

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--date',default=datetime.now(timezone(timedelta(hours=8))).date().isoformat())
day=parser.parse_args().date
key=json.loads((root/'.runtime/credentials.json').read_text())['SERVICE_KEY']
request=urllib.request.Request('http://127.0.0.1:18083/internal/analytics/order-lines?date='+day,headers={'X-Service-Key':key})
lines=json.load(urllib.request.urlopen(request,timeout=20))
assert len(lines)>=2,'LIVE_DEMO 演示需先完成至少两笔模拟付款'
record=dict(source='LIVE_DEMO',date=day,lines=lines,sha256=canonical_hash(lines))
target=root/'.runtime/batch';target.mkdir(exist_ok=True)
(target/'live-orders.json').write_text(json.dumps(record,indent=2),encoding='utf8')
print(json.dumps(dict(source=record['source'],date=day,paidOrderLines=len(lines),sha256=record['sha256'])))
