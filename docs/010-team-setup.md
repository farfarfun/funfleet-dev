# 010 · 单 Hub 团队版配置与试用

[开发计划](project/project-governance/001-overview.md) · [逐项证据](project/project-governance/011-team-evidence.md) · [渠道](008-channels-integration.md) · [灾备](009-team-operations.md)

本页适用于 `development/team-collaboration` 的 Linux x64 构件。正式版 v0.1.0 和当前 FunDeploy 安装项仍为个人版。团队功能默认关闭。真实 Casdoor、模型和渠道尚未联调，先使用受限测试域名、独立服务账号和非生产数据。

## 取得团队试用包

1. 在[同版候选工作流](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179)的构件列表中选择 `funfleet-release-9fe461e9b92631bf6ea0ba05b71f301c5cf37f60`。这个临时构件按工作流设置保留 30 天。若已过期，需从已复验的工作区重新生成并核对新的校验值。
2. 在受限环境解开 Actions 外层归档，核对[同版记录](project/project-governance/011-team-evidence.md#版本与作业)中的 SHA-256。Hub 只需要 `funfleet-linux-x64.tar.gz`，在新的私有目录解开后应有 `funfleet`、`web/` 和 `artifacts.json`。确认清单中的 `workspace`、`run` 及各组件提交与验收记录一致。解压目录内启动时用 `./funfleet hub`。
3. 仅专用执行机需要同版离线镜像。含镜像的 ZIP 留在临时构件内，Hub 无需装载。代理样例与恢复工具分别取自同一工作区提交的 [team-limits.conf](../scripts/team-limits.conf)、[team-proxy.conf](../scripts/team-proxy.conf) 和 [team_recovery.py](../scripts/team_recovery.py)。

## 准备一个站点

使用同一工作区提交的 Web 目录和 Linux 二进制，保留 `web/channels/`。只在 GitHub Actions 编译和打包。Hub 在受限工作目录运行，数据库与 `web/` 平级。数据目录建议 `0700`，团队库 `funfleet.team.sqlite` 使用 `0600`。数据库、密钥、运行日志和备份均放在静态目录外。首次启用前按[迁移与回退契约](project/project-governance/010-team-contract.md)备份已有数据。

假设域名为 `fleet.example.com`，以下值只作示例。由服务管理器注入环境变量，密钥仅对应服务可读，命令行和前端均不带密钥。

| Hub 配置 | 设置与约束 |
| --- | --- |
| `FUNFLEET_PORT` | 设为 `8820`，Hub 仅监听 `127.0.0.1`。原程序未指定端口时为 7310 |
| `FUNFLEET_TOKEN` | 旧控制台独占的随机凭据，至少 32 字符。不提供给团队用户 |
| `FUNFLEET_RUNNERS` | 兼容层必填的非空 JSON 对象，键为旧机器名，值为独立随机凭据，每个至少 32 字符。新站点可保留一项不分发的旧机器配置，无需启动旧 Runner |
| `FUNFLEET_TEAM_ORIGIN` | 精确的 `https://fleet.example.com`，不含末尾斜线、路径或参数。未配置时不启动团队 API、调度和渠道 |
| `FUNFLEET_OIDC_ISSUER` | 默认且正式构建仅允许 `https://id.farfarfun.com` |
| `FUNFLEET_OIDC_CLIENT_ID`、`FUNFLEET_OIDC_CLIENT_SECRET` | 独立 Casdoor 机密客户端。密钥至少 16 字符，使用单独的测试应用 |
| `FUNFLEET_TEAM_BOOTSTRAP` | 仅首次安装使用的独立随机认领码，至少 32 字符。首位所有者登录后移除并重启，再继续邀请 |
| `FUNFLEET_TEAM_LEGACY_GRANTS` | 可选的旧历史核准清单，默认没有任何授权。格式见下文 |
| `FUNFLEET_TEAM_MODEL_URL`、`FUNFLEET_TEAM_MODEL_KEY` | 讨论专用的 HTTPS Responses 服务地址和密钥，路径以 `/responses` 结尾。未配置时可先验证真人聊天 |
| `FUNFLEET_TEAM_MODEL`、`FUNFLEET_TEAM_MODELS` | 默认模型为 `gpt-5.4`，以逗号分隔可用模型 ID。未设清单时只允许默认模型。讨论与任务均检查清单 |
| `FUNFLEET_CHANNELS` | 默认不配置。平台认证、应用字段、回调地址及独立凭据见[渠道接入](008-channels-integration.md) |

1. 在 Casdoor 注册精确回调 `https://fleet.example.com/api/v2/auth/oidc/callback`。启用授权码、PKCE S256、`openid profile`、RS256 和客户端 Basic 认证。若应用支持后通道退出，登记 `https://fleet.example.com/api/v2/auth/oidc/backchannel-logout`。确认实际令牌中的签发者、单一受众、`sub` 与 UserInfo 一致。首轮测试需验证禁用和登出传播。
2. 在数据目录以专用账号启动 `funfleet hub`。保持单个写入进程。用受限 TLS 站点服务已安装的 `web/`，先在 Nginx `http` 中引入一次 [team-limits.conf](../scripts/team-limits.conf)，再在该站点的 `server` 内、其他正则路由之前引入 [team-proxy.conf](../scripts/team-proxy.conf)。保留用于静态目录的普通 `location /`。不要另设会绕过白名单的 `/api` 前缀代理。静态服务应包含 JS、Wasm 和字体 MIME 类型。
3. 配置域名和 SNI 校验、证书、访问来源限制、速率限制及日志脱敏。样例包括路径白名单和[基于客户端地址的初始限流](007-deployment.md#入口限流)。SSE 禁用代理缓冲，Hub 自行验证 Origin 和身份。代理只开放团队路径、团队 Runner 以及 Telegram、钉钉回调。旧控制台、旧写入和旧 Runner API 不向公网开放。未启用的平台也可在入口直接关闭其回调。
4. 核对 `/api/v2/capabilities` 返回 `team=true` 和准确的 `origin`，未登录请求 `/api/v2/me` 得到 401，公网 `/api/v1/fleet` 和 `/api/v2/writes` 得到 404。`/?team=1` 打开团队入口。首次选择「首次部署，认领管理员」，填写认领码，完成 Casdoor 登录。切勿把认领码拼入 URL。

正式构建拒绝以 `FUNFLEET_TEAM_TEST` 开启回环 HTTP 登录。测试用身份、Git 对象、模型和渠道地址只用于 Actions 的隔离环境。候选包的受限 HTTPS 检查只生成授权地址并模拟取消，不访问真实签发者。

## 从邀请到讨论

- 账号以 `(issuer, sub)` 区分。默认空间所有者通过「我的账号」生成邀请。项目可单独邀请。每份邀请允许 1–20 次，默认一次，期限 60–86,400 秒，默认一小时。邀请与设备凭据通过私密渠道传递。用户可从个人设备列表注销本机或全部设备。
- 浏览器使用 `Secure`、`HttpOnly`、`SameSite=Lax` 的主机 Cookie。会话最长 15 分钟，受上游有效期限制。关键操作要求最近 5 分钟认证。Hub 仅在内存保留上游凭据，重启后敏感操作需要重新登录。收到停用或有效退出事件后，Hub 撤销相应会话。上游不能发送事件时，普通读取最迟到会话到期，实际平台时延待测。
- 项目可以独立于 Agent 创建。项目所有者可转移所有权，管理员在可授予范围内增加成员和资源，开发者处理任务，只读成员看不到机器目录和内部执行资料。项目成员仍需被加入相应群。退群后重新入群按新的历史起点读取。
- 在「AI 与技能」创建职业模板、技能和独立 Agent。技能可手写、从本地 `SKILL.md` 或公开 GitHub 仓库的固定提交导入。仅加载审核发布的版本，每个角色最多绑定 16 个技能。同一模板的 Agent 分别保存身份和记忆。空间技能限本空间，项目技能要求所有受众具有内部权限且关闭渠道外发。个人角色只用于本人的专属单聊。
- 在项目或空间的 Agent、职业模板、技能详情页，所有者可选择「转移所有权」。转交前请核对接收人的用户 ID 和当前版本。距上次认证超过 5 分钟时需要重新登录。接收人须在相同范围内有创建权限。个人范围的角色、模板与技能不可转交。转交保留 ID 与版本，不会自动发布技能。原所有者如果没有审核权限，将无法继续查看未发布的草稿。
- Agent 所有者可调整个人、项目或空间范围。先关闭该角色的单聊并让它退出所有群。离开项目专属范围还须原项目管理员或所有者权限。变更前解除不兼容的职业模板和技能，逐项检查当前人格、行为规则和文字，确认目标受众。新范围可看当前版本，原 ID 不变。旧版本和原有记忆转为隔离存档，不能从界面恢复或回退，即使切回原范围也不会重新启用。移除模板绑定不会自动清除已写入的人格或规则。
- 群主选择按提及、主持人邀请或主动参与，并明确允许模型处理。以成员 ID 识别同名角色。每个话题至多一个活动讨论，最多 6 次调用、120 秒、12,000 个 Token，每次输出上限 512。普通跟帖不改变已开始的讨论。显式插话只送到后续步骤，可停止并重新发起。
- 记忆分自我、用户、项目、群、会话、任务六类。关键字检索先过滤范围。更正和遗忘会使相关的助手回答失效，真人独立发布的文字仍保留。已经发送到其他平台或模型服务的内容无法保证从对方删除。

### 导出选中的聊天正文

在一条消息的操作菜单选择「导出所选消息」，选择当前已加载的 1–32 条正文并确认下载 JSON。需要最近 5 分钟内完成认证的非访客网页会话。项目群另需内部成员权限。文件只含群 ID、导出时间、所选正文及其序号、版本、时间和署名，不包含附件、任务卡或被引用消息的原文。已下载的副本无法远程撤回，请按所在项目的数据保管要求处理。

服务端用当前入群代次、逐条版本和读取权限核准一次请求。消息被改动、撤回、来自其他群或早于入群起点时整批失败。重新登录、刷新并核对内容后再选择。渠道设备和个人版凭据不能调用团队导出接口。

## 独立执行机

没有执行需求时，省略这一节和全部 Runner 凭据。执行需要可信的专用 Linux 环境。一个资源对应一台已登记的机器和一个绝对 Git 根目录。不同项目分别使用隔离的系统账号、工作树和运行环境，不能依赖机器标识隔离主机权限。不要让普通群成员操作 Docker 守护进程。

1. 项目所有者或管理员在项目详情登记机器、根目录和允许的动作。资源令牌只返回一次，单独保存。一个项目可登记多台机器。更换机器、令牌或工作树时先撤销原资源，核对所有在途任务，再登记新资源。
2. 只在专用执行机上导入离线 Codex 镜像。按[同版记录](project/project-governance/011-team-evidence.md#版本与作业)核验 `funfleet-linux-x64-bundle.zip`，解压到全新的私有目录 `$bundle`。确认 `/usr/bin/docker` 连接本机默认服务，使用执行机账号运行 `python3 -B "$bundle/release_install.py" "$bundle" 9fe461e9b92631bf6ea0ba05b71f301c5cf37f60 --load-write-image`。使用 Python 3.11 或更高版本。脚本校验提交、文件摘要、平台和各文件系统层后返回本机镜像 ID。不同 Docker 存储方式可能产生不同 ID。使用本机输出，不要照抄构建机 ID。失败时不启动团队 Runner，镜像探测不会自动拉取。
3. 在独立服务环境设置下表变量。不要注入个人令牌、旧 Runner、OIDC 或管理员认领凭据。以登记根目录为参数运行 `funfleet runner team /srv/repo`。执行机主动连接同一 HTTPS Hub，无需额外公网入站端口。

| 执行机配置 | 设置与约束 |
| --- | --- |
| `FUNFLEET_URL` | 与 `FUNFLEET_TEAM_ORIGIN` 完全一致的 HTTPS 来源 |
| `FUNFLEET_TEAM_MACHINE`、`FUNFLEET_TEAM_RUNNER_TOKEN` | 登记机器名和仅该资源可用的 64 位十六进制字符串 |
| `FUNFLEET_WRITES=1`、`FUNFLEET_PROJECT=1` | 使用隔离执行环境，具体动作还受资源和每次审批限制 |
| `FUNFLEET_WRITE_ROOT` | 初次使用为空的专用目录，属服务账号、权限 `0700`、绝对路径不超过 57 字节，不含逗号或冒号。与工作树互不包含，绑定后不得给另一资源复用 |
| `FUNFLEET_WRITE_IMAGE` | 精确的 `sha256:` 加 64 位小写十六进制本地镜像 ID |
| `FUNFLEET_WRITE_MODEL_URL`、`FUNFLEET_WRITE_MODEL_KEY` | 执行专用的 HTTPS 服务地址，路径以 `/v1/responses` 结尾。独立凭据由宿主代理持有，容器只可通过专用套接字发起一次获批请求 |

## 从消息到受审阅的摘要

1. 在允许模型处理的项目群选择 1–32 条可见消息，点「生成任务建议」。执行角色须在群内，接收任务卡的群须属于同一项目。选择资源、相对路径、只读评审或生成修改差异、操作说明与 1–300 秒预算。
2. 常驻技能自动加载，按需技能匹配操作说明，手动技能由用户指定。核对角色、模型、技能版本、来源、实际加载项和委托范围。预览保留五分钟。只有「确认创建任务」才创建任务。重复确认返回同一任务。聊天里的「同意」不会派发。
3. Runner 只接受 Git HEAD 已跟踪的单个 UTF-8 文本文件，不超过 32 KiB。路径不可穿越目录、包含隐藏段或经过软硬链接。扩展名限 `rs dart py ts js go java c cpp h md txt`。支持本地未提交内容，审批会显示是否已修改。不要选择含凭据和未获准材料的文件。
4. 领取后由原委托人核对 HEAD、文件摘要、是否有未提交内容、路径、提供方、模型和所选技能，再批准一次。审批至多有效 120 秒，且不能超过任务期限。审批过期、权限或文件变化须重新预览。模型只接收获准的文件、消息、操作说明、角色和技能。只读返回评审，写入返回隔离副本的差异，原仓库不自动修改。
5. 取消或撤权后停止后续步骤。心跳失联 30 秒或 Hub 重启时，已领取且结果未知的任务占住资源。核实容器已停止、服务调用记录和私有目录后，由委托人或项目所有者手工核对为失败或取消。无群权限的项目所有者只能看到核对所需的最少字段。不要凭超时猜测是否执行成功。
6. 委托人选择「审阅并发布摘要」，填写获准公开的文字并核对接收群、成员和外发设置。预览有效 180 秒。目标或来源变化会阻止使用旧预览。只发布确认的文字，渠道投递失败在渠道页处理，无需重做任务。

## 旧历史与回退

团队库首次由本版打开时在一个事务中升级为 SQLite `user_version=2`，旧团队 Hub 不能读取已升级的库。升级前使用同版恢复工具保全旧库。现有的首版团队库可读入新程序，不允许把结构版本手改回 1。团队库升级不改变个人版的库结构。

默认团队用户不能读取旧会话。仅在明确核实主体、空间、命名空间、线程和可见最后一轮后，为该用户设置 `FUNFLEET_TEAM_LEGACY_GRANTS`。示例中的标识必须替换成已复核的真实记录。

```json
[{
  "issuer": "https://id.farfarfun.com",
  "subject": "verified-subject",
  "space": "default",
  "namespace": "default",
  "thread": "approved-thread-id",
  "last": "approved-last-turn-id"
}]
```

用户经独立登录和认领后只可查看获准边界内的已结束轮次。单线程至多 500 轮、正文合计 2 MiB。历史保留在原库，不迁移共享凭据，不授予续聊、附件或执行权限。撤销清单并重启后，已认领者也不能继续访问。主体归属有冲突时不授权。

需要回退时先关闭入口、渠道和 Runner，核对未决任务与投递，停止 Hub，分别保全当前团队库、旧库和执行机私有目录。按[备份与恢复手册](009-team-operations.md)在全新隔离目录验证。关闭团队配置恢复个人版前先撤下团队公网入口，避免把个人控制台暴露给多用户。回退程序时保留团队库，不将团队表覆盖到旧库。
