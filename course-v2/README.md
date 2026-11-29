# 阅集课程新版

保留旧商城，另外实现登录、买书、卖书三个场景。认证、图书、交易为三个 Spring Boot 服务，使用 Spring Cloud Gateway、Eureka 和 LoadBalancer。付款与物流均为课程演示。

## 本机访问

- 商城：https://localhost:18443
- Eureka：http://localhost:18761
- RabbitMQ：http://localhost:15673
- SkyWalking：http://localhost:18090
- Prometheus：http://localhost:19090
- Grafana：http://localhost:13000

买家 `reader_a`，卖家 `merchant_a`、`merchant_b`、`merchant_c`。密码随机生成，见本机忽略文件 `.runtime/credentials.json`；不能随源码公开。

## 启动与停止

从 `course-v2` 目录运行。首次构建需要 Java 21、Maven、Node 24、pnpm 10.34.7 和 Python；本机工具已准备，不需要修改系统 Java 17。

```powershell
python scripts/prepare-tools.py --observe
python scripts/prepare.py
python scripts/start-faas.py
docker compose --env-file .runtime/secrets.env --env-file .runtime/release.env -f infra/compose.yml -f infra/compose.observe.yml up -d
python scripts/wait-ready.py
```

全新机器需先编译三个 Java 工程、构建前端和函数镜像。构建顺序和自动化命令见 `.github/workflows/course-v2.yml`；已发布的候选镜像使用 `.runtime/release.env` 中的 digest。

```powershell
docker compose --env-file .runtime/secrets.env --env-file .runtime/release.env -f infra/compose.yml -f infra/compose.observe.yml stop
docker compose -f infra/compose.faas.yml stop
```

停止命令保留数据库、封面、消息、索引和报表卷。旧商城位于原源码目录，与新版使用不同 Compose 项目及卷。

## 演示与验证

`verify-contracts.py` 验证协议、安全、并发和幂等；`verify-events.py` 验证真实队列重试、死信及任务恢复；`verify-reports.py` 验证来源隔离、分区替换、空结果清除和旧批次重试。`coverage.py` 按所有业务服务、认证支持类和消息处理器计算分支覆盖率，门槛 80%。本机当前结果及限制见 `docs/IMPLEMENTATION.md`。

运行 `python scripts/demo-batch.py` 会进入维护窗口，先导出本地模拟付款快照，再暂停商城和观测，依次执行一万条演示数据与交易快照的 HDFS/YARN/MapReduce 作业，最后恢复服务并导入两类报表。两类来源分别存储；金额使用整数分。

Fn 平台负责缩略图函数容器的冷启动、执行和空闲回收。商品封面经 RabbitMQ 异步处理；函数不是普通 Spring Boot 接口。`verify-faas.py` 实际验证容器回收前后的不同实例及相同结果。

## CI/CD 与交付

只对 `course/v2-17` 的程序和部署文件运行新版工作流。托管 CI 通过后发布不可变镜像，已注册的 WSL runner 仅对本仓库的该可信 push 分支执行 Ansible 部署；不使用 pull request 触发本机部署。部署核验提交 SHA、镜像 digest、服务就绪及函数处理结果。

正式 Word、可执行文件和本地交付包放在忽略的 `deliverables`，避免学生封面信息与本机凭据公开。运行证据保存在忽略的 `.runtime`；最终交付只收录经过筛选的验证结果。
