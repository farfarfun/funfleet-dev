# 009 · FunFleet 一期个人版交付记录

## v0.1.0 正式发布

2026-12-29，**[下载 FunFleet 个人版](https://github.com/farfarfun/funfleet/releases/tag/v0.1.0)** · [安装、升级与恢复](008-release.md) · [正式版复验](007-evidence.md#v010-正式版复验)。已合入 master，未部署生产服务器。仅限 Linux x64、可信单一所有者和受控访问。

| 正式附件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| [funfleet-linux-x64.tar.gz](https://github.com/farfarfun/funfleet/releases/download/v0.1.0/funfleet-linux-x64.tar.gz) | 22,463,457 | `f4556aa93703fcf284c1c2d95b878b4124d042ad266983ed52c2639327082f7a` |
| [SHA256SUMS](https://github.com/farfarfun/funfleet/releases/download/v0.1.0/SHA256SUMS) | 92 | `9c824d6f413b95b30e76c3cd7c8e14cf1817d15ed82ecfe1524c0012830f796a` |

[工作区 ce6ad8a](https://github.com/farfarfun/funfleet-dev/tree/ce6ad8a8a9e43198a4c55797b7bfef1f5eeed46c) 在 [Actions 52534028665](https://github.com/farfarfun/funfleet-dev/actions/runs/52534028665) 第 1 次构建，安装版本目录 `525340286650011`。固定产品入口 f6b5306、API 6250aa9、CLI a7aa874、Flutter e69a63a、Core cbbcb15。产品仓库标签 `v0.1.0` 位于 260d89e，仅更新 README 说明。安装包所用程序、Web 和版本清单与受检构件一致。

- 默认安装包只含程序、Web 与构建清单。Hub、CLI 与普通 Runner 均无需 Docker。FunDeploy 使用 `127.0.0.1:8820`，手动运行可配置 `FUNFLEET_PORT`，未配置时保留 7310。跨主机连接须设置受限 HTTPS。
- 个人版 95/95 项功能、12/12 项上线检查通过，含另配镜像的隔离写入。受限 TLS 实测 SSE 刷新 0.004 秒，SQLite 样本 454,656 字节，备份 0.004 秒、还原并核对 0.144 秒。真实模型仅执行 2 次随机短请求，和首轮累计 4/6 次。
- [本次完整候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52534028665/artifacts/18148494104)的内层 `SHA256SUMS` 自身摘要为 `5b5de86cdef11c4c4f3dd9a4bb7b65abb8f51608640d7bfcbc6d2acb9e587fcc`。包含镜像的构件仅在 Actions 临时保留，预计 2027-01-28 21:50（上海时间）到期。正式页只放轻量包和该包的单行校验值。
- 真实模型写入、生产负载、手机真机和关页推送未验证。通用 Web Push 默认关闭，Flutter 仍有 10 条点击警告。详见[未验证范围](../../001-overview.md)。

## FunDeploy 接入

[安装与配置步骤](008-release.md#通过-fundeploy-安装) · [FunDeploy 使用说明](https://github.com/farfarfun/fundeploy#funfleet) · [Linux x64 正式包实装](https://github.com/farfarfun/fundeploy/actions/runs/52552446496/job/162598029732)

在包含 [5035cff](https://github.com/farfarfun/fundeploy/commit/5035cff66564cf3b11117adaae4bd5cbf02f5b91) 的 FunDeploy 构建中执行 `fundeploy service funfleet install --version 0.1.0`，再执行 `fundeploy service funfleet config`。Hub 与 Runner 可分开配置和启停，`config --show` 可预览并隐藏凭据。安装目录为 `~/.farfarfun/funfleet`，Hub 默认监听 `127.0.0.1:8820`。本次仅合入接入代码，未另行发布 FunDeploy。

实装验证包括下载和摘要校验、终端配置、Web 资源、令牌隔离、端口变更、进程归属、Runner 上线以及卸载后配置和数据库保留。Runner 使用仅处理版本探测的 Codex 替身，真实模型验收见上方 FunFleet 正式版记录。

## 历史候选 2d7e6bb

以下为 2026-12-29 首轮通过记录。原始构件、运行号和摘要仅用于追溯，正式版请使用上方链接。

[下载本次候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/artifacts/18138639984) · [安装与回退](008-release.md) · [95 项证据](007-evidence.md) · [上线检查](002-codex-launch.md) · [未验证范围](../../001-overview.md)

## 本次适用场景

一名可信所有者通过同源浏览器、PWA 或命令行连接一个 Linux x64 Hub，选择已登记的执行机与 Git 仓库，用 Codex 创建和恢复会话，检查差异、停止任务并审阅独立副本。日常会话默认只读。若要修改一个文件，需要额外开启隔离环境并逐次核准范围。批准会将该文件内容及指令发给配置的模型服务。先移除秘密与禁止外发的材料。

支持 Docker 内的 Codex exec，每台写入 Runner 使用单槽。每次仅限一个已跟踪、符合类型要求的 UTF-8 文件，最大 32 KiB。原仓库及未提交内容保持不变。保留将副本留在执行机，应用到工作区由所有者决定。丢弃只清理该次副本。在途任务失联后等原执行机恢复并确认退出。app-server 只读。

## 下载与独立核对

使用有 Actions 构件读取权限的 GitHub 登录。此次 [构建](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/job/162454075492) 为第 1 次尝试，版本目录 `525102884920011`，构件 ID `18138639984`，ZIP 大小 256,447,385 字节。GitHub 标注过期时间为 **2027-01-28 19:27:17（上海时间）**。本次保留原到期策略。重新构建会产生另一套摘要和运行号，需重新核对。

在可信的 Linux x64 主机设定下面三个变量，再按[取得同版构件](008-release.md#取得同版构件)执行下载、校验和安装。不要执行未经校验的包内脚本。

```bash
RUN_ID=52510288492
SHA=2d7e6bb7f9ab3d777751878bf5db9c3e922e6e30
SUMS_SHA256=eb58bc6319aa32a82f444fa8bcc0afba87c481f223badbe82043fe26fbf0f35f
```

| 对象 | SHA-256 |
| --- | --- |
| GitHub Actions 原始 ZIP | `e59d5c1a511e236c52369a87d4564db7b0862b9a18202d000fa3c877ee15b226` |
| funfleet-linux-x64.zip | `705be5250938365b1e3044375090a4ac0c96d4cf4963fbffb90f01e32ab07674` |
| funfleet-web.zip | `359509088b6bd244b928c34dc27c988c9581cc5f2615adc95245b42ff947b37a` |
| write-image.tar.gz | `5e7230c91357c69b440e57c1897c5106a6d554a95f2ac1072453840650281b51` |
| 构建机镜像 ID | `sha256:02867ea76c9ae4876d5cd4c0a0cea34fdcea51b8cfb0a7220041e99ea55b2a1e` |

工作区 [2d7e6bb](https://github.com/farfarfun/funfleet-dev/tree/2d7e6bb7f9ab3d777751878bf5db9c3e922e6e30) 的分支为 `development/1b-controlled-writes`。Rust 1.101.0，Flutter 3.50.4，Codex CLI 0.154.0。FunFleet CLI 与客户端的包内版本均为 0.1.0，请以完整工作区提交、运行号及摘要识别构件。后续纯记录提交不会进入被测构件。

| 组件 | 固定提交 |
| --- | --- |
| 产品入口 | `6dd01ceebd383e9a531729fc0dbcaf0450254372` |
| API | `91aeb244c101bf803178244e8a116812ab87daf5` |
| CLI | `6c6f4765eafa13c4dac374e3c473138be093074d` |
| Flutter | `e69a63adf79debfd5b94b55d3c1b6b01a0ce8410` |
| Core | `cbbcb15f5b8a472b66c61f180992432a3ca80ea9` |

运行随包安装器时保留 `python3 -B`，避免在受校验目录生成额外文件。使用说明中的 `funfleet` 指 `$FUNFLEET_HOME/current/funfleet`。可将 `$FUNFLEET_HOME/current` 加入可信账号的 PATH。开启写入时，在对应 Runner 主机上重新核验原包及镜像层，使用安装器实际输出的本机镜像 ID。

## 运行记录

| 验证 | Actions | 覆盖范围 |
| --- | --- | --- |
| 源码回归 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288435) | Rust、Flutter、多引擎兼容、临时 Hub、隔离写入和真实浏览器标签页切换 |
| 安装与恢复 | [verify](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/job/162455595395) | 下载上述构件清洁安装，用 1A10 旧版执行升级与回退，受限 HTTPS 与隔离镜像，回环模型 |
| 同包集成 | [七个作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825) | 安装同一份 Linux 程序、Web 和隔离镜像，重新验证 API、CLI、通知、写入、恢复与兼容性 |
| 浏览器专项 | [Chromium 和 Firefox](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561743) | 使用已安装的 Web 和程序，验证快捷键、已读同步、断线补拉、目录变化与 CLI 交叉续聊 |
| 线上前预演 | [手动回环](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561725) | 同包两轮、重载、故障注入及断线恢复均通过，真实请求 0 次 |
| 真实模型 | [线上两轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52512179884/job/162460427308) | Chromium 从受限 HTTPS 新建会话，刷新重登后续聊，断线后恢复。两轮结果均核对成功，无重复 |

线上授权总计 6 次短请求。本次预留 2 次、实际发出 2 次，均为 HTTP 200。受限网关只向已配置的模型传递固定短指令与随机标识，第二轮要求引用首轮回答。未转发项目文件、工具定义、原始 CLI 请求或用户对话。失效凭据、超时、取消、离线与迟到回报均在回环环境中注入，不消耗真实请求。

在 [Ubuntu 26.04](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162459451340) 上，Docker 为同一份归档分配了与 24.04 不同的本机 ID。归档摘要、镜像平台和有序文件系统层均核对通过。两边均通过隔离探测、实际副本修改、中断与恢复验证。

## 验证限制

- 浏览器端用 Chromium 1440 和 360 像素宽度验证写入撤销、重新登录、审阅、丢弃和保留，执行中停止和失联由 CLI 或 API 驱动。临时 Git 仓库的模型写入使用回环样本。未让线上模型修改任何文件。
- 网页在后台且仍打开时，实际标签页切换、关闭提醒、浏览器撤权和退出清理已验证。另一条通用 Web Push 的浏览器注入测试曾间歇出现空通知，原因未确定。个人版保留默认关闭状态，不配置 `FUNFLEET_WEB_PUSH_SUBJECT`。未验真实推送厂商、关页和跨设备投递。
- Flutter 测试通过，但 [web 作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288435/job/162454075855) 的组件点击有 10 条未命中警告，涉及工具详情再次折叠、非 Codex 模型选择和桌面只读发送按钮。未将这些点击视为独立成功证据。Codex 模型与强度、工具展开和普通发送另有断言。

## 升级和回退边界

按[升级、备份与恢复](008-release.md#升级备份与恢复)操作。先关闭入口、暂停派发与外发，等待在途任务核对完成。备份最新 SQLite 和执行机资料、保存旧程序与 Web，在受限环境验证完整性。若需回退，先确认旧版能读最新数据库，在安装目录切换 `current`，复核会话和附件后再恢复访问。禁止用升级前快照覆盖此后新增记录。数据库不兼容时保留最新数据并停用写入。

在 `https://funfleet.test:8443` 上，Nginx 仅监听回环地址。专用测试 CA、错误主机与来源拒绝、证书重签、旧所有者令牌、旧 JWT 和机器令牌失效均通过。SSE 刷新实测 0.003 秒，并验证断点重放。受检日志中没有样本凭据或查询标识。

SQLite 样本 454,656 字节，停服后备份耗时 0.003 秒。恢复自复制快照至核对结束用时 0.121 秒。验证了 Hub ID、会话、消息附件、草稿附件和已取消的写入任务及代次。缺少执行机原生记录时续聊明确失败。回退基线为 `bfe16cd017c1663a77bfe00bc2ad9f993650b6d9`，回退后检查了升级后新增的历史和附件，切回候选后核对写入状态。耗时仅限此样本，不能用于估算生产恢复承诺。

本次限定在 Actions 临时机的专用域名和证书。未接通生产 DNS，未测试真实公网负载、长期续证、异机备份系统、物理手机安装和关页推送。恢复演练不包含执行机仓库、原生 Codex 会话文件或写入副本的迁移。多用户身份、Casdoor 登录、项目级隔离、Skill 管理、独立人格、群聊和跨 IM 接入属于二至六期。
