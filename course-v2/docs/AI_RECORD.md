# 新版 AI 使用与阶段交接记录

## AI 使用记录

| 字段 | 记录 |
|---|---|
| 编号 日期 责任 | COURSE-V2-20261129；2026-11-29 Asia/Shanghai；Codex执行，学生复核状态未确认 |
| 任务与阶段 | 旧商城恢复后的独立新版；登录、买书、卖书；17项技术；实现与验收 |
| 工具及模型 | Codex，GPT-6系列；精确模型构建号界面未提供，不推测 |
| 输入 | 本聊天批准的计划、课程大纲HTML、原设计DOCX、原仓库main和course/v2-17 |
| 原始提示 | 本聊天用户的完整消息；追加要求原文为“添加11 和 13 模拟应用场景并且实现 并且接着上一轮没有实现好的继续规划”；未伪造完整聊天导出 |
| 输出位置 | course-v2及新增.github/workflows/course-v2.yml；运行证据为忽略的.runtime |
| 采纳 | 独立业务服务；同库订单库存事务；真实Hadoop和Fn；来源隔离报表；按16GB主机分组演示 |
| 修订 | 修复Fn IOFS、Nginx DNS、代理日志、刷新重放撤销、异步租约恢复、死信Outbox、分区替换和启动发现就绪 |
| 未采纳 | 原15项方案中排除11和13的范围，被用户明确追加实现要求替代；本机不用K8s |
| 人工修改 | 未收到用户手工修改新代码的说明；本会话不把AI输出描述为学生已独立复核 |
| 实际检查 | Maven verify；90项协议检查；16项核心流程；52项报表检查；6项队列故障场景；浏览器；JaCoCo；两类YARN作业；Fn冷启动与回收；链路与告警；详见IMPLEMENTATION |
| 结果 | 本机16/90/52项HTTP检查与6项消息故障通过；17项技术有实际证据；CI运行46255408521构建与本机CD均成功；本机分支覆盖84.375%，独立CI为85.156% |
| 分支与提交 | course/v2-17；实际代码提交可由git log核对；没有合并旧main |
| 脱敏 | 排除随机密码、JWT签名密钥、内部服务密钥、TLS私钥、runner凭据及完整日志；正式文档封面信息仅留本地 |

## 阶段交接

| 项目 | 内容 |
|---|---|
| 范围 | 旧源码与旧main保留；新版独立Compose项目yueji-v2及单独的库、账号、卷 |
| 契约 | REST /api/v1；JSON-RPC 2.0 /rpc；内部报表与只读就绪接口不经Gateway公开 |
| 迁移 | identity V1；catalog V1至V3；trade V1至V2，Flyway真实执行 |
| 关键证据 | coverage-result、contracts-result、events-result、reports-result、loadbalancer-result、tracing-result、observe-result、faas-result及batch各result |
| 当前环境 | Windows Docker Desktop Linux引擎；Ubuntu WSL；系统Java17保留，构建使用项目工具Java21 |
| 服务状态 | 两类Hadoop维护演示后已恢复商城、搜索、函数和观测；批处理容器停止，卷保留 |
| 交付内容 | 三份正式Word、源码部署包、可执行程序、筛选证据与文件校验；仅存本地忽略目录deliverables |
| 未执行 | 多机集群、生产支付、真实物流、生产性能压测、外部生产部署；不计入通过 |
| 既有工作 | 新版首次提交仅包含course-v2和新增工作流；不得覆盖原源码目录或旧main |
| 后续用途 | 学生独立复核与答辩准备；再次批处理应按维护窗口运行，并更新相应证据 |
| 新决策 | 无需新增业务范围决定；沿用用户已批准的17项方案 |
