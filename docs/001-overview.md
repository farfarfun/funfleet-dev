# FunFleet 功能验收

对标 [HAPI v0.37.5](https://github.com/tiann/hapi/tree/35ef4effbd90f2db81d1204a0b414938f0fb19b8)，当前 [v0.2.0](project/project-governance/013-release.md) 默认使用单一可信所有者个人模式。核对范围包括[使用指南](https://github.com/tiann/hapi/tree/v0.37.5/docs/guide)、[客户端契约](https://github.com/tiann/hapi/tree/v0.37.5/docs/api/client-contract)和 [Hub 路由](https://github.com/tiann/hapi/tree/v0.37.5/hub/src/web/routes)。本表按功能归类，尚未完成逐个命令、协议字段和平台的等价性验收。未单列的能力均未验证。

个人版已在 macOS 15 的 Apple Silicon 和 Intel 上通过原生包及 FunDeploy 联合验收，详见[正式记录](project/project-governance/013-release.md)。Mac 不支持本机隔离写入，未做 Apple Developer ID 签名与公证、真实模型或各代 macOS 实机验证。Windows 正式分发与服务管理待 1C08。

开发顺序见 [六期开发计划](project/project-governance/001-overview.md)，接续任务见 [执行记录与验收规则](project/project-governance/006-tracking.md)。以下 HAPI 历史状态与各期候选版本的复验结果分开记录。

2026-12-31 客户端 `7faf370` 延续 HAPI v0.37.5 的会话、设置、文件与终端界面。团队专有功能沿用相同的布局、控件和层级。可查看[团队六个栏目](images/team-sections.png)、[桌面技能页](images/team-catalog.png)和[手机深色渠道页](images/team-channels-dark.png)。截图使用隔离环境的模拟账号。覆盖范围如下。

| 页面 | 本轮改动和验证 |
| --- | --- |
| 登录、配对、会话、消息、草稿 | 共用主题、对话框和字体。Chrome 禁用外部资源后复验桌面及手机宽度的新建、发送、列表和快捷键。 |
| Hub 设置、机器、模型、用量、存储、任务、审批、写入、Git、共享终端 | 统一菜单、底部面板、输入框、列表和提示。调整文件与终端预览、用量及写入宽度。组件回归通过，未逐个截验弹窗及异常状态。 |
| 团队消息、任务、项目、AI 与技能、渠道、账号 | 六个栏目各检查桌面浅色、手机浅色及深色。二级页共用宽度、分区、编辑和确认组件。双浏览器会话以隔离 Hub、模拟身份及模型验证协作和权限。 |
| Telegram、钉钉、微信 | 群聊、配对、邀请、消息与编辑区统一色彩和间距。模拟渠道联调通过，微信小程序仅更新源码，未发布。 |

未验证外部身份提供商页面、所有平台真机、正式发布包或逐像素一致性。内置简体中文字体子集覆盖界面及常用字，罕见字和其他语言仍可能需要系统或网络字体。

2026-12-31 客户端 `399518a` 参照 HAPI v0.37.5 调整[桌面聊天](images/console-1366-chat.png)、[手机列表](images/console-390-list.png)、[新建会话](images/console-390-start.png)、[手机聊天](images/console-390-chat.png)和 [Casdoor 登录](images/login-390.png)。会话截图来自模拟数据。登录截图来自本机部署的 HTTPS 入口。此次只验收会话主路径，未复刻团队管理等其他页面，未验证手机真机、所有浏览器、全界面像素一致性或正式发布包。

个人版新建会话与界面调整见 1A04、1A06。开发版 `ddc4ae7` 在 [Actions](https://github.com/farfarfun/funfleet-dev/actions/runs/52696875825) 通过 12/12 作业，其中 Flutter 126 项，Chromium 在 1366×900 和 390×844 以只读模拟执行机检查首条消息、新线程及再次新建。[双浏览器与实际 Hub 读取](https://github.com/farfarfun/funfleet-dev/actions/runs/52697414171)通过。只读限制适用于项目文件。完整 HAPI 全界面等价、真实模型首发、手机真机尚未验证。Mac 上的 Casdoor 登录见下文。

## 开发分支的统一工作区

2026-12-31，已将 `95cd003` 的 macOS ARM64 候选部署到所有者开发 Mac，见[执行记录](project/project-governance/006-tracking.md)。Hub、Runner、原有绑定及 HTTPS 登录页检查通过。请用配置的 HTTPS 域名登录，回环端口仅作本机服务入口。本次更新后未重新验证本人登录、实站撤权或模型任务。正式版与公开下载保持不变。

本轮从 `b6a5d33` 接续，见[开发分支验证记录](project/project-governance/014-workspace-verification.md)。本人首次登录已核对，独立受邀账号、上游后通道退出和停用时延需实站验收。真实平台投递、跨文件受控写入、生产持续负载和灾备切换仍待验证。

开发分支 [`95cd003` 候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939)通过 18/18，包含 Linux x64、macOS Intel 与 Apple Silicon、升级回退及浏览器。[Flutter 130 项](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994345)包含 iOS 收起键盘、保留草稿和单次发送。[Windows x64](https://github.com/farfarfun/funfleet-dev/actions/runs/52729419158)验证原生二进制与任务监视，签名安装、服务管理与升级回退仍待验。候选未发布，正式版保持 v0.2.0。

同一客户端 `074c624` 通过 [Android 与 iOS 模拟器 2/2](https://github.com/farfarfun/funfleet-dev/actions/runs/52738618809)。两端使用单次配对码和回环 Rust Hub，验证冷启动、热启动、重放拒绝、单次发送和 Runner 回复显示。手机真机、商店签名、系统推送和 Casdoor 移动端实站登录待验，107–109 仍为部分通过。

2026-12-30，[官方临时 Casdoor](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221/job/163197840898)向统一入口发送单设备和全设备退出事件。停用合成受邀成员后 0.056 秒时，两台设备都已失效，所有者可继续访问。无通知路径使用模拟签发者，第 61 秒首次重验即拒绝。两组数据均来自回环环境。八人并发、配套双库还原与独立团队库异机恢复见[负载与恢复](project/project-governance/014-workspace-verification.md#负载与恢复)。快照之后的写入有丢失风险。

2026-12-30，主线 [Codex 只读首发](https://github.com/farfarfun/funfleet-dev/actions/runs/52724655354)通过。开发分支 `185d986` 的[两次真实模型调用](https://github.com/farfarfun/funfleet-dev/actions/runs/52726762164)使用 gpt-5.6-luna、回环签发者、合成成员和专用 Linux 容器。测试中间层核对请求后只转发合成问题和一行示例代码，原始响应流交给 Hub 和 Runner。讨论、重复确认、单次批准、修改差异、原文件保护及审阅摘要均通过。未验证正式站点直连模型、真实用户材料、费用对账或外部投递。下方正式版及 RC 验收范围保持原样。

2026-12-30 在授权 Mac 本地验证 API `9ccb131` 和客户端 `75d71da`。Flutter 静态检查及 129 项测试通过，Rust 54 项通过，依赖隔离桌面 Codex 套接字的一项跳过。通过 [身份与成员集成测试](../test/console_login.py)、[macOS 锁验证](../test/mac_team_login.py)与打包后的[桌面检查](../test/desktop.py)。使用本机模拟签发者和真实 Hub，在 Chrome 1366×900 与 390×844 验证绑定、复登、团队页面、返回会话、退出，桌面发送第一条测试消息。

本机部署后公网验证首页与旧查询参数均只有 Casdoor 入口，匿名请求及旧用户令牌被拒绝。Runner 独立在线。2026-12-30 所有者确认真实 Casdoor 登录成功。本机和公网均返回 `bindingRequired=false`，旧绑定码复用返回 403。该站点的后通道退出和模型执行、手机真机、旧独立团队数据迁移与全量 HAPI 一致性仍未验收。未发布新版。

## 一期个人版 v0.1.0

2026-12-29，工作区 `ce6ad8a` 在原候选 `2d7e6bb` 基础上支持配置 Hub 回环端口，重新通过一期 [95/95 项功能复验](project/project-governance/007-evidence.md)及 [12/12 项上线检查](project/project-governance/002-codex-launch.md)。[下载、校验与回退](project/project-governance/009-personal-release.md)提供原始构件、组件版本和限制。[正式发布页](https://github.com/farfarfun/funfleet/releases/tag/v0.1.0)只提供轻量包和校验文件。未部署生产。

- [端口专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52534028665/job/162536311931)验证 `127.0.0.1:8820`、Web 与鉴权，端口无效时拒绝启动，不创建数据库。未设置时保留 7310。正式附件不含写入镜像，普通安装默认只读。
- [FunDeploy 安装与配置](project/project-governance/008-release.md#通过-fundeploy-安装)使用正式轻量包。[Linux x64 实装](https://github.com/farfarfun/fundeploy/actions/runs/52552446496/job/162598029732)验证统一配置菜单、交互向导、脱敏预览、8820 回环入口、改端口、Hub 身份与机器登记、子进程停止、卸载保留数据。Runner 注册测试只模拟 Codex 版本探测。FunDeploy 托管的真实模型调用、跨机私有 CA、专用网关、跨版本升级和回退未验。托管 Runner 只读，未提供开机自启。同一机器名下的旧队列不会因切换仓库自动清除。
- 仅验 Linux x64、单一可信所有者、同源 Web 与 CLI。GitHub Actions 临时单域名采用专用证书和受限 HTTPS，已验升级、小样本 SQLite 备份恢复、回退与切回。未验生产 DNS、公网负载、长期续证、异机灾备、执行机资料迁移或手机真机安装。
- 真实模型仅验两轮短答、刷新续聊与断线恢复。隔离写入使用真实 Codex exec 和回环模型，每次只改一个已跟踪的 UTF-8 文件副本，最大 32 KiB。普通会话和 app-server 只读。未验真实模型改代码、多文件写入或自动合并。
- Flutter 组件测试有 10 条点击未命中警告。网页保持打开时的后台提醒单独通过。通用 Web Push 早期注入测试偶发空结果，原因未定，默认关闭。未验关页、厂商推送或真实订阅余额。
- 首发范围包含原清单 87 项及 8 项限定场景，另有 [24 项后移](project/project-governance/003-hapi-scope.md#后移的-24-项)。原清单的部分通过项未改计为全部通过。

## FunFleet 协作平台设计与未验证清单

2026-12-30，正式版 [v0.2.0](project/project-governance/013-release.md) 提供 Linux x64、macOS Apple Silicon 和 Intel 轻量包。团队协作使用单域名、单 Hub 和 FunFleet 自有群。团队能力默认关闭。[v0.2.0-rc.1 预发布检查](project/project-governance/012-rc.md)按原方案 002–007 复核真人拉群、Agent 与项目隔离、四端交付和受限安装。团队功能在个人模式中不可用。[二至六期 35 项开发与隔离证据](project/project-governance/011-team-evidence.md)和原 HAPI 对标状态分别保留，均不代替实站验收。

工作区 `dff37fc` 的 [Flutter 分析和组件测试](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173/job/162845363021)通过 126/126 项，无点击未命中警告。官方 Casdoor v4.38.0 临时实例使用一次性账号，[授权码、PKCE、邀请、防重放、单次和全局登出](https://github.com/farfarfun/funfleet-dev/actions/runs/52623995173/job/162846008712)通过。相应修正没有回移到个人版。[同包回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52625838222)和[浏览器交互](https://github.com/farfarfun/funfleet-dev/actions/runs/52625842430)通过。公开下载内容已与候选输出逐字节核对。[复验范围](project/project-governance/012-rc.md#集成与同包验证)区分同包验证、调试构建与跳过项。

[试用和配置](010-team-setup.md) · [身份与旧数据边界](project/project-governance/010-team-contract.md) · [渠道接入](008-channels-integration.md) · [备份与恢复](009-team-operations.md)

| 领域 | 隔离验证所覆盖的场景 | 未验证或未开放 |
| --- | --- | --- |
| [002 总体架构](002-architecture.md) | 一个 Hub、独立团队库和多个受邀身份。Linux x64、Flutter Web、桌面与窄屏 Chromium、CLI 与专用 Runner | 原生 Android、iOS 或桌面包，其他系统上的团队执行，旧 HAPI 协议全等，生产公网多用户站点 |
| [003 身份与项目](003-access.md) | 官方 Casdoor 临时实例与协议替身、授权码与 PKCE、设备重验和撤销、两人两项目、所有权交接、降权、退出和归档、旧历史受限认领及审计 | 真实 `id.farfarfun.com` 应用、登录与停用传播时间、真实后通道退出、生产账号合并和既有数据迁移。共享机器跨租户执行未开放 |
| [004 Agent 与 Skill](004-agents.md) | 独立人格、访客说明、项目角色和模型策略、同网关切换 Responses 与 Chat Completions、Markdown 导入导出、审核回退、三种加载方式、六类记忆、中文召回、来源失效。模拟固定 GitHub 提交 | 自动从聊天提炼长期记忆，真实 GitHub 文件获取、限流和私库授权，其他托管源，真实人格与检索质量，不同供应商或原生 CLI 会话迁移，真实提供方留存与删除保证 |
| [005 IM 与任务](005-im.md) | 定向邀请、拒绝、撤回、群码、重入历史、发送时的受众变化与回执丢失、个人已读、双端同步、两人三 Agent 三种讨论、并行话题、离线容器真实 Codex、回环模型与跨群摘要 | 旧接口调用省略 `room_version` 时没有受众变更提示。真实团队模型输出、计费和真实修改，非专用执行环境，多文件或直接写回、自动合并。只支持单个已跟踪的 UTF-8 文本文件副本，最多 32 KiB |
| [006 渠道](006-channels.md) | 回环平台、两个 H5 入口、Node 中的小程序页面逻辑、Flutter Web。同名群、配对、换绑、迟到回调、草稿核对、本人撤回、跨设备退群与重新邀请、外部访客与负责人讨论、审阅和发布 | 微信真机、合法域名、主体资质、类目、订阅模板和原生通知跳转。钉钉真实企业、可见范围、机器人收发和企业撤权自动同步。Telegram Bot、Mini App、话题授权及真机。实际网络可达性、剪贴板、限流、送达、平台撤回和外部已复制内容删除均无保证 |
| [007 部署与恢复](007-deployment.md) | 8820 受限 HTTPS 白名单、IP 限流、证书替换、安装与回退、独占写入、短时并发、忙锁、站点统计、两台虚拟机的隔离还原、旧许可失效 | 生产 DNS、TLS 续期与切换，真实断电、磁盘耗尽及损坏，生产异机灾备、持续容量、生产 RTO 和 RPO。备份为明文，需独立加密保管。快照后已确认写入可能丢失 |

这些测试只使用合成业务数据。受限 HTTPS 作业运行安装后的发布构建，验证登录发起与取消。完整 OIDC、渠道与讨论流程在调试构建上使用回环服务。正式构建禁止用调试开关启用不安全的 HTTP 身份来源。团队模式限受控试用，未部署生产。启用外部入口前按[执行记录](project/project-governance/006-tracking.md)补真实账号和环境证据。

## 已有证据

**1B 完成。** dev 04476f2 的 [七项集成作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820)、[浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52509023970)及[受限 HTTPS 安装](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002790)通过。1B09 核对真实 Chromium 标签页切换、退出和撤权后提醒、活动隔离及缺少用量时的界面。网页保持打开时的提醒只显示数量。已验证配额不可用提示，真实订阅余额、实际计费、手机系统安装和关页推送未验证。客户端的通用 Web Push 注入测试另有[间歇性空结果](https://github.com/farfarfun/funfleet-dev/actions/runs/52509532486/job/162451504911)，原因未定，默认关闭。

1B06–08 在 dev a9e8f0e 通过[浏览器审阅、终端和协作复验](project/project-governance/007-evidence.md#1b0608-网页审阅终端及协作)。仅 Linux 单槽 Runner 的隔离 Codex exec 可以申请单个已跟踪文本文件的副本。未验证手机真机、Windows 终端、跨机副本还原、真实厂商执行修改或 app-server 写入。此轮在无头环境模拟页面隐藏，1B09 已另验真实标签页切换。

1B04–05 在 dev 5fe8914 通过 [完整集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52498213835)。Docker 中断、Hub 重启、迟到回报、源文件漂移和隔离副本处置通过。后续浏览器操作与恢复演练另行登记，未验证生产机器灾难恢复或跨机副本迁移。

1B03 通过 [同版集成复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828)。在 dev 1771e22、API 54f6ac8 通过 [单文件副本专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828/job/162403068163)。真实 Codex exec 对接回环服务，在独立副本中改动一个已跟踪文本文件。未验证多文件修改、自动合并、app-server 写入、生产模型写入或进程中断后的副本恢复。

1B02 在 dev ed11373、Core b42518c、API f471db8 通过 [Linux 离线容器探测](https://github.com/farfarfun/funfleet-dev/actions/runs/52491371988/job/162390111273)。限定镜像、非特权身份、子进程、容器只读根、临时 HOME 和无镜像拒绝已核对。未验证其他容器运行时、非 Linux 主机、生产镜像以及实际写入。

1B01 在 dev 24c2f28、API b4c78fb 通过 [单次写入授权专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52488078756)。所有者显式确认、范围绑定、过期与幂等已验证。默认关闭写入，尚未验证隔离进程、实际修改、结果处理和写入中断。

**1A 只读试用** 在 dev bfe16cd 完成 [七项同版复核](project/project-governance/007-evidence.md#1a10-同版只读试用)。[Linux 与 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52469013621) 和 [浏览器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52469011732) 均通过。真实 Codex 对接回环模型，临时 Hub 和受限 PATH 的 Runner 可创建、恢复、查看差异、取消并继续接单。只读接口拒绝写入，原有修改保留。未验证生产部署、强制进程隔离、取消后全部子进程退出或真实厂商连续对话。Chromium 推送两次出现偶发空结果，复验通过，稳定性待查。

1A09 在 dev 8c5cad3、API 82ffcf1、CLI 34d31fd 通过 [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52464792914) 和 [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52464791415)。已验证 Codex 启动、恢复、伪终端、JSON、模型与强度、超时和退出码，以及 Web 到 CLI 的同会话续聊。交叉用例由测试 Runner 回报，未验证线上模型的跨端长会话。

1A08 在 dev d4401bf、API 4bf40e3 通过 [Linux 与 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52461294489)。核对 [启动和恢复契约](project/project-governance/002-codex-launch.md#1a08-启动和恢复契约) 的隔离、幂等和冲突样本。未验证跨公网并发接管、生产旧库回退。

1A07 在 dev a7ed038、API 196f1af 通过 [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52458672944)。配置见 [README](../README.md#仅运行-codex)。策略控制 Hub 派发和 Runner 执行，已核对页面消费的机器能力数据。限制模式下的浏览器实机操作、真实厂商配额和生产滚动切换未验证。

1A06 在 3ecfa98 通过 [Linux 与 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52455566927) 和 [浏览器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52455565438)。核对登记工作树、原有修改、路径拒绝与 Git 差异、技能提示、渲染、引用与快捷键。Chromium 第二块上传返回 503 后，取消上传成功且未派发任务，原样重试后 Runner 收到完整 9 MiB。360×740 双引用发送仅验证 Flutter 组件，真实手机、系统键盘和真实网络中断未验证。

1A05 在 0f6a533 通过 [Linux 与 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52453225582) 和 [浏览器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52453224416)。覆盖定时领取、重排、取消、超时与迟到回报、转向、流式输出、SSE 重放和轮询回退。仅对 Firefox 当前会话快照注入请求失败，恢复后两次刷新都恰有原轮和两轮新增记录。整机断网与公网切换未验证。

1A04 复用 5df40ee 的 [集成运行](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871) 和 [Chromium、Firefox 专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52451947487)。覆盖 42 个会话与 43 条轮次的跨页去重、空页推进、取消后旧游标重置、同键仅一条、跨空间搜索拒绝、未归档删除保护、原生导入与分支、两端已读回放和历史导出。浏览器使用同一测试 Hub，不能推断多用户或跨公网设备已通过。

1A03 的 [Linux 集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871/job/162252281220) 在 dev 5df40ee、API 0c93774 通过。Codex CLI 0.154.0 的 exec 和 app-server 分别使用独立的首轮随机标识，回环服务核对第二轮请求内的首轮用户标识、助手回复、模型与 xhigh 参数。新增 Runner 保护，在 exec 确认恢复到指定线程前不展示回复和工具事件。单元测试覆盖缺少确认及错号，冒烟用替身验证错号时原轮次未被覆盖、app-server 找不到原生历史时返回错误。未模拟真实厂商服务、删除生产会话或验证所有 CLI 版本。此校验约束输出归属，不能保证 CLI 未在本地创建其他线程。Web 首次 Chromium 推送断言未读到通知，[同提交重跑](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871/job/162259529545) 通过，首次原因未查明。

1A02 在 d9f1afc 通过 [Linux 和 Web 集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52446640509) 及 [浏览器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52446639079)。复验原有空间、机器凭据、同机目录、配对码替换与重放。Chromium 连接真实 Hub，模拟 Runner 停止心跳、移除 Codex 或取消登记原目录时，发送按钮禁用，直接提交均收到 409。恢复后重新启用，首条消息 9 MiB 附件在领取端逐字节一致。未验证真实断网、操作系统级项目隔离或长时间离线。

一期 [逐项证据](project/project-governance/007-evidence.md) 按候选版本独立登记。[05b342a 的集成检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52443653907) 的 Linux 与 Web 作业均通过，Rust 格式和工作区测试、Flutter 分析与交互、Web 构建及 Linux 冒烟步骤已通过。005 新增临时 SQLite v5 最小样本，与默认空间的旧文字记录同 ID。在首次迁移及 Hub 再次启动后核对原提示、输出、文件名和存储的 Base64 原文，并验证两空间不串附件。未覆盖任意生产库、损坏库、迁移中断恢复、数据降级及生产附件备份。[同版浏览器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52443820349) 已通过。

[Actions 52207923070](https://github.com/farfarfun/funfleet-dev/actions/runs/52207923070) 在 Linux x64 使用临时 SQLite 和模拟 CLI，覆盖旧记录迁移、凭据隔离、机器路由、幂等提交、Codex 续聊参数、跨机拒绝、运行时输出、取消、未来任务暂缓、Claude 结果回传、改名、置顶、搜索、归档和恢复。该次 Web 构件仅覆盖原单轮界面。

[Actions 52209176800](https://github.com/farfarfun/funfleet-dev/actions/runs/52209176800) 覆盖 Flutter 选中历史会话、继续发送、另开会话，Hub 未读筛选、拒绝删除未归档会话和归档后删除。[Actions 52209549077](https://github.com/farfarfun/funfleet-dev/actions/runs/52209549077) 使用模拟 OpenCode 检查 ACP 初始化、会话创建与加载、消息分片、仅允许一次、拒绝、错误请求 ID 及 Runner 越权审批。

[Actions 52209792146](https://github.com/farfarfun/funfleet-dev/actions/runs/52209792146) 使用 Codex 0.154.0、Claude Code 2.1.358 和 Pi 1.12.0 真实 CLI。模型服务为 CI 内回环地址的测试替身，逐个检查第二轮请求携带首轮回复，含模型和推理强度参数。未访问线上模型，未覆盖真实登录、计费、配额或厂商故障。

[Actions 52210101633](https://github.com/farfarfun/funfleet-dev/actions/runs/52210101633) 检查控制台凭据订阅 SSE、初始快照通知和机器上线通知。断线后重新拉取快照，未验证代理缓冲和浏览器重连。

[Actions 52210475782](https://github.com/farfarfun/funfleet-dev/actions/runs/52210475782) 验证 CLI 从标准输入创建会话、搜索、检查历史和唤醒续聊。

[命名空间](https://github.com/farfarfun/funfleet-dev/actions/runs/52210906256)、[Linux 补充检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52211081019/job/161454916135)和[Web 窄屏及模型设置](https://github.com/farfarfun/funfleet-dev/actions/runs/52211357822)覆盖 012、013、043、048、049、061、077、092、093、105、117。

[Git 验收](https://github.com/farfarfun/funfleet-dev/actions/runs/52211594772) 使用临时 Git 仓库，检查短状态、工作区与 HEAD 差异、HEAD 列表、读文件、文本搜索和路径限制。

[活动记录和存储检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52211924450) 验证命名空间内的轮次和审批等待时间、31 天查询上限和默认空间以外的存储拒绝。[Web 富文本检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52212175990) 覆盖 Markdown、代码块、行内与块级公式、外部图片默认不加载。

[草稿清单](https://github.com/farfarfun/funfleet-dev/actions/runs/52212479074) 验证添加纯文本、幂等、编辑、删除、跨空间不可见和删除会话后清理。新增附件上传、下载、取消引用后删除和容量边界检查，通过 Actions 52264525804 冒烟检查。每条最多 8 个、合计 1 MiB，每会话附件总计 16 MiB。附件保留到显式删除或会话被删除。Flutter 随草稿保存、列出附件与加入输入框通过 Actions 52265118453 Web 测试。断网时可能残留未引用的附件。从草稿直接排队尚未验证。

[Hub SSE 重放](https://github.com/farfarfun/funfleet-dev/actions/runs/52212790854/job/161460355243) 只重放快照失效通知，超过 256 个版本或进程重启时重新获取快照。新增 Flutter 仅在快照成功后保存游标、后台暂停重连、回前台刷新与指数退避，52347546630 的 Flutter 测试通过快照失败后的游标恢复、后台暂停与回前台重连。长时网络中断与真机挂起未验。新增 Bearer 认证的 GET /api/events 与 POST /api/visibility，独立于原有快照流。按空间保留最近 256 条会话和机器变更通知，支持订阅范围、连接状态、心跳、断线恢复与可见性。52352811798 的 smoke 已验证连接、重放、游标优先级、空间隔离和订阅清理，长时心跳待验。新增会话结束、定时任务开始事件和两种 SSE 的 JWT 到期断开。52354340231 的 smoke 验证会话结束与定时派发，Rust 测试验证过期后不再回放。新增 REST 消息回显、取消、消费、转向不确定与重试事件，52353860653 的 smoke 已验证会话订阅中的转向回显、消费、转向丢失、重试、重复发送与取消。回放按事件正文 UTF-8 字节计量，超过 2 MiB 淘汰最旧记录，至少保留最后一条。52355174931 的 Rust 测试通过容量边界、事务回滚与删除后清除消息正文。新增任务结束前推送最终回复，统一处理队列取消和编辑失效，52362335842 的 smoke 通过最终回复与 REST 历史一致及先回复后结束的顺序检查。未支持查询参数令牌、完整消息推送、版本化补丁和可见性驱动的推送抑制。[队列检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52213292172/job/161461975122) 验证编辑、优先执行和拒绝修改运行中任务。

[桌面构件](https://github.com/farfarfun/funfleet-dev/actions/runs/52213596640) 验证 macOS ARM64、Windows x64 的 Rust 发布构建、帮助命令、Hub 启动、健康检查和认证查询。仅为未签名的原生 CLI 和 Hub 构件。两个平台的 Agent 子进程仍未验证。

[OpenCode 1.19.6](https://github.com/farfarfun/funfleet-dev/actions/runs/52214136761/job/161464681551) 通过真实 CLI 两轮本地模型替身检查；同次 Kimi 1.52.0 仅输出迁移提示，无法执行 ACP。[Web 交互检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52214380424/job/161465448813) 覆盖服务不可用回退、重连携带游标、精简视图偏好和 Ctrl+Enter。

[筛选与超时恢复](https://github.com/farfarfun/funfleet-dev/actions/runs/52215207480) 验证活动筛选、偏好存储、超期排队与运行记录的中断、忽略迟到结果、恢复后使用原生 ID 领取新轮次。测试通过调整临时数据库时间模拟超时，尚未验证长时间真实断网。

[移动平台构件](https://github.com/farfarfun/funfleet-dev/actions/runs/52214952885) 已生成 Android 调试 APK 和未签名 iOS 应用，真机和商店签名未验证。[Chromium 分享](https://github.com/farfarfun/funfleet-dev/actions/runs/52216134905/job/161471042453) 验证分享表单、中文和特殊字符、清除地址栏和大小限制。

[图片附件](https://github.com/farfarfun/funfleet-dev/actions/runs/52216663511) 使用真实 Codex、Claude 和 Pi 检查模拟模型收到图片。只支持文本、PNG 和 JPEG，最多 8 件、共 1 MiB。新增长按拖动、前移和后移按钮，按附件实例排序与删除，支持同名文件。跨空间切换时丢弃过期的选取结果。Actions 52254227331 已通过 Flutter 排序、同名删除测试。Actions 52307704688 的真实 Kimi Code 验证文本和图片送达模型，smoke 验证缺少图像能力时拒绝发送。尚未验证相机、系统外部拖放与真机触摸。

[双目录并行](https://github.com/farfarfun/funfleet-dev/actions/runs/52216904054/job/161473522362) 验证同机两个工作目录同时运行及同一会话串行。[Flutter 测试](https://github.com/farfarfun/funfleet-dev/actions/runs/52216904054/job/161473522685) 验证项目分组与提交目录，此次后续 Chromium 检查因隐身模式失败。

[Chromium 常规配置](https://github.com/farfarfun/funfleet-dev/actions/runs/52217252063/job/161474664613) 通过安装条件、分享和超长拒绝检查。未做手机系统级安装、文件分享或商店验证。

[用量与存储](https://github.com/farfarfun/funfleet-dev/actions/runs/52217804496) 验证控制台按日、模型、Agent 查询，附加空间拒绝查询，三种 CLI 均有用量输出。该轮 Codex 第二轮返回累计值，[修正后](https://github.com/farfarfun/funfleet-dev/actions/runs/52218435251) 测得两轮均为 10 个输入、1 个输出。用量统计仅覆盖保留的会话，默认按 UTC 聚合，模型按请求参数归类。新增 IANA 时区选择，按当地日期聚合和确定 7 天、30 天起点。Actions 52340094528 的 smoke 核对上海、纽约和加德满都的日期及窗口起点，52340465042 的 Web 作业通过时区切换。52341081038 的 Rust 测试通过纽约夏令时开始和结束的日期边界。速率按全轮秒数计算，含等待时间。实时生成速率和上下文窗口占用未验证。尚未验证真实计费和在线账户配额。其他 Agent 的统计范围见下文。

115、118 新增 Kimi Coding 固定模板。Runner 同时开启 FUNFLEET_AGENT_QUOTAS=1 并单独设置 FUNFLEET_KIMI_QUOTA_KEY 后，只向 api.kimi.com 的 /coding/v1/usages 发送 GET，禁用重定向。FUNFLEET_KIMI_QUOTA_LOCAL_PORT 仅供回环测试，测试时只用假密钥。默认空间所有者经 agent-quotas 或 usage-query/query 读取五小时和七天窗口，复用整机配额缓存。52427124406 的 Kimi 回环读取已过。52428110214 冒烟已验证配额密钥不会传入 Agent 或任务子进程。新增按机器查询和保存启用开关、测试固定模板，拒绝更改地址，Flutter 用量页面可确认停用或开启，52429053989 的 Kimi 专项和 52429492624 的 Flutter 已通过。不支持自定义模板或其他提供商，实际账户待验。

115 Runner 显式设置 FUNFLEET_AGENT_QUOTAS=1 后，默认空间所有者可在“用量与存储”中查询在线机器的 Codex 配额。每次调用 app-server 的 account/rateLimits/read，仅读取主要与次要窗口的百分比、窗口时长与重置时间。未返回账户凭据，未取得窗口时显示不可用。Actions 52279232635 与 52279485899 已通过 Codex 协议替身与 Flutter 界面检查。新增同一开关下并行查询 Claude Code 五小时和七天窗口，使用 get_usage，禁用项目设置及钩子。Claude 协议替身通过 Actions 52280383977 冒烟检查。Hub 每台机器暂存 60 秒，允许强制刷新，Actions 52280773424 的冒烟测试已验证两种入口复用同一份结果及强制刷新。新增 Codex rateLimitsByLimitId 分组窗口、两种字段拼写和重复窗口过滤，52358488968 的 smoke 已通过协议替身验证。新增已启用 Antigravity ACP 的机器并行调用 agy usage --json，仅读取五小时与周窗口，52364335282 的 smoke 已验证协议替身、异常值和凭据隔离。52375101333 的 smoke 和 Flutter 测试已验证 Codex 积分、免费重置次数、套餐、支出上限、未登录及 API 密钥状态。仅读取白名单字段，不发送邮箱。新增 Claude get_status 识别登录过期和自定义端点，不回传账号或端点，52385125898 的 smoke 已验证乱序响应、过期优先和隐私字段排除，Flutter 已通过自定义服务显示。新增执行机显示名及按 Agent 隔离查询失败，配额命令失败时返回 error，缓存 30 秒，可强制刷新，保留同批其他 Agent 窗口。52395750848 的冒烟和 Flutter 已通过失败隔离、缓存读取及界面检查。新增 Hub 按当前窗口平均消耗速度估算耗尽时间和剩余量，样本至少一分钟，取窗口的 1% 且最多等一小时，缺少数据不预测。仅作提示，未用于调度。52400240425 的冒烟、Rust 单测与 Flutter 已通过时间预测、样本门槛和显示。新增 Codex 账户读取失败时保留成功读取的窗口，配额读取错误不再误报 API 密钥无配额。52405884910 整轮已通过协议异常、界面及真实 CLI 无订阅回环，Codex 返回 error，Claude 返回 custom_provider，均无虚构窗口。真实账户、其他 Agent 与自定义提供商的实际配额未验证。

[已读回执](https://github.com/farfarfun/funfleet-dev/actions/runs/52218171135) 覆盖手动未读冲突、未来版本拒绝、旧回执保留新消息、Flutter 前台自动提交。回执按空间共享，仅在前台显示最新输出后自动提交。离线回执重试另见下文，多设备实测、旧版时间戳迁移尚未验证。

[父子会话](https://github.com/farfarfun/funfleet-dev/actions/runs/52218829685) 验证子会话创建、两级归属、过期预览拒绝、跨空间拒绝、取消排队任务、归档和删除组长。使用两级分组，解散前预览并核对会话和待停止任务，归档后保留关系。跨页、跨机器分组布局、断线 Runner 进程退出和上游 spawn 契约未验证。

引用选择器支持按标题、机器或 ID 跨页搜索会话，每页 40 项，支持折叠非活跃会话、桌面拖放、引用标签和 Git 登记项目中的文件。跨页、标签和拖放已通过 Actions 52234780762 的 Web 作业，Actions 52236503763 已验证 360 像素布局发送完整引用、真实 Codex CLI 收到文件名和会话 ID 并通过 inspect_peer 读取同组会话。回环模型仅验证传参和访问，不代表真机、在线模型自主选工具或文件内容读取。

[Hub 设置及引用选择器](https://github.com/farfarfun/funfleet-dev/actions/runs/52219575549) 验证默认 Agent 与模型、附加空间只读、Flutter 保存、插入完整会话 ID 和带空格文件名。Hub 设置支持所有者设置 spawn-peer 默认 Agent 及模型。113、118 新增 name_once、单会话锁定和 PATCH 会话标题，已通过 Actions 52237403638。新增 titleLockSource 区分手动锁和首次命名锁，恢复允许改名时跨空间解除自动锁，启动时补清理。旧数据无法判定来源，按手动锁保留。Flutter 支持将自动锁转为手动锁，52373766920 的 smoke 和 52374035078 的 Flutter 测试已通过。默认转向见后文。新增 sessionSummaryInChat 控制聊天中显示 Agent 回复末尾的摘要，默认隐藏，原始输出保留。52348659944 的 Flutter 测试已通过显示开关保存。新增独立 sessionSummaryContract，对 Claude 后续任务追加系统提示，默认关闭，可能增加模型用量。52348659944 的 smoke 通过跨空间显示与原文保留。52349125711 已通过真实 Claude CLI 回环测试，开启时系统提示收到指令、关闭时不追加，用户原文保留。新增专用翻译服务设置与单会话覆盖，数据库 v27，默认关闭。仅覆盖普通文字排队，服务失败回退原文，52350253284 的 smoke 通过回环翻译、会话覆盖、重复请求防重、失败回退和命令跳过。52350648602 的 Flutter 测试通过默认设置、原文、译文与摘要展示。52351280179 的 Flutter 测试通过单会话开关与确认，smoke 验证命令式译文拒绝和队列编辑后清除译文。52351280179 还验证了未配置时拒绝开启。外部供应商待验。新增独立 piSummaryContract，仅对 Pi 后续任务追加摘要指令，默认关闭，不继承 Claude 开关，52362621914 已通过 Flutter 测试与真实 Pi、Claude CLI 的回环模型检查。其他 Agent 的摘要指令、转向翻译、错误自动恢复和默认权限切换未验证。

[工具调用](https://github.com/farfarfun/funfleet-dev/actions/runs/52219887764) 验证模拟 Codex、Claude 和 ACP 调用状态及精简视图。073 默认收集前 32 个调用的 ID、标题、状态以及可用的耗时、退出码。仅在 Runner 和 Hub 同时配置 FUNFLEET_TOOL_DETAILS=1 时保存 Codex 命令及输出，各最多 2048 字节，明文可能含敏感信息，仅在可信环境启用。关闭开关不会删除已保存的历史。新增详情已通过 Actions 52248608270。Actions 52291754762 的 smoke 已验证 ACP 结束后只更新标题不重置状态，同次真实 OpenCode 审批测试因缺少目标路径失败。Codex app-server 增加进行中的命令输出预览，仍需双端开启。Actions 52296114680 的 smoke 和 Web 作业已验证进行中输出、截断和迟到事件处理。新增 Claude 子工具的 parentId 保存与 Flutter 上级调用标识。Flutter 展示上级调用链，缺失上级时显示标识。Actions 52332432308 的 smoke、Web 已验证模拟 Claude 子调用与上级标识。Actions 52332988605 的 smoke、Web 已通过三级调用在 Hub 重启后恢复进度和最终状态、拒绝迟到心跳及上级缺失展示。073 按工具详情与进度通过，未验真实 Claude 多级派生与执行机崩溃恢复。

Web 支持同源 URL 片段预填和手工确认，Flutter 用访问令牌换取 4 小时 JWT，快照请求在 401 时重试一次。密钥每次启动重建，原有控制台 Bearer 保留兼容。未验证原生绑定、扫码、设备撤销、持久安全存储、完整 REST 契约与其他请求自动重放。

所有者权限由 Hub 按命名空间裁决，目前覆盖用量、存储和设置。语音凭据管理及多设备实测未验证。Runner 提供前台模式、状态、会话列表、停止会话和诊断，后台服务安装、停止与日志未验证。

[认证交换](https://github.com/farfarfun/funfleet-dev/actions/runs/52220264149) 验证空间隔离、JWT 过期字段、401 重试及配对片段清理。Codex app-server 以可选只读模式接入，未验证在线模型、权限提升、交互提问和运行中转向。

[所有者和成员权限](https://github.com/farfarfun/funfleet-dev/actions/runs/52220600641) 验证 JWT 角色、成员隐藏用量入口、设置只读、拒绝存储和用量 API、机器凭据拒绝跨机停止。通过范围为当前已实现的管理端点，未包含尚未接入的语音凭据。

[Codex 0.154.0 app-server](https://github.com/farfarfun/funfleet-dev/actions/runs/52220843617) 验证真实 CLI 的只读创建、带图输入、恢复、两轮用量，模型端为测试替身。提问仅支持非敏感文本问题和单项选择，真实模型触发、复杂表单与跳过行为未验证。

运行中补充指令仅面向 Codex app-server，每轮最多 16 条，每条 4096 字节，同时只允许一条等待确认。断网恢复和其他 Agent 转向尚未验证。

[交互问答](https://github.com/farfarfun/funfleet-dev/actions/runs/52221319068) 验证协议替身提问、忽略敏感问题、Flutter 选择选项、工具审批与回答互斥。

[协议分片和转向](https://github.com/farfarfun/funfleet-dev/actions/runs/52221706005) 覆盖重复提交、迟到拒绝、分片收发、Flutter 提交和状态。[真实 CLI](https://github.com/farfarfun/funfleet-dev/actions/runs/52221985743) 在模型替身暂停响应期间验证 Claude 和 Codex 已提前显示增量文本，Codex app-server 收到转向指令并将其传给模型。033、066、068 的通过范围为上述 CLI 及模型替身。

模型发现和单轮快速模式仅面向 Codex app-server。未验证厂商实际计费、服务等级、其他 Agent 和运行中模型更新。

Claude 双向模式仅开放初始化、消息、上下文查询，工具请求默认拒绝。运行中权限与推理强度切换尚未实现。

[模型目录与控制模式](https://github.com/farfarfun/funfleet-dev/actions/runs/52222809133) 使用真实 Codex 获取 6 个模型并接受快速模式参数，Claude 双向初始化、带图输入、两轮恢复、增量回复与上下文查询通过，模型服务均为测试替身。计费、厂商实际处理速度和完整权限切换未验证。

后台任务支持前台监督进程、30 秒心跳、状态与进度、同名任务代际校验。分离进程、终态唤醒与短时离线补报已验证，定时心跳实测通过，长时间断网未验证。

生成图片仅支持内联 PNG，最长边 2048 像素，Base64 最多 180000 字符，受整轮输出限额约束。其他格式、真实生成服务和大图未验证。

[内联图片与会话任务](https://github.com/farfarfun/funfleet-dev/actions/runs/52223665887) 验证模拟 Codex 图片事件、Flutter 展示有效 PNG、阻止外链和无效图片、后台任务退出码和任务批次校验。080 通过范围为受限 PNG。

[Git 工作树](https://github.com/farfarfun/funfleet-dev/actions/runs/52224293661) 验证真实 Codex 两轮、HEAD 内容、未提交修改隔离和不合法路径拒绝。工作树需要独立目录，按当前 HEAD 新建分支。续聊必须仍在原仓库和原分支，目录和分支不会自动删除。未验证跨平台、手动切换分支、工作树引用与失败后清理。

[后台任务管理](https://github.com/farfarfun/funfleet-dev/actions/runs/52223958319) 验证命令行登记、修改、清除、过期心跳清理及 Flutter 交互。055 会话分支复制可见文本与工具名称和状态，拒绝选中范围内的附件和图片，不复制工具参数、原始输出或后台任务唤醒。Actions 52272978255 冒烟检查覆盖客户端消息编号、导入图片拒绝与 Pi 导入历史的工具摘要。同机器新建分支要求源机器在线。055、056 的请求编号冲突、附件拒绝与来源不可用提示已通过 Actions 52296114680 的 smoke 和 Web 作业。新增同机器同工作区的 current 分支复用原工作树，共享未提交改动并串行派发，需新版 Hub 与 Runner。Actions 52301593640 已通过实际 Git 工作树复用、技能可见性与双槽串行验证。选择不同目的地时使用目标目录。Actions 52301954305 的 smoke 已按时间线验证追加指令边界、最终回复可见性、未确认指令排除。同轮工具缺少精确时间戳，改为仅随最终回复复制，52342800561 的 smoke 通过边界隔离与完整轮次保留工具的检查。指定消息且省略边界时默认在消息之前截断。新建可移植分支在 REST 列表、详情和导出中提供来源、可见文字消息数、请求指纹与派发状态，旧分支仅有来源。52358199116 的 smoke 已验证默认边界、显式包含、来源与派发状态。Codex 原生回退见下文 055。

项目命令及技能提示仅使用 Git 工作目录中的文件名，支持 Codex 项目技能、Claude 项目命令和技能、Copilot prompt 文件。Codex 内置命令新增 help、status、model、effort、reasoning 和本轮 fast，12 个终端专属命令显示提示且保留草稿，Actions 52238841006 已验证部分命令。插件、其他内置命令和远程执行效果未验证。

Actions 52224882658 和 52225088544 已通过分支、项目命令及技能提示集成检查。094、098 新增任务级凭据及 MCP 标准输入输出，限同组查询和自身改名。Actions 52225804949 的 smoke 步骤已验证跨组隔离、结束失效、协议交互。Actions 52227866937 验证 Codex 0.154.0 app-server 自动注册、延迟发现并调用 list_peers，回环模型收到结果。Claude 可同时开启 FUNFLEET_PEERS=1 和 FUNFLEET_CLAUDE_MCP=1 注册 FunFleet MCP，只预授权同组查询，启用时使用严格 MCP 配置，不加载其他 MCP 服务。Actions 52335434346 全通过，真实 Claude CLI 收到同组列表，真实 Codex CLI 调用 spawn_peer 后子会话收到正确的父会话链接和指令，子任务完成后 Hub 自动发送回执并恢复父会话。098 按 MCP 协议、任务级授权、发现、调用及回执通过。Pi、其他 ACP Agent 自动注册和外部 MCP 服务配置尚未验证。

096 任务关系图在 Actions 52227163900 的 Linux smoke 与 Web 作业验证了事件、幂等写入、双向关联查询、空间隔离、摘要入库、未收尾筛选、客户端展示和跳转。只接收最终输出末行 AGENT_NOTIFY_SUMMARY 单行 JSON，复杂摘要格式尚未验证。该轮真实 CLI 测试另计于 098。

083 Claude 项目命令按目录生成 /qa:test 等分层名称，忽略隐藏目录、含冒号的文件名与符号链接。仅返回名称，未读取命令正文。Actions 52253841047 已验证项目命令发现和输入法提交选择。Runner 同时设置 FUNFLEET_PROJECT=1 和 FUNFLEET_USER_SUGGESTIONS=1 后，允许当前空间查看 Codex 与 Claude 用户技能名和 Claude 用户命令名，最多扫描 512 个目录项。默认关闭。Actions 52273490438 已验证名称去重、用户命令层级和目录符号链接排除。083、118 新增会话级 skills 和 slash-commands 查询，按会话的机器、工作目录与 Agent 读取，独立工作树需 Hub 核对机器、目录和登记记录，Runner 校验 Git 仓库与分支，Actions 52285252354 已验证工作树文件隔离、技能来源与非法路径拒绝。Actions 52274323416 通过 Claude 命名工作区的命令来源及技能过滤检查。Actions 52286034600 验证列表筛选后仍返回选中会话的工作树名和分支请求冲突的 JSON 响应。新增 OpenCode 项目 .opencode/command 与显式开启的 XDG 用户命令补全，Actions 52290773219 已验证来源和层级。新增所有 Agent 的 .agents/skills 及 Grok、Copilot、DeepSeek Harness、Antigravity 专属目录，支持 .grok/commands 和显式开启的 ~/.agents/commands，Actions 52310857289 的各 Agent 专项通过。新增 Claude 插件命令及 Claude、Codex 插件技能，仅允许配置目录内的 plugins/cache，按安装清单选择最近版本。Actions 52310857289 的 native.py 已验证插件版本筛选与越界路径拒绝。Actions 52313378513 已验证 @scope/name 命名空间及非法分隔符拒绝。Runner 显式设置 FUNFLEET_SUGGESTION_DESCRIPTIONS=1 后，最多扫描前 256 项，每项仅读取开头 8 KiB，返回已闭合头部的单行 description（至多 512 字节）。描述可能含敏感信息，仅在可信空间启用。Flutter 可搜索描述，仅插入命令名。未支持完整 YAML、多行描述。Actions 52326199216 的原生测试通过描述过滤，但 Claude 未按预期展开 /build，Actions 52328068068 验证受信目录 Codex 能将 $format 对应的技能正文传给回环模型，Claude 仍只传入原文。新增 Runner 静态展开，需同时开启 FUNFLEET_PROJECT=1 和 FUNFLEET_CLAUDE_COMMANDS=1。仅在可信项目启用，.claude/commands 中最多 32 KiB 的模板将发送给模型。仅支持简单描述和参数提示、单个 $ARGUMENTS，不解析动态命令和工具权限。未匹配时仍交给 CLI。Actions 52330249360 全通过，真实 Claude 与 Codex CLI 分别将 /build 参数替换后的命令正文与 $format 技能正文传给回环模型。083 按发现、提示和选中输入通过，未验证全部厂商命令执行。Actions 52327728626 的 smoke 通过 Codex 9 项内建命令发现。另加 /permission、/permissions 查询只读沙箱和关闭本轮协作写入，Actions 52329227170 的 Web 和 smoke 已通过。不支持 autoReview 和 yolo，尚未覆盖全部内建命令。Actions 52326694241 的 Flutter 作业通过描述搜索和 /plan、/default、/execute 模式切换测试。

085 在 Actions 52227866937 通过 Enter 发送偏好和 Ctrl+Enter 回归。新增 Esc 停止、Codex 模型循环、Alt+S 发送、输入法组词保护用例，Actions 52244589876 通过。ACP 支持 Shift+Tab 或模型设置切换单轮逐次审批与自动拒绝，Hub 持久化决定，仅限发往 Hub 的工具审批，不拦截无需审批的工具，不能与协作写入组合。Actions 52254762230 已通过快捷键、幂等和权限拒绝检查。新增 Ctrl 或 Cmd + K 搜索会话、Ctrl 或 Cmd + G 优先问答、未读及最近十条会话，通过 Actions 52265699620 Web 测试。跨页未读按 Hub 列表顺序选择，最近十条按最后一轮排序，均限当前归档区，通过 Actions 52266146757 的 Web 和 Linux 冒烟检查。模型设置内新增 10 个快捷键的录制、清除、恢复、冲突检查及推理强度增减，通过 Actions 52266682751 Web 测试。第 11 项计划模式绑定与 /plan 命令已接入，模式设置通过 52267469440 Web 测试。Actions 52267673230 在 Chromium 和 Firefox 的发布版客户端通过搜索、未读跳转与草稿快捷键。085 通过范围为上述键盘交互，未逐一实测所有键位、系统截键和键盘布局。真实听写和其他 Agent 的权限模式仍未验证。Actions 52231927696 已验证方向键和 Tab，Enter 导航未单独验证。

086 Claude 读取 API 毫秒数和轮数，Codex app-server 用单调时钟扣除工具调用和问答等待，仍包含网络耗时。Actions 52228098349 验证计时及上下文详情，新补 70% 和 90% 边界、缺少窗口时的模型估算与明确标注、互补百分比，Actions 52245020273 通过。Codex exec 复用工具暂停计时，Pi 使用最后一条助手消息的起止事件，Actions 52252883696 已验证 CLI 与回环模型。ACP 试验性 token_usage 按次相加，usage_update 仅取上下文，不重复计算累计值。没有完整分项时不展示推算的消耗。协议替身通过 Actions 52253423087 的 smoke，OpenCode 无逐次事件时读最终调用的 usage，缓存和推理分项按协议归入输入和输出，Actions 52289252250 已验证真实 OpenCode 与回环模型两轮的输入、输出、上下文和耗时，以及同时出现两类数据时防重复计数。Actions 52290252876 的 Web 作业验证 Claude default 预设估算、紧凑用量格式、读屏标签与速率显示。OpenCode 最终响应仅代表最后调用，多次工具往返时可能低估全轮用量。没有生成耗时的记录仍显示全轮平均，厂商实际生成耗时未验证。

[Actions 52228840436](https://github.com/farfarfun/funfleet-dev/actions/runs/52228840436) 的 Linux smoke 与 Flutter 测试覆盖 114 SQLite 路径、主库、预写日志和共享内存占比、刷新及所有者权限，覆盖 094 单轮授权、组长与直接父会话关联、越组拒绝、非递归和发送上限。存储管理按上游只读统计与刷新验收，不清理用户数据。协作仅限同组同机同目录配置同 Agent，写入授权不继承。

Actions 52229185027 已验证会话内 CLI 回退、非活跃目标退出码 5 和授权后 MCP 写入。桌面 52229228485 已通过，移动 52229231558 已通过 iOS 无签名构建，Android 调试构建通过，均非真机。实际 Agent 写入另见 098。119 完整 CLI 参数及退出码尚未验证。

新增 Hub 持久化回复回执，任务结束后等待父会话空闲再转发，Actions 52229846285 已验证幂等登记和单次投递。098、118 支持客户端消息编号登记，同一父子会话已就绪的回复按登记顺序合并，超过 16 KiB 的批次分次入队。Actions 52275306720 已验证合并、系统来源、投递前后重启和防重。Actions 52276812605 验证 SQLite v25 回执迁移、已接受转向的独立登记及每轮回复仅引用一次。未确认转向不触发投递。Actions 52277548169 已验证回执请求区分无效请求、父会话缺失和消息不存在。

055 新增 POST /api/sessions/{id}/fork 的 latestCompleted=true，限已启用项目查询与 app-server 的新 Runner，仅限原工作区已完成的 Codex 纯文本会话。新增 Flutter 确认创建并打开，仅在 Hub 确认可用时显示。52365701250 的 Flutter 测试通过确认与拒绝提示。新增 fork-preview 当前历史尾部 12 条、总数和版本，确认时校验历史变化，52366329111 的 Flutter 测试已验证预览计数与确认。新增记录成功轮次的原生编号，固定 lastTurnId 并暂缓目标自动续跑，无编号不提供原生分支。52365305378 的真实 Codex 已通过原生分支续聊与来源保留。52366329111 已通过旧预览拒绝。52368953282 的 smoke 通过派发期间来源变化拒绝及旧 Runner 能力检查，真实固定轮次通过 52368746850。超时或来源并发变化可能在运行器留下未关联的本地副本。新增按 messageLocalId 或 FunFleet 消息编号 messageId 在目标用户消息之前分支，Flutter 支持查看分界位置并取消，52368746850 的真实 Codex 0.154.0 与回环模型通过保留与排除计数、旧预览拒绝和实际续聊。未支持附件、导入会话及工作树。

055 新增 POST /api/sessions/{id}/rewind，限独立 Codex 纯文本会话。须先预览 rewind 并确认相同边界，原生分支成功后在同一事务中归档原对话、保留现有会话编号并切换到保留轮次。不会回退工作区文件。工具记录、待答问题、协作和后台任务场景拒绝回退。Flutter 仅在 Hub 允许时提供归档并回退，显示影响范围并保留当前选择。52368485673 的 Flutter 测试通过确认和原会话刷新。52368746850 已通过归档原会话、拒绝缺少或错误预览、重复发送保护和回退后续聊。055 按 Codex 文本分支与回退验收，其他 Agent 的原生分支和回退未验证。

055、115 52373346523 的 smoke 已通过历史页分支入口。新增嵌套分支保留工具和轮次编号，数据库 v29 保存原生轮次累计用量，修复分支首轮重复计数与回退后计零。Actions 52375947104 通过真实 Codex 最新、历史、嵌套分支和回退后首轮用量，逐项核对输入、输出及缓存读取。旧会话仅回填最新累计量，更早轮次的基准可能缺失。
036、118 新增 Codex collaboration-mode，空闲时设置后续轮次计划模式，Flutter 交互通过 52375780378。52375947104 已通过真实 Codex 续聊的计划指令及恢复默认模式。52376779039 已通过旧 Runner、协作写入和排队期间切换拒绝。52382294216 的 smoke 已通过重启后同组回执及离线任务唤醒的计划模式继承，旧 Runner 无法领取。REST abort 仅停止运行中的轮次，DELETE 仍要求先归档。52376779039 已验证保留定时消息、跨空间同编号隔离、归档删除。

056 支持在分支对话框指定目标机器与工作目录，Actions 52229495362 已验证文本交接和目标拒绝。原会话保持不变。新增源离线时跨机文本交接，可选择在 Hub 复制草稿清单及已引用草稿附件，不发送给执行机。Actions 52371805390 的 smoke 和 Flutter 测试已通过草稿复制选择、重试去重、仅复制引用文件、源删除后附件独立下载。Actions 52372230961 的 smoke 已通过源离线时拒绝原工作树、指定跨机交接及重试去重。52373225076 的 native 测试已验证源停止、隔离目标目录与 Codex 配置、两个 Runner 分别运行、交接后两轮续聊，后续分支用量断言失败。新增 sendAttachments 单独授权，将指定范围内的用户消息附件发送到不同工作目录或机器的目标 Agent，最多 8 个、合计 1 MiB，默认关闭。52377279763 的 Flutter 测试已通过授权请求。52377279763 验证未授权拒绝、指定消息边界、重复交接。52377604472 验证独立 Codex Runner 及回环模型收到 PNG 与文本附件，且不含选定范围之后的消息。新增 Pi 交接目标，Flutter 按在线机器提供 Codex、Claude、Pi 选项，切换 Agent 后需重新确认附件。52396460579 的 Flutter 已通过选择 Pi 与附件授权，同轮已验证源 Runner 停止后，隔离的 Pi Runner 收到 PNG 与文本附件并完成两轮续聊，模型为回环服务。新增 omitAttachments 仅交接对话文字，与发送附件互斥，必须指定消息边界。跳过附件仍可能保留正文或工具标题中的文件信息。52398903671 已通过 Claude 接收附件后两轮回环续聊和 Codex 仅接收文字检查。原生历史、回复内嵌图片和项目文件不迁移。

053 CLI 导入 Codex、Claude 单个本地 JSONL 文本记录、去重与实际 CLI 续聊已通过 Actions 52230309175。Pi 线性历史导入、续聊与旧版分叉拒绝已通过 Actions 52232810587。新增同文件最后一条记录的祖先链导入，52347077182 的 smoke 验证分支隔离、重复导入、冲突、重复节点及缺失父节点拒绝。新增解析 Pi 文件内自带完整分支的 parentSession 记录，不访问父文件，列表使用活跃分支的标题、模型、思考级别、末条用户消息和叶节点，52354890982 已通过真实 Pi 记录的模拟分支与重复导入测试。需要跨文件拼接的历史仍不支持。新增 import <agent> --workspace <alias> <file>，需在 FUNFLEET_WORKSPACES 登记并由当前在线 Runner 声明，通过 Actions 52269672499 冒烟检查。新增 --include-images 选择性导入用户内嵌 PNG 与 JPEG，默认仅文本。不访问图片地址或外部文件。每轮上限 8 张、合计 1 MiB，整份请求受 Hub 的 JSON 大小限制。Codex 模拟图片导入和内容去重已通过 Actions 52270101264。新增 --include-tools 仅导入工具编号、名称及状态，未写入参数和原始输出，三种格式的模拟记录通过 Actions 52270505689 冒烟检查。Actions 52271736148 已验证真实 Codex 生成图片记录、删除源图后从内嵌数据导入并续聊。新增 import opencode 工作目录 数据库路径 --session 原生编号，只读导入指定会话文字，核对工作目录、过滤推理与工具、拒绝新旧版本历史分歧。Actions 52286697075 验证真实 OpenCode 数据库、重复导入、目录不符拒绝和 ACP 续聊，52286961871 验证两版数据库的模拟迁移。Runner 同时配置 FUNFLEET_PROJECT=1、FUNFLEET_OPENCODE_DB 绝对路径并启用 OpenCode 后，空间用户可以查看指定工作区最近 100 条会话标题，选择后导入文字。GET /api/opencode/sessions 与 POST /api/opencode/import-sessions 支持指定 machineId，省略时按上线时间和机器名选择当前空间中支持该 Agent、工作区和项目查询的在线机器（52352335438 的真实 Pi、Claude 列表与导入通过，52356722473 已通过 OpenCode 自动选择，多机器排序待验），cwd 使用登记别名，每次最多 8 条，Actions 52287856704 已验证。Flutter 单选并打开已归档会话通过 Actions 52288543533。新增已导入 Claude 会话在普通续聊成功后记录新编号，旧编号不可重复导入，跨会话冲突不切换。新增 JSONL 历史的可见文字消息计数。52352092935 的 smoke 通过编号变化、旧编号防重及冲突拒绝，同轮真实 Pi 与 Claude 历史消息计数已通过。新增 Codex 共享目录的分页分叉父历史，按字节与记录序号双边界读取，仅限同工作区，拒绝缺失、跨目录或循环祖先。52355904476 的 Rust 测试通过嵌套父记录、边界、循环及跨工作区拒绝，真实 Runner 验证模拟父子文件边界、继承内容与重复同步。新增原生摘要字段，Flutter 选择前显示末条提示、消息数和可用的模型信息，52356181611 的 Flutter 测试已验证 Pi 详情与旧列表兼容，52355904476 已验证真实 Codex、Claude 和 Pi 最近提示。新增 OpenCode 迁移后跨版本隐藏已归档或目录冲突的会话，按新旧版本读取最近用户提示与模型名称，52356722473 的 Rust 测试已通过双版本归档、模型过滤、目录不符与预览，同轮真实 OpenCode 验证末条用户提示和自动选机导入。单文件 CLI 仍拒绝依赖父记录的分叉。新增支持 thread/fork 的 Codex app-server Runner 续聊导入历史时先创建独立线程，保留原生来源编号，以后只续聊新线程。52358199116 已在真实 Codex 验证两次续聊共用一个新线程、原文件不含续聊提示。未协商此能力的旧 Runner 和普通 exec 模式首次续聊仍可能修改源会话。仍不含其他 Agent 跨设备选择器、OpenCode 附件。新增 v1、v2 CLI --include-tools，仅导入编号、工具名、状态。52344131816 的 Rust 测试通过 v1 过滤。52344408234 通过双版本一致性单测，52344131816 的 smoke 通过 v1 模拟数据库导入及去重。52345220119 的真实 OpenCode 2 显示助手消息内嵌内容为空，新增独立 session_part 表读取，52345692729 的真实 OpenCode 2.6.7 作业通过读取工具、正文恢复、重复导入和文件内容隔离。

016 同源 Web 支持 Cloudflare Access，Rust 校验 RS256、签发方、受众、有效期与邮箱白名单。Actions 52230752153 使用临时 RSA 密钥验证合法登录、拒绝错误签名与错误声明，新增未知密钥编号提前刷新、30 秒限频和网络故障时保留未过期缓存，回环测试已通过 Actions 52249762868。新增拒绝重复断言头，Hub 登录令牌到期时间取上游断言到期和四小时上限中的较早值，52398903671 的冒烟已通过。真实边缘登录、在线密钥轮换和原生客户端未验证。

018 Actions 52231499028 已验证 Linux Runner 后台启动、重启、停止接单和日志路径。跨平台后台行为、系统自启动与断网退出未验证。

071、072 Claude 控制模式仅开放 AskUserQuestion，支持多选，拒绝敏感问题和其他工具请求。OpenCode 读取审批可能不提供文件路径，已增加缺少目标的界面警告，Actions 52296114680 的 smoke 与 Web 作业验证了目标警告、冲突授权标识拒绝与非敏感问题预填。Actions 52296603496 中 OpenCode 1.18.35 单次允许后读取成功，人工拒绝后工具失败且会话无文字结束。52297975863 复跑出现超时，1.19.6 也曾超时，Actions 52298887739 已在 1.18.35 验证单次允许、手动拒绝与整轮自动拒绝，两个拒绝场景均未向模型提供文件内容。1.19.6 延迟响应后在 52299184025 仍有超时，1.18.35 在 52304110899 的审批复跑中也有超时。两轮续聊保留 1.18.35，读取审批单独验证 1.17.20，Actions 52307236920、52307704688 和 52308280126 的 1.17.20 审批专项连续通过，52308714294 仍遇到允许后超时，尚未解决。审批专项改用 2.6.7，52312142608 允许后读取成功，人工拒绝时工具失败且 ACP 取消本轮，Actions 52312927117 和 52313378513 的 2.6.7 审批专项均已通过，手动和整轮拒绝均未向模型提供内容。Actions 52231499028 已验证真实 Claude CLI 将回答提交给回环模型，权限切换和扩展工具尚未验证。

050 新增本页全部标为已读，确认前固定会话、修订与版本，仅提交本页现有未读记录，失败可手动重试，Actions 52245230232 通过。新增按 Hub 地址和空间随机标识隔离的自动已读回执重试，仅保存会话 ID、版本及可见修订号。Actions 52231781830 已验证恢复缓存、503 后重试及跨空间隔离，新增操作标识，仅移除对应的回执，403 终止重试。数据库旧版升级到 v8 时，历史以已读为基线，已有 v8 及以上数据库不变。并发客户端、旧响应与新操作竞争已通过 Actions 52237150231，Actions 52273772540 使用真实 Hub 与独立的 Chromium 和 Firefox 隐私上下文，验证 503 后重新加载恢复回执、缓存隔离、另一端同步与手动未读保护。尚未验证关闭隐私窗口后持久化、手机真机、会话合并或回退后的修订迁移。

007 增加 Linux x64 安装及升级，校验同一次主分支成功运行的构件摘要，Actions 52232354108 已通过真实构件安装，52232331927 安装测试覆盖重复执行、升级、摘要异常和非法路径。新增 macOS ARM64 和 Windows x64 安装，命令行和 Web 均从同一桌面工作流下载，Windows 需要创建目录符号链接权限。52341323081 已通过桌面构建、模拟升级及 Windows 中断恢复。52343282781 的 Windows、Linux 和 macOS ARM64 作业均已通过真实构件升级、旧目录和数据库保留、Web 入口与帮助命令。Windows 已修正输出编码与旧版 Web 路径分隔符。通过范围为主动运行安装脚本完成安装和升级。无人值守后台升级、签名发行未验证。

008 增加显式启用的 Cloudflare 具名隧道托管，Actions 52232626358 回环进程替身已通过。新增 FUNFLEET_TUNNEL_CONFIG 本地配置文件绝对路径及启动前入口校验，52396911585 已用真实 cloudflared 2026.12.2 离线检查缺少兜底规则、正常规则和带空格路径。运行进程仍为替身。未接入 HAPI 公共中继，真实公网、DNS、长连接与密钥轮换未验证。

036 新增 Codex app-server 单轮计划模式，禁止同时允许协作写入，旧 Runner 不领取计划任务。仅计划轮次协商 experimentalApi，模拟协议和真实 Codex CLI 回环验证已通过 Actions 52268495421。ACP 会话按声明的模型和思考级别进行设置，模型配置缺失时兼容旧 set_model；不支持的推理选项在提交提示前拒绝。协议替身已通过 Actions 52233053263，Codex 新增 xhigh 推理强度，其他 Agent 维持原范围。Actions 52312927117 已通过 exec、app-server 的回环请求校验和 Flutter 设置检查。新增按机器和活跃会话查询 Codex 模型名称、推理强度与服务等级，使用 Runner 启动时的目录，旧版仅有模型 ID。Actions 52324072904 的 smoke 验证隐藏模型过滤、服务等级和额外字段排除。Actions 52324626680 的 smoke 和 Web 作业验证按模型选取推理档位、minimal 传入计划模式以及未声明机器或模型拒绝额外档位。服务等级尚未接入完整账号能力判断，各厂商实际模式、权限切换及旧版本组合未验证。

112 桌面浏览器本机听写仅在支持本地识别且语言包可用时启动，只插入草稿。Chromium 替身已通过 Actions 52233359430，新增默认空间所有者标准音频转写，默认不启用。Hub 设置 FUNFLEET_TRANSCRIPTION_URL（完整 HTTPS 转写端点，回环仅允许 http://127.0.0.1）、FUNFLEET_TRANSCRIPTION_KEY 和 FUNFLEET_TRANSCRIPTION_MODEL 后启用 OpenAI 兼容转写。音频最多 25 MiB，支持 WAV、MP3、M4A、OGG、FLAC 和 WebM。上传后将音频转发给所选服务，可能收费，仅插入草稿。52379239780 的 smoke 已验证接口、权限、语言及类型拒绝和文件名隔离，52379630359 的 Flutter 测试已验证取消与插入。新增将变量前缀改为 FUNFLEET_OPENAI_TRANSCRIPTION、FUNFLEET_GROQ_TRANSCRIPTION、FUNFLEET_ELEVENLABS_TRANSCRIPTION 或 FUNFLEET_DEEPGRAM_TRANSCRIPTION 分别配置各服务，52380086887 的 smoke 已验证五种回环协议，52380458799 的 Web 作业已验证服务选择。52382105723 的 smoke 已验证 Agent 和后台作业无法继承转写和翻译密钥。新增支持 WebM Opus 的安全浏览器中可录音最多 60 秒，隐藏页面或取消即丢弃，停止后还需选择转写服务才会上传。52400884230 的 Web 作业已通过 Chromium 模拟麦克风 WebM 文件头、取消、隐藏页面与释放设备检查。新增 Android 和 iOS 手动开始录音，内存保存单声道 PCM，最多 60 秒，取消、进入后台时丢弃。停止后需确认上传 WAV，转写只加入草稿。52427870719 的 Flutter 测试已验证取消及 WAV 封装。52428293185 已通过 Android 35 模拟器录音、取消、确认上传前零请求、单次 WAV 转写和草稿不自动发送。iOS 录音、真实麦克风、原生离线听写、在线服务和语音助手未验证。

111、118 新增默认关闭的 Web Push，配置 FUNFLEET_WEB_PUSH_SUBJECT 后启用 /api/push/vapid-public-key 和 /api/push/subscribe。每空间最多 32 个订阅，发送空载荷，限受支持推送服务，404 和 410 清理，失败不重试。VAPID 私钥在默认空间数据库中。52421316970 的 Node 回环已验证签名、空正文、跨空间隔离、退订、410 清理和 429 保留。新增浏览器订阅确认和服务工作线程通用提醒，52421744241 的 Chromium 已验证浏览器订阅替身、拒绝错误退订及服务工作线程收到模拟推送后显示通用文字。52422566450 复跑出现通知消失，52423205443 的异步等待提前返回，改为逐次等待读取结果后 52423798477 的 Chromium 已通过。公网推送服务与关闭网页后投递待验。

111 网页后台通知需每次登录主动开启。页面隐藏时仅通知新增审批或问答数量、当前列表可见的会话结束数量及新出现的阻塞提醒数量。52384632270 的 Web 作业已验证提醒去重、列表外会话排除及通知正文。Chromium 替身已通过 Actions 52233862053 的 Web 作业，新增按浏览器标签页分别更新通知，退出或关闭通知时撤下本页提醒。点击尝试聚焦原页面，页面已关闭则打开首页。服务工作线程更新时可能要关闭旧页面再打开。52399745819 的 Web 作业使用 Chromium 通知权限与真实服务工作线程，模拟页面隐藏后已验证两个标签页分别替换、单独清除和关闭时取消待发通知。页面关闭后接收、过滤掉的会话、跨设备推送、原生通知和真机点击未验证。

098、119 同组 MCP 支持按原生会话 ID、工作区和摘要搜索，inspect-peer 新增 --limit 1–100。默认取 30 条，超限拒绝。Actions 52235247148 验证限额、元数据、原生 ID 及 Codex 授权投递。search-peers 新增 --limit 1–100，默认 30，支持 -- 后的短横线开头查询。保留 JSON 数组输出。Actions 52252116778 的 smoke 验证了 41 条搜索与 43 条有序历史。

098 同组 ping_peer 按 deliveryMode 自动选择、排队或明确转向，限运行中、支持转向且无待审批的 Codex，未确认只返回 pending。显式授权的 Codex 任务仅为 FunFleet 的 ping_peer、spawn_peer 配置工具许可。Actions 52235247148 已验证真实 CLI 的 MCP 投递及模拟并发转向。119 命令行 --delivery-mode 与任务内 --receipt hub 已通过 Actions 52235465449，新增 --receipt caller，调用进程等待该轮结束再登记回复，Pi 直接使用 Hub 回执。依赖调用任务仍有效并有空闲执行槽，当前任务上限 300 秒，未覆盖上游六小时持续等待及重连。Actions 52249026166 已验证两槽位 ping 和 spawn 回复。

103 默认空间所有者可管理 GitHub 凭据。Hub 单独配置 FUNFLEET_GITHUB_KEY（随机 32 字节的标准 Base64 编码，须独立备份）后方可保存，SQLite 仅保留 AES-256-GCM 密文及状态摘要。主动保存和复查时向 api.github.com 请求身份和仓库列表。所有者明确点击查询 GitHub 状态后，另读取对应 PR 和检查统计。显式设置 FUNFLEET_GITHUB_RECHECK=1 后每六小时复查，启动补检与到期后复查在请求前记录尝试时间，避免反复重启触发请求。缺少密钥不发请求，密钥丢失无法恢复旧令牌。Flutter Hub 设置支持保存、复查、移除和冲突刷新。Actions 52236095010 验证权限、版本冲突和密文存取，52236268694 的 Web 作业覆盖客户端，新增读取令牌到期时间，区分 GitHub 确认过期、按上次验证日期推测过期、提前失效和请求限流，Actions 52245549291 通过本地数据用例。Actions 52245731675 通过定时复查领取与重启限频测试。新增按名称排序读取首批 100 个仓库，展示前 20 个，区分限流、读取失败与零仓库。已验证身份的令牌超过记录日期会提示复查。Actions 52275735022 已验证仓库分页、限流响应替身和 Flutter 提示。新增凭据请求 4 KiB 限制，错误响应禁止缓存，客户端禁用重定向。52402882465 整轮通过，Rust 单测已覆盖回环账户鉴权、仓库读取、拒绝跳转与保留原凭据。真实 GitHub、长时运行、移动端尚未验证。

110 Telegram Mini App 身份绑定仅在 Hub 配置 TELEGRAM_BOT_TOKEN 后生效。Web 仅限同源 HTTPS 小程序，绑定前需核对 ID 并手动确认。Actions 52237756000 已验证签名、24 小时有效期、凭据换取和跨空间拒绝。Actions 52238333798 已验证 Chromium 启动参数清理。另配置 FUNFLEET_TELEGRAM_WEBAPP_URL（HTTPS 来源）及 FUNFLEET_TELEGRAM_WEBHOOK_SECRET（32–256 位字母数字、下划线或短横线）后，可使用 POST /api/telegram/webhook 接收私聊 /start 和 /app，核对 Telegram 密钥头并按更新编号去重 48 小时，仅通过应答返回打开小程序的按钮。52382105723 的 smoke 已验证密钥头错误、群聊、发送者不匹配、机器人消息、按钮回复及重启前后去重。新增私聊 /pending 仅返回当前空间运行中待审批和问答的数量，具体内容和操作留在小程序。绑定关联数据库及空间令牌摘要。旧绑定升级、令牌轮换或空间数据重建后需要用当前令牌在同一空间重新绑定。52402229226 的冒烟已通过跨空间计数隔离、轮换旧令牌拒绝与重新绑定。新增默认关闭的 FUNFLEET_TELEGRAM_APPROVALS=1 私聊 /review，在绑定空间手动查询一项工具审批。Telegram 会收到工具详情。仅限本人私聊，随机按钮有效期 120 秒，操作前复查绑定、控制权、运行状态与请求编号。52412754742 冒烟已通过默认关闭、终端接管撤销旧按钮、问答和未指定读取路径时不提供按钮。52409823067 的冒烟已通过允许和拒绝回调、跨空间拒绝及防重放。新增 FUNFLEET_TELEGRAM_NOTIFICATIONS 和私聊订阅双重开关，任务完成、审批和问答只发通用文字。按消息时间和更新编号拒绝迟到的旧订阅。52417724560 的冒烟已通过回环投递、去重与退订。52418193904 的冒烟已通过乱序退订保护。新增可选审批消息编辑，成功处理后仅保留决定并清空按钮，52430853906 的回环审批已过。52431481926 已通过 Chromium 启动参数和回环默认按钮检查。新增小程序提醒按钮，可选 startapp 会话链接，默认关闭会话编号传递。真实 Telegram 客户端、机器人注册、会话直达和外网投递未验证。

108 新增 Android text/plain 分享入口，限 16 KiB，登录前不显示正文，确认后仅添加到本地输入框。52385499158 的 Android 模拟器已通过冷启动、热启动、隐藏正文和忽略，52386005154 已通过 HTTPS 配对后预览、手动插入与未发起任务检查。新增单个 Android content URI 分享，只有用户确认后才读取有临时授权的 UTF-8 文本、PNG 或 JPEG，最多 1 MiB，只加入本地附件。只保留最后一个待确认分享，52393384169 的 Android 35 模拟器已通过 MediaStore PNG 分享、确认前无附件、手动加入及未自动发送。新增同类型多文件分享，合并 EXTRA_STREAM 与 ClipData 并去重，最多 8 个，合计 1 MiB，失败时不添加部分文件。测试 APK 通过测试代码把两条已授权 URI 组装为 Android 列表，52395238776 已验证 Android 模拟器显示两个 PNG、重复 URI 去重、确认后出现附件及未发起任务。新增附件栏自动滚动到最新文件，52410214194 的 Flutter 测试通过窄屏可见性。52411368878 在 Android 35 模拟器通过 JPEG、UTF-8 文本、单个和多个 PNG 的分享确认、手动发送、回环 Runner 核对五份附件与回复显示。新增独立测试应用通过 MediaStore 临时授权分享两张不同宽度的 PNG，接收端不再为多图注入 Intent。52419897006 的 Android 35 模拟器已通过独立应用分享、重复 URI 去重、手动发送、三张 PNG 顺序及回环回复。第三方商业应用和真机待验。

109 新增 phone、wear、ios 设备注册、按空间注销、推送密钥格式和偏好校验，公开稳定的 hubId。注册数据与推送密钥保存在空间的 SQLite 中，新建 Unix 数据库权限 0600，已有数据库和备份须单独保护。注册接口已通过 Actions 52238630229，新增显式启用的 FUNFLEET_PUSH_RELAY_URL，启用后重新注册且有独立密钥的 phone、ios 接收加密 ready、permission-request 和 input-request 通知，每次最多 32 个设备，超限或网络失败不补发。52414115798 的 Rust 测试和回环中继已通过上游信封向量、独立解密、跨空间隔离、审批去重、偏好、注销、410 清理与 429 保留检查。未接入系统推送 SDK、真实中继、FCM/APNs 投递、其他事件和原生通知操作。

054 Unix 支持显式 funfleet attach --socket 绝对路径 --list。校验套接字、对端身份和外部 CODEX_HOME，仅读已加载的持久根线程。真实 Codex 0.154.0 列表通过 Actions 52281152916。在目标工作目录用 attach 线程编号 --socket 路径，每 3 秒同步已完成文字到默认工作区只读会话，跳过工具、推理和图片。Actions 52282548562 验证机器鉴权、基线已读、增量未读、重复导入、拒绝历史缩短与远程发送。Ctrl+C 或 detach 会话编号停止本机观察，--new-view 另建视图。Actions 52285252354 已通过真实 Codex 与回环模型两轮文字同步、新视图、两种断开和外部线程保留。Flutter 按钮和键盘发送禁用也已通过。新增 paginated 历史按升序每页 32 轮读取，仅同步完整文本，重复轮次和游标、超过 500 轮时拒绝。Actions 52370122182 已通过分页协议替身及真实 Codex 非分页同步回归。尚未支持实时双向操作、自动接管或 GUI 同步，macOS 桌面未验证。

118 新增 POST /api/sessions/{id}/title-suggestion，默认关闭，用户确认后向独立标题模型发送最近完成轮次的有限文本。每会话十分钟最多五次，限流在重启后重置。Flutter 需手动保存。52422566450 已通过回环限流、跨空间隔离、密钥过滤及 Flutter 确认后手动保存。线上标题服务未验证。

113、118 新增 PATCH /api/sessions/{id}/summary 和 Flutter 编辑摘要，数据库版本 26。版本 28 新增手工摘要 updatedAt 毫秒时间，旧记录缺失时间时返回 0。REST 列表、详情和导出省略未设置的 summary 与 permissionMode，52369650755 的 smoke 已通过升级与重启检查。手工摘要仅限 1–255 个字符，独立于标题和任务关系图，支持搜索。Actions 52336935571 的 smoke 验证标题保留、非法输入和空间隔离，52337281679 的 Web 作业通过摘要编辑测试。Actions 52337861163 的 smoke 已验证旧数据升级与重启后摘要保留，不含模型自动总结。新增 PUT /api/sessions/{id}/pin，none、project 和 global 互斥。Flutter 全局置顶独立分组，旧 Hub 保留原菜单。Actions 52338506381 的 Web 与 smoke 已通过全局分组、置顶模式切换及空间隔离。

118 新增 GET /api/sessions/{id} 及 /export，按 HAPI v2 输出会话、消息和草稿，仅附带已登记的附件元数据。超过 20000 条需 force=true，超过 100 MiB 拒绝。工作目录为登记别名，未提供实际路径和完整 Agent 状态。Actions 52317102290 的 smoke 验证同编号跨空间隔离、消息及草稿元数据、20001 条提醒和强制导出、100 MiB 硬上限。Web 和桌面客户端增加 JSON 导出，Actions 52318627276 的 Web 作业通过独立桌面界面的确认与超限提示测试，Actions 52322203855 在 Chromium、Firefox 下载并解析会话 JSON，未验原生桌面保存、移动端。Actions 52318627276 通过会话列表、活跃筛选、定时计数、草稿索引检查。新增 content-search，按字面子串搜索用户、助手和转向文字，大小写折叠仅 ASCII，不含工具详情、附件和草稿。Actions 52319266831 通过跨会话与单会话检索，未实现上游全文索引和相关性排名。新增 POST /api/sessions/search 按标识、标题、工作区和原生编号排序，Actions 52321043081 的 smoke 已通过。Actions 52323846502 已验证在线机器清单、Agent 可用性、租户独立显示名、清除、权限与 Flutter 机器编辑弹窗。平台与版本由新 Runner 报告，旧版显示 unknown。未细分缺少程序与配置错误，工作目录仅提供别名。新增会话 git-status、git-diff-numstat 与 git-diff-file 只读查询及 Flutter 菜单，限开启 FUNFLEET_PROJECT 的执行机和已登记工作区，单次输出上限 64 KiB，忽略子模块。Actions 52328509581 的 Web 作业通过带空格和 & 的暂存文件差异查看。Actions 52328068068 验证工作树隔离、暂存和未暂存差异、路径越界拒绝与通配符按字面处理。Git 重命名及转义路径仅展示，Actions 52329824965 的 Web 作业验证重命名条目不可点击。新增会话 files 文件名模糊搜索、相对路径精确查询和以 / 结尾的目录递归查询，Actions 52330622982 已通过。仅读取 Git 列出的名称，清单上限 64 KiB，可能含已删除的跟踪文件。不支持通配符、绝对路径、大小和修改时间。新增 Unix Runner 的会话 file 查询，需同时开启 FUNFLEET_PROJECT 和 FUNFLEET_PROJECT_FILES，默认关闭。允许该空间读取 Git 列出的普通文件（含未忽略的未跟踪文件），上限 128 KiB，拒绝符号链接和多硬链接文件。请仅在可信项目和空间启用。Actions 52331227136 验证二进制、忽略文件、链接拒绝和大小限制，未提供 modified。新增 directory 以 Git 文件清单推导直接子项，空目录和忽略项不可见，未区分链接与文件。Actions 52331992990 的 Flutter Web 作业验证逐级浏览与 UTF-8 预览。Actions 52331662494 已验证真实工作树目录隔离。

079、118 新增 REST upload、upload/delete、仅附件发送和历史元数据，通过 Actions 52263472250 冒烟检查。每条消息至多 8 个附件，默认合计 1 MiB，限 UTF-8 纯文本、PNG 和 JPEG。暂存编号与会话绑定，30 分钟或 Hub 重启失效，单空间暂存上限 128 个、默认 16 MiB。发送成功后编号失效，已投递的附件随会话保留。新增分块上传、完成、中止和错误码，旧版通过 Actions 52263873879 冒烟检查。新版 Hub 使用 FUNFLEET_MAX_UPLOAD_BYTES 限制分块上传与单轮合计，最多 50 MiB，暂存总额取配置值与 16 MiB 的较大者，同时最多 16 份未完成上传。推荐每块 4 MiB，单块最大 8 MiB，写入预分配的 SQLite 临时数据。Actions 52278116485 通过 5 MiB 两块上传及 Runner 内容比对。Flutter 发送按 Hub 通告值、最高 8 MiB，Actions 52278624675 冒烟验证 5 MiB 会话提交。手动 Actions 52279967254 冒烟检查验证 50 MiB 七块传输及超限拒绝，草稿与旧版 upload 仍限 1 MiB，大文件发送需同步升级 Runner。新增 Flutter 已有会话超出内联上限后分块提交，保留原轮次模型设置，服务端事务消费，失败回滚。客户端仍在内存中持有完整文件，重试需要重新上传。Actions 52308280126 的 smoke 验证错配拒绝、事务回滚、重传防重和模型保留。52308714294 Web 作业验证分块、返回字节数不匹配和提交失败清理，未验真机。新增首条消息分块上传，Hub 声明 draftUploads 后才启用，以新任务 UUID 隔离暂存文件，旧 Hub 保持内联上限。Actions 52314038384 的 smoke 通过新建会话隔离和交付检查，52314839354 的 Web 作业验证从文件选择到首条消息提交，客户端仍会持有整份 Base64 数据。Actions 52321043081 的 smoke 已验证空文本发送、2 MiB 直接上传、5 MiB 配置超限拒绝。Actions 52322203855 使用 Chromium 选择 9 MiB 文本并新建会话，三个分块均成功，Runner 领取后逐字节相同。079 按文本与图片的上传发送链路通过。定时消息排除附件。暂不支持转向附件、任意二进制、上游默认 512 MiB 或超过 50 MiB 的文件，容量及接口差异记入 118，未验证真机。

113、118 新增设置读取禁止缓存，Flutter 只提交有变化的设置并保留切换 Agent 前已编辑的模型。52383306365 的 smoke 和 Flutter 已验证禁止缓存、无修改不写入和两种 Agent 同时保存。Cursor 临时模型错误自动处理尚未实现。

113、118 新增 POST /api/sessions/:id/messages 的文本排队、7 天内定时、运行中 Codex 转向和 localId 防重复。默认省略 deliveryMode 时排队，default 使用 Hub 所有者在设置中选择的偏好。既有 Flutter 发送入口保持显式排队和手动转向。Actions 52257379622 已通过设置保存和消息路由检查。新增 queued-state 查询、未确认转向标记、未执行后续轮次取消与已执行消息保护，Actions 52257941336 已通过冒烟验证。GET 消息历史新增时间和序号双游标、快照上界、待处理消息置顶与过期游标重置，通过 Actions 52258641894。使用任务时间与行号映射，输出变化会保守地重置历史。52258854861 已通过初版可读修订边界。新增按 HAPI 的最新页或追至当前快照末尾返回可读修订、仅返回当前方向游标、总消息数和空页推进，序号必须为正整数，时间不能为负，已通过 [Actions 52436572037](https://github.com/farfarfun/funfleet-dev/actions/runs/52436572037) 的分页回归。新增上下文定位，返回目标前后各 20 条和待处理本地消息，已通过 Actions 52260150772 的 smoke。新增 tool-call:ID 上下文定位和工具调用结果，工具内容沿用双端显式启用限制，已通过 Actions 52261190790。新增带 localId 的转向历史、排队消息转向、投递中取消保护与不确定投递显式重试，通过 Actions 52262276172 冒烟检查。转向仅支持 Codex。新增 Hub 分配未提供的 localId、标记 webapp 来源和接收时间，精度为秒，旧转向沿用本轮开始时间，已通过 Actions 52262768267 冒烟检查。大附件、SSE 消息逐条回传、原生游标一致性仍有缺口。

119、113、118 新增默认关闭的 githubPrAwareness、运行中任务 link-pr 与 external-refs 查询、替换、更新和移除主关联，仅限 github.com，最多 32 条，不请求 GitHub。52359547389 的 Flutter 测试通过开关保存。新增主关联来源展示、可选中地址和命令行丢弃查询参数。52359547389 的 smoke 验证任务自身关联、跨空间拒绝、替换校验和移除，52359892015 的 Flutter 测试通过来源展示，同轮 smoke 验证去掉查询参数与忽略仓库名大小写去重。新增 Flutter 主 PR 关联、替换和解除。Hub 按上次显示的链接检查并发冲突，保留次要关联，待验。默认空间所有者可主动用 Hub 保存的凭据查询主 PR 状态及首批最多 100 项 check-runs 的统计。仅访问 api.github.com，禁止重定向，不保存结果。52430419959 的回环、Flutter 和冒烟已通过，不含企业域名、旧式 commit status 和真实仓库验证。

036、072、118、119 新增空闲 OpenCode 会话 set-mode 编号或前缀 default|plan 及 POST permission-mode，新 Runner 下轮派发时要求 ACP 声明 build 或 plan，保留工具审批。运行中拒绝切换，其余高权限模式未开放。新增运行器在线及能力检查和 Flutter 切换菜单，52361258063 的 Flutter 测试通过菜单与切换结果，52360828919 的 smoke 通过 CLI 前缀、ACP 模式设置与拒绝运行中切换，同次真实 OpenCode 恢复会话通过 plan 切换。52363275957 的 smoke 通过恢复 default 后 ACP build 派发及工具拒绝。

036、072、118 新增空闲 Copilot 的 POST /api/sessions/{id}/copilot-agent-mode，支持 plan、interactive 和旧 fleet 映射为 interactive。下轮计划模式通过 --mode plan 启动，旧 Runner 不领取指定模式任务。52419094911 的 Flutter 测试已通过菜单切换，同轮真实 Copilot CLI 已通过两轮续聊和 fleet 别名恢复，52419444330 的冒烟通过旧 Runner 隔离、忙时拒绝与计划模式拒绝协作写入。该轮真实 CLI 虽接受启动参数，回环模型未检测到计划指令。新增恢复后按 ACP 声明切换模式并单独发送本轮计划指令，52420752311 已验证三轮回环、模型收到指令及交互轮恢复，不替代文件权限控制，未开放 autopilot。

036、072、118、119 Claude 空闲会话支持 set-mode 和 permission-mode 的 plan 与 default。52386518639 的 smoke 已检查实际传入替身的参数、原生会话编号和计划模式拒绝协作写入，52386797539 的 Flutter 已验证切换。52386797539 全部通过，普通 Claude 与 Claude-control 两轮回环验证了真实 CLI 的计划指令和恢复默认，冒烟覆盖旧 Runner 和排队、运行中拒绝。新 Runner 需与对应 Hub 一起升级，旧 Hub 无法识别 Claude 模式。

036、118 新增显式开启的 DSH 机器和会话模型查询，保留 JSON 双字符串编号，按机器缓存 60 秒。探测只关闭自己创建的会话，异常退出可能留下空记录。52423798477 已通过 Flutter 和 DSH CLI 回环模型查询。Copilot 按工作区缓存 60 秒，仅返回模型编号，52424307379 的 Flutter 已过，未登录 models.list 返回 502。新增 Unix 读取显式 COPILOT_PROVIDERS_CONFIG 绝对路径中的自定义模型，52425724136 的回环查询已通过。登录后 models.list 未验。新增 FUNFLEET_AGY_MODELS=1 开启 Antigravity 机器模型查询，支持 refresh=true，只接受结构化编号。52425724136 已通过真实 CLI 回环和 Flutter 查询。旧表格输出和离线目录未支持。

036、118 新增 OpenCode 机器 opencode-model-variants，使用登记的 cwd 和 FUNFLEET_OPENCODE_MODELS 开关。执行机从 models --verbose 提取编号，独立缓存 60 秒。Flutter 在可用变体中只提供 Hub 支持的 low、medium、high。52426321392、52426559041 已通过真实 CLI、缓存隔离和 Flutter 筛选。

036、118 新增运行中 OpenCode、Kimi、Copilot、Grok 的 reasoning-effort-options 查询，Runner 从 ACP 配置提取选项值和当前值，Hub 按运行任务暂存，结束后清除。52423205443 的冒烟已通过 OpenCode 协议替身、选项分组、去重、隔离和清除。未覆盖四种真实 CLI 的全部配置和运行中修改。

118 新增 POST /api/sessions/{id}/model、Claude 的 /effort 和 Codex 的 /model-reasoning-effort。限空闲且可恢复的 Claude、Codex，修改下轮默认值，单轮显式参数优先，null 清除。推理强度支持 low、medium、high，Codex 另支持 xhigh。新增空闲 Pi 的 model（字符串或 provider、modelId 对象）和独立 effort，OpenCode 的 model 和 model-reasoning-effort。52415892128 已验证 Pi 下一轮继承和 OpenCode 旧协议默认模型。新增 Kimi、Grok、Copilot、Antigravity 的 effort 和 DSH 的 model-reasoning-effort，模型编号支持 DSH 紧凑 JSON 双字符串数组。52416266258 已通过这五个 Agent 真实会话的设置、读回、错误字段拒绝和清除，未逐一验证模型实际接受各推理等级。未覆盖 Cursor、运行中修改及所有厂商特有推理等级。52387536533 已通过普通续聊默认值与清除，52388054044 冒烟已通过跨重启的同组回执与后台唤醒继承。 新增 Flutter 会话操作菜单的默认模型和推理强度，Hub 对上述空闲、可恢复、非桌面共享的会话返回 sessionDefaults。52392431677 的 Flutter 已通过清除默认模型与保存 xhigh，冒烟通过空闲时显示、排队时隐藏。

118 新增 Codex 空闲会话 /service-tier，要求在线 Runner 声明 codex_tiers。主动选择 fast 后续聊和自动唤醒可能产生额外费用，standard 清除快速模式。52389004919 全部通过，52390201786 已验证真实 app-server 切换标准模式后保留历史，在线服务层级和计费未验。

118 新增机器与会话 grok-models，在启用项目查询的登记目录使用 grok models，返回模型编号，按工作区缓存 60 秒。52415082577 的 Flutter 与真实 Grok CLI 回环查询已通过。未覆盖独立工作树、ACP 推理等级及当前模型返回。

118 新增机器与会话 kimi-models，限启用项目查询的 Kimi Runner。从用户主目录执行 kimi provider list --json，只返回模型别名，按机器缓存 60 秒。52415082577 的 Flutter 和 52414604055 的真实 Kimi Code CLI 回环查询已通过。未覆盖旧版 CLI、默认模型和供应商展示。

118 新增机器和会话 opencode-models。机器查询 cwd 只接受登记的工作区别名，要求显式开启项目查询和 FUNFLEET_OPENCODE_MODELS。Runner 使用 opencode models，Hub 仅返回最多 512 个供应商/模型编号，缓存 60 秒。52412334129 的 Flutter 已通过模型选择和发送。52412754742 已通过真实 OpenCode CLI 返回 19 个模型、越界拒绝和会话复读。未覆盖独立工作树、ACP 当前模型和变体查询。

118 新增 GET /api/machines/{id}/claude-models。新 Runner 启用项目查询后从用户主目录初始化 Claude，仅加载用户设置，禁用钩子及 MCP，不发送提示。按机器与 Agent 缓存 60 秒，Flutter 根据已声明的等级选择推理强度。52406970513 的 Flutter 测试已通过 Claude 模型选择和等级过滤。52407840066 的冒烟已通过模型字段过滤和默认值冲突拒绝。52406478150 的 Linux 作业已通过真实 Claude CLI 返回 5 个模型和缓存复读。

118 新增机器与会话 pi-models 接口。限开启项目查询的新 Runner，调用 Pi RPC 仅返回供应商、模型编号、推理能力和上下文大小，最多 512 条。禁用扩展和工具，不创建会话。Flutter 模型设置可手动查询和选择，失败时保留手动输入。不含扩展模型，52401759240 的 Flutter 已验证选择供应商和模型且不显示 Codex 快速模式。新增思考级别映射和 60 秒缓存。明确不支持的等级隐藏，xhigh 和 max 需要已查询的供应商与模型显式支持。模型能力按最近查询结果校验，变更后需重新查询。52401562559 已通过真实 Pi 机器与会话模型查询及供应商前缀续聊。52403255207 的 Flutter 已验证选择 max 并隐藏未声明的 xhigh，同轮真实 Pi 等级表回环已通过。

118 新增机器 list-directory，路径从登记的 Git 工作区别名开始，要求启用 FUNFLEET_PROJECT。默认隐藏点文件，仅列 Git 索引和未忽略的未跟踪路径，不含空目录，索引可能保留已删除路径。52390201786 的真实 Runner 已验证子目录、隐藏文件与越界拒绝。新增 paths/exists，限启用项目查询的新 Unix Runner，每批最多 1000 个路径，按工作区别名检查 Git 可见路径并拒绝跟随符号链接。空目录、忽略文件不可见，52390621787 的冒烟已验证旧 Runner 拒绝，52390621787 已通过真实 Runner 的文件、目录、忽略文件、删除文件和符号链接检查，52392816990 已通过空列表和去重。

118 新增 POST /api/machines/{id}/spawn，省略 Agent 时使用 Hub 的默认 Agent 和模型，显式 Agent 不继承默认模型，只接受登记工作区别名和 remote 启动，创建后等待首条消息，不提前调用 Agent。支持工作树、父会话分组、Codex 计划模式与服务层级。拒绝 yolo、pty 和提升权限。52391299435 已运行通过首次派发、重复消息和续聊断言，后续冒烟因测试变量重名中断，52391845448 的冒烟已通过隔离变量后的复跑，新增拒绝夹带首条消息的 spawn_remit_not_supported 错误，52392816990 的冒烟已验证默认值、父会话分组和错误码。新增 HTTP 200 的 outside_workspace_roots、agent_unavailable 和 runner_upgrade_required 错误响应，52395750848 的冒烟已通过。其他模式、真实跨机器运行尚未对齐。

036、072、113、118、119 新增 Hub 设置 peerSpawnDefaults.permissionMode 的 default 与 plan，限 Claude、OpenCode 使用 plan。CLI 机器模式 spawn-peer 支持 --permission-mode，机器 spawn 在未指定 Agent 时继承设置。任务凭据仍受同组限制，不继承此默认值。ACP 设置和任务使用相同的 provider/model 校验。52394807827 的冒烟与 Flutter 已通过 CLI 默认和显式覆盖、Hub 保存、拒绝危险权限及界面设置，数据库版本 30 单独保存初始 launchPlan，用同一编号重试时模式必须匹配，保留后续权限变更。旧记录按默认模式处理，升级前计划请求重试可能返回 409。52397831678 的冒烟已通过两种模式重试及冲突拒绝。Cursor 自动恢复仍未实现。

118 新增 POST /api/sessions/{id}/reopen。在原机器在线、工作区与能力匹配时解除可续聊会话的归档。resumed 表示本次解除归档，Agent 等待下一条真实消息才启动。活动会话重复调用不派发新任务。Flutter 新增“恢复并打开会话”，保留原有离线手动恢复。52394102093 的 Flutter 已验证恢复后切回未归档列表，52393884775 的冒烟已通过能力不符时保留归档、重复恢复、无虚假派发及按原编号继续。新增 POST /api/sessions/{id}/archive 和 /resume，重复归档返回 alreadyArchived，排队、运行或终端控制中拒绝归档。恢复允许空请求或空对象，也可在 Claude、OpenCode 空闲时指定 permissionMode 为 plan 或 default，模式设置失败时回滚本次解除归档。恢复仍等待下一条真实消息。52400551537 的冒烟已通过重复归档、恢复后续聊、Claude 两种模式及不兼容时保留归档。未实现跨机自动选择、PTY 恢复和换号。

014、107 iOS 已通过无签名构建，52380986829 模拟器打开链接后未看到配对页面，52388054583 在 macOS 26 的 iOS 模拟器通过冷启动、同进程热启动、取消、HTTPS 单次码兑换、已认证列表读取和重放 401。014 按 Web 与两个移动模拟器的配对绑定流程通过，真机和摄像头扫码未验证。52417883420、52423050546、52429189452 分别在连接、收起键盘和回复显示时失败。52728708085 证实点击发送后没有提交请求。客户端 `074c624` 改为按输入焦点显示收起键盘按钮，[52738618809](https://github.com/farfarfun/funfleet-dev/actions/runs/52738618809/job/163225924492) 通过配对、收起键盘、单次提交、回环 Runner 领取与回复显示。

119 inspect-peer、ping-peer 和 set-mode 支持唯一会话前缀、单条 /sessions/ 引用及 Markdown 引用，任务凭据限同组，52362335842 的 smoke 已验证前缀、歧义和组隔离。52363275957 的 smoke 已验证复制引用中的标题干扰、编码路径、重复编号与歧义拒绝。新增参数、歧义及权限错误退出码 2、模式应用失败退出码 4，保留非活动退出码 5，52363664368 的 smoke 已通过。新增 ping-peer --wake 唤醒非活动会话时，Hub 拒绝入队返回退出码 3，52372794916 的 smoke 已通过控制台与任务凭据两种入口，确认未入队。后续 npm 安装失败。52380906295 的 smoke 已验证帮助、选项前置、等号参数、搜索字面量及未知选项拒绝。

118 新增会话列表和详情的 lastNotify、blockedAck、notifyUpdatedAt，PUT /api/sessions/{id}/blocked-ack 仅可确认当前 Agent 结尾通知，要求 observedKey 为 notify:时间戳 和 1–500 字符原因。确认不更改工具审批、问答、未读和工作图状态。Flutter 会话列表增加提醒和确认原因。52384345835 的 smoke 和 Flutter 已验证通知显示、填写原因、跨空间拒绝、确认后隐藏与新通知替换。旧数据不回填，未支持无编号确认、待审批项单独隐藏或跨设备系统通知。

118 新增 POST /api/machines/{id}/restart-runner。只允许单槽前台显式声明外部监管的空闲 Runner，按实例编号签发 15 秒停止请求。Flutter 二次确认，进程退出后由外部服务重新拉起。52416933849 的冒烟已验证退出与替换实例保护，52417724560 的 Flutter 测试已通过二次确认，52418509357 的冒烟已通过 Supervisor 忙时拒绝、空闲正常退出、自动拉起及替换进程完成新任务。

119 新增 runner start 与 start-sync 的 --workspace-root，可重复指定并按原顺序去重。显式目录替代环境变量登记，首项为 default，后续为 root-2 等。Hub 仍只接收别名，无法按任意绝对路径启动。新增子命令帮助及 resume 未知参数拒绝。52408121526 的冒烟已通过前台启动、后台重启、目录列表和错误参数。

119 新增 auth status，仅显示本机配置的 Hub 来源和三类环境令牌是否存在，不发网络请求。connect 和 notify 在直连模式退出码为 1。Unix 新增 auth login 和 logout，控制台令牌以 0600 明文保存并限定 Hub 来源，不保存 Runner 和任务凭据。52432830906 的冒烟已通过伪终端隐藏输入、权限检查、同源使用和退出清除。Windows 新增按来源使用系统凭据管理器，52433839611 已通过随机条目写入、读取和删除。真实终端输入待验。

119 新增 display-links [self] 链接 [标题]，只允许持有当前运行任务凭据的调用，单轮最多 8 个 HTTP 或 HTTPS 链接，保存在 Hub。Flutter 打开前显示来源并要求确认。回环与客户端待验。doctor inline-media 通过任务接口只读检查链接授权和剩余数量，待验。未提供本机媒体发布监听器、图片视频发布和旧版 MCP。

119 usage 增加 ISO 日期、相对时长、毫秒时间戳、31 天窗口、文本工时报表与 hapi.activity.v1 JSON，默认文本，脚本请显式传 --json。未识别本机时 localMachineId 为 null。版本参数返回 FunFleet CLI 组件版本。Actions 52251892696 已通过重叠时间、参数和拒绝访问检查。旧 Hub 兼容和全部命令参数未验。52382920085 的 smoke 已验证 spawn-peer 选项顺序、等号参数、重复选项与任务限制退出码 2、创建冲突退出码 3。机器模式 spawn-peer 支持 --model、--effort、--session-type 和 --dir，目录仅接受 Runner 登记别名。任务内调用仍受同组与同工作区限制。机器模式新增 --wait 和 HAPI_WAIT_ACTIVE_SECS，默认 60 秒回读首条消息，超时退出码 4，保留原会话并输出编号。52391845448 的冒烟已通过参数验证、回读超时和创建请求不重复。Actions 52252502833 已验证参数拒绝和工作区选择，Actions 52252883696 已验证 CLI 创建工作树并保留原目录修改。

014 原生手动粘贴支持 hapicompanion://bind 与 HTTPS 网页配对格式。只预填 HTTPS 来源与不透明令牌，需核对后点击连接。Web 仅接受同源配对，片段优先，旧查询参数会在加载后清理，但仍可能进入服务器日志。Actions 52250115470 已通过 Web 端测试。新增 Android 和 iOS 主动扫码，只接受单个有效配对码。新增 HTTPS 令牌登录后在 Hub 设置手动显示本地生成的配对二维码，新生成码只含单次凭据，5 分钟失效，同空间新码替换旧码，重启清除。仅持有长期令牌者可生成。兑换后使用 4 小时会话，不能续签。旧链接可能含长期凭据，请勿分享。二维码显示 5 分钟后隐藏，初次读取失败后只向原 Hub 重试，52342272396 的 Flutter 测试已通过。Actions 52250114368 通过扫码前版本的移动构建，52250679967 的 Android 依赖下载被 Maven 限流，扫码版 Web 通过 52250681028。生成码时弹窗布局问题已修复，52251517542 已通过集成验证，52251516210 的 Android 调试构建与 iOS 无签名构建均已通过。单次配对码通过 Actions 52255287618 的集成检查，移动版 52255660931 已通过 Android 调试构建与 iOS 无签名构建。新增 funfleet://bind 系统唤起，仅接收单次码，核对来源后才能填入，仍需点击连接。构建通过 Actions 52268308391。Actions 52269106002 已验证 Android 模拟器冷启动及热启动分发，同次 iOS 模拟器未确认应用进程。Actions 52278852316 确认直接启动成功，配对链接冷启动 120 秒内未发现进程。Actions 52282643250 的截图确认系统等待用户允许打开 App，Actions 52288344037 已通过系统确认、冷启动地址核对和取消，热启动显示第二个地址，取消后弹窗仍可见，Actions 52291315022 第三次运行已验证 iOS 模拟器冷启动与同进程热启动分别展示不同的 Hub，两次取消均返回连接页。52378181851 已通过 Android 模拟器冷启动与同进程热启动核对不同地址、取消、拒绝相机权限和返回连接页。52383800222 的 Android 模拟器通过 HTTPS 兑换单次码、访问 Rust Hub 列表和拒绝重放。临时 CA 仅在另行构建的模拟器测试应用中受信任。52380986829 的 Intel 执行机完成 iOS 无签名构建后在模拟器验证步骤超时，后续 52388054583 已通过模拟器 HTTPS 兑换，真实扫码和真机绑定待验。

015 配置 FUNFLEET_PASSKEY_ORIGIN（准确的 HTTPS 来源，不带路径或末尾斜杠）后开放当前 Hub 域名的 WebAuthn 注册和登录。服务端保存 5 分钟单次挑战，按空间管理凭据，令牌变更后旧凭据不可登录。已接入 Flutter Web 同源注册、登录和删除。Actions 52240808585 已通过 Chromium 虚拟认证器，未覆盖官方共享 RP、跨域弹窗、原生系统登录或真机。新增可选同源弹窗注册和登录，PKCE 校验由发起标签页保留验证码，授权码 60 秒内单次使用，兑换前复查凭据。52411086560 已通过错误验证码、回调来源、重复兑换与撤销检查。注册公钥仅在兑换成功后才可登录，52412754742 的 Chromium 虚拟认证器已通过真实弹窗注册、登录、表单跳转与兑换前不可用检查。新增同源 30 天 passkeySession，仅保存摘要，令牌轮换、凭据删除、退出或到期后无法刷新。已签发的 JWT 仍受四小时有效期约束。Flutter 仅在页面内存保存刷新凭据，不跨浏览器重启恢复。新增 WebAuthn 请求 128 KiB 上限、拒绝重复来源头及登录配对响应禁止缓存。52397375907 的 Rust 单测与 Chromium 虚拟认证器已通过重复来源、分块超限和响应头检查。52398903671 已通过刷新签发的令牌最迟随原会话到期检查。Actions 52249452646 已通过虚拟认证器的刷新、过期与撤销验证。

032 仅手动触发 online.yml，在 GitHub Actions 使用 FUNFLEET_MODEL_URL 和密钥 FUNFLEET_MODEL_KEY。默认只查目录，在线验证在空 Git 目录从 Hub 发起任务，受限转发到指定供应商，每个 CLI 最多一次推理请求，仅检查随机短答。会产生费用。目录检查 52259198703 已通过，Actions 52259396480 中 Codex 通过线上随机短答与用量回传，Claude 和 Pi 使用 Haiku 收到 HTTP 502。52259909309 切换到 Sonnet 仍收到 HTTP 502。52260327327 使用 GPT 名称访问 Messages 入口返回 403。新增 responses 模式，仅在 Actions 内将 CLI 文本与线上 Responses 的实际结果和用量转换成 Messages 事件。[Actions 52260751512](https://github.com/farfarfun/funfleet-dev/actions/runs/52260751512) 验证 Claude Code 和 Pi 都通过线上随机短答及用量回传。032 按三种 CLI 在线文本调用通过，均使用网关的 gpt-5.6-luna。all 模式复用此路径，anthropic 模式独立检查原生 Messages 服务。未验证原生 Claude 模型、工具调用、增量流式或多轮线上续聊。

035 设置本机 FUNFLEET_RUNNER_TOKEN 与空间 FUNFLEET_TOKEN 后，funfleet resume 列出本机可恢复会话，指定 ID 可通过终端逐行发送。Hub 以 30 秒租约仲裁新输入，Flutter 可切回远程，已有任务继续。终端 /exit、Ctrl+C 或租约过期交回控制。Actions 52241034080 已验证切换流程，resume 新增 /allow KEY、/deny KEY、/answer KEY TEXT，只处理本会话运行中的请求。Hub 校验控制租约，错误键不发送。交互终端不传 ID 时可输入 /关键词 搜索并按编号选择。管道列表改为编号文本和退出码 1，原 JSON 行和退出码 0 请用 resume --json，52420250988 的冒烟已通过两种列表和伪终端接管。终端拒绝通过 Actions 52256331066，伪终端选择和控制交还通过 52256576992，Actions 52276126978 验证首轮未生成原生会话编号时接管、批准、拒绝、回答及交还。Actions 52276346477 冒烟检查验证后台任务唤醒与回复回执会话的终端回答。Actions 52277144944 验证真实 Codex CLI 流式输出期间本地接管、拒绝远程转向、交还后继续转向，以及 Claude Code 首题终端回答、次题远程回答。测试使用回环模型。原生 Agent TUI 和远程 Shell 尚未验证。

104 Unix 可在本地用 funfleet terminal 会话ID --share-tmux %面板编号 显式共享当前可见文本。需空间令牌及匹配机器的 Runner 令牌，空间内控制台可读，可能包含敏感信息。Ctrl+C 停止共享。Hub 仅在内存保留最新帧，6 秒无更新后拒绝读取。Actions 52241482647 已通过替身隔离和停止测试，Actions 52256010164 的 smoke 通过真实 tmux 当前屏幕、滚动历史隔离、中文刷新与异常退出后过期检查。新增上报可见面板行列数，旧协议可省略尺寸。52342272396 的 smoke 通过真实 tmux 80×10 至 92×12、非法尺寸拒绝、旧版兼容检查。52343510209 的 Flutter 测试通过行列数显示。新增 --color 显式共享前景色、背景色和粗体，Hub 检查色值及正文一致性，Flutter 只渲染文本样式。Actions 52371151768 的 smoke 和 Flutter 测试已通过真实 tmux 彩色中文、粗体、非法样式拒绝及界面显示。新增斜体、下划线、删除线及反色，纯文本与彩色模式均在发送前检查 SGR，遇到隐藏标记拒绝共享。旧 Hub 无法识别新增样式字段，建议同步升级。仅能检测 tmux 实际输出的标记，不能保证屏幕没有敏感数据。52396087950 的 Rust、冒烟与 Flutter 测试已验证样式解析、真实 tmux 斜体及下划线和界面显示，新增 Unix --allow-input 在独立终端显式授权 15 分钟，允许以本机用户权限执行命令。必须信任 Hub 与执行机，输入码仅供本人使用，不可记录日志。输入内容可能出现在面板、历史或进程参数中，禁止输入密码等敏感内容。文本限单行 1024 字节，回车单独发送。每次请求校验空间、临时码和一次性随机值。入队不保证已送达，网络中断时先核对屏幕。Flutter 仅在执行机已授权时显示输入区域。新增 funfleet terminal 会话ID --new-tmux --allow-input，显式从本机当前目录启动单独的 tmux 服务及 /bin/sh。仅传递有限环境变量，不隔离用户权限与磁盘。支持调整窗口及停止共享，停止专用终端会结束其中进程，现有面板仅断开。异常强杀 CLI 可能遗留 tmux 服务。52403873318 的冒烟已通过真实 tmux 中文输入、独立回车、防重放与同步面板拒绝。52404570732 的 Flutter 已通过只读回退、文字、按键和窗口调整。同轮冒烟已验证独立 tmux 服务、尺寸调整、Shell 不继承空间与执行机令牌、远程停止及撤下画面。新增本机接管、归档与解散分组时清除待发输入，交付前复查控制权，52405490473 冒烟已通过。新增每会话 4 个终端，默认编号 1 保留旧接口。52407840066 的冒烟及 Flutter 已验证编号切换、临时码隔离、多终端清理和第 2 个专用终端。新增手动开启的实体键盘输入，普通字符按帧合并，特殊键不排队，失焦、Esc 或失败时停止。52424792236 的 Flutter 已通过。交互终端新增最长 900 毫秒的输入等待，有效输入立即交付等待中的执行机，Flutter 发送后加快刷新，52431998335 已通过真实 tmux、单次交付及 Flutter 刷新。Windows、持续逐字符流和客户端直接创建终端未对齐。

095 job run 和 set 增加计数、倒计时，run 可显式 --wake-on-terminal 和 --wake-prompt。Hub 同事务登记一次唤醒，忙碌时不打断。Actions 52242022769 已验证基础计数、倒计时和唤醒。Actions 52242318451 验证 sleep 倒计时推断、重复完成防重和忙碌抑制。Flutter 会话列表新增进度条和超时提示，Actions 52243221001 通过。新增自动置顶三档（默认后台任务、含执行与排队、关闭），服务端分页前排序，Actions 52244244072 通过。Actions 52242376906 验证此前版本 Android debug 与 iOS 未签名构建，未验证真机。095、098 的 MCP session_job 仅管理本会话进度，支持 list、update、clear，拒绝 set、跨会话、未知字段和过期运行编号，Actions 52242970607 已通过。CLI job run --detach 可选 --detach-log 新文件，父进程等 Hub 登记成功才返回，命令执行结果另查 job list。Actions 52243543396 的 Linux smoke 覆盖后台登记与日志拒绝覆盖。桌面 Actions 52242380060 的 Windows 成功，macOS 15 排队取消，已切换 macOS 26 ARM64，Actions 52244589101 两平台通过。Linux job attach --pid 读取进程启动时间，检测退出后标记完成并说明退出码未知，Actions 52243919666 通过。Actions 52246022088 验证系统唤醒提示及终止时 Hub 离线、两次重启后单次投递。Windows 使用仅等待权限的进程句柄，macOS 核对进程启动时间。新增登记后启动前的双向确认。Actions 52247406599 通过 Windows x64 和 macOS ARM64 独立执行与进程监视，Actions 52246930491 通过父端取消与 30 秒真实心跳，迟到的登记请求与合并竞态未验证。

071 新增 Antigravity ACP elicitation/create 单选表单，按选项标题映射原值，支持 q1_other，拒绝重复选项、敏感标记及其他表单结构。Actions 52334530188 的 Antigravity 专项确认选择回传至 Gemini 回环模型。Actions 52335033796 的 OpenCode 2.6.7 专项通过单选回答。新增最多八题连续单选，先验证完整表单，跳过任一题即取消整份表单，Actions 52335761336 的 OpenCode 专项已验证两题回答全部到达模型。Flutter 按表单能力显示可选输入框、当前题号与取消提示，Actions 52336256667 的 Rust 和 Flutter 测试已验证固定选项、题号、自定义回答与整份取消。Actions 52335434346 全通过，真实 Codex 计划模式调用 request_user_input，Claude 单选、多选和补充文字、Antigravity 与 OpenCode 的 ACP 回答均回传回环模型。071 按交互式问答、跳过和续答通过。未验全部 Agent 的多选、真实在线模型及 ACP 自定义回答。Claude 多选题支持逐项勾选、补充文字和显式提交，按原始选项顺序以逗号加空格连接。Codex 和 Claude 均跳过敏感问题。Actions 52246350659 通过真实 Claude CLI 与回环模型问答。Codex 运行中异步问题支持去重、逐项回答、跳过及继续输出，Actions 52247384898 的 Linux 冒烟测试通过。轮次成功结束后保留未回答问题，使用新编号，明确确认后在原会话排队，Actions 52248165546 通过重启恢复、拒绝旧页面与重复提交。新增 Codex 恢复时与本轮原生回复同步，仅回传问题标识，成功结束后按同一会话和原生编号撤下旧问题。运行中暂时隐藏并拒绝旧轮次问题，乱序原生事件和恢复后拒绝旧问题已通过 Actions 52271736148，其他 Agent 尚未验证。

053、118 新增 Pi、Claude 共享目录的会话选择，默认关闭。仅支持单层可信 JSONL 目录，校验原始工作区与会话编号，跳过无法解析或不完整的记录。Actions 52298887739 已验证 Pi、Claude 的列表、工作区隔离、忽略符号链接、跨 CLI 去重、Flutter 选择及真实 CLI 续聊。新增 Codex 的 /api/codex/sessions 和 /api/codex/sync-session，仅同步文字，重复编号只处理一次，Actions 52300552646 已通过真实 Codex 的选择、跨工作区拒绝、重复同步与 Flutter 验证。Unix 共享目录增加打开文件时拒绝符号链接和多硬链接，52348064507 已通过真实 Pi 和 Claude 历史记录验证。未验证原生分支合并、Cursor 历史与完整桌面接口。

025 Actions 52306806151 的 Cursor 2026.12.23-045d656 专项步骤已验证 agent --model auto acp 未登录时拒绝任务且不能恢复。登录和模型续聊按用户要求保留待验证。

027 Actions 52304110899 中 GitHub Copilot 1.0.129 使用自定义 Anthropic 回环服务，通过两轮真实 ACP、带供应商名称的模型选择与历史恢复。GitHub 托管模型和账户未验证。Actions 52305587372 的 026 Grok Build 1.0.116 和 028 Kimi Code 2.11.1 专项检查均已通过真实 CLI 两轮回环验证。新 Kimi Code 使用 ~/.kimi-code/config.toml，旧 Python 版本的认证失败用例单独保留。两者的厂商账户、在线服务和工具权限均未验证。031 Actions 52306252710 的 Antigravity CLI 1.6.4 专项步骤通过自定义 Gemini 回环模型的两轮恢复，Google 在线账户和配额未验证。

030 Runner 新增 ACP session/resume，保留 session/load 兼容。Actions 52303056007 首次恢复缺少上一轮回复。Runner 在支持时显式调用 session/close 完成持久化后，Actions 52303869396 的专项步骤已通过 DeepSeek Harness 0.4.0-rc.1 只读模式真实 CLI 两轮回环验证，确认第二轮模型收到第一轮回答。未验证线上计费、写操作与其他版本。

## 差距与验收条件

| 范围 | 已有实现 | 未验证或缺失的验收项 |
| --- | --- | --- |
| Hub 与 Runner | 独立令牌、机器心跳、工作区别名白名单、每机 1 至 4 个执行槽位、服务控制 | 真实多机长期断网、跨版本升级、负载分配 |
| Agent | Codex exec 和只读 app-server、Claude Code 双向控制、Pi RPC、按原生 ID 续聊 | 线上多轮续聊、真实工具审批、模型故障恢复与全部权限模式 |
| 更多 Agent | OpenCode CLI 已接入回环模型，Kimi 1.51.0 验证 OAuth 拒绝，ACP 替身覆盖逐次审批与单轮拒绝 | Cursor 授权后完整运行，Antigravity、Grok Build、Kimi、Copilot 与 DeepSeek Harness 在线验证 |
| 会话列表 | 项目与父子分组、归档和恢复、筛选、全文搜索、批量已读、离线回执重试 | 跨页分组、匹配定位、真实设备间同步 |
| 会话历史 | 按轮次保存、双向分页、Codex／Claude／Pi 文本导入和去重、桌面只读列表、跨机文本交接 | 原生分支回退、完整历史与文件迁移、桌面双向接管 |
| 消息 | 排队、定时、取消、Codex 转向、ACP 审批、交互问答、工具状态、SSE 刷新通知 | 跨 Agent 转向、逐事件重放、复杂工具结果、原生历史中的回答同步 |
| 输入与展示 | 会话和文件引用、精简视图、Markdown、数学公式、模型选择、快速模式、上下文估算、快捷键、项目命令、附件重排、受限内联 PNG | 完整推理强度、更多命令与技能来源、大文件上传、真机交互 |
| 项目与协作 | 多工作区、只读 Git、隔离工作树、同组消息、任务图、带附件草稿、终端控制、tmux 默认只读共享与显式授权输入 | 跨项目 Git 查看、多终端及实时字符流、草稿附件清理、长时间跨机协作 |
| 身份与安全 | JWT、机器令牌、空间隔离、单次配对码、Passkey 虚拟认证器、Cloudflare Access 回环验证、GitHub 凭据加密 | 真实身份提供方、跨站登录、生产租户隔离审计 |
| 客户端 | Flutter Web、PWA 分享、iOS 无签名与 Android 调试构建、网页听写与通知、Telegram 签名检查 | 真机安装、系统级分享与唤起、后台推送、真实 Telegram 客户端、语音助手 |
| 运维与协议 | Linux x64、macOS ARM64、Windows x64 和 Web 构件、活动报表、用量与存储、Hub 设置、Runner 诊断 | CLI 完整兼容、无人值守后台升级、隧道与远程部署、存储清理、账户配额、完整 REST 契约、签名发行 |

## 使用限制

升级前停止 Hub 并备份 funfleet.sqlite。首次启动会在事务中升级表结构。旧任务仍可阅读，缺少原生会话 ID 的记录不能续聊。每个机器令牌只绑定一组可信工作区，勿在其他目录复用。Agent 会在执行机保存原生会话，Hub 保存明文提示和输出。保持受限工具配置，勿把工作目录当作沙箱。

控制台收到变更通知后刷新，断线时每 3 秒轮询，Runner 约每 2 秒轮询。停止请求在 Runner 下一次成功轮询时生效，无法撤销已发生的操作，断线或子进程存活时不能保证立即终止。每轮最长 300 秒，Codex app-server 进程输出上限 8 MiB，其他 Agent 单路上限 1 MiB，回传正文上限 192 KiB。队列超过可执行时间 10 分钟会中断。

## 逐项进度

首版清单共 119 项，已通过 99 项，部分完成 20 项，未完成 0 项。按条目计算通过率 83.2%。

通过表示对应条目有 Actions 证据，测试替身的范围在条目或上方证据中限定。部分表示已有代码或局部验证，未完成表示没有可用实现。编号按此版固定，新增验收项追加。条目按功能计数，未按开发工时加权。这份清单不代表上游公布的完整功能数量。

| 类别 | 总项 | 通过 | 部分 | 未完成 |
| --- | ---: | ---: | ---: | ---: |
| 构建与交付 | 8 | 7 | 1 | 0 |
| 身份与机器 | 12 | 10 | 2 | 0 |
| Agent 交互 | 16 | 14 | 2 | 0 |
| 会话组织与历史 | 20 | 18 | 2 | 0 |
| 任务与事件 | 17 | 16 | 1 | 0 |
| 输入与内容 | 14 | 14 | 0 | 0 |
| CLI 与协作 | 11 | 11 | 0 | 0 |
| 项目与文件 | 6 | 4 | 2 | 0 |
| 平台与通知 | 8 | 2 | 6 | 0 |
| 运维与契约 | 7 | 3 | 4 | 0 |

### 仍需完成的验收

优先保证 codex-cli 的启动、续聊、工具审批、消息和任务控制，Codex Desktop 共享等扩展能力后续处理。以下只列 HAPI v0.37.5 的部分完成项。代码已实现但没有足够验证的功能也列在这里。

| 功能与编号 | 剩余工作 |
| --- | --- |
| 远程部署 008 | 公共中继、真实公网 DNS、长连接与密钥轮换 |
| Passkey 015 | 共享 RP、跨域弹窗、原生系统和真机登录 |
| Cloudflare Access 016 | 真实边缘登录、在线密钥轮换、原生接入 |
| Cursor 025 | 按用户要求暂缓登录后的两轮会话验证 |
| Agent 特有模式 036 | 运行中选项变更、更多厂商模式及旧版本兼容 |
| Codex Desktop 054 | 双向操作、自动接管、桌面 GUI 同步 |
| 跨机器迁移 056 | 原生历史、回复内嵌图片和项目文件 |
| Agent 审批 072 | 厂商真实权限组合、工具审批和拒绝策略 |
| GitHub 凭据 103 | 真实账号和仓库权限、长时间自动复查、移动端 |
| 远程终端 104 | Windows、持续逐字符输入、客户端直接创建 |
| iOS 107 | 真机、签名、系统推送和实站登录 |
| Android 108 | 真机、第三方应用分享、签名 |
| 原生 companion 109 | 系统推送 SDK、FCM 和 APNs 的实际投递、原生操作 |
| Telegram 110 | 真实注册、客户端交互、外网投递、会话直达 |
| 推送 111 | 关闭网页后投递、跨设备与真机点击 |
| 语音 112 | 语音助手、原生离线听写、iOS 录音、真实转写服务 |
| Hub 设置 113 | Cursor 临时模型错误自动处理和设置兼容性 |
| 配额 115 | 自定义模板、更多提供商、真实订阅账户 |
| REST 118 | 共享 Codex 操作、Agent 专用接口、消息游标与自定义配额契约 |
| CLI 119 | 参数和退出码差异、Windows 交互登录验证 |

### 构建与交付

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 001 | Linux x64 构建及构件下载入口 | 通过 |
| 002 | Flutter Web 发布构件 | 通过 |
| 003 | Rust 工作区测试和格式检查 | 通过 |
| 004 | Flutter 静态分析和交互测试 | 通过 |
| 005 | 历史 SQLite 表升级并保留旧记录 | 通过 |
| 006 | 原生 macOS 和 Windows 发行 | 通过 |
| 007 | 自动安装和升级 | 通过 |
| 008 | 远程部署与中继隧道 | 部分 |

### 身份与机器

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 009 | 控制台令牌认证与 Runner 越权拒绝 | 通过 |
| 010 | 按机器凭据隔离任务 | 通过 |
| 011 | 机器上线和 Agent 发现 | 通过 |
| 012 | 心跳离线及恢复 | 通过 |
| 013 | 多命名空间数据隔离 | 通过 |
| 014 | 设备配对与绑定 | 通过 |
| 015 | Passkey | 部分 |
| 016 | Cloudflare Access | 部分 |
| 017 | 所有者与成员权限 | 通过 |
| 018 | Runner 服务管理及诊断 | 通过 |
| 019 | 多工作目录选择 | 通过 |
| 020 | 同机并行会话 | 通过 |

### Agent 交互

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 021 | Codex CLI 两轮上下文 | 通过 |
| 022 | Claude Code CLI 两轮上下文 | 通过 |
| 023 | Pi RPC 两轮上下文 | 通过 |
| 024 | ACP 标准协议新建和恢复（替身） | 通过 |
| 025 | Cursor Agent 实际接入 | 部分 |
| 026 | Grok Build 实际接入 | 通过 |
| 027 | GitHub Copilot 实际接入 | 通过 |
| 028 | Kimi 实际接入 | 通过 |
| 029 | OpenCode 实际接入 | 通过 |
| 030 | DeepSeek Harness 实际接入 | 通过 |
| 031 | Antigravity 实际接入 | 通过 |
| 032 | 三种已测 CLI 的在线模型验证 | 通过 |
| 033 | Codex app-server 双向交互 | 通过 |
| 034 | Claude Code 双向控制 | 通过 |
| 035 | 本地终端与远程接管 | 通过 |
| 036 | Agent 特有模式与向后兼容 | 部分 |

### 会话组织与历史

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 037 | 创建和幂等重试 | 通过 |
| 038 | 续聊和历史读取 | 通过 |
| 039 | 跨机器续聊拒绝 | 通过 |
| 040 | 改名 | 通过 |
| 041 | 置顶 | 通过 |
| 042 | 标题搜索 | 通过 |
| 043 | 消息与 ID 搜索 | 通过 |
| 044 | 归档和恢复 | 通过 |
| 045 | 删除归档会话与保护未归档会话 | 通过 |
| 046 | 标为已读及未读筛选 | 通过 |
| 047 | 活跃筛选与显示偏好 | 通过 |
| 048 | 会话列表分页 | 通过 |
| 049 | 消息历史翻页 | 通过 |
| 050 | 自动已读与设备回执 | 通过 |
| 051 | 按机器与项目分组 | 通过 |
| 052 | 父子会话分组与解散 | 通过 |
| 053 | 本地历史导入和去重 | 通过 |
| 054 | Codex Desktop 共享 | 部分 |
| 055 | 分支与回退 | 通过 |
| 056 | 跨机器迁移 | 部分 |

### 任务与事件

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 057 | 按机器领取排队任务 | 通过 |
| 058 | 运行中阶段输出 | 通过 |
| 059 | 取消运行中和排队中的任务 | 通过 |
| 060 | 延迟任务到期前不分发 | 通过 |
| 061 | 定时到点投递 | 通过 |
| 062 | 长任务超时和离线补偿 | 通过 |
| 063 | SSE 初始通知与变更通知 | 通过 |
| 064 | Web 重连及轮询回退 | 通过 |
| 065 | SSE 断点重放 | 通过 |
| 066 | 增量文本实时展示 | 通过 |
| 067 | 排队编辑和重排 | 通过 |
| 068 | 运行中转向 | 通过 |
| 069 | ACP 仅允许一次或拒绝（替身） | 通过 |
| 070 | 阻止错误审批请求和 Runner 自批 | 通过 |
| 071 | 交互式问答 | 通过 |
| 072 | 其他 Agent 的审批和策略 | 部分 |
| 073 | 工具调用详情与进度 | 通过 |

### 输入与内容

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 074 | Web 选择历史会话并发送 | 通过 |
| 075 | Web 独立新会话发送 | 通过 |
| 076 | CLI 模型和推理强度参数传递 | 通过 |
| 077 | Web 模型与推理强度设置 | 通过 |
| 078 | 动态发现模型和快速模式 | 通过 |
| 079 | 附件上传与发送 | 通过 |
| 080 | 生成图片展示 | 通过 |
| 081 | Markdown 与代码块 | 通过 |
| 082 | 数学公式 | 通过 |
| 083 | 斜杠命令和技能提示 | 通过 |
| 084 | 会话与文件引用 | 通过 |
| 085 | 键盘快捷键 | 通过 |
| 086 | 上下文与生成速率 | 通过 |
| 087 | 精简视图 | 通过 |

### CLI 与协作

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 088 | spawn-peer 创建并投递首条消息 | 通过 |
| 089 | inspect-peer 查看历史 | 通过 |
| 090 | search-peers 标题查找 | 通过 |
| 091 | ping-peer 唤醒并排队发送 | 通过 |
| 092 | ping-peer 列表与过滤 | 通过 |
| 093 | 文件和标准输入消息 | 通过 |
| 094 | 会话间受限身份与自动关联 | 通过 |
| 095 | 会话后台 job | 通过 |
| 096 | 任务关系图 | 通过 |
| 097 | 草稿清单 | 通过 |
| 098 | MCP 集成 | 通过 |

### 项目与文件

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 099 | Git 状态 | 通过 |
| 100 | Git 差异 | 通过 |
| 101 | 文件浏览与搜索 | 通过 |
| 102 | worktree | 通过 |
| 103 | GitHub 凭据管理 | 部分 |
| 104 | 远程终端 | 部分 |

### 平台与通知

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 105 | Web 窄屏布局 | 通过 |
| 106 | PWA 安装和分享 | 通过 |
| 107 | iOS 客户端 | 部分 |
| 108 | Android 客户端 | 部分 |
| 109 | 原生 companion | 部分 |
| 110 | Telegram | 部分 |
| 111 | 推送通知 | 部分 |
| 112 | 语音助手及听写 | 部分 |

### 运维与契约

| 编号 | 验收项 | 状态 |
| --- | --- | --- |
| 113 | Hub 设置界面 | 部分 |
| 114 | 存储统计及管理 | 通过 |
| 115 | 用量和配额 | 部分 |
| 116 | 活动记录 | 通过 |
| 117 | 健康检查 | 通过 |
| 118 | REST 契约兼容 | 部分 |
| 119 | CLI 参数和错误码兼容 | 部分 |
