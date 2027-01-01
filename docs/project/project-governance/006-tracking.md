# 迁移执行记录

2027-01-01，所有者要求停止旧版开发。M01 已将工作区 9c1bdc1 和各 gitlink 对应提交备份到六个仓库的 backup/pre-hapi-20270101。保留旧部署。上游 main 固定于 6e73bb13ed180c1a3de376c1e80f07caf346dc4f，目录 hapi/ 的 4427 个文件及文件模式对应 Git tree 360b40b660b2e6c02024636e3ba5e0cbf0181f25。下一项 M02，先采集原版行为。

## 2027-01-01 · M01 完成，M02 Web 路径验收完成

- 远端备份已核对。工作区 9c1bdc1、funfleet 8ef9060、funfleet-api b6d8377、funfleet-cli b76a5b8、funfleet-client 7faf370、funfleet-core afcd60c。旧版运行数据、密钥和本机部署未切换。
- 108b532 更新迁移计划。18fa0a3 导入原版。用 git rev-parse 18fa0a3:hapi 复核上游 tree。105a69c 在改造前固定原版 HTTP 行为。5148258 抽离业务 API 与通用 Core。详见[架构记录](../../002-architecture.md)。
- e3f5620 仅调整两个 CLI 测试准备步骤。macOS 默认平台会走 lsof，Linux 样例显式指定 linux。Runner 的控制端先于机器连接就绪，测试需等连接完成再模拟子进程退出。未改 CLI 产品代码，真实连接前退出场景仍未验。使用隔离 HOME、清空继承的 HAPI 变量并解析 HOME/TMPDIR 的真实路径后，受影响的 5 个文件 132 项通过。
- 开发 Mac，Bun 1.4.4，冻结锁文件安装。bun run typecheck 四项通过。分别执行 test:cli、test:hub、test:web、test:shared、test:relay。CLI 7164 通过、42 跳过，Hub 3048 通过、3 跳过，Web 6534 通过、1 预期失败，Shared 811 通过，Relay 118 通过。跳过项含 Windows、PowerShell、真实 Agent 和外部运行时集成。bun run build 通过，覆盖 CLI 类型检查、Web 和 Hub 构建。
- e7b5a49 加入自动检查。sh scripts/test-storage-contract.sh 对原版执行 5 项，对迁移版执行相同 5 项和新增 4 项，均通过。复查修正临时目录清理，再跑后无残留。bun scripts/check-migration.mjs 通过。node scripts/storage-smoke.mjs 用本机 Chrome 验证匿名 401、其他命名空间 403、所有者 200、no-store、总量与图表路径。无真实账号或外部模型调用。
- 下一项是 M03 第 1 组 features。其他未验能力见[验收表](../../001-overview.md)。尚未发布或替换旧实例。
- [Ubuntu Actions 53077958911](https://github.com/farfarfun/funfleet-dev/actions/runs/53077958911) 在 e7b5a49 上通过源码与导入检查、类型检查、存储对照、两组 CLI 测试、构建及 Chrome 冒烟。该工作流不发布。

## 2027-01-01 · M03 登录与启动优先

- 对照备份版 docs/007-deployment.md、test/console_login.py、客户端 identity/casdoor.dart 与 Rust 的 identity/console.rs。启用 Casdoor 时由 Rust 校验绑定、内部账号和默认工作区授权，新 Hub 对已登录浏览器签发绑定当前会话的 JWT。仅转发六个身份接口，关闭替代登录。接线、命令和回退见[启动指南](../../003-login-startup.md)。
- 开发 Mac，Bun 1.4.4。四项 typecheck 和 build 通过。Hub 3048 通过、3 跳过。Web 6534 通过、1 项预期失败。源码范围及依赖检查、原存储 Chrome 冒烟通过。
- node scripts/login-smoke.mjs 使用模拟身份 API、真实 Hub、Chrome 和 Runner。覆盖首次绑定、邀请、授权拒绝、身份不可用、模拟撤权后 SSE 及终端断开、退出、切换模式拒绝旧会话、独立机器凭据及 Runner 在线。
- python3 scripts/rust-login-smoke.py 使用本机旧版调试构件和备份版签名 OIDC 测试服务。真实 Rust 首次绑定、回调、会话、退出后拒绝访问及再次免绑定登录通过。另在临时端口连接当前 8820 实例，只读核对 Casdoor 已绑定、匿名 401。未切换公网代理或变更真实账号。
- 剩余限制已写入验收表。接续 features 读写用例，旧业务记录、团队页及多机令牌映射仍待单独迁移。

## 2027-01-01 · 开发 Mac 部署

按所有者要求直接切换 8820。提交 88284bb 从干净归档构建，Bun 1.4.4，安装目录 ~/funfleet-hapi-home/current。launchd 管理 com.farfarfun.funfleet 下的 identity、hub、runner。旧 UI 与 Runner 已下线，Rust 身份服务仅在 127.0.0.1:18820 运行，根路径 404。原库未导入 HAPI。

本机 Hub 和公网 HTTPS 健康检查通过，构建 ID f863accbad3d。匿名 me 返回 401。Chrome 确认绑定仍有效、登录按钮发起 OIDC 返回 200，跳转目标、S256 和回调地址匹配。未代用户完成真实认证。Hub 的机器接口确认 Runner 在线，工作目录限定为本仓库，检查时心跳距今 5 秒。

## 2027-01-01 · HAPI 主线

原 master 5385734 已归档到 archive/legacy-master-20270101 并核对远端提交。旧开发版 backup/pre-hapi-20270101 保持在 9c1bdc1。master 快进至基于 HAPI 的 d469378，CI 跟随 master。归档和旧组件只作参考。此调整不更换已部署的构件。

## 2027-01-01 · M03 会话历史与 Runner 范围

沿用 HAPI Hub 本机 SQLite 和 SSE。按会话校验历史，浏览器分页副本按来源和会话共享。详见 [会话历史](../../004-history.md)。

- Bun 1.4.4 类型检查、构建和迁移范围校验通过。Hub 3049 通过、3 跳过，Shared 811 通过，Web 6536 通过、1 项预期失败。
- 无 Runner 的内存库与 Hono 路由验证旧响应、命中免读、跨空间拒绝、追加、更新、移动、删除及事务回滚。重入测试保留 220 条，不重新下载两页。同步异常保留警告并结束加载状态。
- 隔离 Hub 和 Chrome 使用 425 条合成消息。详情请求模拟挂起后显示重试，历史仍可并行返回。分页中途模拟版本变化会中断，重试可同步完整。刷新命中 unchanged，断网检索到首条，模拟 403 后本地搜索不可见，清除后 IndexedDB 页数为零。测试覆盖开启及关闭 Service Worker 的浏览器。未读取另一套 HAPI 的用户历史。
- 本机启动脚本 ~/funfleet-hapi-home/bin/start-runner 按所有者要求改为 ~/workspace，launchd 重启后核对 startedWithArgv 和 Hub /cli/machines 返回的 workspaceRoots，均为 /Users/bingtao/workspace，心跳有效。

接续第 1 组 features，其余未验证项见 docs/001-overview.md。

首次 Actions 53146875620 的刷新检查收到完整尾页。提前在鉴权时打开 IndexedDB，缓存读取的降级等待上限从 80 ms 调为 500 ms。拆分请求校验值、响应标记和正文断言以定位后续回归。修改后本机类型检查、构建和 Chrome 历史复验通过。

## 2027-01-01 · 本机部署与 Codex 实调

- 部署版本 620944a，干净 git archive 构建和 Chrome 历史测试通过。切换 8820 后本机及 https://funfleet.farfarfun.com 的 health 均返回构建 722e0cbe795f，匿名 me 为 401。本人要求后续只用本地验证，迁移工作流保留手动入口，移除 push 和 pull_request 触发。
- 真实问题定位到后台 Codex 使用了默认服务，消息 64 ms 即被接收但模型连接超时。FunFleet 专用启动入口改用现有 custom 服务配置。未修改全局配置。隔离 Hub 和 Runner 使用 gpt-6.3-astra、medium 实调，新会话 11.4 秒收到正确回复，停止并恢复后 13.6 秒收到正确回复。
- 原生 Codex 0.180.0 拒绝在恢复参数中直接切换已有线程的服务商。临时会话验证原提供方错误、仅改地址仍失败、修正提供方后恢复并收到正确回复。用户要求修复的单个旧线程在进程停止后备份原始记录，仅同步调整该线程的 session_meta 与本机索引中的 model_provider。按原 ID 恢复并确认 custom、gpt-6.3-astra、medium，Hub 中既有记录保留。未自动重发原请求。备份保存在本机受限目录 ~/funfleet-hapi-home/state/provider-backups。
