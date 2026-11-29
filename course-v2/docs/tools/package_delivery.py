"""按白名单整理本地课程交付；不发布个人信息或运行凭据。"""
from pathlib import Path
import hashlib
import json
import subprocess
import zipfile

root = Path(__file__).resolve().parents[2]
runtime = root / '.runtime'
output = root / 'deliverables'
output.mkdir(exist_ok=True)
qa = json.loads((runtime / 'document-qa-result.json').read_text(encoding='utf8'))
assert qa['status'] == 'PASSED'
for document in qa['documents']:
    assert hashlib.sha256((output / document['name']).read_bytes()).hexdigest() == document['sha256']

# 严禁凭据跟随源码、二进制或证据归档，即使它出现在意外的测试结果中。
credentials = json.loads((runtime / 'credentials.json').read_text(encoding='utf8'))
secrets = [value.encode() for value in credentials.values() if isinstance(value, str) and len(value) >= 12]


def safe_bytes(file):
    data = file.read_bytes()
    assert not any(value in data for value in secrets), 'Sensitive value in ' + file.name
    return data


files = subprocess.check_output(['git', 'ls-files', '-z', '--', 'course-v2', '.github/workflows/course-v2.yml'], cwd=root.parent).decode().split('\0')
with zipfile.ZipFile(output / '阅集新版-源码与部署.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for name in sorted(filter(None, files)):
        parts = Path(name).parts
        assert not set(parts) & {'.runtime', 'deliverables', 'node_modules', 'target', '.git'}
        archive.writestr(name, safe_bytes(root.parent / name))

with zipfile.ZipFile(output / '阅集新版-可执行程序.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for module, jar in [('backend', 'course-service'), ('registry', 'course-registry'), ('gateway', 'course-gateway')]:
        file = root / module / 'target' / (jar + '-0.1.0.jar')
        archive.writestr(module + '/' + file.name, safe_bytes(file))
    for file in sorted((root / 'frontend' / 'dist').rglob('*')):
        if file.is_file():
            archive.writestr('frontend/dist/' + file.relative_to(root / 'frontend' / 'dist').as_posix(), safe_bytes(file))
    archive.writestr('release-manifest.json', safe_bytes(runtime / 'deployed-manifest.json'))

evidence = output / '验证记录'
evidence.mkdir(exist_ok=True)
names = [
    'core-result.json', 'contracts-result.json', 'reports-result.json', 'events-result.json',
    'browser-result.json', 'cover-result.json', 'faas-result.json', 'loadbalancer-result.json',
    'tracing-result.json', 'observe-result.json', 'coverage-result.json', 'report-browser-result.json',
    'ci-result.json', 'deployment-result.json', 'deployed-manifest.json', 'document-qa-result.json',
    'final-health-result.json', 'ansible-idempotency-result.json',
    'batch/result.json', 'batch/live-result.json', 'batch/demo-result.json',
    'batch/import-result.json', 'batch/live-import-result.json',
    'batch/job.log', 'batch/live-job.log', 'batch/result.tsv', 'batch/live-result.tsv',
    'coverage/jacoco.xml', 'reports-simulated.png', 'reports-live.png', 'monitoring-dashboard.png',
]
for name in names:
    file = runtime / name
    assert file.exists(), 'Missing evidence ' + name
    target = evidence / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(safe_bytes(file))
for file in (runtime / 'coverage').rglob('*'):
    if file.is_file() and (file.suffix == '.exec' or 'html' in file.relative_to(runtime / 'coverage').parts):
        target = evidence / file.relative_to(runtime)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(safe_bytes(file))
# 托管 CI 与本机结果各自留存，避免把不同环境的数量混在一起。
hosted = runtime / 'ci-tests-final' / 'course-v2' / '.runtime'
if not hosted.exists():
    hosted = runtime / 'ci-tests-final' / '.runtime'
assert hosted.exists(), 'Missing hosted CI evidence'
for file in hosted.rglob('*result.json'):
    target = evidence / '托管CI' / file.relative_to(hosted)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(safe_bytes(file))

instructions = '''阅集商城课程新版交付说明

1. 先阅读 02-系统设计与安装使用手册.docx。当前商城 https://localhost:18443。
2. 买家 reader_a，卖家 merchant_a / merchant_b / merchant_c；密码仅在原工程 .runtime/credentials.json，不随包分发。
3. 01 为需求及17项技术验收，02 包含架构、数据、API、安装和使用，03 为真实测试报告。
4. 源码包包含新版代码、迁移、Docker Compose、Ansible、函数、Hadoop及GitHub Actions；旧商城保留于原目录。
5. 可执行程序包包含三个Java21可执行JAR和前端dist；完整环境仍需按手册通过Compose部署依赖。
   release-manifest.json 指向CI已测试的五个不可变镜像。首次部署使用prepare.py生成本机随机凭据；保留既有数据卷时沿用原凭据。
6. 验证记录区分本机与托管CI。Hadoop SIMULATED为生成数据，LIVE_DEMO为本地模拟付款快照；两类来源分开显示。
7. Hadoop维护演示：python scripts/demo-batch.py；过程短暂停商城并在结束时恢复。不要并发运行下单验收。
8. 停止环境使用同一Compose文件组合的stop命令，保留数据库和文件卷；不使用删除卷选项。
9. 文档含从原设计文档引用的个人封面信息，仅作本地课程交付；不得直接提交到公开仓库。
10. 支付和物流为课程模拟，未执行多机生产部署或持续性能压测。AI辅助与学生复核状态见测试报告及docs/AI_RECORD.md。
'''
(output / '交付说明.txt').write_text(instructions, encoding='utf-8-sig')
manifest = []
for file in sorted(output.rglob('*')):
    if file.is_file() and file.name != '文件校验.json':
        manifest.append(dict(path=file.relative_to(output).as_posix(), bytes=file.stat().st_size, sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
(output / '文件校验.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps({'status': 'PASSED', 'files': len(manifest), 'bytes': sum(item['bytes'] for item in manifest)}, ensure_ascii=False))
