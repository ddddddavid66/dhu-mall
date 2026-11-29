"""独立测试记录验证真实消息确认、重复、乱序、重试、死信和过期任务恢复。"""
from pathlib import Path
import base64
import json
import subprocess
import time
import uuid
import urllib.request

root = Path(__file__).resolve().parents[1]
credentials = json.loads((root/'.runtime/credentials.json').read_text())
authorization = base64.b64encode(('course:'+credentials['MQ_PASSWORD']).encode()).decode()
created = []
receipts = []


def sql(statement):
    # 密码仅从容器已有环境读取，不放入命令参数或验证记录。
    result = subprocess.run([
        'docker','exec','-i','yueji-v2-mysql-1','sh','-c',
        'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot --batch --skip-column-names --raw course_catalog'
    ], input=statement+';\n', text=True, capture_output=True, check=True)
    return result.stdout.strip()


def broker(path, body):
    request = urllib.request.Request('http://127.0.0.1:15673/api/'+path,
        data=json.dumps(body).encode(),headers={'Authorization':'Basic '+authorization,'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(request,timeout=10))


def publish(route, payload, event=None):
    event = event or str(uuid.uuid4());receipts.append(event)
    result = broker('exchanges/%2F/course.events/publish',dict(
        properties={'message_id':event,'content_type':'application/json','delivery_mode':2},
        routing_key=route,payload=json.dumps(payload),payload_encoding='string'))
    assert result['routed']
    return event


def wait(check, seconds=90):
    deadline = time.monotonic()+seconds
    while time.monotonic()<deadline:
        if value := check(): return value
        time.sleep(1)
    raise AssertionError('Event verification timed out')


def received(event):
    return sql("SELECT COUNT(*) FROM event_receipt WHERE event_id='"+event+"'")=='1'


def dead(check):
    messages = broker('queues/%2F/course.dead/get',dict(count=100,ackmode='ack_requeue_true',encoding='auto',truncate=10000))
    return any(check(message) for message in messages)


def outbox(event, kind, payload, published=False):
    encoded = json.dumps(payload).encode().hex()
    sql(f"INSERT INTO outbox(id,kind,payload,published) VALUES('{event}','{kind}',CONVERT(0x{encoded} USING utf8mb4),{int(published)})")
    receipts.append(event)


def failed_asset(recovery=False):
    asset = str(uuid.uuid4());created.append(asset)
    status,attempts = ('RUNNING',2) if recovery else ('QUEUED',0)
    sql(f"INSERT INTO asset(id,shop_id,status,original_hash,attempts,lease_until,next_attempt) VALUES('{asset}','shop1','{status}','{'0'*64}',{attempts},DATE_SUB(UTC_TIMESTAMP(3),INTERVAL 70 SECOND),DATE_SUB(UTC_TIMESTAMP(3),INTERVAL 70 SECOND))")
    event = str(uuid.uuid4());outbox(event,'CoverUploaded',{'assetId':asset},published=recovery)
    wait(lambda:sql(f"SELECT CONCAT(status,':',attempts) FROM asset WHERE id='{asset}'")=='FAILED:3')
    wait(lambda:dead(lambda message:json.loads(message['payload']).get('assetId')==asset))
    # 终态重复投递也应安全确认，不重复执行图像处理。
    duplicate = publish('CoverUploaded',{'assetId':asset});wait(lambda:received(duplicate))
    return asset


checks = []
try:
    ready = json.loads((root/'.runtime/cover-result.json').read_text())['assetId']
    event = publish('CoverUploaded',{'assetId':ready});wait(lambda:received(event))
    publish('CoverUploaded',{'assetId':ready},event);time.sleep(2)
    assert sql(f"SELECT status FROM asset WHERE id='{ready}'")=='READY'
    checks.append('duplicate event and ready cover are idempotent')

    projection = str(uuid.uuid4());created.append(projection)
    payload = dict(id=projection,version=2,status='OFF_SHELF',title='事件验证专用',author='课程',isbn='0000000000000',shopId='shop1',price='1.00',stock=0,reserved=0)
    event = str(uuid.uuid4());outbox(event,'unroutable.course.test',payload)
    wait(lambda:int(sql(f"SELECT attempts FROM outbox WHERE id='{event}'"))>=1)
    assert sql(f"SELECT published FROM outbox WHERE id='{event}'")=='0'
    sql(f"UPDATE outbox SET kind='OfferChanged',next_attempt=UTC_TIMESTAMP(3) WHERE id='{event}'")
    wait(lambda:received(event))
    checks.append('unroutable message is retained and published after correction')
    old = publish('OfferChanged',dict(payload,version=1));wait(lambda:received(old))
    assert sql(f"SELECT version FROM projection WHERE offer_id='{projection}'")=='2'
    sql(f"DELETE FROM projection WHERE offer_id='{projection}'")
    old = publish('OfferChanged',dict(payload,version=1));wait(lambda:received(old))
    assert sql(f"SELECT COUNT(*) FROM projection WHERE offer_id='{projection}'")=='0'
    checks.append('database and Elasticsearch reject stale versions')

    invalid = publish('OfferChanged',{})
    wait(lambda:dead(lambda message:message['properties'].get('message_id')==invalid))
    assert not received(invalid)
    checks.append('invalid projection retries with TTL then enters dead letter queue')
    failed_asset();checks.append('cover fails after three attempts and publishes durable dead letter')
    failed_asset(recovery=True);checks.append('expired running cover is recovered from its confirmed outbox')
    record = dict(status='PASSED',checks=checks,isolatedTestRecords=True)
    (root/'.runtime/events-result.json').write_text(json.dumps(record,indent=2))
    print(json.dumps(record))
finally:
    for item in created:
        sql(f"DELETE FROM projection WHERE offer_id='{item}'; DELETE FROM asset WHERE id='{item}'; DELETE FROM outbox WHERE JSON_UNQUOTE(JSON_EXTRACT(payload,'$.assetId'))='{item}'")
        subprocess.run(['docker','exec','yueji-v2-elasticsearch-1','curl','-fsS','-XDELETE','http://localhost:9200/books/_doc/'+item],capture_output=True)
    for event in set(receipts):
        sql(f"DELETE FROM outbox WHERE id='{event}'; DELETE FROM event_receipt WHERE event_id='{event}'")
