# 007 · 一期候选版本逐项证据

[分期计划](001-overview.md) · [范围与后移项](003-hapi-scope.md) · [执行记录](006-tracking.md) · [原清单](../../001-overview.md#逐项进度)

## 候选索引

每行的批次对应下表的提交、环境和运行链接。后续复验追加批次并只更新受影响行。基线定位到具体用例不等于首发通过。1C04 需在最终候选上逐行复核。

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

S 指 [test/smoke.py](../../../test/smoke.py) 的临时 Hub 与替身，N 指 [test/native.py](../../../test/native.py) 的真实 CLI 与回环模型，F 指 [conversation_test.dart](../../../apps/funfleet-client/test/conversation_test.dart) 的模拟 API。行号基于表中提交。其余 Dart 用例相对 apps/funfleet-client/test，脚本相对 test。标为「待验」的行只指出可复用入口和下一步，不以整个作业成功推断全部验收条件已满足。

## 95 项分工

| 编号 | 功能 | 任务 | 批次 | 用例定位 | 结论和待核对边界 |
| --- | --- | --- | --- | --- | --- |
| 001 | Linux x64 构建及构件下载入口 | 1C01 | L | ci.yml·upload-artifact | 待验。核对正式版和调试版区分及下载摘要 |
| 002 | Flutter Web 发布构件 | 1C01 | W | ci.yml·flutter build web | 待验。与 Linux release 同版安装 |
| 003 | Rust 工作区测试和格式检查 | 1A01 | L | ci.yml·cargo fmt/test --workspace | 通过。工作区格式与锁定依赖测试 |
| 004 | Flutter 静态分析和交互测试 | 1A01 | W | ci.yml·flutter analyze/test | 通过。静态分析、交互测试及 Web 构建 |
| 005 | 历史 SQLite 表升级并保留旧记录 | 1A01 | L | S:239–269、check_archive | 通过。无版本文字库、v5 附件库升级和重开，核对同 ID 跨空间隔离与附件字节 |
| 007 | 自动安装和升级 | 1C01 | L | installer.py | 待验。复验空机安装、原版本升级及回退 |
| 008 | 远程部署与中继隧道 | 1C02 | L | relay.py | 待验。离线隧道用例不覆盖正式域名、TLS 和 SSE 代理 |
| 009 | 控制台令牌认证与 Runner 越权拒绝 | 1A02 | L2 | S:432–442、587–600 | 通过。无效令牌、伪造 JWT、Runner 读控制台与用户凭据轮询均拒绝 |
| 010 | 按机器凭据隔离任务 | 1A02 | L2 | S:646、967、1260–1267 | 通过。同一空间错误机器无法领取、续聊或停止其他机器任务 |
| 011 | 机器上线和 Agent 发现 | 1A02 | L2+K2 | S:609–616、757–774、browser-reads.cjs | 通过。机器上线、Web 能力移除和恢复 |
| 012 | 心跳离线及恢复 | 1A02 | L2+K2 | S:2252–2258、browser-reads.cjs | 通过。心跳过期禁止提交，原机器重连后可发送 |
| 013 | 多命名空间数据隔离 | 1A02 | L2 | S:262–269、671–675、849、908–913 | 通过。同编号消息、附件与跨空间导出隔离 |
| 014 | 设备配对与绑定 | 1A02 | L2 | S:482–496 | 通过。被替换及已使用的配对码均拒绝，未实测等待自然过期 |
| 017 | 所有者与成员权限 | 1A02 | L2 | S:587–598 | 通过。成员读取用量和存储返回 403，限现有空间模型 |
| 018 | Runner 服务管理及诊断 | 1A02 | L2 | S:1255–1268、3632–3686 | 通过。诊断、Supervisor 重启与忙时保护 |
| 019 | 多工作目录选择 | 1A02 | L2+K2 | S:2067–2079、2348–2361、browser-reads.cjs | 通过。拒绝未登记目录与跨目录恢复 |
| 020 | 同机并行会话 | 1A02 | L2 | S:2348–2357 | 通过。同机双目录并发且同会话串行 |
| 021 | Codex CLI 两轮上下文 | 1A03 | L3 | N:965–1051、S:2092–2100 | 通过。exec 和 app-server 两轮分别校验首轮随机标识和回复，错误 ID 不接收新输出 |
| 032 | 三种已测 CLI 的在线模型验证 | 1C03 | L | N:929、online.yml → online.py（未运行） | 待验。N 回环只作预检，另需授权的线上两轮证据 |
| 033 | Codex app-server 双向交互 | 1A03 | L3 | N:1228–1274、S:2209–2273 | 通过。app-server 转向、提问、只读和缺失原生历史 |
| 035 | 本地终端与远程接管 | 1B07 | B | S:1803–1884、4001–4044，login_test.dart:121–191 | 通过。本地 CLI 选择与退出、错误机器拒绝、远程收回、切换冲突重试。实际等待控制租约 30 秒，旧票据不能再发消息，控制期间写入不派发 |
| 036 | Agent 特有模式与向后兼容 | 1A03 | L3 | S:1104–1118、2019、N:1015–1039 | 通过。Codex 计划模式、旧能力拒绝和切回默认 |
| 037 | 创建和幂等重试 | 1A04 | L3 | S:649–650、3194–3198 | 通过。同键重试与变参冲突 |
| 038 | 续聊和历史读取 | 1A04 | L3 | S:970–980、N:1044–1051 | 通过。核对原生上下文和历史排序 |
| 039 | 跨机器续聊拒绝 | 1A04 | L3 | S:974、2381 | 通过。错机器和错目录续聊 |
| 040 | 改名 | 1A04 | L3 | S:1236、2456 | 通过。改名和标题锁 |
| 041 | 置顶 | 1A04 | L3 | S:1238–1252 | 通过。全局与项目置顶、冲突拒绝 |
| 042 | 标题搜索 | 1A04 | L3 | S:1237、2333 | 通过。标题搜索大小写与分页上限 |
| 043 | 消息与 ID 搜索 | 1A04 | L3 | S:887–902 | 通过。消息、编号搜索及私有内容排除 |
| 044 | 归档和恢复 | 1A04 | L3 | S:1149–1176、1250–1252 | 通过。归档重试、恢复及忙时拒绝 |
| 045 | 删除归档会话与保护未归档会话 | 1A04 | L3 | S:967、1013–1015 | 通过。归档前保护及删除不影响源会话 |
| 046 | 标为已读及未读筛选 | 1A04 | L3 | S:797、839–868 | 通过。手动未读与版本冲突 |
| 047 | 活跃筛选与显示偏好 | 1A04 | W3 | F:780–783、919–931 | 通过。活跃筛选和重载保留 |
| 048 | 会话列表分页 | 1A04 | L3 | S:2301–2319 | 通过。42 个会话跨页无重复 |
| 049 | 消息历史翻页 | 1A04 | L3 | S:820–836、2320–2329、3201–3234 | 通过。空页、旧游标及上下文窗口 |
| 050 | 自动已读与设备回执 | 1A04 | K3 | browser-reads.cjs:40–97 | 通过。双浏览器已读同步与失效回执 |
| 051 | 按机器与项目分组 | 1A04 | W3 | F:551–572、1178–1179 | 通过。机器与项目分组、提交目录不串用 |
| 052 | 父子会话分组与解散 | 1B08 | B | S:2265–2303、4014–4016、4045–4057 | 通过。多级分组、跨空间及过时预览拒绝、定时与在途子任务解散。未核对写入阻止解散，已解散任务的旧凭据失效，迟到结果不能复活任务 |
| 053 | 本地历史导入和去重 | 1A04 | L3 | N:1276–1385、S:3421–3527 | 通过。Codex 历史导入及重复、错误目录 |
| 055 | 分支与回退 | 1A04 | L3+W3 | N:1082–1166、F:1055–1068 | 通过。分支回退保留原工作区 |
| 057 | 按机器领取排队任务 | 1A05 | L4 | S:653、2274–2285 | 通过。领取归属与重复轮询 |
| 058 | 运行中阶段输出 | 1A05 | L4 | S:1255、3283–3307 | 通过。运行状态与工具进度 |
| 059 | 取消运行中和排队中的任务 | 1A05 | L4 | S:1273–1291、1322、3226–3234 | 通过。排队和运行中取消、拒绝迟到完成 |
| 060 | 延迟任务到期前不分发 | 1A05 | L4 | S:1287–1300 | 通过。定时未到不领取 |
| 061 | 定时到点投递 | 1A05 | L4 | S:2281–2299 | 通过。到期一次投递与事件顺序 |
| 062 | 长任务超时和离线补偿 | 1A05 | L4 | S:2355–2369 | 通过。超时中断、离线恢复与迟到上报 |
| 063 | SSE 初始通知与变更通知 | 1A05 | L4 | S:616–623 | 通过。SSE 初始快照与机器变更 |
| 064 | Web 重连及轮询回退 | 1A05 | W4+K4 | F:182–190、908–918、browser-reads.cjs:99–128 | 通过。503 后轮询及带游标重连 |
| 065 | SSE 断点重放 | 1A05 | L4 | S:658–677 | 通过。有效游标重放与过期恢复 |
| 066 | 增量文本实时展示 | 1A05 | L4 | N:1228–1257 | 通过。回环暂停期间验证增量可见 |
| 067 | 排队编辑和重排 | 1A05 | L4 | S:2345–2354 | 通过。编辑与置前，运行中拒绝 |
| 068 | 运行中转向 | 1A05 | L4 | N:1228–1257、S:2844–2872 | 通过。补充指令只送达目标轮次 |
| 070 | 阻止错误审批请求和 Runner 自批 | 1A03 | L3 | S:1418、3316 | 通过。过期、越权及跨空间回答拒绝 |
| 071 | 交互式问答 | 1A03 | L3+W3 | N:298、1274、S:2209–2250、question_test.dart | 通过。非敏感提问和输入选项，敏感字段过滤 |
| 073 | 工具调用详情与进度 | 1A05 | L4 | S:3283–3307 | 通过。嵌套工具状态恢复和详情脱敏 |
| 074 | Web 选择历史会话并发送 | 1A04 | W3 | F:1165–1190 | 通过。选择历史后继续发送 |
| 075 | Web 独立新会话发送 | 1A04 | W3+K3 | F:1174–1194、browser-reads.cjs:99–141 | 通过。新会话与原历史分离，重试去重见 037 |
| 076 | CLI 模型和推理强度参数传递 | 1A03 | L3 | N:986、1044–1051 | 通过。模型与 xhigh 进入第二轮请求 |
| 077 | Web 模型与推理强度设置 | 1A03 | W3 | F:1188–1194、1989–1990 | 通过。模型强度设置和清除 |
| 078 | 动态发现模型和快速模式 | 1A03 | L3 | N:939–958、S:2198–2213 | 通过。模型目录、快速模式和无效强度拒绝 |
| 079 | 附件上传与发送 | 1A06 | L5+W5+K5 | S:3074–3192、chunk_upload_test.dart、browser-reads.cjs:154–180 | 通过。错配与超限拒绝、失败清理、原样重试与逐字节核对 |
| 080 | 生成图片展示 | 1A06 | W5 | response_test.dart:32 | 通过。有界本地 PNG，拒绝非法图片 |
| 081 | Markdown 与代码块 | 1A06 | W5 | response_test.dart:46–74 | 通过。Markdown 和代码块，外部图片默认关闭 |
| 082 | 数学公式 | 1A06 | W5 | response_test.dart:46–74 | 通过。行内与块级公式 |
| 083 | 斜杠命令和技能提示 | 1A06 | L5+W5 | N:783–786、832、875–876，F:811–815 | 通过。斜杠命令、Codex 技能建议与选择 |
| 084 | 会话与文件引用 | 1A06 | L5+W5 | N:723、911–920，F:761–828 | 通过。文件和会话引用、跨目录拒绝 |
| 085 | 键盘快捷键 | 1A06 | W5+K5 | shortcuts.cjs:28–37、F:1165–1194 | 通过。浏览器搜索、未读跳转和草稿快捷键，Flutter 输入框回车与组合键发送 |
| 086 | 上下文与生成速率 | 1A06 | W5 | context_usage_test.dart、F:965、1038 | 通过。上下文估算、全轮平均和估算生成速率展示 |
| 087 | 精简视图 | 1A06 | W5 | F:1053–1057 | 通过。精简视图和偏好持久化 |
| 088 | spawn-peer 创建并投递首条消息 | 1B08 | B | S:1714–1721、2277–2279、2914–2939、3977–3999，N:1254–1271 | 通过。子会话继承目录、引擎、关联及首条消息，改引擎或递归授权被拒绝 |
| 089 | inspect-peer 查看历史 | 1B08 | B | S:1732–1745、2638–2665、2894–2907，N:1233–1239 | 通过。按 ID、短 ID 和链接查看历史，条数限制、越组拒绝与受限 MCP 查询 |
| 090 | search-peers 标题查找 | 1B08 | B | S:1721、1733、2569–2572、2634–2665 | 通过。标题查询、连字符、条数和同组可见边界 |
| 091 | ping-peer 唤醒并排队发送 | 1B08 | B | S:1742–1745、2911–2939、2960–2993、3064–3084，N:1240–1253 | 通过。排队唤醒、来源、回执去重，跨组、未经许可唤醒及伪造来源拒绝 |
| 092 | ping-peer 列表与过滤 | 1B08 | B | S:1737–1739、2634–2665、2906，N:1228–1232 | 通过。默认活跃、显式列出非活跃、受限同组可见及数量上限 |
| 093 | 文件和标准输入消息 | 1B08 | B | S:1719–1721、1740–1745、2277–2279、2922 | 通过。标准输入派生、文件唤醒、正文与文件混用拒绝 |
| 094 | 会话间受限身份与自动关联 | 1B08 | B | S:2614–2665、2901–2939、check_delegated_write_boundaries，N:1262–1269 | 通过。限制同行凭据的组与有效期。派生会话不继承写许可，委派、子任务、终端票据均不能申请、审批和领取 |
| 095 | 会话后台 job | 1B08 | B | S:195–252、2097–2214、2995–3005、3477–3509 | 通过。任务心跳、过期、重复终态只唤醒一次、离线完成与重启恢复、Codex 限定策略 |
| 096 | 任务关系图 | 1B08 | B | S:2716–2807 | 通过。关系事件去重、交接、回执及事件链接，跨空间与伪造主体拒绝 |
| 097 | 草稿清单 | 1B08 | B | S:1085–1098、1118–1171、1206、1239–1260 | 通过。草稿附件、幂等重试、数量限制、在用附件保护、跨空间及派生隔离。未核对从草稿直接排队 |
| 098 | MCP 集成 | 1B08 | B | S:2614–2665、2706–2708、2926–2939、3951–3999，N:1228–1270，release.py | 通过。MCP 工具协商、委派次数与只读上限。实际 Codex 回环调用列举、查看、唤醒和派生，私有 CA 另验列举 |
| 099 | Git 状态 | 1A06 | L5 | N:709–718、854–861 | 通过。已登记仓库状态与已有修改 |
| 100 | Git 差异 | 1A06 | L5 | N:859–871 | 通过。暂存与工作区差异、越界路径 |
| 101 | 文件浏览与搜索 | 1A06 | L5 | N:709–727、877–920 | 通过。文件预览、链接拒绝和目录搜索 |
| 102 | worktree | 1A06 | L5 | N:844–851、1065–1070 | 通过。工作树分支和原有修改隔离 |
| 104 | 远程终端 | 1B07 | B | S:1885–2096，F:1202–1252，terminal_input_test.dart | 通过。只读共享、分槽、输入挑战轮换、防重放、失效帧、进程更换与明确断开。真实 tmux 验证，未实等 15 分钟输入上限 |
| 105 | Web 窄屏布局 | 1A06 | W5 | F:816–828 | 通过。360×740 组件布局和发送两类引用 |
| 106 | PWA 安装和分享 | 1B09 | W | share.cjs | 待验。Chromium 分享及安装条件 |
| 111 | 推送通知 | 1B09 | L | push.cjs | 待验。需补实际后台提醒和退出后不泄漏 |
| 113 | Hub 设置界面 | 1B09 | L+W | S:3224、F:896–902 | 待验。设置变更、持久化和旧端回退 |
| 114 | 存储统计及管理 | 1B09 | L | S:1550、1571–1572 | 待验。存储统计及成员拒绝 |
| 115 | 用量和配额 | 1B09 | L | S:1553–1572、2133 | 待验。用量时区、配额缺失和限权 |
| 116 | 活动记录 | 1B09 | L | S:1525–1551 | 待验。活动时间范围与空间隔离 |
| 117 | 健康检查 | 1C02 | L | S:432–435 | 待验。健康检查、版本与公网可用性 |
| 118 | REST 契约兼容 | 1C03 | L | S:813–829、3170–3221 | 待验。常用 REST 组合、错误与重试，需线上交叉续聊 |
| 119 | CLI 参数和错误码兼容 | 1A09 | L6+K6 | S:46–96、browser-reads.cjs:181–201 | 通过。启动、恢复、终端、JSON、超时退出与 Web 交叉续聊，限 003 约定范围 |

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
