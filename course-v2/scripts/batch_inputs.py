"""为模拟数据与本地交易快照分别准备可复查的 MapReduce 输入。"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import random
import uuid


@dataclass(frozen=True)
class BatchInput:
    source: str
    run_id: str
    input_dir: Path
    prefix: str
    input_rows: int
    expected: dict


def canonical_hash(rows):
    content=json.dumps(rows,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(content).hexdigest()


def prepare_input(work,source):
    if source=='SIMULATED':
        rng=random.Random(42)
        rows=[]
        for index in range(10000):
            quantity=rng.randrange(1,5)
            # 保留固定随机种子和明确的统计日期，便于独立复算。
            book=str(rng.randrange(1,21))
            cents=quantity*rng.randrange(1000,10000)
            rows.append((f'SIM-{index}','2026-11-'+str(22+index%7),'shop'+str(index%3+1),book,quantity,cents))
        prefix=''
    elif source=='LIVE_DEMO':
        snapshot=json.loads((work/'live-orders.json').read_text(encoding='utf8'))
        assert snapshot['source']==source and canonical_hash(snapshot['lines'])==snapshot['sha256']
        assert len(snapshot['lines'])>=2,'LIVE_DEMO 演示需先完成至少两笔模拟付款'
        rows=[]
        for item in sorted(snapshot['lines'],key=lambda line:line['orderItemId']):
            assert item['paidDate']==snapshot['date']
            assert all(isinstance(item[field],int) and not isinstance(item[field],bool) and item[field]>0 for field in ('quantity','paidCents'))
            rows.append((item['orderItemId'],item['paidDate'],item['shopId'],item['bookId'],item['quantity'],item['paidCents']))
        prefix='live-'
    else:
        raise ValueError('Unsupported analytics source')
    folder=work/(prefix+'input');folder.mkdir(parents=True,exist_ok=True)
    expected={}
    with (folder/'part0.tsv').open('w',encoding='utf8',newline='\n') as first,(folder/'part1.tsv').open('w',encoding='utf8',newline='\n') as second:
        for index,row in enumerate(rows):
            (first if index%2==0 else second).write('\t'.join(map(str,row))+'\n')
            key='\t'.join(row[1:4]);total=expected.setdefault(key,[0,0]);total[0]+=row[4];total[1]+=row[5]
    run_id='run-'+uuid.uuid4().hex[:12]
    record=dict(source=source,runId=run_id,rows=len(rows),sha256={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in ('part0.tsv','part1.tsv')})
    (work/(prefix+'snapshot.json')).write_text(json.dumps(record,indent=2),encoding='utf8')
    return BatchInput(source,run_id,folder,prefix,len(rows),expected)
