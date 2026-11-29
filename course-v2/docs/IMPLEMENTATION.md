# 新版实施记录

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
