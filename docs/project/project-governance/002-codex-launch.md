# 一期 · Codex CLI 上线验收

[返回分期计划](001-overview.md) · [一期 95 项功能范围](003-hapi-scope.md) · [现有证据](../../001-overview.md) · [部署与迁移](../../007-deployment.md)

## 版本边界

首发范围为**单一所有者自用版**。Linux x64 运行一个 Hub，使用可信 Runner 和明确授权的 Git 仓库，支持多机、登记目录和并行会话。电脑和手机使用同源 Flutter Web 或 PWA。域名走 HTTPS，访问限制到所有者和指定机器，管理接口不对公众开放。需要让第二个人登录时，先完成二期独立身份、资源授权和隔离，禁止共用管理员令牌。

Codex CLI 由执行机安装并登录。首版通过 Runner 调用真实 `codex`，支持新建、续聊、模型与推理强度、进度、交互问答和停止。验证版本为 0.154.0。复用 `exec` 和 `app-server`，按能力显示选项。启动和恢复见 [CLI 使用说明](../../../README.md#从命令行启动和恢复-codex)。受控写入使用单独授权的隔离 exec 任务，普通会话与 app-server 保持只读。

## 12 项验收清单

[正式版 v0.1.0](009-personal-release.md) 对工作区 `ce6ad8a` 重做 12/12 项并通过。I、K、R、O 的正式版运行见 [007 复验记录](007-evidence.md#v010-正式版复验)。下文保留首轮验收基线。

本页检查上线风险，功能范围另见 [95 项映射](003-hapi-scope.md)。本次 [个人版候选](009-personal-release.md) 以 dev `2d7e6bb7f9ab3d777751878bf5db9c3e922e6e30` 验收，**12/12 项通过**。适用于单一可信所有者和本次受限 HTTPS 环境。生产部署与多用户开放未验证。下表 I、K、R、O 关联 [同版工作流和用例](007-evidence.md#1c04-同版复核)。1A10 的[历史七项检查](007-evidence.md#1a10-同版只读试用)单独保留。

| 编号 | 上线检查 | 同版证据与结论 |
| --- | --- | --- |
| 01 | 控制台与 Runner 分离认证 | I、O 通过。009–010、013、017，控制台和机器凭据混用、错机器领取及跨空间查询均拒绝 |
| 02 | 机器上线、离线、恢复与目录选择 | I、K、O 通过。011–012、018–020，模拟能力变化、停止真实 Runner 心跳、离线拒绝与恢复，未登记目录拒绝 |
| 03 | Codex 会话与参数 | I、R、O 通过。021、032–033、071、076–078，真实 CLI 0.154.0 的 exec、app-server 用回环模型验证上下文和参数，真实模型仅验 exec 两轮短答 |
| 04 | Web 创建、历史、续聊和窄屏 | I、K、R、O 通过。037–039、049、074–075、105，重复提交只产生一轮。360 像素宽与桌面均核对副本，未使用物理手机 |
| 05 | 运行进度、取消与重连 | I、K、O 通过。057–059、062–068，SSE 重放、快照请求失败后恢复、取消与迟到回报。进程退出另见 12 |
| 06 | 查看文件、Git 状态和差异 | I 通过。099–102，限登记仓库，核对暂存、未提交修改、链接及越界拒绝。多用户项目隔离待二期 |
| 07 | 首发仅需 Codex | I、R 通过。check_codex_policy 核对混装、旧接口、派生与后台唤醒。清洁安装仅装 Codex 作为执行引擎，Hub 与 Runner 显式启用限定模式 |
| 08 | 同版正式构件和安装 | R、I、K 通过。001–002、007，清洁安装 release、Web 和镜像、机器注册、CLI 两轮、错误版本或损坏包拒绝激活，后续复验均取自同次运行 |
| 09 | 受限 HTTPS、升级和恢复 | R 通过。008、117，专用测试 CA、回环 Nginx、访问限制、SSE、密钥轮换、日志样本、SQLite 与附件还原及回退。实测数据见 [交付记录](009-personal-release.md) |
| 10 | 一次完整线上验收 | O 通过。032、118，Web 创建、随机标识、重登后引用首轮、断线恢复，真实模型请求数及回环故障边界见 [交付记录](009-personal-release.md) |
| 11 | 授权修改与差异验收 | I、R 通过。writes.py、browser-writes.cjs、write_cli.py 验证所有者、单次范围、模型必填、越界拒绝、脏文件保护、漂移、保留与丢弃。仅隔离 exec，模型回环 |
| 12 | 写入中断与恢复 | I、R 通过。writes.py 的 verify_edit 核对停止、Runner 中断、Hub 重启、旧租约和迟到结果拒绝、未知状态保护及已保留差异恢复。未验跨主机故障迁移 |

## 首轮实施顺序

| 顺序 | 负责人角色 | 完成标志 |
| --- | --- | --- |
| 1A 第一步 | API、Runner、Flutter | 从现有功能复验 01–06。先覆盖会话管理、附件、任务队列、历史、Git 查看与浏览器重连，明确标注只读 |
| 1A 第二步 | CLI、API、Runner | 落实 07，补 Codex 启动、恢复和常用参数，核对目录与任务身份。使用只装 Codex 和已安装多种 CLI 的两类机器验证 |
| 1B 第一步 | Rust API、Core、Runner | 在一次性测试仓库验证 11、12 的授权、隔离和中断行为。工作树用于管理差异，系统账号或容器限制实际进程权限 |
| 1B 第二步 | Flutter、集成验收 | 从浏览器发起实际修改并审阅，分别验证保留、丢弃、停止和失联。复验终端交接、协作会话、后台任务、MCP 和浏览器提醒 |
| 1C 第一步 | 发布维护者 | 完成 08、09，使用同一版本恢复一份临时数据，记录实际恢复时间和未恢复范围 |
| 1C 第二步 | 集成验收 | 完成 10，逐组核对 95 项功能的复验结果、已知限制和降级。通过 12 项上线检查，提交个人版发布记录，正式发布另行授权 |

## 人工演示建议

下述步骤供另行演示。已运行的自动化场景见 [007](007-evidence.md)，未实测物理手机或向线上模型提交示例仓库。

在 Actions 的临时 Git 仓库放一个含边界错误的函数和一处用户未提交的修改。使用已授权的测试入口，按下列顺序核验。

1. **读。** 从手机浏览器请 Codex 定位边界错误，记录第一轮随机标识。在电脑打开同一会话，要求说明上一轮的标识与文件位置。确认仓库没有新增改动，刷新后两轮历史各出现一次。
2. **改。** 只授权修复目标文件。先演示丢弃差异，再演示保留差异，两次均检查用户原有修改未丢失。代码行为验证放在 GitHub Actions。首版不要求自动提交、合并或部署。
3. **停。** 在独立任务执行时断开 Runner 后点击停止，确认界面没有提前宣称进程已退出。恢复连接后核对结果、进程和遗留变更，重试确认不得再次执行。

## 上线判断

- 1A 只供受限测试环境试用。公网入口无法证明受限时，仅保留内网验证。备份不能恢复、身份可绕过、重复派发或结果错误归属都要阻止上线。
- 可写版必须额外通过 11–12。禁止用关闭沙箱或默认自动批准来实现写入。隔离或停止无法确认时关闭新写入，保留可用的只读路径，先核对在途任务与工作副本。
- 当目标改为公网多人使用时，把二期的 Casdoor、按用户授权、撤权与跨项目隔离并入开放前条件。个人版通过不能替代这些验证。

## 复核入口

现有 [Runner 执行与引擎发现](../../../apps/funfleet-api/src/runner.rs)、[Codex 交互与权限](../../../apps/funfleet-api/src/codex.rs)、[Hub 任务生命周期](../../../apps/funfleet-api/src/hub.rs)、[集成构件](../../../.github/workflows/ci.yml)、[线上检查](../../../.github/workflows/online.yml)。

历史样本包括 [真实 CLI 两轮回环](https://github.com/farfarfun/funfleet-dev/actions/runs/52209792146)、[Codex 线上短答](https://github.com/farfarfun/funfleet-dev/actions/runs/52259396480)、[流式输出与转向](https://github.com/farfarfun/funfleet-dev/actions/runs/52221985743)、[工作树隔离](https://github.com/farfarfun/funfleet-dev/actions/runs/52224293661)。候选版应记录提交号、环境、版本、Actions 链接、通过范围和例外。


## 1A08 启动和恢复契约

两个入口都要求控制台 Bearer 令牌和同空间的 `X-FunFleet-Runner` 令牌。机器由后者决定。客户端不传机器名，也不传真实文件路径。

- `POST /api/v1/codex` 要求 `Idempotency-Key` 为规范小写 UUID。请求体沿用 spawn 字段，例如 `{"agent":"codex","directory":"default","model":"gpt-5.4","effort":"high"}`。目录为登记别名。成功返回 `{"type":"success","sessionId":"…"}`，状态为 waiting，首条消息另发。同机同键重试返回原会话，选项改变或已归档返回 409。映射与会话在同一事务写入，随会话删除。沿用 spawn 的业务错误时 HTTP 200 仍可能返回 type=error，调用方必须检查。
- `GET /api/v1/codex/resume?native=<UUID>` 精确查找根会话或续接的原生 ID。另可用 `?last=true` 查默认目录，追加 `&all=true` 扩至本机全部目录。最近按最后插入轮次的顺序定义。查询不切换控制权。成功返回 sessionId。互斥参数错误为 400，跨机、已归档、只读桌面和无匹配为 404，精确匹配多条、运行中、排队中、已有终端控制或当前目录不可用为 409。最近一条不可用时不自动选更旧记录。
- 交互终端继续使用 `POST /api/v1/sessions/{id}/terminal` 申请独占租约。已有租约只能凭票续租。保留通用终端接管运行中审批的行为，桌面只读记录不能接管。接口查询和租约申请分两步，申请失败时不能继续发送。

## 1B01 单次写入契约

Hub 默认关闭写入。启用时由个人版所有者在现有 Codex 会话中选择一个已跟踪的普通文本文件。此次授权仅允许在独立副本修改该文件，不继承到普通消息、协作任务或后续轮次。原有会话、旧 Runner 与旧 API 沿用只读执行路径。没有经过隔离验证的 Runner 不得领取写入。工作树会话、桌面只读会话和归档会话不开放该入口。

- `POST /api/v2/writes` 提交 UUID 格式的 id 和 scope。scope 固定 thread、machine、workspace、path、head、digest、prompt 和 model。写入请求必须指定具体模型。head 为仓库提交，digest 为选中文件当前字节的 SHA-256。服务端核对在线机器、会话与登记目录，返回 id、generation、expires、scope 和 state。提交本身不执行。
- `POST /api/v2/writes/{id}/approve` 必须回传相同的 generation 和完整 scope。幂等键绑定首次请求，同键变更返回 409。新范围必须新建并显式确认。审批和领取前重新核对范围，Runner 在复制时再次检查基线。确认窗口为 15 分钟，过期不得重新激活。
- `GET /api/v2/writes/{id}` 读取单项。请求、读取与批准均只接受默认空间所有者的控制台身份。执行机凭据只用于独立的领取和回报协议。代次由 Hub 持久化生成，旧任务不自动转换，切回旧版前需先停止写入并核对未完成任务。
- 状态从 requested 经 approved、claimed、running 到 review，按所有者选择进入 kept 或 discarded。未领取时可 cancelled 或 expired。执行期间停止进入 stopping，进程状态不明进入 unknown。确认已退出才能核对副本或定为 failed。失败与未知不自动重跑。

## 1B02 隔离环境

首条受控写入路径限定 Linux x64 的单槽 Codex Runner。Hub 和 Runner 均需显式设置 `FUNFLEET_WRITES=1`。Runner 还需启用 `FUNFLEET_PROJECT=1`，使用已登记的 Git 仓库，并通过 `FUNFLEET_WRITE_IMAGE` 指定已审核的本机容器镜像 ID（sha256 加 64 位小写十六进制）。禁止使用浮动标签。镜像构建入口为 [write.Dockerfile](../../../scripts/write.Dockerfile)。编译和测试仅在 Actions。Docker 管理权限仅供可信维护者使用，禁止将 daemon 套接字暴露给模型。

Core 提供固定的无网络容器参数。Runner 启动时以普通用户执行探测，检查只读根文件系统、临时 HOME、能力集、子进程身份、仅回环网卡、外链写入拒绝和 Codex 版本。限制 CPU、内存、进程数量和临时目录大小。探测失败、无本地镜像、未启用或运行平台不支持时，Runner 仍可接受只读任务，写入能力不对外声明。Hub 对旧 Runner 未声明的能力按关闭处理。运行探测成功不等于所有者已经授权。

## 1B03 单文件副本和模型通道

首条写入路径为 Linux 上隔离的 Codex exec。app-server 保持只读。配置私有、独立于所有登记工作目录的 FUNFLEET_WRITE_ROOT，模型服务使用专用的 FUNFLEET_WRITE_MODEL_URL、FUNFLEET_WRITE_MODEL_KEY。容器只能通过一次性 Unix 套接字调用固定模型端点的 Responses API。凭据由 Runner 添加，服务地址限定 HTTPS，回环测试允许 127.0.0.1。容器无宿主机仓库挂载、无外部网络。Runner 只接收指定文件的候选文本，拒绝任意命令、路径和多文件输出。

- 所有者用 `POST /api/v2/writes/prepare` 传 thread、path、prompt、model，取得目标、基线与已修改标志。再按 1B01 创建并确认。仅支持通过路径和大小检查的已跟踪源文件，禁止隐藏路径、链接、非文本和敏感材料。
- Runner 以独立凭据从 `/api/v2/runner/writes/claim` 领取。Hub 原子绑定任务代次和随机凭据。执行机核对登记目录、HEAD 与内容摘要，建立单独副本，以 `/api/v2/runner/writes/{id}/report` 回报状态。机器、代次或凭据不符均不能更新。
- 普通会话不分发副本任务。副本保留只读基线和候选文件，以任务 ID 定位。不合并、不提交、不推送。容器执行中断或结果不明时禁止自动重跑。

## 1B04–06 写入审阅契约

现有 fleet 的 owner 为 true，机器 writeIsolation 为 1，且 Hub 返回 writesEnabled 为 true 时允许提议。仅支持当前在线 Codex 普通会话。通过控制台 Bearer 使用以下接口，错误需明确反馈，超时不假定成功或重试创建。

- 写入列表为 `GET /api/v2/writes?thread=<会话 UUID>`，返回 tasks 数组，最新优先。单项包含 id、generation、scope、expires、state、dirty 及可空的 decision。除最近 100 条外保留全部未完成记录。decision 为 keep 或 discard 时，仅允许重试原处置，不能换成其他选择。prepare 接收 thread、path、prompt、model，返回 scope 和 dirty 布尔值。请求和确认沿用 1B01。expires 是 Unix 秒。完整 id 用于后续操作。
- `POST /api/v2/writes/{id}/stop` 发送 generation，返回任务。停止中 stopping、失联 unknown 均未确认退出，不允许清理。进入 review 才能审阅。
- `GET /api/v2/writes/{id}/diff` 返回 path、diff、drift、copyId。drift 为 true 表示源文件已改变。副本无差异时 diff 为空。保留和丢弃通过 `POST /api/v2/writes/{id}/resolve` 发送 generation 和 action（keep 或 discard），成功返回终态任务 kept 或 discarded。保留只保留副本，丢弃只清理该副本。源文件变化时展示冲突，禁止覆盖源文件。重复操作不创建新任务。

## 同版命令行与网页

按 [003 的同版复验](003-hapi-scope.md#同一候选版本怎样复验)，两种入口都通过同一受限 HTTPS 地址核对。命令行使用与 Flutter 相同的写入业务 API，原有的 `funfleet codex` 普通启动和恢复仍为只读。写入请求以标准输入接收指令。审批要求明确确认，并按用户审阅过的完整请求回传 id、代次和范围。查询和审阅不产生批准、执行或合并。丢弃、停止与保留都绑定任务代次。
