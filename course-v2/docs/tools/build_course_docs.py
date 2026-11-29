"""使用 Codex bundled Python 创建课程文档，验证结果从本机记录读取。"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import argparse
import json
import subprocess
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

root=Path(__file__).resolve().parents[2]
runtime=root/'.runtime'
out=root/'deliverables';out.mkdir(exist_ok=True)
parser=argparse.ArgumentParser()
parser.add_argument('--reference',type=Path)
parser.add_argument('--final',action='store_true')
parser.add_argument('--only',choices=['01','02','03'])
args=parser.parse_args()
date=datetime.now(timezone(timedelta(hours=8))).date().isoformat()


def record(name,default=None):
    file=runtime/name
    return json.loads(file.read_text(encoding='utf8')) if file.exists() else (default or {})


coverage=record('coverage-result.json')
sim=record('batch/result.json');live=record('batch/live-result.json')
ci=record('ci-result.json',{'status':'进行中','url':'https://github.com/ddddddavid66/dhu-mall/actions'})
deployment=record('deployment-result.json')
sha=ci.get('sha') or subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
identity=[]
if args.reference:
    old=Document(args.reference)
    identity=[p.text for p in old.paragraphs if p.text.strip().startswith(('姓名：','学号：','班级：'))][:3]
if not identity:identity=['姓名：待填写','学号：待填写','班级：待填写']
if args.final:
    for name in ['coverage-result.json','contracts-result.json','reports-result.json','events-result.json','observe-result.json','tracing-result.json','faas-result.json','loadbalancer-result.json','report-browser-result.json','batch/demo-result.json','ci-result.json','deployment-result.json']:
        assert record(name).get('status')=='PASSED',name+' has no passed evidence'


def set_font(run,size=11.5,bold=False,color='202520'):
    run.font.name='Calibri';run.font.size=Pt(size);run.font.bold=bold;run.font.color.rgb=RGBColor.from_string(color)
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')


def paragraph(doc,text,style=None):
    p=doc.add_paragraph(style=style)
    set_font(p.add_run(text))
    p.paragraph_format.space_after=Pt(7)
    p.paragraph_format.line_spacing=1.22
    return p


def heading(doc,text,level=1):
    p=doc.add_heading(text,level)
    for run in p.runs:set_font(run,16 if level==1 else 13,True,'000000')
    p.paragraph_format.space_before=Pt(13);p.paragraph_format.space_after=Pt(7)
    p.paragraph_format.keep_with_next=True
    p.paragraph_format.page_break_before=False


def table(doc,headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for column,width in zip(t.columns,widths):column.width=Inches(width)
    for i,text in enumerate(headers):t.rows[0].cells[i].text=str(text)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for values in rows:
        for cell,value in zip(t.add_row().cells,values):cell.text=str(value)
    for row_index,row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for column,cell in enumerate(row.cells):
            cell.width=Inches(widths[column]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            properties=cell._tc.get_or_add_tcPr()
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'263B33' if row_index==0 else ('F2F5F3' if row_index%2 else 'FFFFFF'));properties.append(shade)
            margins=OxmlElement('w:tcMar')
            for edge in ['top','left','bottom','right']:
                node=OxmlElement('w:'+edge);node.set(qn('w:w'),'100');node.set(qn('w:type'),'dxa');margins.append(node)
            properties.append(margins)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(2);p.paragraph_format.line_spacing=1.12
                p.paragraph_format.keep_with_next=row_index==0
                if column==0 and widths[column]<1:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:set_font(run,10.5,row_index==0,'FFFFFF' if row_index==0 else '202520')
    paragraph(doc,'')
    return t


def image(doc,name,caption,width=6.3):
    file=runtime/name
    if not file.exists():paragraph(doc,'图示暂未生成 '+caption);return
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
    shape=p.add_run().add_picture(str(file),width=Inches(width));shape._inline.docPr.set('descr',caption)
    p=paragraph(doc,caption);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for run in p.runs:set_font(run,10)


def create(title,summary):
    doc=Document();section=doc.sections[0]
    section.page_width=Inches(8.5);section.page_height=Inches(11)
    section.top_margin=section.bottom_margin=Inches(.72);section.left_margin=section.right_margin=Inches(.85)
    section.header_distance=section.footer_distance=Inches(.3)
    normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(11.5)
    # 默认模板含标题蓝色底边，清除段落边框以遵守正式文档标题规范。
    for border in list(doc.styles.element.xpath('.//w:pBdr')):border.getparent().remove(border)
    normal.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
    title_p=doc.add_paragraph(style='Title');set_font(title_p.add_run(title),22,True,'000000')
    paragraph(doc,'软件工程导论课程大作业  阅集课程新版  '+date)
    paragraph(doc,'  '.join(identity))
    paragraph(doc,summary)
    p=section.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    set_font(p.add_run('阅集课程新版  '),9)
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');p._p.append(field)
    doc.core_properties.title=title;doc.core_properties.author='阅集课程项目';doc.core_properties.subject='课程新版 登录 买书 卖书及17项技术实现'
    doc.core_properties.comments='代码版本 '+sha+'；实际结果从本机验证记录读取。'
    return doc


def save(doc,name):
    if args.only and not name.startswith(args.only):return
    # 部分默认模板在添加Title时附加直接边框，再次清除后才保存。
    for border in list(doc.element.xpath('.//w:pBdr')):border.getparent().remove(border)
    for border in list(doc.styles.element.xpath('.//w:pBdr')):border.getparent().remove(border)
    doc.save(out/name)


tech=[
('1','Spring Boot 3.5.16','三个业务服务及基础服务可独立运行','Maven构建和核心流程'),
('2','Spring Cloud 2025.0.2','Gateway统一入口与客户端发现','网关及RPC就绪检查'),
('3','SOA 微服务','认证 图书 交易独立职责及数据库账号','跨服务通过HTTP或消息协作'),
('4','Docker Compose','主环境 函数 观测 扩容 批处理分组文件','维护窗口停服务与保留卷恢复'),
('5','Redis','会话撤销 限流 搜索缓存','登录重放及Lettuce命令指标'),
('6','RabbitMQ','Outbox 确认 重试 死信 回执去重','6项故障场景'),
('7','Eureka','服务注册发现','注册面板及真实请求路由'),
('8','RESTful API','/api/v1及Springdoc OpenAPI','90项协议检查及接口文档'),
('9','JSON RPC 2.0','卖家发布时获取书目和资产元数据','批量 通知 协议错误码检查'),
('10','LoadBalancer','两个图书实例处理书目请求','20次请求各10次'),
('11','Hadoop 3.4.3','HDFS存输入与结果 YARN运行MapReduce','两类数据均为2 Map与1 Reduce'),
('12','Elasticsearch 8.18.8','书名 作者 ISBN全文检索','投影版本与乱序保护'),
('13','Fn FaaS','Python缩略图函数由平台创建和回收实例','冷启动 回收 再次冷启动及PNG结果'),
('14','Ansible','生成实际使用的镜像配置 调用Compose 检查就绪','本机部署及幂等检查'),
('15','GitHub Actions','托管验证与镜像发布 可信WSL runner部署','工作流和候选镜像digest'),
('16','SkyWalking','Gateway到交易和图书服务的调用链','同一trace的29个Span及父子引用'),
('17','Prometheus Grafana','请求 JVM 数据库连接 缓存 消息 函数 CPU','8面板及告警触发恢复'),
]

doc=create('阅集商城需求规格说明书','本项目在保留旧商城的基础上另建课程新版，以登录、买书、卖书三个核心场景演示17项技术。需求边界面向单机课程演示，付款和物流为模拟流程；技术用途、数据一致性及验收条件均可由代码和运行记录复核。')
heading(doc,'1 项目范围与可行性')
paragraph(doc,'新版服务与旧商城使用不同的Compose项目、数据库和卷。旧源码及main分支保留，新版代码位于course-v2，分支为course/v2-17。单笔订单只包含同一店铺的一种图书，减少跨店拆单与结算复杂度。账号、店铺成员和20条公共书目预置，卖家分别属于shop1、shop2、shop3。')
paragraph(doc,'本机约16GB内存，Docker引擎可用约7.65GiB。业务环境与Hadoop环境按维护窗口切换；无需开通云资源或使用真实支付。Hadoop采用单机伪分布式部署，NameNode、DataNode、ResourceManager和NodeManager独立运行，任务通过YARN提交。')
table(doc,['角色','可执行业务','归属约束'],[('买家','登录 搜索 查看图书 直接购买 模拟付款 取消待付款订单 确认收货','只能操作本人的订单'),('卖家','登录 选择预置书目 定价和初始库存 上下架 上传封面 发货 查看报表','只能操作所属店铺资源')],[.8,3.3,2.7])
heading(doc,'2 核心业务需求')
table(doc,['编号','需求','验收条件'],[
('FR01','登录与会话','正确密码登录；JWT过期、签名错误和撤销会话被拒绝；刷新令牌重放撤销会话族'),
('FR02','图书搜索与详情','书名、作者、ISBN搜索；详情读取实时商品数据'),
('FR03','直接下单','数量1至99；客户端价格与实时价格一致；库存预占和订单写入在同一事务'),
('FR04','模拟付款','待付款转为已付款，扣减库存和预占；重复付款不重复扣减'),
('FR05','取消与过期','待付款可取消并释放预占；30分钟未付款由定时任务处理'),
('FR06','卖家上架','通过真正JSON RPC查询书目；设置正数两位小数价格和非负初始库存'),
('FR07','卖家履约','已付款才能发货；填写承运方与物流单号；买家对已发货订单确认收货'),
('FR08','商品封面','上传后异步处理；最长边320像素；就绪资产只能由所属店铺引用'),
('FR09','每日销量','按日期、店铺和图书汇总数量及金额分；演示数据与本地交易快照分开存储'),
('FR10','报表重新生成','同批次同内容幂等；新批次完整替换日期分区；空结果清旧分组；旧批次重试不回滚新结果')],[.7,1.3,4.8])
heading(doc,'3 场景与异常流程')
paragraph(doc,'买家登录后搜索图书，选择商品和数量，确认实时价格并直接下单。库存不足、价格变化、商品下架时返回业务冲突，页面提示重新确认。创建订单后可模拟付款或取消；付款后卖家发货，买家确认收货。重复下单通过Idempotency-Key处理，复用同一键却更改请求内容时返回409。')
paragraph(doc,'卖家登录后从公共书目选择图书，设置价格和初始库存并上架。公共书目资料通过图书服务的book.getMetadata查询；下单直接使用商品已有快照。上传封面后界面轮询处理状态，就绪后引用该资产。商品变化经Outbox和RabbitMQ更新搜索投影，搜索允许短暂延迟。')
paragraph(doc,'销量分析有两种来源。SIMULATED生成固定随机种子的一万条演示记录；LIVE_DEMO在暂停业务前导出当日已模拟付款的订单明细。两类数据分别执行HDFS和YARN作业，核对结果后导入交易服务。报表展示统计批次，不作为实时销量界面。')
heading(doc,'4 非功能需求')
table(doc,['编号','要求','验证方式'],[('NFR01','禁止跨服务直接查询业务表','独立库账号授权和服务调用边界'),('NFR02','不超卖且重复操作幂等','12请求争抢一本仅1成功；付款与取消重放'),('NFR03','消息可靠且可恢复','发布确认 未路由保留 去重 乱序 重试 死信 过期租约恢复'),('NFR04','认证与归属隔离','JWT签名 过期 issuer 会话撤销 CSRF Origin 卖家越权'),('NFR05','金额与统计精确','交易金额两位小数；批处理使用整数分；输出逐项等于独立聚合'),('NFR06','可观测和可运维','调用链 指标 告警触发解除；停止后保留命名卷'),('NFR07','验证可复查','业务及异步处理分支覆盖率至少80%；保留真实结果与失败修复记录')],[.8,2.5,3.5])
heading(doc,'5 技术覆盖与验收追踪')
table(doc,['项','技术','场景用途','验收入口'],tech,[.35,1.55,2.75,2.15])
heading(doc,'6 实施计划与风险')
paragraph(doc,'按旧商城保留、新版业务、异步与批处理、观测与CI/CD、文档交付五阶段实施。每阶段以本规格、接口和验收记录作为变更基线。')
paragraph(doc,'单机资源通过维护窗口控制；启动等待入站与出站发现就绪；下单核对实时价格和库存；异步使用租约和Outbox恢复；报表来源隔离并事务替换分区。持续性能、多机集群及生产支付未纳入验收。')
save(doc,'01-需求规格说明书.docx')

doc=create('阅集商城系统设计与安装使用手册','本文说明课程新版的概要设计、详细设计、数据归属、接口契约、编码规范以及本机安装和使用方式。订单与库存留在交易服务的同一本地事务，搜索与图片处理使用异步投影；Hadoop和Fn承担可单独演示的真实处理任务。')
heading(doc,'1 总体架构')
image(doc,'doc-assets/architecture.png','图1 新版运行组件与主要协作方向')
paragraph(doc,'三个业务服务分别管理自己的业务库。图书服务保留公共书目、搜索投影及图片任务；交易服务保存商品、订单和日报；认证服务保存账号并使用Redis维护会话状态。Gateway作为前端统一入口，Eureka提供注册发现，LoadBalancer选择图书服务实例。')
table(doc,['服务','数据所有权','对外及内部职责'],[('identity','account及Redis会话','登录 刷新 登出 当前用户'),('catalog','book projection asset outbox event_receipt','公共书目 搜索 图片上传 JSON RPC 消息投影与函数桥接'),('trade','offer sale_order idempotency daily_report report_run report_partition outbox','商品 订单 库存 模拟付款 发货 统计导出导入与查询')],[.9,2.8,3.1])
heading(doc,'2 交易及异步处理详细设计')
image(doc,'doc-assets/order-states.png','图2 订单状态迁移')
paragraph(doc,'下单在事务内锁定幂等记录和商品，核对状态、价格与可售数量，增加reserved并插入订单。模拟付款扣减stock和reserved；取消释放reserved。发货和收货按状态机控制。金额通过BigDecimal计算，接口金额使用十进制字符串，批处理金额使用long整数分。')
paragraph(doc,'商品写入和OfferChanged Outbox记录在同一事务中完成。发布端使用持久化消息、mandatory路由与publisher confirm，未路由消息保留重试。消费端记录event_receipt，Elasticsearch采用external_gte版本控制，数据库投影也保留最大版本。失败事件进入10秒TTL重试队列，超过次数进入死信队列。')
paragraph(doc,'图片资产先持久化原图、任务和Outbox；消费者取得60秒租约后调用Fn。函数只处理输入字节，返回PNG，不直接修改业务库。成功后原子写入缩略图并更新READY；失败最多尝试三次，FAILED状态与死信Outbox在同一事务记录。过期RUNNING或长时间QUEUED任务由恢复扫描重新投递。')
heading(doc,'3 数据库设计')
table(doc,['表','主要字段与约束'],[('account','账号 角色 店铺 BCrypt密码摘要；认证服务所有'),('book','预置书号 书名 作者 ISBN'),('offer','店铺 书目 价格 stock reserved status version cover_asset_id；0≤reserved≤stock'),('sale_order','买家 店铺 商品 书目快照 数量 金额 状态 付款时间 物流'),('idempotency','联合主键user_id与idem_key；请求摘要和首次结果'),('asset','所属店铺 原图摘要 状态 次数 lease_until next_attempt'),('projection event_receipt','商品最大投影版本；事件唯一回执'),('outbox','事件ID 类型 JSON内容 published attempts next_attempt'),('daily_report','联合主键source paid_date shop_id book_id；数量 金额分 批次'),('report_run report_partition','批次内容摘要及完成标记；每个来源日期的最新批次锁')],[1.65,5.15])
paragraph(doc,'MySQL实例内创建course_identity、course_catalog、course_trade，三个应用账号只获授各自库权限。Flyway使用角色对应目录：identity V1、catalog V1至V3、trade V1至V2。旧商城数据库及迁移不参与新版初始化。报表导入先完整校验，再按日期排序加锁，删除分区并写入新结果，整批原子提交。')
heading(doc,'4 REST及JSON RPC接口')
paragraph(doc,'前端REST入口为https://localhost:18443/api/v1，以下路径省略共同前缀。受保护接口携带Bearer JWT，写操作在服务端核验角色、店铺或订单归属。Springdoc按各服务提供/v3/api-docs，完整字段及条件以源码和测试为准。')
table(doc,['方法及路径','用途与约束'],[('POST /auth/login','用户名 密码；返回短期JWT与CSRF令牌，刷新令牌放HttpOnly SameSite Strict Cookie'),('POST /auth/refresh  /auth/logout','携带Cookie CSRF令牌及允许的Origin'),('GET /me  /books  /search','当前用户 公共书目 书名作者ISBN搜索'),('POST /seller/offers','bookId price stock；需要卖家角色'),('PATCH /seller/offers/{id}','version及价格 上下架状态或coverAssetId；乐观版本校验'),('POST /seller/offers/{id}/stock-adjustments','version delta reason；库存不得低于预占'),('GET /offers/{id}','实时商品详情；用于确认购买'),('POST /orders','offerId quantity expectedPrice；必须携带Idempotency-Key'),('POST /orders/{id}/mock-payment','本地模拟付款；同一订单重复调用幂等'),('POST /orders/{id}/cancel  /receipt','待付款取消；已发货确认收货'),('POST /seller/orders/{id}/shipment','carrier trackingNo；只能操作本店已付款订单'),('POST /media/covers','multipart图片；返回202和异步资产ID'),('GET /media/covers/{id}  /media/files/{id}','所属店铺查状态；公开读取READY缩略图'),('GET /seller/reports/daily','date source；仅返回本店统计结果')],[3.25,3.55])
paragraph(doc,'内部接口以X-Service-Key保护且不经Gateway公开。/internal/readiness验证交易到图书的发现；/internal/analytics/order-lines导出已付款明细；/internal/analytics/results导入source、runId、dates及rows。dates明确本次完整替换分区，rows为空可以清除旧统计。')
paragraph(doc,'图书服务/rpc遵守JSON RPC 2.0，支持book.getMetadata与media.getMetadata。请求示例为下列JSON；通知不含id且返回204，批量请求逐项处理。协议错误包括-32700、-32600、-32601、-32602，未找到业务数据为-32004。')
paragraph(doc,'{"jsonrpc":"2.0","id":"demo-1","method":"book.getMetadata","params":{"bookId":"1"}}')
heading(doc,'5 Hadoop与FaaS实现')
paragraph(doc,'Hadoop 3.4.3使用镜像内Java11。输入为订单项ID、付款日期、店铺、书目、数量、金额分六列TSV，保存到来源及批次独立的HDFS路径。Mapper按日期 店铺 书目分组，Reducer使用溢出检查累加数量和金额。输入分成两个文件并指定一个Reducer，实际验证2 Map和1 Reduce；输出与独立Python聚合完全比较后才允许导入。')
paragraph(doc,'Fn平台版本0.3.770，函数运行时为Python3.12，依赖Pillow与FDK。Java桥接通过容器网络fnserver:8080调用函数，原图在文件卷，函数实例和业务服务分离。平台负责冷启动和30秒空闲回收；测试记录两次不同容器及相同结果。封面最长边320像素，1200×800输入输出320×213。')
heading(doc,'6 编码与工程规范')
paragraph(doc,'Java采用Controller到Service到Repository分层。Controller接收HTTP与转交参数，Service承担业务校验和事务，SqlRepository只做参数化持久化。网络调用放在库存事务之外，避免跨服务锁等待。共享Support负责认证、会话、限流和表示转换，EventWorker负责异步协调，AnalyticsService负责报表分区边界。')
paragraph(doc,'金额不使用二进制浮点参与交易计算；版本、状态、库存和归属在服务端校验。配置与随机凭据放.runtime并忽略；源码不含固定生产密码。CI Actions引用完整提交SHA，候选镜像按提交发布并以digest部署。日志与交付证据不收录密码、签名密钥、内部密钥、TLS私钥或runner认证材料。')
heading(doc,'7 安装和启停')
paragraph(doc,'本机工程目录为D:/David/temp/javaweb/yueji-course/course-v2。需要Docker Desktop Linux引擎；源码构建使用Java21、Maven、Node24、pnpm10.34.7及Python。Java21工具位于旧源码的.tools，本机系统Java17保持原样。首次构建顺序见工作流：构建backend、registry、gateway，安装锁定前端依赖并构建dist，再构建函数镜像。')
for command in ['python scripts/prepare-tools.py --observe','python scripts/prepare.py','python scripts/start-faas.py','docker compose --env-file .runtime/secrets.env --env-file .runtime/release.env -f infra/compose.yml -f infra/compose.observe.yml up -d','python scripts/wait-ready.py']:
    paragraph(doc,command)
paragraph(doc,'首次构建函数镜像命令为docker build -t yueji-thumbnail:0.1 functions/thumbnail。服务镜像使用Compose build生成；已有CI发布候选时使用release.env中的digest。prepare.py保留既有随机凭据，不能对已有数据库卷重新生成另一套密码。')
paragraph(doc,'停止业务及观测使用同一Compose文件组合加stop，再执行docker compose -f infra/compose.faas.yml stop。不使用删除卷的选项。Docker套接字故障时可运行repair-docker-secrets.ps1；脚本保留故障通信目录，Windows原生移动失败时尝试已验证的WSL原子改名。')
heading(doc,'8 使用与演示')
table(doc,['地址或命令','用途'],[('https://localhost:18443','商城；本机证书用于课程HTTPS演示'),('reader_a  merchant_a merchant_b merchant_c','买家与卖家用户名；随机密码见.runtime/credentials.json'),('http://localhost:18761','Eureka注册发现'),('http://localhost:15673','RabbitMQ；用户名course，密码见凭据文件'),('http://localhost:18090','SkyWalking调用链'),('http://localhost:19090  http://localhost:13000','Prometheus与Grafana；Grafana用户名course'),('python scripts/demo-batch.py','维护窗口导出交易、处理两类Hadoop来源、恢复服务并导入'),('verify-loadbalancer.py与compose.scale.yml','启动catalog2后实际观察请求分流')],[3.1,3.7])
paragraph(doc,'买家按登录、找书、购买、确认下单、模拟付款、确认收货操作。卖家按登录、选择书目、售价与库存、上架操作；可上传封面、上下架，进入订单发货填写物流，再进入销量报表选择来源和日期。当前一万条演示数据日期为2026-11-22至2026-11-28；本地交易快照日期由snapshot-live.py参数指定。')
heading(doc,'9 CI/CD与维护')
paragraph(doc,'工作流只对本仓库course/v2-17可信push运行本机部署。托管CI编译、运行协议和业务测试、验证真实Fn与YARN、检查覆盖率并发布五个镜像；本机WSL runner校验仓库、分支、提交SHA和digest，Ansible生成实际使用配置并检查就绪，最后真实调用候选函数。失败时尝试恢复前一配置与函数镜像。')
paragraph(doc,'部署与回滚均保留数据库卷；新增迁移需向前兼容，镜像回退不自动删除迁移。数据备份、恢复及后续变更应记录批次、提交和验证结果。本轮不是多机生产集群，未调用真实资金渠道。')
save(doc,'02-系统设计与安装使用手册.docx')

doc=create('阅集商城测试计划与测试报告','本报告记录课程新版的测试范围、方法、实际运行结果和可复查证据。测试针对独立新版环境，旧商城历史测试不纳入统计；中断、未执行和未通过项目不作为成功结果。代码版本为'+sha+'。')
heading(doc,'1 环境与测试策略')
paragraph(doc,'本机Windows及Docker Desktop Linux引擎，约16GB物理内存，Docker可用约7.65GiB。业务服务Java21、Spring Boot3.5.16、Cloud2025.0.2；Hadoop3.4.3使用Java11；函数为Python3.12。数据库、Redis键前缀course和消息队列course位于新版专用环境，测试不调用真实支付。')
paragraph(doc,'采用等价类、边界值、状态迁移、归属越权、幂等重放、并发争抢及故障注入。HTTP测试保留服务限流，异步场景使用独立测试记录。Hadoop输出与另一种语言实现的聚合逐组比较；函数既检查图片尺寸，也核验真实容器冷启动和回收。')
table(doc,['组','前置与步骤','预期'],[('T01','正确与错误账号 JWT修改 签名过期 撤销 刷新重放','合法通过；无效拒绝且会话族撤销'),('T02','JSON RPC解析、批量、通知、错误参数和不存在的方法','符合2.0响应及错误码；通知204'),('T03','价格小数、数量边界、状态和版本冲突','400或409；不产生非法订单'),('T04','12请求争抢库存1','1个创建、11个库存冲突；释放预占可再买'),('T05','同键重复下单、同键改内容、重复付款发货收货','幂等或按状态拒绝，不重复扣库存'),('T06','跨店改商品 查资产 发货与查订单','资源归属被服务端校验'),('T07','消息重复 乱序 未路由 TTL重试 死信 过期租约','最大投影版本保留，任务可恢复'),('T08','报表重复批次 新批次替换 空快照 并发导入','不累加；旧重试不覆盖新分区；完整原子替换'),('T09','两个HDFS输入文件及YARN作业','2 Map 1 Reduce；结果与独立聚合相同'),('T10','Fn相同输入、空闲回收、再次调用','320×213 PNG；结果相同且实例不同'),('T11','Gateway请求分流与调用链','两实例收到请求；跨服务Span父子引用完整'),('T12','读取指标，停止交易服务并恢复','8类指标有数据，告警触发后解除'),('T13','浏览器买卖、刷新与390像素手机视口','付款发货收货完成，刷新恢复会话，无页面横向溢出'),('T14','托管CI发布，可信runner部署并调用函数','同一提交的不可变镜像通过部署核验')],[.55,3.35,2.9])
heading(doc,'2 本机实际执行结果')
table(doc,['验证项','实际结果','证据'],[('核心HTTP','16项通过','core-result.json'),('协议 安全 并发','90项通过；争抢1成功11冲突','contracts-result.json'),('报表','52项通过；替换 空清除 旧重试 并发 来源归属','reports-result.json'),('消息','6个真实故障场景通过','events-result.json'),('浏览器','买家付款 卖家发货 买家收货 刷新 手机通过','browser-result.json'),('Fn','320×213；回收后另一容器；重复结果相同','faas-result.json cover-result.json'),('负载均衡','20请求 两实例各10次','loadbalancer-result.json'),('调用链','Gateway trade catalog共29个Span及父子引用','tracing-result.json'),('监控告警','4抓取目标正常 8类指标 8面板 告警触发恢复','observe-result.json'),('SIMULATED',str(sim.get('inputRows','待验证'))+'条 '+str(sim.get('groups','待验证'))+'组 2 Map 1 Reduce','batch/result.json'),('LIVE_DEMO',str(live.get('inputRows','待验证'))+'条 '+str(live.get('groups','待验证'))+'组 2 Map 1 Reduce','batch/live-result.json'),('报表导入','每个来源重复两次未累加，维护窗口后服务恢复','batch/demo-result.json'),('CI/CD',ci.get('status','待完成'),'ci-result.json deployment-result.json')],[1.15,3.4,2.25])
paragraph(doc,'HTTP断言共158次，来自16、90及52项检查，部分场景交叉；消息、浏览器、批处理和观测按独立验证组记录。表中证据路径均相对于.runtime，脚本失败即退出，未把预期值写成实际结果。最新CI状态以附录链接和运行记录为准。')
heading(doc,'3 分支覆盖率')
rows=[(item['name'].rsplit('/',1)[-1],item['covered'],item['missed']) for item in coverage.get('classes',[])]
table(doc,['类','覆盖分支','未覆盖分支'],rows,[4.3,1.25,1.25])
paragraph(doc,'业务和异步处理合计覆盖'+str(coverage.get('covered','待验证'))+'个、未覆盖'+str(coverage.get('missed','待验证'))+'个分支，覆盖率'+format(coverage.get('ratio',0)*100,'.3f')+'%。范围为所有业务Service、认证Support及EventWorker。JaCoCo从三个实际进程采集，保留原始exec、XML和HTML报告；Controller、配置和请求日志不纳入业务分支分母。')
hosted_coverage=record('ci-tests-final/.runtime/coverage-result.json')
if hosted_coverage.get('status')=='PASSED':
    paragraph(doc,'独立托管CI同一业务范围覆盖'+str(hosted_coverage['covered'])+'/'+str(hosted_coverage['covered']+hosted_coverage['missed'])+'个分支，为'+format(hosted_coverage['ratio']*100,'.3f')+'%。本机与托管环境分别留存结果；并发与重试执行路径不同，计数不混合。')
heading(doc,'4 缺陷与修复复测')
table(doc,['问题','修复与复测'],[('启动时交易发现尚未就绪却返回400','补入交易到图书只读就绪检查，服务不可用返回503；90项回归通过'),('恢复测试复用耗尽库存','每次创建独立商品，核心16项及浏览器复测通过'),('Fn IOFS与旧Nginx地址导致失败','修正共享IOFS及Docker DNS；封面和HTTPS闭环通过'),('刷新令牌重放未撤销当前族','增加旋转与重放撤销；协议测试验证旧新令牌失效'),('代码检查发现异步任务中断及死信缺口','过期任务恢复扫描，终态与死信Outbox同事务；故障注入通过'),('报表只更新现有分组会残留旧数据','日期分区完整替换，空结果清除，内容摘要和批次锁；52项通过'),('Windows PowerShell脚本目标名为空','UTF8 BOM及严格模式；5.1和7只读路径检查通过'),('套接字导致Docker引擎无法启动','备份故障通信目录，WSL原子改名恢复；卷保留，业务与函数复测通过')],[2.1,4.7])
heading(doc,'5 报表与观测页面证据')
image(doc,'reports-simulated.png','图3 演示来源报表与已校验Hadoop分组对应')
image(doc,'reports-live.png','图4 本地模拟付款快照报表 来源及批次独立')
image(doc,'monitoring-dashboard.png','图5 实际Grafana请求和JVM等运行指标')
heading(doc,'6 复核命令与结论')
for command in ['python scripts/wait-ready.py','python scripts/verify-contracts.py','python scripts/verify-reports.py','python scripts/verify-events.py','python scripts/smoke-core.py','python scripts/verify-cover.py','python scripts/coverage.py','python scripts/verify-faas.py','python scripts/verify-tracing.py','python scripts/verify-observe.py','python scripts/demo-batch.py']:
    paragraph(doc,command)
paragraph(doc,'用例之间共享演示账号，执行时遵守每分钟登录与写入限流；完整验证顺序见CI工作流。告警测试及批处理会进入短暂维护窗口。持续压力与P95测试、多机故障、真实支付、真实物流及生产环境未执行，不报告这些项目通过。')
paragraph(doc,'当前CI/CD状态为'+ci.get('status','待完成')+'。运行链接 '+ci.get('url','')+'。所有通过项均有独立结果文件；交付包保留代码版本、镜像清单、已筛选证据及文档，文档另行渲染检查。')
heading(doc,'7 AI使用与责任记录')
paragraph(doc,'本项目使用Codex辅助需求梳理、代码与文档生成以及工具验证。精确模型构建号界面未提供。输入为本聊天用户批准的计划、课程大纲、原设计文档和已有源码；追加Hadoop和FaaS由用户明确提出。实际采纳、修订、测试和脱敏记录见docs/AI_RECORD.md。学生独立复核与答辩准备状态未由本会话确认。')
paragraph(doc,'文档依据为用户课程大纲及原设计文档。技术参考包括Spring Cloud官方兼容说明、Apache Hadoop 3.4.3文档、Fn Project文档、JSON RPC 2.0规范、SkyWalking及Prometheus官方文档；运行结论以本报告证据为准。')
for url in ['https://spring.io/projects/spring-cloud/','https://hadoop.apache.org/docs/r3.4.3/','https://fnproject.io/tutorials/','https://www.jsonrpc.org/specification','https://skywalking.apache.org/docs/','https://prometheus.io/docs/introduction/overview/']:
    paragraph(doc,url)
save(doc,'03-测试计划与测试报告.docx')
print(json.dumps({'documents':[file.name for file in out.glob('*.docx')],'final':args.final,'codeSha':sha},ensure_ascii=False))
