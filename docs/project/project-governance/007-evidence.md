# 007 · 一期候选版本逐项证据

[分期计划](001-overview.md) · [范围与后移项](003-hapi-scope.md) · [执行记录](006-tracking.md) · [原清单](../../001-overview.md#逐项进度)

[一期个人版构件与摘要](009-personal-release.md) · [上线检查](002-codex-launch.md)

## v0.1.0 正式版复验

工作区 `ce6ad8a8a9e43198a4c55797b7bfef1f5eeed46c` 修改 Hub 监听端口和 CLI 帮助，新增端口验收和附件导出。下表 95 个编号沿用原用例与分组，I、K、R、O 均在新提交重新执行，**95/95 项功能与 12/12 项上线检查通过**。验收包含临时镜像及隔离写入环境，公开轻量包默认只读。

| 代号 | 正式版 GitHub Actions | 结论 |
| --- | --- | --- |
| R | [构建与恢复](https://github.com/farfarfun/funfleet-dev/actions/runs/52534028665/job/162536311931) | 8820 回环监听、鉴权、Web、非法端口、默认 7310 兼容、HTTPS、升级与回退、隔离镜像、两种附件重解和比对均通过 |
| I | [同包集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52535626293) · [源码](https://github.com/farfarfun/funfleet-dev/actions/runs/52534028557) | 两组均为 7/7 个作业通过。[单独的 external_owner](https://github.com/farfarfun/funfleet-dev/actions/runs/52535626293/job/162540586667) 通过。Flutter 点击未命中警告仍为 10 条 |
| K | [同包浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52535625982) · [源码](https://github.com/farfarfun/funfleet-dev/actions/runs/52534025819) | Chromium 与 Firefox 通过 |
| O | [回环](https://github.com/farfarfun/funfleet-dev/actions/runs/52535626320) · [真实两轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52536065524/job/162541585363) | 线上请求 2 次，刷新、续聊和断线恢复通过。故障注入仍为回环 |

## 1C04 同版复核

同版复验使用 dev `2d7e6bb7f9ab3d777751878bf5db9c3e922e6e30`。构建与 HTTPS 验收用 Ubuntu 24.04 x64，安装包集成复验用 GitHub 的 Ubuntu 26.04 镜像。Rust 1.101.0，Flutter 3.50.4，Codex CLI 0.154.0。按 [003 的首发范围](003-hapi-scope.md)核对，95 个不同编号按一期范围通过，失败、未复验、降级均为 0。原清单 008、036、104、111、113、115、118、119 仍为部分，原 119 项的历史口径不变。另验的 12 项上线检查不叠加进功能数。

| 同版复验 | 运行及测试方法 |
| --- | --- |
| R | [候选包与安装复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492)。下载并安装打包后的 Linux release、Web 和 Docker 镜像，使用受限 HTTPS、临时 SQLite、真实 CLI 及回环模型，另建 1A10 基线用于升级回退 |
| I | [同包集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825)。linux 执行 Rust 工作区测试与授权，web 执行 Flutter 组件与 Chromium 分享。smoke 使用真实 Hub、临时 SQLite 和脚本样本，native 使用真实 CLI 与回环模型，两个 isolation 作业分别验证通知与容器副本 |
| K | [同包浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561743)。Chromium 和 Firefox 快捷键、真实 Hub、脚本驱动的机器状态及两端会话，含 CLI 交叉续聊 |
| O | [同包预演](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561725) · [线上两轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52512179884)。只有浏览器两轮样本调用真实模型。错误凭据、取消、超时、离线及迟到回报使用隔离的故障样本 |

I、K、O 手动指定 52510288492，检验工作流、仓库、分支、提交和运行结果。集成脚本沿用 target/debug 路径，运行文件取自安装后的 release。源码级单元测试和 Flutter 组件测试仍使用同一提交的源码。详见 [载入构件](../../../.github/actions/load-candidate/action.yml)和[交付记录](009-personal-release.md)。

### 1C01–03 环境与边界

- [安装、恢复和副本](https://github.com/farfarfun/funfleet-dev/actions/runs/52510288492/job/162455595395)核对安装摘要、专用证书、入口访问控制、SSE、令牌轮换与日志。小样本实测时间、安装路径及回退步骤见 [009](009-personal-release.md)。[Ubuntu 26.04 副本](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162459451340)使用同一归档，Docker 导入 ID 与构建机不一致，走本机 ID 后验证平台与逐层摘要，隔离探测和修改均通过。
- [已安装程序](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162458358010)、[Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162458357650)和[键盘专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561743/job/162458355634)记录的 SHA256SUMS、程序与 main.dart.js 摘要逐项一致。浏览器验证了 9 MiB 首轮附件重试、真实命令行续聊与两轮输出。另有[实际后台提醒](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162459451379)，未将通用 Web Push 的厂商投递计入 111。
- [线上运行](https://github.com/farfarfun/funfleet-dev/actions/runs/52512179884/job/162460427308)中，Chromium 首轮收到随机标识，重新登录，第二轮提示不包含标识，真实 Codex 续聊正确引用上一轮回答并按要求增加后缀。阻断网页快照请求再恢复，两轮 ID、内容及终态仍分别只出现一次。两次上游均为 HTTP 200，实际消耗见 [1C03 台账](006-tracking.md#1c03-请求台账)。未用真实模型做写入、工具调用或故障注入。
- 受限 MCP、Unix 终端与任务派发的异常样本另见 [smoke](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162458834338)。[native](https://github.com/farfarfun/funfleet-dev/actions/runs/52511561825/job/162458834274)覆盖真实 CLI 与回环模型，另行执行的 `desktop::tests::external_owner` 通过。同包集成 7/7 个作业通过。对历史组件点击警告和 Web Push 偶发空结果的处理见 [009 验证限制](009-personal-release.md#验证限制)。

## 前期批次索引

下表保留各阶段首次复验与修复记录。95 项表的用例行号均指向最终候选。后文各次专题验收中的行号仍按各自提交定位。

| 批次 | dev 提交 | 环境与证据 |
| --- | --- | --- |
| L | 05b342a | [ci.yml · linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52443653907)，Ubuntu x64、临时 SQLite、Rust、模拟 CLI 或真实 Codex 0.154.0 回环 |
| W | 05b342a | [ci.yml · web](https://github.com/farfarfun/funfleet-dev/actions/runs/52443653907)，Flutter 3.50.4 组件测试、Web release 与 Chromium 分享 |
| K | 05b342a | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52443820349)，浏览器键盘与已读专项，通过 |
| L2 | d9f1afc | [ci.yml · linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52446640509)，临时 Hub、两空间、两机与 Supervisor |
| K2 | d9f1afc | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52446639079)，真实 Hub、Chromium、模拟心跳和能力变更 |
| L3 | 5df40ee | [ci.yml · linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871)，API 0c93774，Codex CLI 0.154.0 双路径回环及故障替身 |
| W3 | 5df40ee | [ci.yml · web](https://github.com/farfarfun/funfleet-dev/actions/runs/52449630871)，Flutter 参数、问答与交互 |
| K3 | 5df40ee | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52451947487)，真实 Hub、Chromium 和 Firefox |
| L4 | 0f6a533 | [ci.yml · linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52453225582)，API 0c93774，队列、超时、真实 CLI 回环 |
| W4 | 0f6a533 | [ci.yml · web](https://github.com/farfarfun/funfleet-dev/actions/runs/52453225582)，Flutter 故障回退、输入与渲染 |
| K4 | 0f6a533 | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52453224416)，Firefox 快照请求中断补拉、Chromium 恢复与分块上传 |
| L5 | 3ecfa98 | [ci.yml · linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52455566927)，Ubuntu、API 0c93774、临时 Git 工作树与回环 CLI |
| W5 | 3ecfa98 | [ci.yml · web](https://github.com/farfarfun/funfleet-dev/actions/runs/52455566927)，Flutter 组件测试 |
| K5 | 3ecfa98 | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52455565438)，Chromium 注入上传失败、双浏览器快捷键 |
| L6 | 8c5cad3 | [ci.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52464792914)，API 82ffcf1、CLI 34d31fd、Linux 伪终端与本地 Hub、Web |
| K6 | 8c5cad3 | [shortcuts.yml](https://github.com/farfarfun/funfleet-dev/actions/runs/52464791415)，Chromium 与 CLI 交叉续聊、模拟 Runner 回报 |
| B | a9e8f0e | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274) · [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52503256314) · [安装版 HTTPS](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258341/job/162431635892)。Ubuntu、tmux、真实 Codex 0.154.0 与回环模型、Flutter 组件、Chromium 和 Firefox |
| B9 | 04476f2 | [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820) · [浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52509023970) · [HTTPS](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002790)。真实 Chromium 标签页切换和隔离任务回环 |

S 指 [test/smoke.py](../../../test/smoke.py)，N 指 [test/native.py](../../../test/native.py)，F 指 Flutter [conversation_test.dart](https://github.com/farfarfun/funfleet-client/blob/e69a63adf79debfd5b94b55d3c1b6b01a0ce8410/test/conversation_test.dart)。其余 Dart 用例相对 apps/funfleet-client/test，其他脚本默认相对 dev 的 test 目录。组件测试用模拟 API，除 O 明确说明的两轮之外，所有模型样本都在回环环境中进行。

## 95 项复验明细

| 编号 | 功能 | 任务 | 前期批次 | 同版复验 | 用例定位 | 结论和边界 |
| --- | --- | --- | --- | --- | --- | --- |
| 001 | Linux x64 构建及构件下载入口 | 1C01 | — | R | candidate.yml·bundle/verify，release.py:359–375 | 通过。Rust release、五组件 SHA、摘要、独立下载、安装与镜像 ID 检查 |
| 002 | Flutter Web 发布构件 | 1C01 | — | R | release.py:147–149、186–190，candidate_online.cjs:66–104 | 通过。Flutter 3.50.4 release 与 Linux 同包，核对实际静态文件和 Chromium 重载续聊 |
| 003 | Rust 工作区测试和格式检查 | 1A01 | L | I | ci.yml·cargo fmt/test --workspace | 通过。工作区格式与锁定依赖测试 |
| 004 | Flutter 静态分析和交互测试 | 1A01 | W | I | ci.yml·flutter analyze/test | 通过。静态分析、交互测试及 Web 构建 |
| 005 | 历史 SQLite 表升级并保留旧记录 | 1A01 | L | I | S:461–491、check_archive | 通过。无版本文字库、v5 附件库升级和重开，核对同 ID 跨空间隔离与附件字节 |
| 007 | 自动安装和升级 | 1C01 | — | R + I | release.py:359–452、528–538，installer.py | 通过。清洁安装、1A10 升级、损坏 Web 与错 SHA 拒绝切换、回退及恢复新版 |
| 008 | 远程部署与中继隧道 | 1C02 | — | R + I | release_https.py:89–123，release.py:117–145、250–275、377–415、495–505，relay.py | 通过。专用域名、受限 TLS、SSE 重放、凭据和证书轮换。隧道只验离线配置，未接公网 |
| 009 | 控制台令牌认证与 Runner 越权拒绝 | 1A02 | L2 | I | S:654–664、809–822 | 通过。无效令牌、伪造 JWT、Runner 读控制台与用户凭据轮询均拒绝 |
| 010 | 按机器凭据隔离任务 | 1A02 | L2 | I | S:868、1189、1482–1489 | 通过。同一空间错误机器无法领取、续聊或停止其他机器任务 |
| 011 | 机器上线和 Agent 发现 | 1A02 | L2+K2 | I + K | S:831–838、979–996、browser-reads.cjs | 通过。机器上线、Web 能力移除和恢复 |
| 012 | 心跳离线及恢复 | 1A02 | L2+K2 | I + K | S:2504–2510、browser-reads.cjs | 通过。心跳过期禁止提交，原机器重连后可发送 |
| 013 | 多命名空间数据隔离 | 1A02 | L2 | I | S:484–491、893–897、1071、1130–1135 | 通过。同编号消息、附件与跨空间导出隔离 |
| 014 | 设备配对与绑定 | 1A02 | L2 | I | S:704–718 | 通过。被替换及已使用的配对码均拒绝，未实测等待自然过期 |
| 017 | 所有者与成员权限 | 1A02 | L2 | I | S:809–820 | 通过。成员读取用量和存储返回 403，限现有空间模型 |
| 018 | Runner 服务管理及诊断 | 1A02 | L2 | I | S:1477–1490、3884–3938 | 通过。诊断、Supervisor 重启与忙时保护 |
| 019 | 多工作目录选择 | 1A02 | L2+K2 | I + K | S:2304–2316、2600–2613、browser-reads.cjs | 通过。拒绝未登记目录与跨目录恢复 |
| 020 | 同机并行会话 | 1A02 | L2 | I | S:2600–2609 | 通过。同机双目录并发且同会话串行 |
| 021 | Codex CLI 两轮上下文 | 1A03 | L3 | I | N:1025–1111、S:2322–2330 | 通过。exec 和 app-server 两轮分别校验首轮随机标识和回复，错误 ID 不接收新输出 |
| 032 | 三种已测 CLI 的在线模型验证 | 1C03 | — | O | candidate_online.py:46–125、324–408，candidate_online.cjs:66–109 | 通过。仅 Codex。真实模型两轮，续聊沿用首个随机标识，刷新、断线恢复后无重复 |
| 033 | Codex app-server 双向交互 | 1A03 | L3 | I | N:1292–1338、S:2439–2503 | 通过。app-server 转向、提问、只读和缺失原生历史 |
| 035 | 本地终端与远程接管 | 1B07 | B | I | S:1803–1884、4001–4044，login_test.dart:121–191 | 通过。本地 CLI 选择与退出、错误机器拒绝、远程收回、切换冲突重试。实际等待控制租约 30 秒，旧票据不能再发消息，控制期间写入不派发 |
| 036 | Agent 特有模式与向后兼容 | 1A03 | L3 | I | S:1319–1333、2249、N:1075–1099 | 通过。Codex 计划模式、旧能力拒绝和切回默认 |
| 037 | 创建和幂等重试 | 1A04 | L3 | I | S:864–865、3424–3428 | 通过。同键重试与变参冲突 |
| 038 | 续聊和历史读取 | 1A04 | L3 | I | S:1185–1195、N:1104–1111 | 通过。核对原生上下文和历史排序 |
| 039 | 跨机器续聊拒绝 | 1A04 | L3 | I | S:1189、2611 | 通过。错机器和错目录续聊 |
| 040 | 改名 | 1A04 | L3 | I | S:1451、2686 | 通过。改名和标题锁 |
| 041 | 置顶 | 1A04 | L3 | I | S:1453–1467 | 通过。全局与项目置顶、冲突拒绝 |
| 042 | 标题搜索 | 1A04 | L3 | I | S:1452、2563 | 通过。标题搜索大小写与分页上限 |
| 043 | 消息与 ID 搜索 | 1A04 | L3 | I | S:1102–1117 | 通过。消息、编号搜索及私有内容排除 |
| 044 | 归档和恢复 | 1A04 | L3 | I | S:1364–1391、1465–1467 | 通过。归档重试、恢复及忙时拒绝 |
| 045 | 删除归档会话与保护未归档会话 | 1A04 | L3 | I | S:1182、1228–1230 | 通过。归档前保护及删除不影响源会话 |
| 046 | 标为已读及未读筛选 | 1A04 | L3 | I | S:1012、1054–1083 | 通过。手动未读与版本冲突 |
| 047 | 活跃筛选与显示偏好 | 1A04 | W3 | I | F:786–789、925–937 | 通过。活跃筛选和重载保留 |
| 048 | 会话列表分页 | 1A04 | L3 | I | S:2531–2549 | 通过。42 个会话跨页无重复 |
| 049 | 消息历史翻页 | 1A04 | L3 | I | S:1035–1051、2550–2559、3431–3464 | 通过。空页、旧游标及上下文窗口 |
| 050 | 自动已读与设备回执 | 1A04 | K3 | I + K | browser-reads.cjs:40–97 | 通过。双浏览器已读同步与失效回执 |
| 051 | 按机器与项目分组 | 1A04 | W3 | I | F:557–578、1204–1205 | 通过。机器与项目分组、提交目录不串用 |
| 052 | 父子会话分组与解散 | 1B08 | B | I | S:2265–2303、4014–4016、4045–4057 | 通过。多级分组、跨空间及过时预览拒绝、定时与在途子任务解散。存在尚待核对的写入时拒绝解散，已解散任务的旧凭据失效，迟到结果不能复活任务 |
| 053 | 本地历史导入和去重 | 1A04 | L3 | I | N:1340–1449、S:3651–3757 | 通过。Codex 历史导入及重复、错误目录 |
| 055 | 分支与回退 | 1A04 | L3+W3 | I | N:1142–1226、F:1081–1094 | 通过。分支回退保留原工作区 |
| 057 | 按机器领取排队任务 | 1A05 | L4 | I | S:868、2504–2515 | 通过。领取归属与重复轮询 |
| 058 | 运行中阶段输出 | 1A05 | L4 | I | S:1470、3513–3537 | 通过。运行状态与工具进度 |
| 059 | 取消运行中和排队中的任务 | 1A05 | L4 | I | S:1488–1506、1537、3456–3464 | 通过。排队和运行中取消、拒绝迟到完成 |
| 060 | 延迟任务到期前不分发 | 1A05 | L4 | I | S:1502–1515 | 通过。定时未到不领取 |
| 061 | 定时到点投递 | 1A05 | L4 | I | S:2511–2529 | 通过。到期一次投递与事件顺序 |
| 062 | 长任务超时和离线补偿 | 1A05 | L4 | I | S:2585–2599 | 通过。超时中断、离线恢复与迟到上报 |
| 063 | SSE 初始通知与变更通知 | 1A05 | L4 | I | S:831–838 | 通过。SSE 初始快照与机器变更 |
| 064 | Web 重连及轮询回退 | 1A05 | W4+K4 | I + K | F:183–191、914–924、browser-reads.cjs:99–128 | 通过。503 后轮询及带游标重连 |
| 065 | SSE 断点重放 | 1A05 | L4 | I | S:873–892 | 通过。有效游标重放与过期恢复 |
| 066 | 增量文本实时展示 | 1A05 | L4 | I | N:1292–1321 | 通过。回环暂停期间验证增量可见 |
| 067 | 排队编辑和重排 | 1A05 | L4 | I | S:2575–2584 | 通过。编辑与置前，运行中拒绝 |
| 068 | 运行中转向 | 1A05 | L4 | I | N:1292–1321、S:3074–3102 | 通过。补充指令只送达目标轮次 |
| 070 | 阻止错误审批请求和 Runner 自批 | 1A03 | L3 | I | S:1633、3546 | 通过。过期、越权及跨空间回答拒绝 |
| 071 | 交互式问答 | 1A03 | L3+W3 | I | N:288、1338、S:2439–2480、question_test.dart | 通过。非敏感提问和输入选项，敏感字段过滤 |
| 073 | 工具调用详情与进度 | 1A05 | L4 | I | S:3513–3537 | 通过。嵌套工具状态恢复和详情脱敏 |
| 074 | Web 选择历史会话并发送 | 1A04 | W3 | I | F:1191–1216 | 通过。选择历史后继续发送 |
| 075 | Web 独立新会话发送 | 1A04 | W3+K3 | I + K | F:1200–1220、browser-reads.cjs:129–180 | 通过。新会话与原历史分离，重试去重见 037 |
| 076 | CLI 模型和推理强度参数传递 | 1A03 | L3 | I | N:1046、1104–1111 | 通过。模型与 xhigh 进入第二轮请求 |
| 077 | Web 模型与推理强度设置 | 1A03 | W3 | I | F:1214–1220、2015–2016 | 通过。模型强度设置和清除 |
| 078 | 动态发现模型和快速模式 | 1A03 | L3 | I | N:999–1018、S:2428–2443 | 通过。模型目录、快速模式和无效强度拒绝 |
| 079 | 附件上传与发送 | 1A06 | L5+W5+K5 | I + K | S:3304–3422、chunk_upload_test.dart、browser-reads.cjs:154–180 | 通过。错配与超限拒绝、失败清理、原样重试与逐字节核对 |
| 080 | 生成图片展示 | 1A06 | W5 | I | response_test.dart:32 | 通过。有界本地 PNG，拒绝非法图片 |
| 081 | Markdown 与代码块 | 1A06 | W5 | I | response_test.dart:46–74 | 通过。Markdown 和代码块，外部图片默认关闭 |
| 082 | 数学公式 | 1A06 | W5 | I | response_test.dart:46–74 | 通过。行内与块级公式 |
| 083 | 斜杠命令和技能提示 | 1A06 | L5+W5 | I | N:843–846、892、935–936，F:817–821 | 通过。斜杠命令、Codex 技能建议与选择 |
| 084 | 会话与文件引用 | 1A06 | L5+W5 | I | N:783、971–980，F:767–834 | 通过。文件和会话引用、跨目录拒绝 |
| 085 | 键盘快捷键 | 1A06 | W5+K5 | I + K | shortcuts.cjs:28–37、F:1191–1220 | 通过。浏览器搜索、未读跳转和草稿快捷键，Flutter 输入框回车与组合键发送 |
| 086 | 上下文与生成速率 | 1A06 | W5 | I | context_usage_test.dart、F:971、1064 | 通过。上下文估算、全轮平均和估算生成速率展示 |
| 087 | 精简视图 | 1A06 | W5 | I | F:1079–1083 | 通过。精简视图和偏好持久化 |
| 088 | spawn-peer 创建并投递首条消息 | 1B08 | B | I | S:1714–1721、2277–2279、2914–2939、3977–3999，N:1254–1271 | 通过。子会话继承目录、引擎、关联及首条消息，改引擎或递归授权被拒绝 |
| 089 | inspect-peer 查看历史 | 1B08 | B | I | S:1732–1745、2638–2665、2894–2907，N:1233–1239 | 通过。按 ID、短 ID 和链接查看历史，条数限制、越组拒绝与受限 MCP 查询 |
| 090 | search-peers 标题查找 | 1B08 | B | I | S:1721、1733、2569–2572、2634–2665 | 通过。标题查询、连字符、条数和同组可见边界 |
| 091 | ping-peer 唤醒并排队发送 | 1B08 | B | I | S:1742–1745、2911–2939、2960–2993、3064–3084，N:1240–1253 | 通过。排队唤醒、来源、回执去重，跨组、未经许可唤醒及伪造来源拒绝 |
| 092 | ping-peer 列表与过滤 | 1B08 | B | I | S:1737–1739、2634–2665、2906，N:1228–1232 | 通过。默认活跃、显式列出非活跃、受限同组可见及数量上限 |
| 093 | 文件和标准输入消息 | 1B08 | B | I | S:1719–1721、1740–1745、2277–2279、2922 | 通过。标准输入派生、文件唤醒、正文与文件混用拒绝 |
| 094 | 会话间受限身份与自动关联 | 1B08 | B | I | S:2614–2665、2901–2939、check_delegated_write_boundaries，N:1262–1269 | 通过。限制同行凭据的组与有效期。派生会话不继承写许可，委派、子任务、终端票据均不能申请、审批和领取 |
| 095 | 会话后台 job | 1B08 | B | I | S:195–252、2097–2214、2995–3005、3477–3509 | 通过。任务心跳、过期、重复终态只唤醒一次、离线完成与重启恢复、Codex 限定策略 |
| 096 | 任务关系图 | 1B08 | B | I | S:2716–2807 | 通过。关系事件去重、交接、回执及事件链接，跨空间与伪造主体拒绝 |
| 097 | 草稿清单 | 1B08 | B | I | S:1085–1098、1118–1171、1206、1239–1260 | 通过。草稿附件、幂等重试、数量限制、在用附件保护、跨空间及派生隔离。未核对从草稿直接排队 |
| 098 | MCP 集成 | 1B08 | B | I + R | S:2614–2665、2706–2708、2926–2939、3951–3999，N:1228–1270，release.py | 通过。MCP 工具协商、委派次数与只读上限。实际 Codex 回环调用列举、查看、唤醒和派生，私有 CA 另验列举 |
| 099 | Git 状态 | 1A06 | L5 | I | N:769–778、914–921 | 通过。已登记仓库状态与已有修改 |
| 100 | Git 差异 | 1A06 | L5 | I | N:919–931 | 通过。暂存与工作区差异、越界路径 |
| 101 | 文件浏览与搜索 | 1A06 | L5 | I | N:769–787、937–980 | 通过。文件预览、链接拒绝和目录搜索 |
| 102 | worktree | 1A06 | L5 | I | N:904–911、1125–1130 | 通过。工作树分支和原有修改隔离 |
| 104 | 远程终端 | 1B07 | B | I | S:1885–2096，F:1225–1275，terminal_input_test.dart | 通过。只读共享、分槽、输入挑战轮换、防重放、失效帧、进程更换与明确断开。真实 tmux 验证，未实等 15 分钟输入上限 |
| 105 | Web 窄屏布局 | 1A06 | W5 | I | F:822–834 | 通过。360×740 组件布局和发送两类引用 |
| 106 | PWA 安装和分享 | 1B09 | B9 | I | Flutter test/share.cjs:9–16、115–124、218–257 | 通过。Chromium 核对安装条件、standalone 清单、中文分享、一次性读取、退出清除及超限拒绝。未实测系统分享面板 |
| 111 | 推送通知 | 1B09 | B9 | I | browser-notices.cjs、push.cjs，Flutter test/share.cjs、login_test.dart | 通过。实际切到另一标签页，审批和完成仅显示计数。开关关闭、撤权或退出后无新提醒。仅验页面仍开的场景 |
| 113 | Hub 设置界面 | 1B09 | B9 | I | S:163–253、2215–2268，F:837–912，login_test.dart:21–26、95–115 | 通过。Codex 限定模式过滤不可用设置、拒绝非法更新和成员写入，退出限定模式并重启恢复配置 |
| 114 | 存储统计及管理 | 1B09 | B9 | I | S:1770–1772、1793–1799，F:982–992，login_test.dart:80–94 | 通过。SQLite 主库、WAL、SHM 大小与相对路径，刷新、成员拒绝、退出清理。仅验存储统计及权限 |
| 115 | 用量和配额 | 1B09 | B9 | I | S:1774–1799、2372–2424，N:1011–1020、1132–1139，F:276–341、982–1051 | 通过。日期、时区、权限、配额未启用、错误与部分可用。区分未上报和零消耗，未核对真实订阅余额或计费 |
| 116 | 活动记录 | 1B09 | B9 | I | S:1747–1762、1773、1793–1799，browser-notices.cjs·activity | 通过。CLI 和 REST 核对运行、等待和完成时间，跨空间同 ID 隔离，整 31 天可读，多 1 毫秒拒绝 |
| 117 | 健康检查 | 1C02 | — | R | release.py:171–190、245–275、450–452、495–505、528–538 | 通过。受限 HTTPS 健康、协议版本、机器认证，升级恢复和回退保持 Hub ID |
| 118 | REST 契约兼容 | 1C03 | — | I + O | candidate_online.py·rest_checks、fault_checks、run，candidate_online.cjs | 通过。登录、机器、问答、分页、重试和冲突用协议样本，真实 CLI 回环覆盖取消与迟到结果，线上两轮另验 |
| 119 | CLI 参数和错误码兼容 | 1A09 | L6+K6 | I + K + R | S:46–96、browser-reads.cjs:181–208 | 通过。启动、恢复、终端、JSON、超时退出与 Web 交叉续聊，限 003 约定范围 |

## 1A07 首发策略

dev a7ed038、API 196f1af 的 [Ubuntu Linux 和 Web 集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52458672944) 通过。S:46–119 的临时 Hub、SQLite 和本地 CLI 替身覆盖 Runner 只探测 Codex、doctor 检出混装、旧 Runner 上报多引擎时的能力过滤、旧 spawn、普通提交、续聊、分支拒绝、Codex 正常交付、已排队 Claude 和后台唤醒被拦截及解除后的恢复。默认多引擎回环套件通过。本项属于上线检查 07，不重复计入 95 项。

## 1A08 启动与恢复

dev d4401bf、API 4bf40e3 的 [Linux、Web 集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52461294489) 通过。S:46–113 的本地 Hub 与 SQLite 夹具核对双凭据、目录拒绝、同键重放与冲突、等待态终端租约、默认与全部目录最近会话、跨机、归档、桌面、续接 ID 歧义、控制权与目录撤销。CLI 端到端另在 1A09 验收。

## 1A10 同版只读试用

候选 dev bfe16cd，入口 6dd01ce，API 82ffcf1，CLI 34d31fd，Flutter ae1e990，Core 5c14280。[Linux 与 Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52469013621) 和 [Chromium、Firefox](https://github.com/farfarfun/funfleet-dev/actions/runs/52469011732) 共用这五个组件指针。以下为七项上线检查，独立于 95 个功能编号。

| 检查 | 同版定位 | 状态与范围 |
| --- | --- | --- |
| 01 | S:93–154、1047、1168 | 通过。控制台及机器双凭据，跨机器和跨空间拒绝 |
| 02 | browser-reads.cjs:129–152、N:466–531 | 通过。心跳过期、能力与目录变化、恢复后重新发送 |
| 03 | S:46–92、N:466–531、1117、1301–1322 | 通过。模型、强度、终端、退出码、真实 Codex 0.154.0 及回环历史 |
| 04 | F:816–828、browser-reads.cjs:154–201 | 通过。360 宽组件、Chromium 首条附件、CLI 续聊、页面恢复 |
| 05 | browser-reads.cjs:99–128、N:513–524、1301–1322 | 通过。Firefox 快照失败与补拉、输出、转向和 Hub 取消状态。进程退出证明留至 1B04 |
| 06 | N:466–531、917–993，S:1911、2022 | 通过。只读接口拒绝写请求，暂存区和工作区差异、路径边界、已有文件修改保留，未授权终端输入拒绝 |
| 07 | S:163–236、N:466–531 | 通过。全新临时 Hub，Runner 的 PATH 只提供 Codex、Node 和 Git，混装上报过滤与关闭回退另测 |

试用范围仅限单一可信所有者在临时 Linux 环境使用只读功能。模型服务在本地回环，浏览器场景由模拟 Runner 提交回报。未证明整个操作系统具备强制写隔离，也未开放受控写入、生产公网或多用户访问。

## 1B01 单次写入授权

dev 24c2f28、API b4c78fb 的 [集成运行](https://github.com/farfarfun/funfleet-dev/actions/runs/52488078756) 在 Ubuntu 上通过 [test/writes.py](../../../test/writes.py) 的 verify_approval。全新 SQLite、真实 Hub、模拟 Runner，旧轮询不能领取写入。默认开关关闭、错误机器、目录、隐藏路径、成员与执行机审批、变更范围、重放、四路并发、过期、重启与数据库拒绝跳过状态均已核对。后续任务另验真实隔离和写入。

## 1B02 离线容器

dev ed11373、Core b42518c、API f471db8 的 [isolation 作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52491371988/job/162390111273) 在 Ubuntu Docker 构建 Codex 0.154.0 镜像后通过。Runner 的 isolation_probe.cjs 核对用户与子进程 uid 65534、零有效能力、禁止提权、只读根、无主机凭据、仅回环接口及链接越界失败。test/writes.py 的 verify_isolation 另验浮动标签和缺失本地镜像均不声明写入能力，Hub 拒绝新写入。此项只验证隔离前提，未执行模型写入。

## 1B03 基线和隔离副本

dev 1771e22、API 54f6ac8、Core b42518c 的 [容器作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828/job/162403068163) 在 Linux Docker 中通过 [verify_edit](../../../test/writes.py)。临时仓库有一处未提交修改、一个链接和一个无关文件。Runner 拒绝链接，过期摘要没有触发模型请求。Codex CLI 0.154.0 通过一次性套接字连接回环 Responses 服务，无关文件内容、Runner 令牌未进入请求。副本中的示例数值从 41 改为 42，基线、原文件及 Git 状态保持不变。app-server 仅支持原有只读路径。

Linux 回归通过。Web 首次 [Chromium 推送为空](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828/job/162403068636)，[同版复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52495216828/job/162413102548) 通过。稳定性另在 1B09 核对。

## 1B04–05 中断、对账与副本处置

dev 5fe8914、API c8a6df6、Core cbbcb15、Flutter f4c2ff2 在 Ubuntu [全量回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52498213835) 及 [容器专项](https://github.com/farfarfun/funfleet-dev/actions/runs/52498213835/job/162413127838) 通过。1B04 首次在重连时误将过渡中的 unknown 当成终态。修正等待逻辑后仍要求最终为 review，核对中途终止 Runner、重启 Hub、丢弃拒绝、旧代次和旧结果拒绝、无重复执行、容器已退出。1B05 首次编译因内部 action 判别字段重名失败，修为 decision。对同一文件核对 diff、原文件漂移、重复保留和丢弃。已保留副本与工作目录均未被另一个任务的清理影响。

## 1B06–08 网页审阅、终端及协作

dev a9e8f0e 采用 API d4b9799、CLI 6c6f476、Flutter adf96ba、Core cbbcb15 和入口 6dd01ce。1B06 的 [Chromium 实测](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162431849652) 与 [HTTPS 安装包实测](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258341/job/162431635892) 均在 1440、360 像素宽执行撤销、丢弃、保留，核对重新登录后的任务与原文件内容。此前定位失败涉及无障碍标签合并、聚焦后的额外输入框和模型字段失焦，改为按字段定位并核对实际输入。Flutter 的 writes_test.dart 验证重复操作、失联与停止中、禁止未知状态清理及处置重试。浏览器使用真实 Hub 和隔离 Codex，模型为回环服务。

1B07 的 [smoke](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162430718910) 及 [Flutter 组件](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162430270649) 验证终端切换、断开与权限。1B08 另用 [native](https://github.com/farfarfun/funfleet-dev/actions/runs/52503258274/job/162430718944) 验证真实 Codex 和 MCP。模拟多机投递用于注入越权、错序和迟到结果，测试 Runner 驱动的写入权限用例另有 Docker 验证。终端控制阻塞本会话的写入领取，不阻塞其他会话独立获批的任务。归档与解散必须先处理在途写入。

## 1B09 通知、设置与管理

dev 04476f2，入口 6dd01ce、Core cbbcb15、API 91aeb24、CLI 6c6f476、Flutter e69a63a。按顺序复核 01–07、11–12，9/12 通过。[完整集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820)、[双浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52509023970)与[安装后 HTTPS](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002790)全部通过。临时机先安装了 Codex 0.154.0，使用回环模型，没有调用线上模型。

- [真实标签页切换](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820/job/162451374180)采用 Xvfb、有界面 Chromium、真实 Hub、脚本 Runner 与 Service Worker。关闭 Playwright 自己的焦点模拟后逐次核对页面隐藏，审批和结束通知仅显示数量。关闭开关、撤销授权、退出后无新增，已显示的提醒和会话内容按预期清除。同 ID 的活动记录不串空间，31 天加 1 毫秒被拒。
- [Flutter 与浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820/job/162449674796)验证安装条件、分享只取一次、统计时间范围与退出清理。配额未取得时显示不可用，统计无上报和确有零消耗分别显示。设置保留 Codex 策略与恢复，详见 106、111、113–116。
- [单次写入](https://github.com/farfarfun/funfleet-dev/actions/runs/52509002820/job/162451374230)验证模型必填、审批、CLI 和 Chromium 副本处置、失联和重启。重新连接后再次读取之前保留的非空差异，ID、路径、内容和漂移标记一致。中断的另一任务在确认实际退出后才允许丢弃。
