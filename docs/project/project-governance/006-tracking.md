# 006 · 执行记录与验收规则

[总计划](001-overview.md) · [一期任务](004-codex-backlog.md) · [二至六期任务](005-collaboration-backlog.md) · [验收证据](../../001-overview.md)

## 当前进度

2027-01-01 所有者决定停止旧实现，工作区与五个组件保存在 backup/pre-hapi-20270101。旧任务单冻结。迁移分支从 tiann/hapi main 的 6e73bb13 重建，按 farfarfun-skill/engineering 的 app-architecture（f98a42de）执行。M01 固定完整上游源码、许可证与原版测试。M02 从只读存储用量开始，经业务 API 调用技术核心，对照原版并保留回退。M03 按上游实际功能逐项验收，未完成前不引入 FunFleet 扩展。

2026-12-31 所有者要求将 HAPI 参考范围扩至全部客户端页面。沿用 1A04、1A06、2A02，覆盖个人工具及弹窗、团队各栏目和二级页、渠道客户端。对照同版设置、文件、聊天和终端，FunFleet 独有功能保留原操作和权限。分开记录自动测试、截图、未实测页面。

2026-12-31 12:04（上海时间）1A04、1A06、2A02 客户端 `7faf370` 已推送。Flutter 3.50.4 锁文件校验、静态检查、130 项测试及 release Web 构建通过。六个团队入口各验 1320×844 浅色、375×844 浅色和深色。隔离环境 test/team.py --browser 完成双账号、四客户端、权限变更、渠道配对与撤回测试。发现禁止外部字体时中文显示方框，已随包提供 Noto Sans SC 子集和 OFL 许可，test/session-start.cjs 限制外部资源并检查字体加载，1366×900、390×844 复验通过。仅替换本机 Web，备份 `backup-web-before-7faf370-20261231-120410`。公网脚本和字体 SHA-256 与本机构建一致，两个宽度的 Casdoor 登录入口复验通过。见[覆盖范围及未验项](../../001-overview.md)。

2026-12-31 按所有者要求优先复现 HAPI v0.37.5 会话界面（1A04、1A06）。对照官方 Web 组件与截图重排登录、列表、新建、聊天，保留团队授权及首次发送语义。以 Flutter 测试与桌面、手机宽度浏览器交互复验，2A02 独立身份联调另记。

2026-12-31 10:07（上海时间）客户端 `399518a` 已推送。1A04、1A06 本机通过 Flutter 静态检查、130 项测试及 release Web 构建。Chrome 在 1366×900 和 390×844 以模拟 Runner 复验首次发送、回复、分组折叠和再次新建，另验搜索、未读及草稿快捷键。隔离 Hub 与 Chrome、Firefox 通过 test/browser-reads.cjs，覆盖回执同步、导出、断线恢复、机器离线与能力变化、9 MiB 首条附件中断重试及 CLI 续聊。[页面截图及未验范围](../../001-overview.md)。仅替换本机 Web 目录，保留 `backup-web-before-399518a-20261231-100719`，Hub 和 Runner 沿用下方候选。回环与 HTTPS 的 main.dart.js SHA-256 均为 `75ea1148f1bc0ec94ec549a9ee579771072be815c1f3e8f054e8e6cd4120a829`，两种宽度均只显示一个 Casdoor 登录入口。本轮未登录真实账号或调用模型。

2026-12-31 06:56（上海时间），所有者要求部署本机。按 1C06、2A02、6A08 在 Apple Silicon Mac 更新 Hub、Runner 和 Web，采用[已验收候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994238) `95cd003`，API `b6d8377`、客户端 `074c624`。构件 ZIP 和内部轻量包校验通过，轻量包 SHA-256 为 `a30c45383e9f9fe812743ed123f0edcf0c784f423a7dbd104be3f711a4519f59`。停机时无排队或执行任务，原程序、Web、启动配置、配套双库和日志文件保存在本机私有目录 `backup-before-95cd003-20261231-065635`。在副本上检查双库完整性与所有者绑定通过。沿用现有配置，Hub ID 不变，绑定无需重做，Codex Runner 在线。匿名请求控制台返回 401。公网脚本首次下载超过 25 秒，复取和独立 Chrome 读取的摘要均与本机一致。1366×900 和 390×844 下 HTTPS 域名显示 Casdoor 登录，回环地址因来源不匹配拒绝进入。未使用本人会话、停用真实账号或执行模型任务，未发布新版本。

2026-12-30，1A04、1A06、HAPI 107–108 [移动复验 `c97c1c5`](https://github.com/farfarfun/funfleet-dev/actions/runs/52738618809) 2/2 通过。与 `95cd003` 候选的五个组件相同。iOS 和 Android 均通过冷、热启动、单次码配对、重放拒绝、一次提交及回环 Runner 回复展示。另验 iOS 收起键盘保留草稿、Android 五个附件与录音确认。真机及签名待验。详见[验证记录](014-workspace-verification.md#客户端与构件)。实站从 2A02 的独立受邀成员接续，保留所有者已完成的首次登录记录。

2026-12-30，107–108 [Android 复跑](https://github.com/farfarfun/funfleet-dev/actions/runs/52736359630/job/163218375271)在 Maestro 卸载驱动与首个分享 Intent 之间发生 ADB 离线。将设备就绪检查统一移到每次 Maestro 结束后，核对原进程及恢复测试隧道，替换文件复制重试。[iOS 热启动](https://github.com/farfarfun/funfleet-dev/actions/runs/52734455474/job/163211910341)中自动化报告点击取消，失败截图仍显示同一测试弹窗。以控件是否仍可见决定再次点击，保留地址、进程及取消后页面检查，继续复验。客户端和 API 不变。

2026-12-30，1A04、1A06、1C01、1C06–07、2A02–04、6A08 在 [`95cd003`](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939) 复验 18/18 通过。API `b6d8377`、Flutter `074c624`。官方临时实例停用后两台设备在 0.060 秒时均拒绝访问。独立测量 512 条有序消息，P95 为 28.21 毫秒，有 1 条耗时 1013.76 毫秒，需进一步分段测量。异机恢复 1.453 秒，快照后 1 条已确认写入丢失。详见[分项记录](014-workspace-verification.md)。未部署或发布。

2026-12-30，1A04、1A06、107–108 复验 `95cd003`，客户端 `074c624`。[Flutter](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994345) 130 项通过，含组字中拒绝发送、焦点解除、键盘收起和单次提交。[Android](https://github.com/farfarfun/funfleet-dev/actions/runs/52734455474/job/163211910837) 已完成配对及图片分享，在准备文本附件时 ADB 报告设备离线。仅对离线失败的同路径测试文件复制重连一次，重建原端口转发，不重试分享或发送动作。

2026-12-30，1A04、1A06、HAPI 107 [iOS 首轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52728708085/job/163192475199)构建、冷启动、热启动、配对和重放拒绝通过，收起键盘操作被跳过，点击发送后代理没有观察到请求。检查发现输入框的局部上下文位于已经吸收键盘高度的 Scaffold 下。改为跟随输入焦点显示收起操作，校验焦点解除、草稿和发送，复验模拟器。Android 同次已通过。

2026-12-30，1C01、1C06–07 [候选 `9fb1c9a`](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621)通过 18/18。Linux x64、Apple Silicon、Intel 三个包与双浏览器均通过，限 Actions 候选。后续仅更新验证方法和记录，[停用复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221)和[独立测量](https://github.com/farfarfun/funfleet-dev/actions/runs/52730645627)各通过 12/12。组件提交不变。

2026-12-30，6A08 [独立测量 `a1d4ab6`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730645627/job/163199614521)在其他测试 Hub 退出后通过。512 条消息用时 31.55 秒，P95 为 35 毫秒，最大 39.33 毫秒，事务最长 4 毫秒。与三轮并跑结果分开登记。1C08 [Windows 复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52729419158/job/163194879932)用时 2.68 秒就绪。1C01、1C06–08、2A02–08、5A01–05、6A03–08 的版本及作业见[统一工作区验证](014-workspace-verification.md)。

2026-12-30，6A08 同一 API 与客户端在三次 Actions 运行的 512 条节拍写入中 P95 分别为 [38.55](https://github.com/farfarfun/funfleet-dev/actions/runs/52727650120/job/163189557792)、[115.18](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196225013)、[91.44](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221/job/163197840899) 毫秒。三轮同机并行运行其他独立 Hub。将该用例移到并行用例退出后单独执行，保持相同用户、请求和鉴权，增加超过 500 毫秒的请求数和事务耗时峰值。保留三轮原始结果，不据此承诺吞吐或推断根因。

2026-12-30，2A02–04 [官方临时实例 `1255743`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221/job/163197840898)通过。统一入口单设备和全设备退出分别为 0.129、0.130 秒。管理接口停用受邀账号后 0.056 秒时已收到后通道退出，两台设备的资料和订阅均拒绝，所有者仍可进入控制台。未接触实站人员。

2026-12-30，2A04 从 `070c440` 接续。补充 Casdoor v4.38.0 临时实例的受邀成员停用，分别记录官方实现的行为和模拟签发者显式返回停用的结果。

2026-12-30，1C08 [Windows 2025 首轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52728092295/job/163190393489)单测及构建成功，原生 Hub 的首次健康探测已建立连接，读取响应 2 秒超时。Hub 先绑定端口再初始化 SQLite，旧探测只重试连接错误。按 15 秒总时限处理启动期的拒绝连接及读取超时，保留健康内容、机器、会话和进程断言，记录就绪耗时并复验。同期 [macOS 15](https://github.com/farfarfun/funfleet-dev/actions/runs/52728092295/job/163190393794) 和 Web 通过。

2026-12-30，6A08 开发分支的统一入口增加控制台与团队库配套离线还原复验。旧恢复作业覆盖独立团队库，未涉及 `console_grants`。在新的临时目录停机复制两库，核对同一所有者 ID、旧 Cookie 失效、重新登录与错配拒绝。保留独立团队恢复脚本的表结构检查，统一工作区的完整灾备、撤权复核和生产切换另验。1C06–08、HAPI 107–108 仅核对 Actions 构建与隔离用例，不签发或发布新版本。

2026-12-30，[开发分支模型复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52726762164/job/163185905191)在 `185d986` 通过。2 次 HTTP 200，讨论 48 tokens，隔离修改 135 tokens。验证批准前没有文件请求、重复确认只创建一个任务、差异符合预期、原文件不变、摘要重复确认只有一条。合成本地身份，测试转发层只发送固定样本，未接入真实团队或生产账号。本轮共 7 次模型请求，含主线 1 次和三组各 2 次。1A04、1A06、6A08 复验 API `b6d8377`、Flutter `50135c0` 的数据库初始化与用量界面拆分、站点指标和 8 名合成用户的 512 条有序写入。

2026-12-30，5A03 [第二次两次调用](https://github.com/farfarfun/funfleet-dev/actions/runs/52726097147)均返回 200，讨论与修改文本逐字匹配，分别为 46 和 154 tokens。网关增加 `response.metadata`，Runner 仍按未知事件拒绝。本轮 API `f696beb` 仅忽略该元数据，不转发给容器，保留工具拒绝、用量检查和唯一完成事件，追加正反例。6A08 API `54d265f` 提供按空间刷新的通知和站点等待统计。用新提交重新执行两次短样本。

2026-12-30，2A02–04 在 [官方临时实例](https://github.com/farfarfun/funfleet-dev/actions/runs/52725037526/job/163180653827)验证两个入口的单设备及全设备退出。[身份刷新](https://github.com/farfarfun/funfleet-dev/actions/runs/52725037526/job/163180653819)模拟停用后第 61 秒首次复查，两台设备均失效。旧迁移测试仍要求没有用户表，按默认一人团队改为核对旧所有者、授权与团队身份分离。1C01 固定客户端 `26606e4` 的依赖和 Rust 1.101.0。1C03 只读线上验证一次成功。5A03 [首次两次调用](https://github.com/farfarfun/funfleet-dev/actions/runs/52725610346)均返回 200，讨论命中，Runner 未接受结果。补齐测试转发层的结构化输出约束和无正文诊断后复验。6A08 进入隔离复验，按空间过滤消息和已读刷新，跨空间行为保留全局通知。

2026-12-30，所有者授权本轮真实模型验证。先在 [master 只读作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52724655354) 核对一次 Codex 请求，再用开发分支的临时工作区、统一登录和合成单文件验证。仅用 GitHub Actions 的既有模型配置，不使用真实仓库内容或用户登录信息。与早期 1C03 候选台账分开。API `1684351` 补充活跃浏览器身份刷新时的停用重验。

2026-12-30，集成维护者从 `b6a5d33`（API `9ccb131`、Flutter `75d71da`）按所有者要求逐项优化。保留默认一人团队、独立机器认证和现有登录绑定。先核对 2A02–04，再按[任务单](005-collaboration-backlog.md#本轮复验顺序)执行。全部可执行检查放到 Actions。开发分支不切换已部署服务。

2026-12-30 17:45（上海时间），2A02 实站首次绑定。所有者确认工作区 `8e830d4` 的 Casdoor 登录成功。公网与本机 `/api/v2/capabilities` 均为 `login=casdoor`、`bindingRequired=false`。回环复用原绑定码返回 403，匿名和旧用户令牌访问控制台均返回 401。Runner 在线。未读取本人浏览器会话。后通道退出、账号停用传播和真实模型首发仍待验证。

2026-12-30 1A04、1A06、2A02、6A08，API `9ccb131`、客户端 `75d71da` 已分别推送。授权 Mac 上 `cargo fmt --check`、`cargo test --workspace --locked`（54 通过，1 项依赖隔离桌面套接字跳过）、`flutter analyze`、`flutter test`（129 通过）及本地 release 构建完成。用 `test/console_login.py` 验证令牌和 Casdoor 指向同一个 ID、并发绑定、增加第二个成员、跨用户拒绝、首发、退出断流、持久化与禁用。通过 `test/mac_team_login.py`、`test/desktop.py` 和 Chrome 两种宽度的登录与工作区往返。打包备份后更新 Mac Hub、Runner 和 Web。公网页面摘要与本地一致，三个地址均只显示 Casdoor。真实登录和模型待验，见[验收表](../../001-overview.md#开发分支的统一工作区)。

2026-12-30 所有者确认统一团队模型。1A04、1A06、2A02 以默认一人团队接续。首个内部账号及团队成员在初始化时建立，登录只校验绑定。成员增加后仍使用同一团队、相同的登录入口和授权检查。复验会话与团队页面切换、同团队成员隔离、退出及重启。

2026-12-30 按所有者要求调整 2A02、1A04、1A06。取消本机个人与团队双入口方案，先建立内部用户，再绑定 Casdoor 的 issuer 和 sub。登录仅解析身份，个人授权与 Runner 机器认证分别核验。先在本机隔离测试，再切换域名入口。

2026-12-30，所有者授权这台 Apple Silicon Mac 今后本地编译、测试、打包并部署修复。1C06、2A02、6A08 从 893fba2 接续，本机使用锁定依赖验证 macOS 互斥、离线备份保护、重启和登录，保留回退副本。正式发布和跨平台验证的流程保持不变。

2026-12-30，1A04、1A06 工作区 ddc4ae7 / 客户端 71fb899 在 [Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52696875825/job/163086683465) 的 1366 和 390 像素宽度以只读模拟机器完成首发和新建，Flutter 126 项和[双浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52697414171)通过。已用核对摘要的 Web 构件更新本机，未发正式版。2A02 启用团队站点时 macOS 首次创建空库出现 DatabaseBusy，回退到个人启动参数。按 1C06、2A02、6A08 修复 Darwin 的 SQLite 与 flock 互斥，验证单实例、旧库重启、离线锁和授权入口。Linux 锁策略不变。

2026-12-30 2A02，所有者建立独立 Casdoor 应用并保存本机凭据。公开元数据及应用登录初始化接受精确回调。启用后默认进入团队空间，个人控制台保留显式独立入口，仅接受原有个人认证，不允许团队登录失败后自动降级。Mac 为本人受限试用，未授权生产开放。1A04 首轮 52696303729 的表单与弹窗工作树标题重复，浏览器在请求进入模拟服务前即检查线程，分别区分标签和等待响应。

2026-12-30，所有者反馈个人版“只读、不能新建会话发送首条消息”，要求对照 HAPI v0.37.5 优化界面和配置。优先复开 1A04、1A06，覆盖个人登录、桌面与窄屏新建表单、切换执行机、首条消息和会话列表。保留首条消息才创建会话、服务端裁决与文件只读边界。2A02 同时准备 Casdoor 应用，真实登录未验收。待 Actions 证据。

2026-12-30 11:13（上海时间），[v0.2.0 正式版](013-release.md) 已发布并更新 Latest。工作区 `4c7a63b`、产品 `8ef9060`，单次 [Actions](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251) 验证 18/18，六个正式附件复取一致。六仓库快进合并后核对并清理 15 个本地和 15 个远端开发分支，保留 master、标签和提交历史。1C07 完成。1C06 完成，[FunDeploy 联合验证](https://github.com/farfarfun/fundeploy/actions/runs/52668997480) 通过 2/2。1C08 Windows 正式版留作长期规划。团队受限，实站从 2A02 接续。

2026-12-30（上海时间），所有者追加个人版 macOS 和一次 Actions 发布要求。原 Linux 候选已完成[同包回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52665105723)，尚未打标签。追加 1C06，构建 Apple Silicon、Intel 两种轻量包并验证 Hub、Web、Runner 和 FunDeploy 安装。1C07 将构建、集成、同包验证与浏览器验证并入一次候选运行。Windows 正式包、服务管理与升级回退列入后续 1C08。保持 Linux 写入边界，团队默认关闭。

2026-12-30（上海时间），所有者确认改发正式版 `v0.2.0` 并更新 Latest。RC.2 两次运行 52662674878、52662674748 已取消，未打标签。按 1C05、6A08 在 master 重跑隔离验收，团队功能默认关闭。六仓库先快进合并，确认各分支提交均在远端主线后清理本地和远端开发分支，保留标签。详见[正式版记录](013-release.md)。

2026-12-30（上海时间），所有者要求发新版。从 `6d9af17` 接续，按上次发布范围准备 `v0.2.0-rc.2`，保留 `v0.1.0` 为正式最新版。沿用 1C05 和 6A08，先更新组件版本及工作区锁文件，再在 Actions 验证同一候选的集成、受限 HTTPS、回退、浏览器和隔离写入。核对公开附件与正式版指向。相比 RC.1 不改变功能或数据格式。实站 2A02 仍待独立测试应用，未启用生产或真实模型，不发布 FunDeploy。

2026-12-30 06:29（上海时间），完成 **7/7 组**。工作区 `dff37fc` 已通过[同包回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52625838222)及[双浏览器检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52625842430)。产品 `6388b22` 已发布 [v0.2.0-rc.1 预发布版](https://github.com/farfarfun/funfleet/releases/tag/v0.2.0-rc.1)，仅提供轻量包和单行校验清单。已从 GitHub 复取并逐字节核对，`v0.1.0` 仍为正式最新版。未合入 master，未部署生产，未发布 FunDeploy。见[同版证据及跳过范围](012-rc.md#集成与同包验证)与[真实环境接续条件](012-rc.md#真实环境接续条件)。下一项实站验收仍为 2A02。

2026-12-30 06:17（上海时间），`dff37fc` 的[集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173) 12/12 和[候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995399) 3/3 通过。最新四端复验包含本人撤回、退群、旧设备清理及重邀历史边界。第 7 组使用本次候选运行编号启动[同包回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52625838222)和[浏览器交互](https://github.com/farfarfun/funfleet-dev/actions/runs/52625842430)。

2026-12-30 06:06（上海时间），`2d870c6` 的[四端复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52622802884/job/162842661117)通过首次提交前的受众变化、409 后再核对与旧确认失效。客户端 `87cd9ae` 继续补验钉钉撤回、微信退出、Telegram 群主发新码和重新加入后的历史边界。

2026-12-30 06:02（上海时间），复查 3A01–03、6A03–07 的本人撤回、退群与短时邀请。API 有独立设备权限和拒绝用例。三个渠道页面缺少本人撤回与退群操作，钉钉和 Telegram 页面缺少群主发码入口。沿用现有权限补齐界面，验证确认、取消、同名群、消息变化和另一设备退出后的清理，保留管理员操作在 Web。

2026-12-30 05:56（上海时间），`8ce6bb0` 的[集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52619886366) 12/12、[候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52619886298) 3/3 通过。复查 3A03、6A04、6A06–07 发现渠道页面在首次发送前自动更新群资料时，编辑中的文字仍可能随新名单发送。继续第 3、6、7 组。为微信、钉钉和 Telegram 增加编辑中变更受众时的名单及外发政策核对，覆盖再次变更、撤权和未确认回执。更换候选并重新做同包复验。

2026-12-30 05:38（上海时间），`5195bfe` 的[同项目跨群及模型配置](https://github.com/farfarfun/funfleet-dev/actions/runs/52618682054/job/162827867660)和[临时官方身份服务](https://github.com/farfarfun/funfleet-dev/actions/runs/52618682054/job/162827867619)通过。按 3A02–04、6A07 再收紧成员变动与发送恰好并发时的处理。四端附带看到的群版本，Hub 在同一写事务核验。旧版本未落库的内容不得进入新受众，已落库的同键重试只返回原消息，不重复投递。

2026-12-30 05:32（上海时间），按 4A03、5A03 和 6A08 复核站点与执行机的模型凭据。修正只填 HTTPS 地址仍显示可讨论的情况，补验同项目不同群复用同一 Agent 以及渠道恢复前受众变化。缺少讨论密钥不影响真人聊天。与所有者、旧机器、登录、引导及渠道复用的密钥不得发往模型服务。新增检查仅使用合成凭据。

2026-12-30 05:27（上海时间），本轮完成 6/7 组首轮隔离复验。第 4 组 `a0af1f7` 的[API](https://github.com/farfarfun/funfleet-dev/actions/runs/52615800077/job/162818187890)验证显式访客授权、两类发起人、三种模式、成员权限与双引擎回退。[浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52615800077/job/162818723503)从角色创建到项目单独撤销均通过。上轮点击范围说明导致超时，已改为选择控件当前值。第 7 组[受限 HTTPS](https://github.com/farfarfun/funfleet-dev/actions/runs/52614547967/job/162815363703)中缺失 Origin 的附件模拟请求先触发来源检查，补同源头后再验证匿名拒绝、限流和证书轮换。补测访客授权即时联动四端，以及新访客在小程序提出需求到仅收到已审阅摘要的流程。

2026-12-30 05:12（上海时间），复核 002 的客户群案例。既有四端场景中的微信用户是项目成员，尚不足以证明外部客户可以和同一位老王讨论。按 4A03–05 增加空间 Agent 的可选访客人格、无私有材料的三种讨论、撤销和跨群委托复验。按 6A02–06 增补解绑、换绑、应用撤权前的材料迟到时不能归于新用户，6A08 对照恢复规则。[详细边界](012-rc.md#复核后的实现约束)。

2026-12-30 05:09（上海时间），本轮完成 5/7 组首轮隔离复验。`e0f9716` 补过第 5 组的[在途撤权与审阅](https://github.com/farfarfun/funfleet-dev/actions/runs/52611854212/job/162804939156)和[隔离写入](https://github.com/farfarfun/funfleet-dev/actions/runs/52611854212/job/162804939201)。`03d9900` 的[第 4 组](https://github.com/farfarfun/funfleet-dev/actions/runs/52613361448/job/162809870026)因测试未提交必填的技能列表，在请求解析时得到 422，补齐字段后继续验证 403。第 7 组增加团队站点按 IP 限流、替换专用证书及同端口重启。

2026-12-30 04:53（上海时间），本轮完成 4/7 组首轮隔离复验。第 6 组[四端](https://github.com/farfarfun/funfleet-dev/actions/runs/52609609014/job/162797302951)和[渠道换绑](https://github.com/farfarfun/funfleet-dev/actions/runs/52609609014/job/162796797429)已通过。开发版 `07fd5fd` 的[模型策略、任务和中文召回](https://github.com/farfarfun/funfleet-dev/actions/runs/52610604490/job/162800341107)、[客户端](https://github.com/farfarfun/funfleet-dev/actions/runs/52610604490/job/162799537797)和[异机恢复](https://github.com/farfarfun/funfleet-dev/actions/runs/52610604490/job/162801023929)通过。继续第 4、5 组的引擎切换、技能材料与受众变化，第 7 组增加安装文件的版本核对。

2026-12-30 04:41（上海时间），本轮完成 3/7 组首轮隔离复验。第 1–3 组的[身份](https://github.com/farfarfun/funfleet-dev/actions/runs/52608668923/job/162793564453)、[项目与群内邀请](https://github.com/farfarfun/funfleet-dev/actions/runs/52608668923/job/162793564438)和[客户端](https://github.com/farfarfun/funfleet-dev/actions/runs/52608668923/job/162792902278)在 `75452ba` 通过。继续第 4–6 组，重点覆盖项目模型服务授权、混合群记忆与过期撤销、审批失效及企业应用撤权后身份归属。运维复验在[恢复作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52608668923/job/162794270219)起步。最终版本仍需同版复验。

2026-12-30 04:01（上海时间），所有者明确优先完整落实 002–007，并补充 Agent、项目与真人拉群的专项复核。HAPI 的历史差异保留，不作为本次发布阻断项。按[七组场景](012-rc.md#场景复核清单)逐一验收，沿用原任务编号。目前在第 1 组并行核对 2A02–04，第 2–6 组同步审阅。

2026-12-30 03:51（上海时间），从首个待实站验收项 2A02 开发。基线 `7bd2468`，API `bde4c05`，Flutter `34ac85b`。身份、客户端、集成维护者并行补验下列三项。按原编号登记，保留上一轮隔离结果，不增加计划项。继续在 Actions 临时环境内使用合成身份和独立服务，不联系真实站点。后续按[预发布检查](012-rc.md)复核六期与 HAPI 差异。下表已更新为本轮的隔离复验结果。

| 任务 | 复验状态 | 本轮交付与拒绝路径 |
| --- | --- | --- |
| 2A02 登录 | 隔离通过 | [官方 Casdoor v4.38.0 临时实例](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173/job/162846008712)核对邀请、授权码、PKCE 和签名。真实应用待验 |
| 2A03 设备 | 隔离通过 | [Flutter](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173/job/162845363021)核对设备过期、身份变动、重登与跨账号缓存清理 |
| 2A04 撤权 | 隔离通过 | [团队用例](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173/job/162846008816)核对上游停用、认证中断、设备和在途授权。单设备及全局登出另验临时官方实例 |

真实站点的独立应用、回调和受邀测试账号仍待提供。环境就绪时先由身份维护者核对 2A02。实站验收保持独立，回退沿用[身份契约](010-team-contract.md)和[备份说明](../../009-team-operations.md)。

2026-12-30（上海时间），按所有者确认的交付范围，二至六期开发与隔离验证 **35/35**，连同一期 **59/59**。二期 8/8、三期 6/6、四期 8/8、五期 5/5、六期 8/8。工作区 `9fe461e`，分支 `development/team-collaboration`。完整组件提交、对应作业和各项边界见 [011 逐项证据](011-team-evidence.md)。试用见[团队部署说明](../../010-team-setup.md)。

**实站验收从 2A02 接续。** 先复验 Casdoor 测试应用，再验模型与各 IM 测试应用。账号、资质和回调环境未就绪。前置条件满足后由身份、渠道和运维维护者逐项复核，下表“隔离通过”不授权对真实用户开放。上述 `9fe461e` 开发基线未发版、未部署，也未更改 FunDeploy 的个人版安装目标。

开工记录保留原验收口径。2026-12-29 开发基线 `4d00143`，API `6250aa9`、CLI `a7aa874`、Core `cbbcb15`、Flutter `e69a63a`。开工后按所有者要求并行处理 35 项。首轮 [2A01 基线](https://github.com/farfarfun/funfleet-dev/actions/runs/52558072830/job/162618276424)通过，原记录为 25/59 项。隔离验证与实际账号、真机及生产验收分栏记录。

2026-12-29 所有者批准一期个人版正式发布，随后接入 FunDeploy，默认端口 8820。此项为一期交付的补充工作，沿用 59 项计划。FunDeploy 仅合入主分支，不发布它的新版本。保持单一可信所有者和回环监听，未授权生产部署。

2026-12-29 **一期个人版已验收**。一期 24/24 项，1A 10/10 项，1B 9/9 项，1C 5/5 项。按一期范围，95/95 项功能和 12/12 项上线检查通过。历史 HAPI 记录独立计算。已合入 master 并发布 [v0.1.0](009-personal-release.md)，未部署生产。

执行人开工时填写实际日期、负责人和开发基线，完成后更新本节与下表。

| 任务 | 状态 | 负责人 | 工作区与组件版本 | Actions 或文档证据 | 剩余问题及下一步 |
| --- | --- | --- | --- | --- | --- |
| 1A01 | 已验收 | dev 集成维护者 | 3c0df41 → 05b342a，组件不变 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52443653907) · [95 项](007-evidence.md) | Linux、Web 和浏览器专项通过，旧库重开不串附件 |
| 1A02 | 已验收 | dev 集成维护者 | 4266223 → d9f1afc，组件不变 | [首次浏览器失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52446130879) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52446639079) · [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52446640509) | 首次手动刷新遇到重复工具提示，改为等待状态变化，同版 Linux、Web、浏览器复验均通过 |
| 1A03 | 已验收 | API 与 dev 集成维护者 | dev 5df40ee，API 0c93774 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871) | Linux 双路径通过。[首次 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871/job/162252280775) 未读到推送，[同 SHA 重试通过](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871/job/162259529545)，未确定首次缺失原因 |
| 1A04 | 已验收 | dev 集成维护者 | 5df40ee | [双端浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52451947487) | 同版 19 项复验，含历史空页和旧游标重置，详见 007 |
| 1A05 | 已验收 | dev 集成维护者 | 5df40ee → 0f6a533 | [首次专项失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52452634529) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52453224416) · [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52453225582) | Firefox 离线模式未触发预期提示，改为中断快照请求，恢复两轮无重漏，同版三组通过 |
| 1A06 | 已验收 | dev 集成维护者 | 3ecfa98 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52455566927) · [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52455565438) | 14 项通过，含第二块失败清理及重试，详见 007 |
| 1A07 | 已验收 | API 与 dev 集成维护者 | dev a7ed038，API 196f1af | [Linux、Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52458672944) | 限定策略与关闭回退通过，详见 007 |
| 1A08 | 已验收 | API 与 dev 集成维护者 | dev d4401bf，API 4bf40e3 | [Linux、Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52461294489) | 草稿已合入，契约见 002，证据见 007 |
| 1A09 | 已验收 | CLI、API 与 dev 集成维护者 | dev 8c5cad3，API 82ffcf1，CLI 34d31fd | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52464792914) · [首次专项失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52464087933) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52464791415) | Flutter 可选文字未命中 DOM 查询，改查浏览器快照回复和两轮完成状态 |
| 1A10 | 已验收 | dev 集成维护者 | dev bfe16cd，五个组件见 007 | [首次失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52467421699) · [集成复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52469013621) · [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52469011732) | 01–07 通过。首次取消后清理目录失败，改为等待 Runner 完成后续任务并核对旧任务仍取消。首次 Chromium 推送为空，复验通过，原因未定。下一项 1B01 |
| 1B01 | 已验收 | API 与 dev 集成维护者 | dev 24c2f28，API b4c78fb | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52488078756) | 授权专项、Linux 与 Web 回归已通过 |
| 1B02 | 已验收 | Core、API 与 dev 集成维护者 | dev ed11373，Core b42518c，API f471db8 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52491371988) | 隔离作业、Linux 与 Web 回归通过 |
| 1B03 | 已验收 | API、Runner 与 dev 集成维护者 | dev 1771e22，API 54f6ac8 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828) | Codex exec 隔离副本通过，首次 Web 通知为空，[同版复验通过](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828/job/162413102548) |
| 1B04 | 已验收 | API、Runner | dev 5fe8914，API c8a6df6，Core cbbcb15 | [首次失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52497074792/job/162409303795) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52498213835) | 退出确认、重启对账和迟到结果隔离通过 |
| 1B05 | 已验收 | API、Runner | dev 5fe8914，API c8a6df6 | [编译失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52497652657) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52498213835) | 修正内部判别字段重名，差异、漂移、保留和幂等丢弃通过 |
| 1B06 | 已验收 | Flutter 与集成维护者 | dev a9e8f0e，Flutter adf96ba | [首次失败](https://github.com/farfarfun/funfleet-dev/actions/runs/52499572218/job/162419031728) · [焦点](https://github.com/farfarfun/funfleet-dev/actions/runs/52500547902) · [输入](https://github.com/farfarfun/funfleet-dev/actions/runs/52501861109) · [复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162431849652) | 桌面与窄屏、重登、撤销、审阅及处置均通过 |
| 1B07 | 已验收 | 终端维护者 | dev a9e8f0e，CLI 6c6f476，API d4b9799 | [终端与租约](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162430718910) · [组件](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162430270649) | Unix 输入与写入权限独立，详见 007 |
| 1B08 | 已验收 | 协作维护者 | dev a9e8f0e，API d4b9799 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274) · [私有 CA](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258341/job/162431635892) | 受限 MCP、幂等唤醒、分组解散与写授权隔离通过 |
| 1B09 | 已验收 | 客户端及集成维护者 | dev 04476f2，Flutter e69a63a | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820) · [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52509023970) · [安装包](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002790) | 01–07、11–12 通过，真实后台及退出、用量、存储、活动见 007 |
| 1C01 | 已验收 | 构件维护者 | dev 2d7e6bb | [构建](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/job/162454075492) | 版本、摘要和组件见 [009](009-personal-release.md) |
| 1C02 | 已验收 | 集成维护者 | dev 2d7e6bb | [临时 HTTPS 与回退](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/job/162455595395) | 454,656 字节库备份 0.003 秒、还原与核对 0.121 秒，旧凭据失效，已验证回退 |
| 1C03 | 已验收 | 线上验收维护者 | dev 2d7e6bb | [手动预演](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561725) · [真实两轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52512179884) | 两次 HTTP 200，刷新重连后无漏轮或重复 |
| 1C04 | 已验收 | 集成维护者 | dev 2d7e6bb | [同包集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825) · [功能证据](007-evidence.md) · [上线检查](002-codex-launch.md) | 集成 7/7、功能 95/95、上线检查 12/12 均通过 |
| 1C05 | 已验收 | 发布维护者 | dev 2d7e6bb → ce6ad8a | [正式发布](https://github.com/farfarfun/funfleet/releases/tag/v0.1.0) · [交付记录](009-personal-release.md) · [安装与回退](008-release.md) | 1C01–04 在正式版本重新通过。只发布轻量包和对应校验清单。Docker 镜像随临时 Actions 构件自然过期 |
| 2A01 | 隔离通过 | 身份与迁移 | dev 9fe461e | [身份与迁移](011-team-evidence.md#二期受邀团队) | 旧历史只读。迁移前另备份个人库和附件 |
| 2A02 | 隔离通过 | 身份与运维 | dev b6a5d33 → 1255743 | [统一登录](014-workspace-verification.md#身份与授权) | 本人实站首次登录通过，独立受邀账号待验 |
| 2A03 | 隔离通过 | 身份与客户端 | dev 1255743 | [账号与设备](014-workspace-verification.md#身份与授权) | 官方实例覆盖邀请与多端退出，实站跨设备退出待验 |
| 2A04 | 隔离通过 | 身份与审计 | dev 1255743 | [停用及退出](014-workspace-verification.md#身份与授权) | 官方临时实例停用后两台设备失效。独立实站账号的传播时间待验 |
| 2A05 | 隔离通过 | 项目与客户端 | dev 9fe461e | [项目与客户端](011-team-evidence.md#二期受邀团队) | 每个资源独占机器名，访客无资源列表 |
| 2A06 | 隔离通过 | 授权与集成 | dev 9fe461e | [资源授权](011-team-evidence.md#二期受邀团队) | Web 单次 1–32 条正文，排除附件与任务卡。已下载副本不能撤回 |
| 2A07 | 隔离通过 | 执行机与 API | dev 9fe461e | [执行机](011-team-evidence.md#二期受邀团队) | Linux x64 专用执行环境，不同租户不能共享宿主凭据或工作树 |
| 2A08 | 隔离通过 | 集成与运维 | dev 9fe461e | [集成与恢复](011-team-evidence.md#二期受邀团队) | 真实 Casdoor 撤权仍需复验 |
| 3A01 | 隔离通过 | IM 与 API | dev 9fe461e | [群与成员](011-team-evidence.md#三期自有群聊) | 项目成员关系与群关系分开维护 |
| 3A02 | 隔离通过 | 消息与存储 | dev 9fe461e | [消息一致性](011-team-evidence.md#三期自有群聊) | 设备需要保留重试键，第三方回执另行核对 |
| 3A03 | 隔离通过 | 消息与客户端 | dev 9fe461e | [消息客户端](011-team-evidence.md#三期自有群聊) | 覆盖 Flutter Web，未验原生手机包 |
| 3A04 | 隔离通过 | 同步与客户端 | dev 9fe461e | [增量同步](011-team-evidence.md#三期自有群聊) | SSE 仅通知刷新，断线后重新鉴权获取可见内容 |
| 3A05 | 隔离通过 | 讨论与客户端 | dev 9fe461e | [固定助手](011-team-evidence.md#三期自有群聊) | 讨论使用无状态 Responses 协议，不创建执行任务 |
| 3A06 | 隔离通过 | 讨论与集成 | dev 9fe461e | [跨群隔离](011-team-evidence.md#三期自有群聊) | 模型服务使用回环替身，不复用原生会话 |
| 4A01 | 隔离通过 | 技能与客户端 | dev 9fe461e | [技能中心](011-team-evidence.md#四期角色与技能) | 预览仅处理受限的文本素材，不运行脚本 |
| 4A02 | 隔离通过 | 技能与 Core | dev 9fe461e | [版本与导入](011-team-evidence.md#四期角色与技能) | Git 对象来自回环替身，未验真实 GitHub 限流、私有仓库及其他托管站点 |
| 4A03 | 隔离通过 | 角色与客户端 | dev 9fe461e | [职业与角色](011-team-evidence.md#四期角色与技能) | 调整范围须先退出所有会话。旧内容隔离存档，切回不恢复。真实模型人格表现待测 |
| 4A04 | 隔离通过 | 角色与执行机 | dev 9fe461e | [技能加载](011-team-evidence.md#四期角色与技能) | 任务按操作说明匹配，模型端读取测试标记，未调用真实模型服务 |
| 4A05 | 隔离通过 | 记忆与客户端 | dev 9fe461e | [记忆与隐私](011-team-evidence.md#四期角色与技能) | 查询「积分兑换」的授权命中样本见 011，未评估语义召回率 |
| 4A06 | 隔离通过 | 角色与 API | dev 9fe461e | [经验审核](011-team-evidence.md#四期角色与技能) | 人工复核仍然必要，未验证真实计费或全量敏感信息识别 |
| 4A07 | 隔离通过 | 讨论与客户端 | dev 9fe461e | [讨论调度](011-team-evidence.md#四期角色与技能) | 单话题只有一个活动讨论，普通跟帖不会自动进入进行中的模型请求 |
| 4A08 | 隔离通过 | IM 与集成 | dev 9fe461e | [多人协作](011-team-evidence.md#四期角色与技能) | 单附件上限 1 MiB。外部收件人已保存的副本无法保证删除 |
| 5A01 | 隔离通过 | 任务与客户端 | dev 9fe461e | [任务建议](011-team-evidence.md#五期任务执行) | 从获准的项目群发起，由真人填写执行指令 |
| 5A02 | 隔离通过 | 任务与 API | dev 9fe461e | [确认与审批](011-team-evidence.md#五期任务执行) | 只批准一次模型调用。变更后必须重新预览 |
| 5A03 | 隔离通过 | 执行机与 API | dev 185d986、9fb1c9a | [真实模型与单文件修改](014-workspace-verification.md#模型与单文件修改) | 真实模型使用合成单文件。只支持 32 KiB 以内的文本副本，不自动合并 |
| 5A04 | 隔离通过 | 任务与客户端 | dev 9fe461e | [结果可见性](011-team-evidence.md#五期任务执行) | 核对入口不授予群史、路径和结果访问权 |
| 5A05 | 隔离通过 | 集成与渠道 | dev 9fe461e | [跨群交付](011-team-evidence.md#五期任务执行) | 四端均使用测试身份。回执不明时不自动重投 |
| 6A01 | 隔离通过 | 渠道与客户端 | dev 9fe461e | [账号绑定](011-team-evidence.md#六期渠道与恢复) | 原个人版 Telegram 绑定不继承。真实账号仍需逐个平台核对 |
| 6A02 | 隔离通过 | 渠道与 API | dev 9fe461e | [认证与投递](011-team-evidence.md#六期渠道与恢复) | 外部平台没有全局恰好一次保证。未知结果先人工核对 |
| 6A03 | 隔离通过 | Telegram 接入 | dev 9fe461e | [Telegram](011-team-evidence.md#六期渠道与恢复) | Bot、私聊话题授权和 Mini App 真机待验 |
| 6A04 | 隔离通过 | 微信接入 | dev 9fe461e | [微信小程序](011-team-evidence.md#六期渠道与恢复) | 在 Node 中运行小程序页面逻辑，微信运行时、真机与正式域名待验 |
| 6A05 | 隔离通过 | 微信与运维 | dev 9fe461e | [微信提醒](011-team-evidence.md#六期渠道与恢复) | 类目、模板审批、真机订阅和真实送达待验 |
| 6A06 | 隔离通过 | 钉钉接入 | dev 9fe461e | [钉钉](011-team-evidence.md#六期渠道与恢复) | 实际组织、工作台可见范围及主动单聊权限待验。企业撤权由管理员操作 |
| 6A07 | 隔离通过 | 四端集成 | dev 9fe461e | [四端同群](011-team-evidence.md#六期渠道与恢复) | 四端界面与服务协议分层验证，未向真实账号发信 |
| 6A08 | 隔离通过 | 运维与集成 | dev 9fb1c9a → 95cd003 | [负载与恢复](014-workspace-verification.md#负载与恢复) | 统一工作区验证离线双库，独立团队库另验异机恢复。生产切换、真实断电和持续高负载待验 |

未登记任务默认待开始。每项一行，重试保留失败证据和最终修复记录。任务状态使用待开始、进行中、待验收、阻塞、隔离通过、已验收。隔离通过表示该项开发及限定环境验证完成，真实验收以逐项证据和未验清单为准。出现回归时重新打开原任务，暂停依赖它的交付。

## 一期交付补充 · FunDeploy

2026-12-29，交付维护者从 FunDeploy `7e19b17` 拉取基线，以独立工作树接入已发布的 FunFleet v0.1.0。此项包含 8820 端口、Hub 和 Runner 独立配置与运行、凭据保护和正式包实装。沿用一期统计。

- [初版](https://github.com/farfarfun/fundeploy/actions/runs/52538523818)在变更端口后观察到停服时仍有监听。加强进程归属和退出检查后，[Linux 复验](https://github.com/farfarfun/fundeploy/actions/runs/52539300858/job/162552637915)通过。该轮两个 macOS 作业未分配到执行机。
- [交互版](https://github.com/farfarfun/fundeploy/actions/runs/52542394102)新增的跨 Hub 测试未填写另一台机器名，Linux 与 macOS 均拒绝该配置。补齐样本后，[d64bd5d 的 Linux 实装](https://github.com/farfarfun/fundeploy/actions/runs/52542902631/job/162565022487)通过。验证使用正式下载和临时 Git 仓库，未调用真实模型。
- 主分支更新至 `0714c37` 后，接入 [02cf2c5](https://github.com/farfarfun/fundeploy/commit/02cf2c5a5f751eaa5663e05b8a8f1a35b39e3ac3) 改用统一的服务配置入口。与 HAPI 共用文件路径展示和敏感字段掩码。[Linux x64](https://github.com/farfarfun/fundeploy/actions/runs/52544638494/job/162571037347) 通过 8 项 FunFleet 单元测试、4 项离线服务测试、全服务只读预览、交互终端向导及正式包安装到卸载的完整流程。
- 2026-12-29 23:27（上海时间）在最新主分支 `cbc5184` 上合入 [5035cff](https://github.com/farfarfun/fundeploy/commit/5035cff66564cf3b11117adaae4bd5cbf02f5b91)，保留同期配置、Paperclip 与镜像同步改动。[主分支 Linux x64 实装](https://github.com/farfarfun/fundeploy/actions/runs/52552446496/job/162598029732)通过，未创建 FunDeploy 发行标签。
- 2026-12-30 [同一 master CI](https://github.com/farfarfun/fundeploy/actions/runs/52552446496) 第三次尝试补齐托管 macOS 作业，合计 12/12 通过。仍未发布 FunDeploy。

## 每次开发怎样接续

1. 读取本页和当前任务的范围，先检查 dev 与相关组件的状态、指针及上一次 Actions。若本页提示与任务明细冲突，以按顺序首个未验收项为准。先识别并保护现有未提交改动。
2. 在记录表将该项改为进行中。确认用户路径、接口、数据迁移、影响组件、失败路径、验收样本和回退办法。新契约先确定字段、鉴权与兼容行为，界面先列出成功、空态和拒绝反馈。已有实现可直接复验。
3. 同项涉及多个仓库时，按依赖先交付通用能力、Rust 业务 API，再交付有依赖的 CLI 和 Flutter。无关仓库不改。组件分别提交推送后，dev 才固定指针并提交集成用例、必要锁文件和说明。记录每个组件 SHA。
4. 除 GitHub Actions 外，所有者授权的这台开发 Mac 也可本地编译、测试、打包和部署修复。其他本机仅编辑、格式化和静态检查。验收时记录提交、测试环境、命令或运行链接、实际结果和未覆盖项。确认所用 SHA 与目标一致，失败后在同一任务内修复复验。
5. 将事实证据与待验证项更新到 [001](../../001-overview.md)，本页登记结果及下一项。涉及发布的任务对同一候选构件重新核对，不跨版本拼接通过记录。提交仅更新记录时注明对应的被测 SHA。
6. 独立开发可并行。按任务表顺序验收，依赖未通过时不提前计数或开放入口。遇到外部条件阻塞，登记缺口、责任角色、解除条件及复查时间，继续同项内不依赖该条件的准备。不得把模拟通过、禁用入口或未执行写成验收通过。

## 一期用例分配

以下按首要验证任务分配 95 个编号。在 [007 逐项证据](007-evidence.md) 中为每个编号维护单独的证据行，记录测试文件或用例、候选 SHA、环境、Actions、结论和缺口。此表负责分工，详细功能取舍以 [003](003-hapi-scope.md) 为准。一个场景可复用证据，编号不重复计数。

| 验证任务 | HAPI 编号 | 数量 | 首选复核入口 |
| --- | --- | ---: | --- |
| 1A01 | 003–005 | 3 | ci.yml 的 linux、web 作业及旧库升级样本 |
| 1A02 | 009–014、017–020 | 10 | test/smoke.py、机器和配对用例 |
| 1A03 | 021、033、036、070–071、076–078 | 8 | test/native.py、smoke.py、Flutter 参数与问答 |
| 1A04 | 037–051、053、055、074–075 | 19 | 历史、导入、分支、test/browser-reads.cjs |
| 1A05 | 057–068、073 | 13 | 队列、转向、断线与工具状态 |
| 1A06 | 079–087、099–102、105 | 14 | 附件、引用、Git、窄屏与 Flutter 测试 |
| 1A09 | 119 | 1 | CLI 入口、诊断、控制台输出和错误退出 |
| 1B07 | 035、104 | 2 | Unix 终端控制与 Flutter 接管界面 |
| 1B08 | 052、088–098 | 12 | 协作、分组、草稿、后台任务和 MCP |
| 1B09 | 106、111、113–116 | 6 | 分享、通知、设置、存储、活动和用量 |
| 1C01 | 001–002、007 | 3 | candidate.yml、同包 ci.yml、test/release.py 及 test/installer.py |
| 1C02 | 008、117 | 2 | HTTPS、SSE 和健康检查 |
| 1C03 | 032、118 | 2 | online.yml 线上 Codex 和常用 REST 契约回归 |

上线检查另记 01–12。01–07 在 1A10 复核，11–12 在 1B09 复核，08–10 在 1C01–03 执行，1C04 汇总全部。首发新增写入能力即使没有单独的 HAPI 编号，也必须完成 1B01–06。

## 1A01 环境登记（开工快照）

- 2026-12-29 以 dev `3c0df41` 的五个固定组件为基线，测试提交 `05b342a` 未改变指针。API 工作树的 hub.rs、hub/control.rs、hub/machine.rs 有启动和恢复草稿，未进入该次检出，1A08 再核对。
- Actions 提供临时 Ubuntu 运行环境，受控写入所需的进程隔离能力待 1B02 验证。受限 HTTPS 测试域名和备份目标尚未确认，1C02 前由运维核对。Casdoor 域名仅用于统一认证。
- 仅核对到 online.yml 使用的仓库模型地址变量和凭据条目已配置，未读取密钥、调用线上模型或确认余额。模型可用性、预算和测试账号范围待 1C03 前确认。

## 候选复验问题记录

- 2026-12-30 在复核 4A02–03 时发现，普通成员转交未发布技能后再按原账号读取详情会导致整个事务回滚。`9fe461e` 将转交响应改为仅含 ID、版本和新所有者的回执，敏感操作需要最近五分钟内认证。[团队集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360413)检查双方的读写权限、草稿发布、访客、个人范围、重复提交、过期认证与错误接收人。
- 2026-12-30 个人版对话组件的 10 条点击警告已在开发分支处理。下拉框按实际控件定位，滚动回可见区域后再折叠，禁用按钮直接断言不可操作。[首次修正](https://github.com/farfarfun/funfleet-dev/actions/runs/52578926444/job/162690409184)和 `9fe461e` 的[组件复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162698658358)均通过 73 项，无点击未命中警告。`1538d37` 另移除多余导入，修正 `detach --help` 与 `runner team --help`，由[个人版回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360449)核对没有登录凭据时也能查看帮助。

- 2026-12-30 团队权限变更后重验下载条件。`aaf3bc2` 的[窄屏下载](https://github.com/farfarfun/funfleet-dev/actions/runs/52577166583/job/162685490537)核对真实文件。`6b5adb8` 的[浏览器回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52577887066/job/162688118465)另检查下载完成后临时链接失效。已复制的文件仍须由用户保管。
- 2026-12-30 `ad4bbbf` 在[团队集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52574854451/job/162676882641)、[四端](https://github.com/farfarfun/funfleet-dev/actions/runs/52574854451/job/162677369702)和[另一台虚拟机](https://github.com/farfarfun/funfleet-dev/actions/runs/52574854451/job/162677550721)补验角色换范围后的旧历史隔离、同名群与提醒、审阅外发和跨机恢复。团队库升级到版本 2，旧程序不得打开新库。
- 2026-12-30 新增窄屏撤回用例时，[首次](https://github.com/farfarfun/funfleet-dev/actions/runs/52569975344/job/162659195685)仍显示弹窗，[分段断言](https://github.com/farfarfun/funfleet-dev/actions/runs/52571101787/job/162663115055)和[同步后复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52572497663/job/162667975540)显示请求在刷新时中断。将界面断言移出模拟 HTTP 定时回调，按刷新通知和游标推进等待。保留撤回后正文与草稿清理断言。[复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52573995108/job/162673190325)同时验证项目仍可读时降权会关闭一次性凭据弹窗。
- 2026-12-30 [早期 Chromium 流程](https://github.com/farfarfun/funfleet-dev/actions/runs/52565430391/job/162645236261)无法通过文档根节点找到 Flutter 只读控件，改用可穿透开放 Shadow DOM 的 Playwright 定位和可访问性属性。[双浏览器复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52566650178/job/162649376991)通过。[恢复脚本初验](https://github.com/farfarfun/funfleet-dev/actions/runs/52563378924/job/162636932196)因参数名不一致中断，[修复后复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52564116829/job/162639494958)通过。

- 2026-12-30 协作分支首次 [接口集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52556566068)。10cd5f3 的讨论参数与调用方未一同纳入，Rust 格式和发布构建被拒，346138b 已修复。Flutter 撤权组件测试没有使用逻辑屏幕尺寸，c4dd327 调整测试视口。cc9693d 的 [团队作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52558072830/job/162618276424) 通过身份、项目与两群讨论隔离，模拟禁用重验至失效为 0.005 秒。钉钉毫秒过期校验失败，833c5e5 使用毫秒并预留请求时延。

- 1B09 的 [无头环境](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162431849652) 只模拟页面隐藏。改用有界面 Chromium 后，[首次](https://github.com/farfarfun/funfleet-dev/actions/runs/52505284663/job/162439858356)与[第二次](https://github.com/farfarfun/funfleet-dev/actions/runs/52506092511/job/162441320471)仍未真正切到后台。关闭 Playwright 原调试连接的强制前台设置后，[五次标签页切换](https://github.com/farfarfun/funfleet-dev/actions/runs/52506889221/job/162444004509)及隐私检查通过。
- df61ee2 的 [Chromium 跨端检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52508348358/job/162447464319)在页面已有两轮时截获了较早发出的快照请求，只读到一轮。04476f2 改为只取 CLI 回报后发起的请求，保留两轮 ID 顺序并同时断言两次输出，[首次复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52509023970)通过。
- df61ee2 的 [Ubuntu 26.04 同包验证](https://github.com/farfarfun/funfleet-dev/actions/runs/52508348386/job/162448691293)显示归档与构建机相同，但 Docker 导入 ID 发生变化，Runner 探测失败并保持只读。f41fcfa 改为核验归档、唯一导入 ID、目标平台和有序文件系统层，仍要求明确的本机 ID，禁止浮动标签。2d7e6bb 将 Docker 子进程环境与 Runner 对齐，要求唯一成功回执。[Ubuntu 26.04 同包复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162459451340)中再次观察到 ID 不同，新安装器成功核验层摘要，隔离与修改通过。
- 1C02 的旧版[首次](https://github.com/farfarfun/funfleet-dev/actions/runs/52498551120/job/162417113524)和[再次](https://github.com/farfarfun/funfleet-dev/actions/runs/52499572184/job/162419282437)误将新建草稿预期状态设为 200，46bb12d 按契约改为 201。[后续整组](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258341)通过，实际交付以 009 的版本和数据为准。
- f41fcfa 的[通用 Web Push 注入](https://github.com/farfarfun/funfleet-dev/actions/runs/52509532486/job/162451504911)偶发未读到通知，原因未定。2d7e6bb 的 [Web 复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288435)通过。111 的网页打开时后台提醒有独立标签页切换与退出验证，关页推送和厂商投递仍待验证，个人版保持 Web Push 默认关闭。

## 1C03 请求台账

仅允许手动验收本次候选，6 次短请求为总授权。每个线上运行在发出请求前预留 2 次，失败和取消不释放预留。不得重跑原线上作业。预演使用回环模型，不带线上密钥。

| 版本与运行 | 状态 | 预留 | 发出或结果不确定 | 说明 |
| --- | --- | ---: | ---: | --- |
| df61ee2 [预演](https://github.com/farfarfun/funfleet-dev/actions/runs/52508348271) | 通过 | 0 | 0 | 旧候选，未发起线上验证 |
| 2d7e6bb [预演](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561725) | 通过 | 0 | 0 | 同包、无模型凭据 |
| 2d7e6bb [线上](https://github.com/farfarfun/funfleet-dev/actions/runs/52512179884) | 通过 | 2 | 2 | 仅发随机短样本，两轮已逐字核对。累计预留 2/6，实耗 2/6，未使用余量 |
| ce6ad8a [预演](https://github.com/farfarfun/funfleet-dev/actions/runs/52535626320) | 通过 | 0 | 0 | 8820 及正式附件重建后的同包复验，无模型凭据 |
| ce6ad8a [线上](https://github.com/farfarfun/funfleet-dev/actions/runs/52536065524) | 通过 | 2 | 2 | 两次 HTTP 200，累计预留 4/6、实耗 4/6。未重跑原验证，无真实模型写入 |

## 依赖与风险（按最迟核对节点登记）

| 事项与影响 | 责任角色 | 最迟核对节点 | 处置与解除条件 |
| --- | --- | --- | --- |
| 草稿与固定版本不一致，可能重复实现 | API、CLI 维护者 | 1A01 开始时及 1A08 前 | 核对实际提交、保留在途改动，缺口以可检出的版本为准 |
| 缺少系统隔离，可能误写原仓库 | Runner 维护者 | 1B02 | 提供可隔离的 Linux 测试环境，越界和停止测试通过前维持只读 |
| 证书、线上额度或恢复环境缺失 | 运维 | 1C02–03 前 | 预备受限域名、备份和限额账号，线上回报与回环分开 |
| Casdoor 未注册或停用时延不清 | 身份维护者 | 2A02、2A04 前 | 核对精确回调、测试主体、撤销策略和实测时延 |
| 模型保密、记忆授权与用量边界不清 | 项目及 API 维护者 | 3A05、4A05 前 | 确认允许的模型接收方、保留周期及预算，未授权材料不外送 |
| 平台准入、资质和可达性影响外部接入 | 渠道维护者 | 6A03–06 各平台开工前 | 提前申请测试应用并验证可达性。受限能力逐项披露，不转用非官方通道 |
| 单 Hub 故障影响所有用户 | 运维 | 1C02 首验、每期交付前复核 | 按 007 演练备份、恢复、对账和回退，记录可接受目标与实测差异 |

## 变更规则

2026-12-30，按本轮项目分析追加统一入口撤权、团队运行指标、负载及构建复现检查。已有 59 项的原验证范围保持不变。没有独立实站账号、模型接收范围与费用限额、平台测试应用时，保留实站待验并继续独立的隔离优化。由身份、模型与渠道维护者分别在资源就绪及下一候选前复查。跨文件写入和 Windows 交付各自验收后才开放。

六期顺序以本目录为准。技术设计 007 的 A–G 用于验收分类，新增约束先核对相应设计章节。对范围、依赖、顺序或验收标准的变更，先记录用户指示或新证据、受影响编号、调整方案与需要复验的路径，再同步总览及任务单。未完成的核心安全要求不能靠调整统计口径消失。任务内的常规实现选择无需另开阶段。

| 日期 | 基线或变更 | 影响 |
| --- | --- | --- |
| 2026-12-30 | 所有者要求按原方案全部复核，在隔离复验通过后发布 `v0.2.0-rc.1` 预发布版，保留 `v0.1.0` 为正式最新版。 | 核对 004、005 六期交付，另列 HAPI v0.37.5 原始 119 项差异。运行同版构建、集成、浏览器、受限安装和回退验证。正式环境和真实账号另行验收，不调用线上模型，不发布 FunDeploy。 |
| 2026-12-30 | 所有者要求覆盖 002–007 全部细节。007 B 要求换引擎保留 Agent 身份，原 4A03 只检查更名和升级。 | 4A03、04、07 追加同一获准模型服务内的纯文本 Chat Completions 讨论引擎，默认关闭。核对稳定 ID、技能兼容、在途切换、无历史缓存继承及撤回配置。5A03 保持专用 Codex 执行，不新增第三方 CLI 或真实服务调用。 |
| 2026-12-30 | 所有者确认先完成全部开发和隔离验证，真实平台待提供测试环境。 | 2A01–6A08 分别登记隔离结果和真实验收缺口。实测环境为 GitHub Actions。未连接真实 Casdoor、外部消息账号或线上模型。 |
| 2026-12-29 | 用户明确要求完成全部剩余开发，允许并行。按已冻结接口并行准备 Rust 身份和项目、Flutter、原生群聊和角色、渠道客户端与回调。 | 2A01–6A08。依赖项按序集成验收。外部真实账号未就绪时继续隔离实现和验证，受影响能力默认关闭。未经验证不开放生产，不再调用一期候选的模型账号。 |
| 2026-12-29 | 原候选仅能监听 7310。为满足 FunDeploy 8820 接入，Hub 增加可选端口，未配置时保留 7310。新增轻量 Linux x64 包与完整包。所有者指定正式页只放轻量包和对应校验值，含镜像的 Actions 构件按原期限过期。FunDeploy 配置向导区分 Hub 和 Runner。 | 1C01–05 按正式版本重建、复验和记录，原 2d7e6bb 证据单列。发布到产品仓库后，FunDeploy 校验正式附件、启动并验证 8820。 |
| 2026-12-29 | 沿用单人 Codex 首发及六期路线，细化开发顺序、证据和失败路径 | 1A01 至 6A08，正式发布日期和具体人员待定 |
| 2026-12-29 | 所有者指定在 GitHub Actions 临时单域名环境用专用测试证书和受限访问做恢复演练。授权本次候选线上验证合计最多 6 次短模型请求，仅限随机标识和无敏感样本。 | 1C02–03，不操作生产域名、不记录密钥。跨运行累计计数，未确认是否到达提供商的请求按已用计，预算用完后停止。预占和实耗见 [1C03 请求台账](#1c03-请求台账)。 |
| 2026-12-29 | 所有者要求加快进度并行开发。由最早未验收项牵头，分组件并行开发，按依赖顺序集成与逐项验收。同一候选可复用完整回归，失败只阻断相关依赖。 | 1B03–1C05。API 负责中断与副本，Flutter 按冻结契约开发，构件、受限环境和线上样本分开准备。正式发布仍需另行授权。 |
| 2026-12-29 | 受控写入的模型选择在两个客户端均为必填。Runner 无可用默认模型，旧版 API 却接受空值，可能使已确认任务在建立副本后才失败。 | 1B01、1B03。新写入改在 Hub 提前拒绝空模型，复验缺省、空值及非法选项。已有普通只读会话保持兼容。 |
