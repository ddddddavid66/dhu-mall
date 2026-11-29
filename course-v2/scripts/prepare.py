"""只生成本机随机凭据；已有配置不覆盖，不初始化已有数据库卷。"""
from pathlib import Path
import secrets
import json

root=Path(__file__).resolve().parents[1]
r=root/'.runtime';r.mkdir(exist_ok=True)
config=r/'credentials.json'
if not config.exists():
    values={k:secrets.token_hex(24) for k in ('DB_PASSWORD','MYSQL_ROOT_PASSWORD','REDIS_PASSWORD','MQ_PASSWORD','JWT_KEY','SERVICE_KEY','BUYER_PASSWORD','SELLER_PASSWORD','GRAFANA_PASSWORD')}
    config.write_text(json.dumps(values,indent=2),encoding='utf8');config.chmod(0o600)
v=json.loads(config.read_text())
if 'GRAFANA_PASSWORD' not in v:
    v['GRAFANA_PASSWORD']=secrets.token_hex(24)
    config.write_text(json.dumps(v,indent=2),encoding='utf8')
v.update(APP_ROLE='identity',ALLOWED_ORIGIN='https://localhost:18443',RABBITMQ_DEFAULT_USER='course',RABBITMQ_DEFAULT_PASS=v['MQ_PASSWORD'])
fn=r/'fn-function.json'
if fn.exists():v['FN_FUNCTION_ID']=json.loads(fn.read_text(encoding='utf-8-sig'))['id']
(r/'secrets.env').write_bytes(''.join(f'{k}={value}\n' for k,value in v.items()).encode())
sql=[]
for name in ('identity','catalog','trade'):
    sql += [f'CREATE DATABASE IF NOT EXISTS course_{name} CHARACTER SET utf8mb4;',f"CREATE USER IF NOT EXISTS '{name}'@'%' IDENTIFIED BY '{v['DB_PASSWORD']}';",f"GRANT ALL ON course_{name}.* TO '{name}'@'%';"]
(r/'init.sql').write_bytes('\n'.join(sql).encode())
if not (r/'release.env').exists():
    (r/'release.env').write_bytes(b'SERVICE_IMAGE=yueji-v2-service:0.1\nWEB_IMAGE=yueji-v2-web:0.1\nREGISTRY_IMAGE=yueji-v2-registry:0.1\nGATEWAY_IMAGE=yueji-v2-gateway:0.1\n')
print('Random local configuration prepared; secrets omitted.')

from datetime import datetime,timedelta,timezone
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
tls=r/'tls';tls.mkdir(exist_ok=True)
if not (tls/'fullchain.pem').exists():
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Yueji course localhost')])
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
          .not_valid_before(datetime.now(timezone.utc)-timedelta(minutes=5)).not_valid_after(datetime.now(timezone.utc)+timedelta(days=30))
          .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),critical=False).sign(key,hashes.SHA256()))
    (tls/'privkey.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    (tls/'fullchain.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
