# 011 · 二至六期开发与隔离验证

[开发任务单](005-collaboration-backlog.md) · [进度与问题记录](006-tracking.md) · [团队配置](../../010-team-setup.md) · [未验证清单](../../001-overview.md)

2026-12-30（上海时间），`development/team-collaboration`。本轮按所有者确认的范围统计开发和 GitHub Actions 隔离验证。二期 8/8、三期 6/6、四期 8/8、五期 5/5、六期 8/8，共 35/35。加上已发布的[一期个人版](009-personal-release.md) 24/24，开发计划合计 59/59。每一行代表一项计划任务，未将测试数量或用户操作步骤重复计入。

本轮使用合成业务数据，身份、模型和各个平台均由本地回环服务模拟。未接入真实 Casdoor、模型账号或真实 IM 收件人。团队功能默认关闭。正式版与 FunDeploy 的个人安装项仍为 v0.1.0。真实应用验收、发版、合入主分支和生产部署另行处理。

## 版本与作业

本页保留六期开发基线的程序、测试提交和验收条件。后续预发布版的修正、官方 Casdoor 临时实例及同版验证另见[预发布记录](012-rc.md)。

| 仓库 | 被测提交 |
| --- | --- |
| funfleet-dev | [`9fe461e9b92631bf6ea0ba05b71f301c5cf37f60`](https://github.com/farfarfun/funfleet-dev/commit/9fe461e9b92631bf6ea0ba05b71f301c5cf37f60) |
| funfleet | [`260d89edde297f3c0293c04973676916964983ff`](https://github.com/farfarfun/funfleet/commit/260d89edde297f3c0293c04973676916964983ff) |
| funfleet-api | [`bde4c0574733815cac9bae3061beb4b4c79bbf04`](https://github.com/farfarfun/funfleet-api/commit/bde4c0574733815cac9bae3061beb4b4c79bbf04) |
| funfleet-cli | [`47737ec4c7c6466672ea47831e21673466487104`](https://github.com/farfarfun/funfleet-cli/commit/47737ec4c7c6466672ea47831e21673466487104) |
| funfleet-client | [`34ac85b518c29c0658420e55f3f8122642f8974b`](https://github.com/farfarfun/funfleet-client/commit/34ac85b518c29c0658420e55f3f8122642f8974b) |
| funfleet-core | [`d009f2d04083b42fe719415746872be8879bd803`](https://github.com/farfarfun/funfleet-core/commit/d009f2d04083b42fe719415746872be8879bd803) |

[集成 52581311190](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190) **11/11 通过**，[候选包 52581311179](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179) **3/3 通过**。两个工作流在上表同一工作区提交的首次运行均成功。

Flutter 静态分析通过，组件测试 73/73，无点击未命中警告。Linux 常规 Rust 测试通过 50 项。依赖独立 Hub 和 Codex 套接字的 `desktop::tests::external_owner` 在常规作业中标为忽略，由[原生工具作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360492)单独执行并通过。

[临时试用构件](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179/artifacts/18170912987)由候选工作流首次运行生成，按上传时设置于 2027-01-29 02:11（上海时间）到期。下面是外层归档内各文件的 SHA-256。Hub 使用轻量包，专用执行机才需要离线镜像。参见[取得团队试用包](../../010-team-setup.md#取得团队试用包)。这些构件没有发布到正式页。

| 文件 | SHA-256 |
| --- | --- |
| `funfleet-linux-x64.tar.gz` | `0d42f65abebfcdaa25b314fdc2e9d8769148fdea25158bf138a0e670c780af1e` |
| `funfleet-linux-x64-bundle.zip` | `2d21cd9d1e69515bbe44a34b6e933e5195496c54b9b225a4ae5087caea3ff7f9` |

| 作业 | 验证方式 |
| --- | --- |
| [Linux](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162698658205)、[Flutter](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162698658358)、[Web](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162698657581) | Rust 格式、工作区测试和调试构建。Flutter 分析与组件测试，另行构建 Web 并运行分享入口回归 |
| [团队集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360413) | `test/team.py` 启动临时 Hub 与 SQLite，调用 OIDC、Git 对象、模型和渠道的回环替身。按任务检查允许路径与拒绝路径，另为异机恢复创建并备份全新的合成库 |
| [浏览器和四端](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699934480) | Chromium 驱动两个独立的 Flutter Web 会话。另用全新的数据库驱动同一 Hub 上的 Flutter、Telegram 和钉钉页面及 Node 中的微信 Page 逻辑。核对消息和审批 |
| [执行隔离](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699934644) | Docker 中的真实 Codex 进程、回环模型和专用 Linux 资源。检查输入和技能、单次审批、文件差异与撤销清理 |
| [跨机恢复](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162700012812) | 第二台 GitHub 托管 Linux 虚拟机下载同次 Hub、Web 和合成快照，替换配置与身份签名密钥，逐项核准后重读附件、恢复写入并核对队列 |
| [个人版回归](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360449)、[原生工具](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360492)、[适配器](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699360445)、[通知](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311190/job/162699934606) | 兼容性检查和个人版已有流程。跨引擎的个人会话测试不代表团队版已支持该引擎 |
| [原基线](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179/job/162698657901)、[候选包](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179/job/162698658506)、[安装与受限 HTTPS](https://github.com/farfarfun/funfleet-dev/actions/runs/52581311179/job/162700634525) | 验证安装、代理白名单、端口 8820、旧凭据拒绝、OIDC 发起与取消、渠道静态页面、个人版回退。正式构建不接受回环测试模式 |

下表的 Python 文件及 `team-browser.cjs` 位于工作区 [test](../../../test/)。Flutter 组件测试位于 [客户端 test](https://github.com/farfarfun/funfleet-client/tree/34ac85b518c29c0658420e55f3f8122642f8974b/test/)，四端用例 `clients.cjs` 位于[渠道测试目录](https://github.com/farfarfun/funfleet-client/tree/34ac85b518c29c0658420e55f3f8122642f8974b/channels/test/)。

## 二期受邀团队

| 任务 | 能力 | 隔离验证结果 | 对应用例 | 边界与剩余验证 |
| --- | --- | --- | --- | --- |
| 2A01 | 身份与迁移 | 新旧认证主体和数据分库。错误结构整笔回滚，旧共享凭证不能认领真人 | team.py · check_migration、check_login | 旧历史只读。迁移前另备份个人库和附件 |
| 2A02 | 统一登录 | 授权码和 PKCE S256，校验签名、签发者、受众、nonce、UserInfo。拒绝错误密钥、重放、超期和取消后的回调 | team.py · check_login，release_team.py | 需真实 Casdoor 应用和精确回调联调 |
| 2A03 | 账号与客户端 | 引导认领、并发登录、邀请撤回和耗尽、同名不同主体、设备列表、独立退出和缓存失效 | team.py · check_login，team-browser.cjs，team_test.dart | 真实受邀账号及其跨设备退出待验 |
| 2A04 | 身份与审计 | 本机和全设备撤销、签名后通道退出、防重放、禁用重验。认证中断时敏感写入返回 503 | team.py · check_login | 上游没有事件时以短会话兜底，实际传播时间待测 |
| 2A05 | 项目与客户端 | 两人两个项目，多目录、成员角色、邀请和所有权转移。拒绝删除末位所有者、越权操作与版本冲突 | team.py · check_projects，team-browser.cjs，team_test.dart | 每个资源独占机器名，访客无资源列表 |
| 2A06 | 资源授权 | 按用户、空间、项目、入群起点与逐条版本核验搜索、引用、历史、订阅、私有附件和已选正文导出。旧凭据及渠道不能代为导出 | team.py · check_projects，team_im.py · check_history，team_tasks.py，team_channels.py，team-browser.cjs | Web 单次 1–32 条正文，排除附件与任务卡。已下载副本不能撤回 |
| 2A07 | 执行机 | 专用凭据与目录、离线容器、临时 HOME。拒绝重用绑定、共享令牌、链接和越界路径，模型输入无同仓其他文件或环境标识 | team_runner.py，writes.py | Linux x64 专用执行环境，不同租户不能共享宿主凭据或工作树 |
| 2A08 | 集成与恢复 | 停用后现有 SSE 关闭、重连失败。在途撤权停止，隔离迟到结果。恢复后清除设备和执行许可，个人版回归独立运行 | team.py · check_login，team_runner.py，team_recovery.py | 真实 Casdoor 撤权仍需复验 |

## 三期自有群聊

| 任务 | 能力 | 隔离验证结果 | 对应用例 | 边界与剩余验证 |
| --- | --- | --- | --- | --- |
| 3A01 | 群与成员 | 独立单聊、普通群、项目群、成员代次和可读起点。重入不恢复旧历史，关闭会话不删除任务记录 | team_im.py · check_history、project_room，team_tasks.py · run | 项目成员关系与群关系分开维护 |
| 3A02 | 消息一致性 | 并发单调编号、同键去重、内容冲突、引用、提及、编辑及撤回。数据库忙时回滚，同键重发一次 | team_im.py · check_history，team_recovery.py | 设备需要保留重试键，第三方回执另行核对 |
| 3A03 | 消息客户端 | 桌面和窄屏 Chromium 同群、成员设置、历史分页、丢失回执重发。退群及角色降级后清理列表、正文与弹窗 | team-browser.cjs，team_chat_test.dart，team_im.py | 覆盖 Flutter Web，未验原生手机包 |
| 3A04 | 增量同步 | 同账号双设备 SSE 同步已读，另一人未读独立，旧游标不倒退。隐藏事件推进游标，4,100 个事件的缺口在重启后触发重新同步 | team_im.py，team_chat_test.dart | SSE 仅通知刷新，断线后重新鉴权获取可见内容 |
| 3A05 | 固定助手 | 按稳定 ID 提及，同名不串人，重复提交只触发一次，模型回复中的提及不产生下一轮。禁用工具与外部动作 | team_im.py · check_discussion，team-browser.cjs | 讨论使用无状态 Responses 协议，不创建执行任务 |
| 3A06 | 跨群隔离 | 同一 Codex 助手加入两个项目群，独立标记核对实际请求。移除、预算不足、取消和迟到回复不补发 | team_im.py · check_discussion、check_mode，team-browser.cjs | 模型服务使用回环替身，不复用原生会话 |

## 四期角色与技能

| 任务 | 能力 | 隔离验证结果 | 对应用例 | 边界与剩余验证 |
| --- | --- | --- | --- | --- |
| 4A01 | 技能中心 | 创建、分类搜索和本地导入，校验私人、空间、项目可见性。拒绝越界、外部链接、脚本、未知依赖和超限 | team_im.py · check_catalog，team_assets_test.dart，team-browser.cjs | 预览仅处理受限的文本素材，不运行脚本 |
| 4A02 | 版本与导入 | 公开 GitHub 仓库按固定提交及子目录导入。拒绝重定向、内网 URL、特殊条目、截断树和对象不符。普通成员转交未发布草稿后不能再读取，审核发布后可见。引用、回退和停用保持版本边界 | team_im.py · check_git_import、check_catalog、check_transfer，Core source 单测 | Git 对象来自回环替身，未验真实 GitHub 限流、私有仓库及其他托管站点 |
| 4A03 | 职业与角色 | 无项目建角色，同模板多实例独立。编辑人格、头像、规则与偏好，升级、回退和项目角色转交保留 ID。旧所有者不再有编辑权。范围变更重验权限和依赖，阻断旧版本和记忆，复制不带私有记录 | team_im.py · check_catalog、check_agent_scope、check_transfer、check_memory，team_assets_test.dart | 调整范围须先退出所有会话。旧内容隔离存档，切回不恢复。真实模型人格表现待测 |
| 4A04 | 技能加载 | 常驻、按需、手动按权限加载。审批前展示来源、版本和实际选择，Runner 只能接收所选正文。紧急停用使在途审批失效 | team_im.py，team_tasks.py · check_skill_revocation，team-browser.cjs，team_runner.py | 任务按操作说明匹配，模型端读取测试标记，未调用真实模型服务 |
| 4A05 | 记忆与隐私 | 六类记忆、关系、中文检索、更正与遗忘。成员重入和权限变化重新授权。撤回来源后，直接与间接助手回答失效，保留手写消息 | team_im.py · check_memory、check_task_memory、check_source_invalidation | 查询「积分兑换」的授权命中样本见下文，未评估语义召回率 |
| 4A06 | 经验审核 | 候选经验、受限内容筛查、人工审核与技能建议。拒绝不改变角色。限制请求预算并拒绝未获准模型及工具输出 | team_im.py · check_catalog、check_memory、check_mode，模型解析单测 | 人工复核仍然必要，未验证真实计费或全量敏感信息识别 |
| 4A07 | 讨论调度 | 提及、主持人提议邀请、主动筛选和停止。当前步骤冻结，显式插话绑定话题、讨论代次与权限。主持人不得选择受限候选 | team_im.py · check_mode，team_discussion_test.dart | 单话题只有一个活动讨论，普通跟帖不会自动进入进行中的模型请求 |
| 4A08 | 多人协作 | 两人三 Agent 三种模式逐一检查正常发言、超时、预算、人工停止、撤权、分片中断和同话题冲突。PNG、私有附件、回复及撤回下载检查 | team_im.py · check_history、check_mode，team_chat_test.dart | 单附件上限 1 MiB。外部收件人已保存的副本无法保证删除 |

## 五期任务执行

| 任务 | 能力 | 隔离验证结果 | 对应用例 | 边界与剩余验证 |
| --- | --- | --- | --- | --- |
| 5A01 | 任务建议 | 选择来源、项目、接收群、角色、资源、范围和预算。预览不入队，文字同意无效，撤回来源或访客委托失败 | team_tasks.py · run，team-browser.cjs，team_tasks_test.dart | 从获准的项目群发起，由真人填写执行指令 |
| 5A02 | 确认与审批 | 并发确认只建一个任务。审批绑定文件、模型、角色、技能、代次与期限。拒绝错误摘要、过期审批、他人和机器自批 | team_tasks.py · launch、complete、check_skill_revocation，team-browser.cjs | 只批准一次模型调用。变更后必须重新预览 |
| 5A03 | 隔离执行 | 专用 Runner 领取、心跳和授权。拒绝漂移、未跟踪和链接文件，执行中撤权并清理，失联占用资源直至人工核对 | team_runner.py，team_tasks.py · run，team_recovery.py | 单个受支持的文本文件，最多 32 KiB。仅返回评审或副本差异，不自动合并 |
| 5A04 | 结果可见性 | 单张任务卡跟进状态，屏蔽访客、来源已失效的详情和迟到回报。无群权限的项目所有者只能核对失联所需字段 | team_tasks.py，team-browser.cjs，team_tasks_test.dart | 核对入口不授予群史、路径和结果访问权 |
| 5A05 | 跨群交付 | 需求群选取两条消息，内部群接收任务。人工确认目的群与受众后只发布摘要，重复确认不重复发言，渠道故障独立核对 | team_channels.py · check_review、check_outbox，team_tasks.py · publish_case | 四端均使用测试身份。回执不明时不自动重投 |

## 六期渠道与恢复

| 任务 | 能力 | 隔离验证结果 | 对应用例 | 边界与剩余验证 |
| --- | --- | --- | --- | --- |
| 6A01 | 账号绑定 | 平台登录和 Web 两端确认一次性挑战。核对稳定用户 ID、两个企业同名员工、错绑、解绑、应用隔离与订阅预览 | team_channels.py · pair、check_pairs、check_revocation，team_channels_test.dart | 原个人版 Telegram 绑定不继承。真实账号仍需逐个平台核对 |
| 6A02 | 认证与投递 | 回调认证、收件冲突和去重、同事务登记投递。按路由重试和限流，永久失败与未知回执分开。发送中重启、解绑或暂停不重复派发 | team_channels.py · check_routing、check_outbox、check_configuration、check_revocation | 外部平台没有全局恰好一次保证。未知结果先人工核对 |
| 6A03 | Telegram | Bot 引用 81、82 分别回原群，话题与引用冲突转人工选择。Mini App 依群 ID 区分同名群，重新选群后确认。检查迟到启停指令及话题停用 | team_channels.py · check_routing、check_bot_commands、check_configuration，clients.cjs | Bot、私聊话题授权和 Mini App 真机待验 |
| 6A04 | 微信小程序 | 页面执行登录、配对、邀请、重复扫码和前台补拉。恢复后可分页翻阅共 66 条、合计超过 1 MiB 的消息，单次 setData 小于 1 MiB | team_channels.py · create_rooms、check_pairs、browser，clients.cjs | 在 Node 中运行小程序页面逻辑，微信运行时、真机与正式域名待验 |
| 6A05 | 微信提醒 | 拒绝和额度用尽仍能聊天，模板变更使旧同意失效。页面点击重新授权、回环提醒送达及撤销登录后重新配对 | team_channels.py · check_wechat、check_configuration，clients.cjs | 类目、模板审批、真机订阅和真实送达待验 |
| 6A06 | 钉钉 | 工作台登录与应用机器人单聊。隔离跨企业同一员工编号，限制短期回复地址，核对过期降级、限流、暂停和企业范围变更 | team_channels.py · check_ding、check_configuration、check_revocation，clients.cjs | 实际组织、工作台可见范围及主动单聊权限待验。企业撤权由管理员操作 |
| 6A07 | 四端同群 | Flutter、微信、钉钉、Telegram 核对同群 8 条消息的 ID、作者、顺序和引用。同名群重选、重复回调、老王总结、内部任务经 Flutter 审阅后只发布一次摘要 | team_channels.py · check_review、browser，clients.cjs，team-browser.cjs | 四端界面与服务协议分层验证，未向真实账号发信 |
| 6A08 | 单 Hub 恢复 | 4 路并发、SQLite 写锁 503、幂等重试、密钥轮换和篡改拒绝。在第二台虚拟机恢复同版 Hub 与 Web，复核数据缺口、附件、旧许可和未知结果 | team_recovery.py、team_host_recovery.py，release_team.py | 临时 Linux 虚拟机、合成样本。生产异机恢复、真实断电和持续高负载待验 |

## 可复核的场景

- **账号停用**。在回环环境中，本地会话停用到现有事件流关闭为 0.003 秒，重新连接被拒绝。模拟身份服务的 UserInfo 拒绝到会话失效为 0.006 秒。未计入上游停用向应用传播的等待时间。
- **所有权转交**。普通成员将未发布技能转交给另一个账号，接口只返回 ID、版本和接收人。原所有者无法再获取草稿及历史，只有在审核发布后才能看到公开版本。项目 Agent 转交后由新所有者改名，保留原 ID。访客、错误接收人、过期认证和错误版本均不能完成转交。
- **中文记忆与来源**。向群发送「积分用于抵扣」，据此写入「核对积分兑换与退款规则」并加随机标记。查询「积分兑换」只返回授权条目。核对发给模拟模型的请求中的直接和间接来源。撤回原文或更正记忆后，相关助手回复失效，手写消息仍保留。该样本只证明权限过滤和子串检索。
- **技能和执行**。给同一角色绑定常驻、按需和两个手动技能。操作说明匹配 `invoices` 时，未手动选择的预览只加载前两项。再选择一个手动技能，检查实际请求有三份正文，排除第四份、同仓其他文件、未授权消息和宿主凭据。原仓未提交的内容保持不变。
- **四端协作**。两个群同名，Telegram 和钉钉先预览再重选，错误目标仍为空。微信在拒绝后仍能聊天，再申请一次提醒并重新登录。老王受邀总结，内部任务完成后，测试用受邀用户身份在 Flutter 操作审阅界面，只发布确认的摘要。四端核对同群 8 条消息，重复确认不会增加消息。平台登录、SDK 和送达回执均来自隔离替身。
- **服务恢复**。备份内容包含敏感数据。生产备份另需加密。异机演练使用一次性合成数据，不包含真实账号、密钥或运营资料。测试故意在快照后新增一条已确认消息和一次撤权，检查恢复后的数据缺口、权限及未知操作。[同版演练记录](../../009-team-operations.md#六期开发基线实测)列出实际时延和计时边界。

## 后续真实验收

1. 使用受限测试域名为 `id.farfarfun.com` 注册独立应用，核对声明、邀请、退出、停用、设备与在途撤销时延。所有者和凭据通过受控渠道配置，禁止在文档或日志保存密钥。
2. 在得到模型接收范围、费用额度和数据保留授权后，用非敏感样本复验讨论及单文件审批。真实团队模型和公开 GitHub 对象仍需单独留证。
3. 依次按[渠道接入](../../008-channels-integration.md)核对真实 Telegram、微信、钉钉应用和受邀账号，在真机上核实实际消息 ID、回执、撤销和失败处理。平台未授权的能力保持关闭。
4. 使用真实站点与备份介质验证持续负载、证书续期、故障、核准、回退与重新开放条件。将实测结果与[未验证清单](../../001-overview.md)逐项核对。
