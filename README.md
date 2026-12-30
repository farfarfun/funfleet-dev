# FunFleet

FunFleet 是面向多台开发机的 Agent 会话控制台。此工作区固定 Rust 与 Flutter 各组件版本，统一运行 GitHub Actions 集成验证。开发分支以一人团队为起点，添加成员沿用同一个工作区。[v0.2.0 正式版](https://github.com/farfarfun/funfleet/releases/tag/v0.2.0) 提供 Linux x64、macOS Apple Silicon 和 Intel 轻量包和校验清单。Hub 和 Web 共用一个回环端口，手动指定 `FUNFLEET_PORT=8820` 即可与 FunDeploy 的默认端口一致。

[安装与恢复](docs/project/project-governance/008-release.md) · [发布记录与摘要](docs/project/project-governance/013-release.md) · [验收状态与未验证项](docs/001-overview.md)

开发分支的 [统一登录和工作区](docs/007-deployment.md#默认工作区与登录) 使用稳定的内部用户 ID。启用 Casdoor 唯一入口后，登录、会话和成员管理共用同一个浏览器会话。下方正式版安装说明保留原有参数。

## 团队协作受限试用

[v0.2.0 正式版](https://github.com/farfarfun/funfleet/releases/tag/v0.2.0)包含 Casdoor 受邀账号、项目、独立 Agent、Skill、多人群聊和受审批的执行任务。真人和 Agent 共用 FunFleet 群。微信小程序、钉钉工作台、Telegram 和 Web 可以作为同一群的不同入口。角色可跨项目复用，每个项目独立限制技能和操作。含访客的群使用单独审核的访客说明。

正式版 v0.2.0 的团队功能默认关闭。请使用独立的受限测试站点，升级团队库前先做备份。真实统一登录、团队模型、三种 IM 测试应用和手机真机仍待联调。FunDeploy 安装项仍按个人模式配置。下载前请核对[被测版本、摘要与限制](docs/project/project-governance/013-release.md)。下方的共享令牌和个人机器配置只适用于可信个人环境。

[启用单 Hub 和 Casdoor](docs/010-team-setup.md) · [渠道配对与投递](docs/008-channels-integration.md) · [团队库备份和恢复](docs/009-team-operations.md)

## 在本机试用调试构件

从 [Actions](https://github.com/farfarfun/funfleet-dev/actions/workflows/candidate.yml) 的同一次成功运行下载 Linux x64 和 Web 构件。将前者解压至空目录、后者解压至该目录的 web/，确认 web/index.html 存在。不要在 web/ 内放入私有文件。仅在可信环境使用。

    chmod +x funfleet
    umask 077
    export FUNFLEET_TOKEN=$(openssl rand -hex 32)
    export FUNFLEET_RUNNER_TOKEN=$(openssl rand -hex 32)
    export FUNFLEET_RUNNERS="{\"alpha\":\"$FUNFLEET_RUNNER_TOKEN\"}"
    ./funfleet hub

先在安全位置保存这两个随机令牌。浏览器访问 http://127.0.0.1:7310 并使用 FUNFLEET_TOKEN 登录。另开终端，只设置对应机器的 FUNFLEET_RUNNER_TOKEN，确保已登录的 codex、claude 或 pi 在 PATH 中。

    ./funfleet runner start /path/to/trusted/git/repository

每台机器使用不同的随机令牌，在 Hub 的 FUNFLEET_RUNNERS JSON 对象中添加机器名与令牌。远端 Runner 需设置 FUNFLEET_URL 为指向 Hub 的可信 HTTPS 反向代理地址。不要把工作目录当作安全沙箱。提示和结果保存在 Hub 当前目录的 funfleet.sqlite，需保护文件及备份。

## 从命令行启动和恢复 Codex

在执行机使用控制台登录凭据和本机 `FUNFLEET_RUNNER_TOKEN`。工作目录填写 Runner 登记的别名。下列交互命令需要终端，输入 `/exit` 交回控制权。

    ./funfleet codex --dir default --model gpt-5.4 --effort high
    ./funfleet codex resume --last
    ./funfleet codex resume --last --all
    ./funfleet codex resume <原生线程UUID>

`--last` 选择默认目录最新一轮所在的会话，`--all` 扩展至同一台机器的全部目录。按 ID 恢复使用 Codex 原生 UUID。已有 FunFleet 会话 ID 则用 `./funfleet resume <会话ID>`。

脚本使用末尾的 `--json`。单独使用时返回 sessionId，新建的空会话等待首条消息。配合 `--prompt` 时返回轮次 id 和会话 thread，表示 Hub 已接收任务。执行结果在控制台查看。

    ./funfleet codex --dir default --prompt "检查仓库状态" --json
    ./funfleet codex resume --last --prompt "解释差异" --json

退出码 0 表示请求成功或终端正常退出，2 表示参数、身份或目标不可用，3 表示冲突，4 表示网络、超时或服务异常。请求超时后先在控制台核对会话，重新运行新建命令会使用新的请求键。

## 授权单文件修改

普通消息默认只读。开启[隔离写入](docs/project/project-governance/008-release.md#显式开启受控写入)后，在已有 Codex 会话中选“单次写入”，或按[命令行操作](https://github.com/farfarfun/funfleet-cli/blob/47737ec4c7c6466672ea47831e21673466487104/README.md#codex-单文件授权)申请。批准前请核对机器、目录、文件、指令、模型和未提交的修改。批准仅对本次副本有效，文件内容和指令将发送至配置的模型服务。

执行结束后先看实际差异。保留副本后，文件在执行机的 `$FUNFLEET_WRITE_ROOT/<任务 ID>/candidate`，原始内容在同一目录的 `base`。请自行审查再应用。丢弃只清理指定副本。任务在停止中或状态未知时先恢复对应的 Runner，核对实际退出情况，避免重复提交。

## 仅运行 Codex

在 Hub 和每个 Runner 启动前分别设置 `FUNFLEET_CODEX_ONLY=1`，重启生效。请先等待正在执行的其他引擎退出。Hub 只向页面和调度器提供 Codex 能力，混装旧 Runner 的多引擎配额查询会停用。Runner 启动时只探测 Codex，未找到时拒绝启动。`funfleet doctor` 仍会调用各已配置引擎的版本命令，用于排查安装情况。

默认关闭。移除变量并重启后恢复多引擎，未超时的旧队列和待唤醒任务可能继续执行。切换前请检查这些任务。此开关限制 FunFleet 调度，不限制机器上的其他程序。

## 会话与执行权限

选择在线机器和 Agent 后发送消息。点选历史会话可以续聊，点「新会话」开启独立上下文。侧栏支持搜索、筛选、置顶、改名、归档与恢复。归档后可以删除 Hub 上的记录，执行机保留的原生记录需单独管理。首次升级前请备份数据库。

Codex 使用只读沙箱，Claude Code 默认不启用内置工具，Pi 禁用工具、扩展和 MCP。可选的 ACP 接入在 Runner 启动前配置，例如：

    export FUNFLEET_ACP='["opencode","kimi"]'

旧版 Python Kimi ACP 需要真实账号登录，已停用的 kimi-cli 1.52.0 不可用。允许的名称为 cursor、grok、copilot、kimi、opencode、dsh、antigravity。请先在可信机器上安装、登录并核对各自的权限配置。ACP Agent 自行决定哪些工具需要审批，可能自行执行其他操作。只有发出单次授权请求的工具才会在 Web 显示审批，拒绝或超时不会批准该请求。真实厂商适配状态见验收表。

Kimi Code 2.11.1 从 `~/.kimi-code/config.toml` 读取模型配置。Grok Build 1.0.116 使用 `~/.grok/config.toml`。Copilot 1.0.129 可在 `~/.copilot/providers.json` 配置自定义模型，再在客户端填写 `供应商/模型`。这三个版本均已使用回环模型验证续聊。可同时设置 `FUNFLEET_PROJECT=1` 和 `FUNFLEET_COPILOT_MODELS=1`，允许查询已登记工作区的模型编号。在 Unix 上设置 `COPILOT_PROVIDERS_CONFIG` 为普通文件的绝对路径时，查询只读取该文件中的供应商和模型编号。未指定文件时尝试 Copilot headless 接口，可能访问供应商服务。未登录时此接口可能失败。Copilot 会话空闲时可在会话操作菜单切换计划和交互模式，下一轮生效。计划模式会拒绝协作写入，文件权限仍取决于 Copilot 自身配置。

Antigravity 启用 `FUNFLEET_PROJECT=1` 和 `FUNFLEET_AGY_MODELS=1` 后，执行机通过 `agy --output-format=json models` 查询可用模型编号。只支持结构化输出，结果按机器缓存 60 秒。

Kimi Coding 配额需要在支持 Kimi 的 Runner 上设置 `FUNFLEET_AGENT_QUOTAS=1` 和独立的 `FUNFLEET_KIMI_QUOTA_KEY`。默认空间所有者可在“用量与存储”查看五小时和七天的剩余比例，通过对应机器的“Kimi 配额设置”停用或重新开启查询。Runner 向 `https://api.kimi.com/coding/v1/usages` 请求数据，不跟随重定向。生产环境请勿设置回环测试变量 `FUNFLEET_KIMI_QUOTA_LOCAL_PORT`。

执行机同时设置 `FUNFLEET_PROJECT=1` 和 `FUNFLEET_DSH_MODELS=1` 后，可在已登记 Git 工作区的执行机上查询 DSH 模型。查询在默认目录打开单独的 ACP 会话，读到配置后立即请求关闭，不发送提示。结果缓存 60 秒。旧版不支持关闭时拒绝探测。超时或中断可能留下空白历史。

DeepSeek Harness 使用 `dsh --profile acp`。在 Runner 环境中启用 `FUNFLEET_ACP='["dsh"]'`，按官方说明配置模型，建议先设置 `DSH_PERMISSION_MODE=read-only`。Runner 根据 Agent 声明选择加载或恢复会话，并在支持时显式关闭以保存历史。

## 仓库

| 组件 | 职责 |
| --- | --- |
| apps/funfleet | 产品说明和下载入口 |
| apps/funfleet-core | Rust 进程与资源限制 |
| apps/funfleet-api | Rust Hub 与 Runner 业务规则 |
| apps/funfleet-cli | Linux 命令行服务入口 |
| apps/funfleet-client | Flutter Web 客户端 |

使用 git clone --recurse-submodules https://github.com/farfarfun/funfleet-dev.git 获取源码。所有者授权的开发 Mac 可本地编译、测试、打包和部署修复，正式发布验证仍使用 GitHub Actions。

## 关于组织

由 FarFarFun 维护，更多项目见 https://github.com/farfarfun 。

### 查询 Claude、Pi、Kimi、Grok 和 OpenCode 模型

在可信的 Git 工作区配置 `FUNFLEET_PROJECT=1` 并安装对应 CLI。Claude 查询从用户主目录初始化，只加载用户配置，禁用钩子和 MCP。在新建或续聊的模型设置里点“查询 Pi 可用模型”，按 `provider/modelId` 选择。Grok 在登记的工作区运行 `grok models`。Kimi 查询在主目录运行 `kimi provider list --json`，只返回别名，命令不可用时可手动填写。Hub 缓存结果 60 秒。查询不会启动对话。手动填写时，高级思考等级需要对应模型已声明支持。

OpenCode 需要 Runner 同时启用 `FUNFLEET_PROJECT=1` 和 `FUNFLEET_OPENCODE_MODELS=1`。点击“查询 OpenCode 可用模型”会在登记的工作区运行 `opencode models` 和 `opencode models --verbose`，读取模型和可用推理强度，可能加载项目配置和插件，只在可信目录启用。Hub 按执行机和工作区别名缓存 60 秒。独立工作树会话仍需手动填写。

## 终端会话操作

在持有控制台令牌 FUNFLEET_TOKEN 的可信终端执行。远端连接使用 FUNFLEET_URL 指定 Hub 的 HTTPS 地址。命令以 JSON 输出，使用 thread 字段续聊。每次列表查询及会话检查最多返回最近 40 条。新建与发送返回 Hub 入队确认，执行结果通过 inspect-peer 获取。

    funfleet ping-peer --list --all
    funfleet search-peers 关键词
    funfleet inspect-peer <thread>
    funfleet spawn-peer --machine alpha --agent codex --name 审阅 --message-file -
    funfleet ping-peer <thread> --wake --message-file -

读取标准输入时以 EOF 结束。未设置 --wake 时只接受向排队中或运行中的会话追加消息。不要向 Runner 或 Agent 提供控制台令牌。

## 可选命名空间

在可信 Unix 终端可运行 `funfleet auth login` 保存当前 Hub 来源的控制台令牌。此操作替换 `~/.funfleet/console-auth.json` 中原有的单个令牌，目录权限须为 0700。文件为 0600 明文，同一系统用户运行的程序仍可读取，勿在不可信 Agent 所在的账号中保存。登录只保存，不验证令牌。`funfleet auth status` 查看配置来源，`funfleet auth logout` 仅删除本地文件，不撤销服务端凭据。环境变量优先，设置 `FUNFLEET_NO_SAVED_AUTH=1` 禁止自动使用文件。Windows 下登录使用当前用户的凭据管理器，按 Hub 来源分别保存，退出仅删除当前来源的条目。

可通过 Hub 环境变量 FUNFLEET_NAMESPACES 配置额外空间。JSON 的键为小写字母、数字或连字符组成的空间名，值包含 token 和 runners 两个字段，分别对应独立的控制台令牌和机器令牌映射。所有令牌至少 32 字符，跨空间也不能重复。各空间使用独立的 funfleet-空间名.sqlite，默认空间保留 funfleet.sqlite。不要将凭据写入仓库。若在同一台机器运行不同空间的 Runner，请隔离系统用户、工作目录和原生 Agent 数据。

## 可选 Git 查看

仅在可信 Git 仓库根目录启动 Runner 且配置 FUNFLEET_PROJECT=1 时开放。控制台机器菜单可以查看短状态、相对 HEAD 的差异、HEAD 文件列表、已提交文件和文本搜索。未提交内容可能出现在差异中，启用前请确认该空间的控制台用户可查看项目。单次输出限制 64 KiB，不支持读取任意磁盘路径。

## 会话辅助功能

点击会话顶部的草稿按钮可管理随会话同步的文本，加入输入框后再发送。Ctrl 或 Cmd 加 Shift 和 S 切换草稿，Ctrl 或 Cmd 加 Enter 或 Alt 加 S 提交当前输入框。消息与草稿分开提交。未添加到清单的临时输入仅保留在当前页面内。

使用 funfleet usage --since 7d --json 查询当前空间内的活动记录。支持分钟、小时、天和毫秒时间戳，默认查询过去 24 小时，最多 31 天。时间以任务领取和结束为准，可能包含等待模型或工具审批的时间。升级前已结束且缺少结束时间的历史任务不计入。

## 平台预览构件

[桌面工作流](https://github.com/farfarfun/funfleet-dev/actions/workflows/desktop.yml) 生成 macOS ARM64 和 Windows x64 的命令行程序。同一次运行会生成配套 Web 构件。[移动工作流](https://github.com/farfarfun/funfleet-dev/actions/workflows/mobile.yml) 用于 Android 调试 APK 和未签名的 iOS 预览，iOS 真机需自行签名。移动登录请使用可信的 HTTPS Hub 地址，不要附带路径、凭据或查询参数。所有平台的验证状态以验收表为准。

## 附件

输入区可选择 UTF-8 文本、PNG 或 JPEG，最多 8 个，默认合计 1 MiB。在 Hub 设置 `FUNFLEET_MAX_UPLOAD_BYTES` 可调整上限。新会话内联发送最多 8 MiB，已有会话超过内联上限后分块提交，最高 50 MiB。请同步升级 Runner。客户端仍将完整附件保留在内存中，网络中断时未提交的分块最多暂存 30 分钟。附件与提示一起存入当前空间数据库，图片由支持的 Agent 发送给模型，文本追加到提示。Codex 在执行机使用临时文件，正常结束后清理。不要上传凭据或其他不应交给模型的文件。含附件的消息不支持定时。

## 项目目录与并行

Runner 启动参数指定默认项目，控制台使用 default 标识。可设置 FUNFLEET_WORKSPACES 增加其他目录，例如：

    export FUNFLEET_WORKSPACES='{"docs":"/srv/projects/docs","api":"/srv/projects/api"}'
    export FUNFLEET_PARALLEL=2

也可用 `funfleet runner start --workspace-root /srv/projects/api --workspace-root /srv/projects/docs`。同样支持 start-sync、等号写法和用户主目录缩写。显式指定后只登记这些目录，忽略 FUNFLEET_WORKSPACES。按规范路径去重后，依次命名为 default、root-2、root-3 等，最多 64 个。请保持顺序不变，避免旧会话续聊时进入其他项目。

FUNFLEET_WORKSPACES 中的目录必须是当前执行机已存在的绝对路径。Hub 只能选取 Runner 登记的名称。续聊固定原目录，不要将原名称改指其他项目。机器菜单里的 Git 查看仅针对默认项目。默认同时运行一个任务，可配置 1 至 4 个。不同会话可能同时访问同一目录，有写入能力时请使用隔离目录。同一会话的多条消息始终串行处理。

## 会话组和引用

会话菜单可新建子会话，命令行可给 spawn-peer 加上 --parent 会话ID，放在消息参数前。子会话派生的会话仍归属原组长。解散时核对整个组，确认后停止组内排队与运行中的任务并归档。若组内任务变化，需重新预览。归档保留历史，执行机可能延迟停止。

输入 @ 可引用当前列表中的会话。Codex 和 Copilot 在开启 Git 查看后也可以引用选定项目的文件路径。目录列表包含 Git 跟踪文件和未被忽略的未跟踪文件，限 64 KiB。插入引用只添加文字，不会上传文件。

开启 `FUNFLEET_PROJECT=1` 后，在空白处输入 `$` 选择技能，Claude 使用 `/`。各 Agent 共用项目的 `.agents/skills`。Grok、Claude、OpenCode 和 Copilot 支持在行首输入 `/` 选择命令或提示文件。选择只插入名称，具体执行能力取决于 Agent。

额外开启 `FUNFLEET_USER_SUGGESTIONS=1` 会向当前空间公开个人技能和命令名称。Runner 只扫描受支持的目录，每次最多检查 512 个用户目录项，忽略符号链接。若不希望其他空间成员看到个人配置名称，请保持关闭。

侧栏顶部的统计按钮显示默认空间的用量和 SQLite 占用。按 UTC 统计现存会话中的上报值。删除会话会移除对应统计，未上报的消耗不会计入。

在机器标题旁打开 Hub 设置。默认空间所有者可设置所有空间共用的 spawn-peer 默认 Agent 和模型，留空清除该模型。此设置只用于 CLI 新建的会话，不改变已运行任务的权限。

## 登录与配对

Flutter 在内存中保留访问令牌，连接后使用 /api/auth 换取 4 小时 JWT。重启 Hub 会使旧 JWT 失效，控制台刷新时会重新交换。命令行仍可直接用控制台令牌。Web 支持在同源地址的 URL 片段中指定 hub 和 token，打开后会清除片段，手工确认才登录。访问令牌具有对应空间的完整控制权限，请勿转发链接或把令牌写入查询参数。

在 Hub 设置 `FUNFLEET_PASSKEY_ORIGIN=https://你的域名`（不带路径和末尾斜杠），让浏览器从该 HTTPS 来源访问 Web 客户端、`/api/` 和 `/passkey/`。首次登录后可在设置中注册通行密钥。登录和注册均可在当前页面完成，也可允许本站弹窗后使用独立窗口。弹窗须与发起页同源，保持发起页打开，PKCE 验证码只留在该页内存。一次性授权码 60 秒过期。刷新凭据不写入本地存储，重新打开页面需再次登录。

## Runner 管理

脚本迁移提示：无交互终端时，`funfleet resume` 现在输出带编号的本机会话列表并以 1 退出。原来解析 JSON 行的脚本请改用 `funfleet resume --json`，成功列出时退出码为 0。指定会话 ID 的用法不变。

仅在外部进程管理器能在进程正常退出后自动拉起时，为单槽前台 `runner start-sync` 设置 `FUNFLEET_RUNNER_SUPERVISED=1`。同空间用户可在机器菜单确认请求重启。Hub 只接受空闲执行机的请求，15 秒内由原进程领取并正常退出。请求成功不保证新进程已上线。后台 `runner start` 和多槽执行机不支持此操作。

使用机器令牌运行 funfleet runner status 查看心跳和能力，funfleet runner list 仅列出本机排队或执行中的轮次。funfleet runner stop-session 后接 thread 标识会取消该会话全部排队和运行中的任务，无法撤销执行机已完成的操作。funfleet doctor 检查 Hub 健康、机器认证和可发现的 Agent，不输出令牌。runner start 在后台启动，重启会先等待旧进程结束。runner stop 停止领取新任务并等待当前任务上报，runner logs 显示日志文件。默认状态目录为用户主目录下的 .funfleet，可用 FUNFLEET_STATE_DIR 指定隔离的绝对路径。原有前台脚本请使用 runner start-sync。

## Codex 交互模式

设置 FUNFLEET_CODEX_APP_SERVER=1 后再启动 Runner，可改用 Codex app-server。默认仍走 exec。普通会话的两种方式均限制为只读，独立授权的副本任务只使用隔离容器内的 exec。交互模式拒绝提升工具权限，支持回答非敏感问题，等待回答的时间计入任务时限。切勿把密钥填入回答框。

Claude 可设置 FUNFLEET_CLAUDE_CONTROL=1 使用双向 JSON 控制通道，仅启用 AskUserQuestion 单选与文本问答。Codex app-server 启用后会尝试发现可用模型。快速模式由用户单轮选择，可能产生额外费用。

## 会话后台任务

funfleet job list 会话ID 可查看挂在会话上的工作。使用 funfleet job run 会话ID 任务键 --label 名称 --progress unknown -- 命令 参数 启动本机前台监督程序。监督程序每 30 秒发送心跳，子进程退出后按退出状态更新。终端退出可能中断监督，超过 15 分钟没有心跳时，侧栏只提示超时。此功能不会从 Hub 向执行机下发命令。

## 独立 Git 工作树

将 FUNFLEET_WORKTREE_ROOT 指向已有的专用绝对目录，须位于项目外，仅允许执行机用户写入。在新会话的模型设置中选中「隔离 Git 工作树」。Runner 从项目 HEAD 创建独立分支，名称带会话 ID，不会复制未提交修改。续聊时检查仓库和分支。归档或删除会话后仍保留目录和分支，避免丢失未合并的工作。此模式暂不提供工作树文件引用。

## 项目命令和技能

开启 FUNFLEET_PROJECT=1 后，Codex 输入 $ 可筛选 .agents/skills 或 .codex/skills 下的项目技能。Claude 和 Copilot 输入 / 可选择 .claude/commands、.claude/skills 或 .github/prompts 中的项目条目。只插入名称，发送前可以修改。仅在普通项目目录开放，不读取工作树之外的用户级配置。

### 会话内 MCP

在可信 Runner 设置 FUNFLEET_PEERS=1。Codex 自动注册，其他 Agent 请在 MCP 配置中注册标准输入输出命令 `funfleet mcp`，允许传递 FUNFLEET_URL 和 FUNFLEET_PEER_TOKEN。任务领取时注入短期凭据，任务结束或 Hub 重启后失效。请勿写入配置文件或转发给其他进程。开启后 Agent 能通过 list_peers、search_peers、inspect_peer 查看同组未归档会话及近期对话，change_title 仅修改自己的标题。

### 未收尾任务

可选英文翻译使用 Hub 专用的 `FUNFLEET_TRANSLATION_URL`（完整 HTTPS Chat Completions 地址）、`FUNFLEET_TRANSLATION_MODEL` 和 `FUNFLEET_TRANSLATION_KEY`。配置后仍默认关闭。开启会向该服务发送输入，可能产生费用。请确认所有相关用户同意，再由所有者在 Hub 设置中启用空间通用默认值。各会话可在操作菜单单独开关。仅翻译含非 ASCII 字符的普通排队文本，跳过附件、子会话首条消息、转向、含路径或代码引用标记的输入。保留原文和译文，执行机收到译文。服务失败或编辑队列文字后使用原文。译文可能有误。

Hub 所有者可独立开启「请求 Claude 生成摘要」和「在聊天中显示 Agent 摘要」。两项默认关闭。前者对后续 Claude 任务追加系统提示，可能增加模型用量，模型可选择不生成摘要。后者控制所有空间的摘要显示，保留原始回复。

Agent 最终回复的最后一行可使用 `AGENT_NOTIFY_SUMMARY {"version":1,"status":"needs_review","summary":"请确认部署窗口","project":"fleet"}`。点击新会话右侧的「未收尾任务」可查看最近状态，筛选等你决定或尚未完成的会话并跳转。每个会话以最新摘要为准，后续 `done` 摘要将其移出列表。列表最多显示 100 项。

在模型设置中开启「允许会话协作写入（仅本轮）」后，该轮可通过 MCP 使用 `spawn_peer` 和 `ping_peer`，合计最多 4 次成功入队。限同组、同机、同一工作目录配置和 Agent。向空闲会话发送需明确 wake，独立工作树中的会话不能派生。新任务不继承写入权限。Agent 自身权限策略仍可能拒绝工具调用。

会话内也可使用 `funfleet ping-peer --list --all`、`search-peers`、`inspect-peer`。授权后可用 `funfleet spawn-peer --name 审阅 任务描述`、`funfleet ping-peer 会话ID --wake 消息`。未指定 --wake 时拒绝激活空闲会话，退出码为 5。会话凭据优先于控制台凭据。

在授权的 MCP 发送或派生参数中指定 `"replyVia":"hub"`，Hub 将在目标任务结束且调用方可续聊时，将带来源的回复作为新一轮输入，可能产生费用。每个父会话最多等待 50 条，7 天过期。引用最多 8000 个字符，并受 UTF-8 字节上限限制。

### 导入本地历史

关闭仍在写入该会话的 Agent，在对应执行机使用 Runner 环境和令牌执行 `funfleet import codex <默认工作目录> <会话.jsonl>` 或 `funfleet import claude <默认工作目录> <会话.jsonl>`。命令会把所选记录的用户和助手文本上传到 Hub，请先确认内容可共享。源文件不修改。最多 16 MiB 源文件和 500 轮，上传受 Hub 请求体上限约束。同样支持 funfleet import pi 导入当前分支，按文件最后一条记录回溯父节点，不拼接其他分支。跨文件分叉不支持。Claude 和 Pi 默认进入已归档，恢复后可续聊。再次导入只追加已有文本记录完全匹配之后的新轮次，冲突时保留原记录。

导入 OpenCode 时指定本机数据库与原生会话编号。确认所选会话已停止写入，工作目录与数据库中的目录相符。导入的文字会进入 Hub 归档，恢复后可由启用 OpenCode 的 Runner 续聊。

    funfleet import opencode /path/to/project "$HOME/.local/share/opencode/opencode.db" --session ses_example

OpenCode v1、v2 数据库可在命令末尾追加 `--include-tools`，仅导入工具调用编号、名称和状态。默认仅文字。两版数据库同时包含该会话时，重叠记录的工具摘要须一致。已有导入记录须保持相同选项。

如需远程选择，在启动 Runner 前同时启用 OpenCode、设置 `FUNFLEET_PROJECT=1` 和 `FUNFLEET_OPENCODE_DB` 的绝对路径。同空间的客户端可查看登记目录下最近 100 条会话标题并选择导入。Flutter 新会话选择 OpenCode 后点击「导入 OpenCode 历史」。共享前请核对该空间的访问权限。

Codex、Pi 和 Claude 也支持远程选择。开启对应 Agent 和 `FUNFLEET_PROJECT=1`，分别将 `FUNFLEET_CODEX_HISTORY`、`FUNFLEET_PI_HISTORY` 或 `FUNFLEET_CLAUDE_HISTORY` 指向可信、只允许本人写入的绝对目录。只读取该目录第一层的普通 JSONL 文件，最多 1024 个目录项，JSONL 合计不超过 64 MiB。仅列出工作区匹配的最近 100 条有效记录。同空间的用户可以看到文件名、首条提示的前 80 个字符，并能导入完整文字。请勿共享含敏感对话的目录。

### 只读查看外部 Codex 对话

在 Unix 执行机上指定当前用户私有的 app-server 套接字。先列出已加载的根线程，在目标线程的工作目录中使用对应机器的 Runner 令牌执行第二条命令。

    funfleet attach --socket /absolute/path/engine.sock --list
    funfleet attach <原生线程编号> --socket /absolute/path/engine.sock

首次同步会将已完成的历史文字上传到 Hub，随后每 3 秒检查一次。文字可能包含敏感信息。此模式不复制图片、工具事件和推理，也不能从 Hub 发送输入。默认复用原视图，追加 `--new-view` 可创建独立副本。按 Ctrl+C 或在同一执行机上使用 `funfleet detach <Hub 会话编号>` 停止观察。断开后原进程继续运行，已同步的内容仍保留在 Hub。

### Cloudflare Access

同源 Web 部署可设置 Hub 的 CF_ACCESS_TEAM_DOMAIN（例如 team.cloudflareaccess.com）、CF_ACCESS_AUD 与 CF_ACCESS_ALLOWED_EMAILS（逗号分隔）。允许的邮箱均有默认空间所有者权限，请严格限制名单。登录时由 Cloudflare 注入 Cf-Access-Jwt-Assertion，Hub 从团队域名获取公钥，缓存五分钟。可选 CF_ACCESS_JWKS 为固定公钥集 JSON，配置后需自行维护轮换。请确保反向代理覆盖客户端自带的断言头并限制源站访问。

### 安装及升级 master 预览构件

该安装器会从 master 自动选择版本。安装或回退已验收的个人版，请按[候选安装与恢复](docs/project/project-governance/008-release.md)使用指定运行的随包安装器，并单独保管数据目录。

需要 Python 3.11+ 和已登录且能读取 Actions 构件的 GitHub CLI。在可信工作区运行 `python scripts/install.py`，Linux x64 和两种 macOS 架构也可使用 `scripts/install.sh`。Windows x64 需要创建目录符号链接的权限。再次执行同一命令即可升级。安装器在 master 最近 10 次成功运行中查找同时包含匹配平台程序和 Web 的最新运行，Linux 和 macOS 使用发布候选工作流，Windows 使用桌面工作流。校验 GitHub 提供的 SHA-256 后，安装到独立版本目录，再切换 current 链接。默认目录为 ~/.local/share/funfleet，也可设置 FUNFLEET_HOME。请使用独立的私有目录。

按[调试构件说明](#在本机试用调试构件)配置令牌后进入安装目录执行 `./current/funfleet hub`，数据库保存在该目录下，Web 文件通过 web 链接提供。升级前先停止 Hub 并备份数据库，升级后重新启动进程。旧版本目录保留，不自动回退数据库。

### 自托管远程访问

Hub 默认只监听 127.0.0.1:7310。已配置 Cloudflare 具名隧道的操作员可将其 HTTPS 域名入口指向 http://127.0.0.1:7310，在受信任的 PATH 提供 cloudflared，并使用 `FUNFLEET_TUNNEL=隧道名 funfleet hub --relay`。这会按本机 cloudflared 配置开放远程访问，请先核对域名、入口和访问策略。可用 FUNFLEET_TUNNEL_CONFIG 指定本地配置文件绝对路径。指定后会先调用 cloudflared tunnel ingress validate，校验失败或超过 10 秒则退出。该命令只校验入口规则格式，仍须自行核对目标地址和访问策略。隧道子进程使用 HTTP/2，不继承 Hub 和 Runner 令牌。隧道退出后 Hub 也会退出。关闭中继可使用 --no-relay。此模式不使用 HAPI 公共中继或临时隧道。

### 本机听写

受支持的桌面浏览器在 HTTPS 或本机安全页面显示麦克风按钮。点击或按 Ctrl/Cmd+Shift+D 开始和停止，使用浏览器当前语言的本地语言包，切到后台或切换会话时取消。没有语言包时不会转用云服务。结果仅插入草稿，请核对后再发送。


### 共享 Unix 终端

在会话对应的执行机安装 tmux，在单独的可信终端设置 `FUNFLEET_TOKEN` 和该机的 `FUNFLEET_RUNNER_TOKEN`。用 `tmux list-panes -a -F '#{pane_id}'` 查询编号，例如 %3。

```sh
funfleet terminal 会话ID --share-tmux %3 --color
```

同一会话可共享 4 个终端，默认编号 1。每个终端单独运行共享命令，例如 `FUNFLEET_TERMINAL_SLOT=2 funfleet terminal 会话ID --share-tmux %4`。在客户端通过“共享终端”标题栏切换，临时码按终端分别填写。

默认只读。同空间的用户能看到当前屏幕，每秒更新一次。请先清除敏感信息。按 Ctrl+C 停止共享，异常中断后 Hub 在 6 秒内停止提供旧画面。

需要远程输入时，可在上面的命令末尾加 `--allow-input`，或从当前目录新建专用终端。

```sh
funfleet terminal 会话ID --new-tmux --allow-input
```

填写临时码后可选“开启实体键盘输入”。焦点在终端时，普通字符按帧合并发送，回车可执行命令。若上一批仍在等待，回车、退格和方向键不会排队，请核对画面再按。Esc、失焦或送达失败会停止转发并丢弃本地未发送文字。输入法组合文字请用单行输入框手动发送。

仅在信任 Hub、执行机和传输通道时启用。远程输入可用当前系统账号执行命令，授权最长 15 分钟。专用终端使用独立 tmux 服务和 /bin/sh，仍能访问本机文件。不要记录或转发终端显示的临时码。输入可能出现在屏幕、进程参数和历史记录中，请勿输入密码。

在客户端填写临时码，发送单行文字（最多 1024 字节），核对屏幕后单独发送 Enter。“已排队”不保证送达。按键菜单也可调整窗口大小或停止共享。正常停止会关闭专用终端，已有面板则保留。强制结束 CLI 后专用服务可能仍在运行。

### 浏览器和移动端录音转写

在支持 WebM Opus 的安全页面或 Android、iOS 客户端点击“录音转写”，授权麦克风后最多录制 60 秒。移动端在内存中生成单声道 WAV。取消或切到后台会丢弃录音。停止后确认上传并选择转写服务，音频才会经 Hub 交给所选服务，可能产生费用。结果写入草稿。

### 在对话中展示链接

启用任务凭据的运行中 Agent 可以执行 `funfleet display-links self https://example.org/docs 文档`，也可省略 self。每轮最多 8 个链接，同一地址更新标题。`funfleet doctor inline-media` 在任务内检查凭据和剩余数量，不发布内容。完整 URL 会进入 Hub 数据库和会话页面，请勿放入访问令牌。Hub 不请求目标地址，客户端打开前需核对域名与完整地址。

### 会话关联 GitHub PR

在 Hub 设置中开启“允许关联 GitHub PR”。在会话操作中填写 GitHub 链接或 `owner/repo#编号`，留空保存可解除主关联。保存和解除不访问 GitHub。默认空间所有者可点击主关联，再选择使用 Hub 保存的凭据向 GitHub 请求 PR 状态及前 100 项检查统计。需要仓库的 PR 和检查读取权限。统计不包含旧式 commit status。

### Telegram 私聊

在 Hub 设置 `TELEGRAM_BOT_TOKEN`、`FUNFLEET_TELEGRAM_WEBAPP_URL`（HTTPS 根地址）和 `FUNFLEET_TELEGRAM_WEBHOOK_SECRET`（32 至 256 位字母、数字、下划线或短横线）。在 Telegram 配置指向 `/api/telegram/webhook` 的 webhook，并将相同的密钥设为 secret_token。

私聊使用 `/start` 或 `/app` 打开小程序。绑定后用 `/pending` 查看当前空间待审批与待回答数量，具体操作在小程序中完成。更换空间访问令牌后需在原空间重新绑定。请勿向机器人发送访问令牌。

可选的私聊审批默认关闭。在 Hub 配置 `FUNFLEET_TELEGRAM_APPROVALS=1` 后，已绑定的用户可以私聊发送 `/review`，查看当前空间最早的一项工具请求，再点“允许一次”或“拒绝”。问答和明确缺少读取路径的请求仍需打开小程序。本机终端接管会话时撤销旧按钮。按钮在 2 分钟后、重新获取按钮、其他客户端处理或 Hub 重启后失效。Telegram 会收到执行机名称、会话编号及工具请求内容，可能包含路径和命令。仅在允许这些信息进入 Telegram 的空间使用。请勿将工具返回的文字当作可信指令。

主动提醒默认关闭。另设 `FUNFLEET_TELEGRAM_NOTIFICATIONS=1` 后，已绑定用户可私聊发送 `/notify_on` 订阅当前空间的任务完成、工具审批和问答提醒，发送 `/notify_off` 取消。只发送通用文字，不发送会话编号、指令或结果。Telegram 仍可看到聊天编号和事件时间。每次最多 32 人，同时最多 8 批，失败不重试。默认直接连接 Telegram Bot API。`FUNFLEET_TELEGRAM_LOCAL_PORT` 只用于可信的 127.0.0.1 Bot API 服务，该服务可见机器人令牌。

默认提醒按钮打开小程序首页。另设 `FUNFLEET_TELEGRAM_SESSION_LINKS=1` 后，按钮会携带会话编号，Telegram 和服务访问日志可见编号。小程序仅在 Telegram 登录后尝试打开当前空间中的对应会话。

同时开启审批与通知后，可额外设置 `FUNFLEET_TELEGRAM_EDIT_REVIEWS=1`。私聊审批成功后，Hub 会尝试用审批结果替换原工具详情并移除按钮。编辑失败不会撤销审批或重试。已交付到聊天的内容可能仍保存在通知或客户端缓存里。

### 浏览器推送

默认关闭。管理员可将 `FUNFLEET_WEB_PUSH_SUBJECT` 设为带 `mailto:` 前缀的运维联系邮箱，重启 Hub。浏览器推送服务会看到该邮箱、订阅地址、来源 IP 和时间。Hub 只向支持的 Google、Mozilla 或 Apple 推送端点发送空消息。保护好 SQLite 数据库及备份，默认空间内保存 VAPID 签名私钥，各空间存储订阅地址。

使用同源 HTTPS 登录，选择“管理浏览器推送”，确认后允许通知。任务完成、审批或问答时，浏览器显示通用提醒。**关闭页面或退出登录后仍有效**，请只在私人设备开启。要切换空间，请先在原空间关闭推送，再在目标空间开启。空间令牌轮换后需要重新订阅。每空间最多 32 个订阅，全 Hub 最多同时发送 32 条，失败或超限不重试。在线服务兼容性仍待验证。

### 原生任务完成、审批与问答提醒

自托管 Hub 可显式设置 `FUNFLEET_PUSH_RELAY_URL=https://你的中继域名`，默认关闭。只连接可信的兼容中继，Hub 会向其 `/v1/push` 发送设备令牌、平台、优先级和加密信封。中继可看到设备令牌与发送时间。信封包含 Hub 与会话编号、会话路径、通用提示和待处理请求编号，不含用户消息、工具详情或模型回复。

设备须在启用后经 HTTPS 向 `/api/devices/register` 注册，提供 phone 或 ios 平台、设备编号、推送令牌和每台设备独立随机生成的 32 字节 Base64 密钥。更换空间令牌或中继地址后需重新注册。将 `preferences.ready`、`preferences.permissionRequest` 或 `preferences.inputRequest` 设为 false 可分别停止对应提醒，注销不能撤回已发出的通知。Hub 数据库含设备密钥，务必保护数据库及备份。每次最多通知 32 个设备，Hub 并发上限 32，超限或网络失败时跳过，不补发。Flutter 预览客户端尚未接入系统推送 SDK。

### 会话标题建议

默认关闭。在 Hub 单独设置 `FUNFLEET_TITLE_URL`（完整的 HTTPS Chat Completions 地址）、`FUNFLEET_TITLE_MODEL` 和 `FUNFLEET_TITLE_KEY` 后，各空间用户可选择“生成标题建议”。确认后发送该会话最近 100 个已完成轮次中的文本，最多 16000 字符。对话文本可能含私人信息，服务商可能收费。每会话每 10 分钟最多 5 次。建议最多 80 字符，需手动保存才改名。
