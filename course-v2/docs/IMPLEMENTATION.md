# 新版实施记录

## 最终运行验收

2026-11-29，17项技术均已实现。程序候选提交为 `c4cb98d3badc6b0d33c6967192815867132ec65c`，后续提交仅整理文档与交付工具。第二次完整流水线的托管检查和本机CD全部成功：[实际运行记录](https://github.com/ddddddavid66/dhu-mall/actions/runs/46255408521)。五个镜像按digest发布，本机已部署清单与CI产物逐项相同；再次执行Ansible为ok=7、changed=0、failed=0。旧main、旧源码与旧数据卷保留。

本机核心16项、协议安全90项、报表52项、6类真实消息故障、浏览器付款发货收货、Fn冷启动与回收均通过。业务分支本机覆盖216/256（84.375%），独立托管CI覆盖218/256（85.156%）；编译业务类SHA256相同，运行路径不同，结果分别保存。双图书实例20次请求各10次；三服务调用链29个Span；监控4个抓取目标、8类指标和8个面板；实际告警触发与恢复通过。

本机Hadoop分别处理SIMULATED一万条/420组与LIVE_DEMO本地模拟付款快照13条/1组，两者均实际运行2 Map和1 Reduce并与独立聚合精确比较。重复导入不累加，空结果清除与旧批次重试已验证。CI中的LIVE_DEMO是独立测试环境的3条快照，不与本机数据混合。页面分别查询两类来源，数值与本机Hadoop导入结果逐项相符。

最终镜像恢复观测后，HTTPS及8个健康地址通过，6个应用容器与发布清单一致，4个Prometheus目标正常；新的卖家封面经RabbitMQ/Fn生成320×213 PNG，同一trace贯穿gateway、trade和catalog。OAP内存水位导致的拒收已将堆调整为1GiB、容器上限1.75GiB并复测。

课程Word、可执行程序与筛选后的结果保存在本地忽略目录deliverables；个人封面信息不进入公开仓库。多机生产部署、持续性能压测、真实支付与真实物流未执行。镜像回退路径已实现，本轮未故意破坏候选进行自动回滚演练。

## 阶段历史记录

以下记录保留各阶段当时的完成状态；当前状态以上方最终运行验收为准。

2026-11-29，分支course/v2-17。旧main和旧源码目录未修改，所有运行凭据与数据在忽略的.runtime，不得随源码发布。

已实际验证：三服务独立库和账号、Eureka/Gateway、Redis、JSON-RPC、RabbitMQ投影、ES搜索、15项核心HTTP检查；另90项HTTP协议/安全检查与12请求争抢一本；真实浏览器付款发货收货及手机无横向溢出；Fn冷启动、重复结果、空闲回收与再次冷启动；卖家上传经MQ/Fn生成320x213封面；Hadoop10000条、420组、2map/1reduce与独立精确结果校验；Ansible部署及第二次changed=0。

证据在.runtime/*result.json和.runtime/batch。旧版179/10测试不计入新版。当前已完成：业务与异步处理分支覆盖率84.375%（216/256，包含AnalyticsService、TradeService、IdentityService、CatalogService、Support及EventWorker）；52项报表HTTP检查；双实例20次请求各10次；监控8类指标和8面板；实际停止交易服务触发告警、重启后解除；Gateway到trade到catalog的29个Span及父子引用。

Hadoop再次实际执行：SIMULATED一万条、420组；LIVE_DEMO实际模拟付款13条、1组。均为2个Map和1个Reduce，结果与独立Python聚合逐项相同；来源分别存储、每类重复导入两次未累加，维护窗口后恢复服务。报表支持完整分区替换、清除空结果、并发导入串行化、内容摘要幂等，旧批次重试不覆盖较新分区。

仍在完成：GitHub Actions及可信WSL runner的本地CD、正式Word、实际报表页面截图与最终交付包。未执行项不计通过。本机runner已在线，尚未用一次成功的工作流执行作为CI/CD完成证据。

已修复Hadoop换行与调度队列、Fn IOFS、空索引搜索、Nginx动态DNS、SkyWalking TTL、刷新绝对期限与重放撤销、Fn租约及消息重试。接入代理后日志需写console，避免只读代理目录写日志。

AI使用：Codex执行，精确构建号界面未提供；输入为本聊天批准的17项计划、原文档和源码。原始提示见当前聊天，未伪造导出。无真实支付或生产发布。一次失败注册异常曾包含临时runner注册参数；临时配置已删除，后续错误处理必须避免回显凭据。

2026-11-29 环境交接：Docker Desktop Secrets Engine 的 engine.sock 报 Windows 1920，Linux Engine API 不可达。执行 scripts/repair-docker-secrets.ps1 已复现目录移动 Access denied；关闭已核验安装路径的 Docker 进程、停止 WSL 后仍失败。管理员进程启动返回“操作已被用户取消”，未完成提权修复。普通文件管理器自动化的窗口状态与输入结果不一致，已停止该方式，未改名或删除故障目录。尚未恢复服务或重跑测试，不计成功。原数据库磁盘、命名卷及运行凭据未修改；新加观测代理控制台日志配置，待引擎恢复验证。

上述阻塞已于 2026-11-29 14:07（Asia/Shanghai）解除：Windows PowerShell 5.1 把无 BOM 的 UTF-8 中文注释与下一行备份路径赋值合并，造成“destDirName 为空”。已将修复脚本保存为 UTF-8 BOM/CRLF，加入严格模式、停止进程前的目标路径检查及只读 PlanOnly 模式；5.1 和 7 的路径验证均通过。管理员确认后本机目录改名仍失败，原生 API 返回 17；通过 WSL 对同一通信目录原子改名成功，备份在 C:/Users/123/AppData/Local/docker-secrets-engine.saved-20261129-140647。已补入有路径限制、不覆盖已有备份的 WSL 备用脚本，3 项不安全目标拒绝检查通过。未为验证备用流程再次强制关闭已恢复的引擎。

恢复后 Docker Engine 29.9.2 可用，原有卷仍列出；新版核心服务、Elasticsearch 与 Fn 已启动。16 项核心 HTTP 检查通过；封面处理经 RabbitMQ/Fn 生成 320×213 PNG；HTTPS 首页返回 200。恢复测试改为创建本次商品，避免复用旧并发测试耗尽的库存。证据：.runtime/docker-repair-compatibility.json、docker-recovery-result.json、core-result.json、cover-result.json；其余新版验收继续执行，尚不计整体验收完成。
