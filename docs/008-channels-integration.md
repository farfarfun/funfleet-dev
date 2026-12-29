# 008 · 外部渠道接入与验收

[渠道设计](006-channels.md) · [身份和授权](003-access.md) · [单 Hub 运维](007-deployment.md) · [验收状态](001-overview.md)

本页对应 6A01–07 的开发分支。**个人版 v0.1.0 不包含这些接口。** 当前使用回环服务验证协议。微信类目与模板审批、钉钉测试组织和应用可见性、Telegram Bot 与 Mini App 的真机体验、真实 Casdoor 登录与停用传播均需另行留证。平台凭据只交给获准的 Hub，未获准的应用保持关闭。

## 接入前准备

1. 先在受限环境启用团队登录，确认两名受邀真人能在独立浏览器进入同一群。群主在设置中选择外发上限。默认 `off`，`notice` 只发通用提醒，`full` 允许已授权接收人收到文本。启用外发前应取得群成员同意，并告知接收平台、可能保留的副本和撤回限制。
2. 按[团队部署步骤](010-team-setup.md)使用 [Nginx 代理配置](../scripts/team-proxy.conf) 的路径白名单。只开放团队 API、所需平台回调和客户端静态文件。不要通配转发 `/api/v2/`，必须阻止 `/api/v2/writes`、旧接口和直接访问 Hub 的 8820 端口。回调请求体上限 64 KiB。代理须保留平台认证请求头，关闭请求体、密钥、回调参数和带令牌 URL 的日志。将示例 `https://fleet.example.com` 替换为与 `FUNFLEET_TEAM_ORIGIN` 完全一致的 HTTPS 来源。
3. 在部署的静态根目录保留 `apps/funfleet-client/channels/` 下的 `telegram/index.html`、`dingtalk/index.html`、`chat.js`、`chat.css` 和 `wechat/lib/hub.js` 的相对路径。两个 H5 入口需要对应官方 SDK，静态部署应限制脚本来源，沿用浏览器同源请求。检查两个目录地址均返回对应 HTML，不能落入 Flutter 首页。微信小程序工程单独配置和提交平台审核。
4. 给 Hub 服务账号注入 `FUNFLEET_CHANNELS`，值为下面的 JSON 数组。仅列出本次部署实际使用的应用。另由受限环境分别注入各 `secret_var` 与 `webhook_var` 指定的密钥。不要把真实密钥写入版本库、命令行、客户端、截图或故障工单。调整配置后重启 Hub，在渠道设置核对启用状态。

```json
[
  {
    "app": "tg",
    "provider": "telegram",
    "space": "default",
    "app_id": "123456789",
    "secret_var": "FUNFLEET_CHANNEL_TG",
    "webhook_var": "FUNFLEET_CHANNEL_HOOK",
    "enabled": true,
    "push": true,
    "topics": false
  },
  {
    "app": "wx",
    "provider": "wechat",
    "space": "default",
    "app_id": "wxExample",
    "secret_var": "FUNFLEET_CHANNEL_WX",
    "enabled": true,
    "push": false
  },
  {
    "app": "ding",
    "provider": "dingtalk",
    "space": "default",
    "app_id": "dingExample",
    "tenant": "dingCorpExample",
    "secret_var": "FUNFLEET_CHANNEL_DING",
    "robot_code": "dingExample",
    "enabled": true,
    "push": false
  }
]
```

`app` 是唯一的路由别名，由字母、数字、下划线或连字符组成。每个应用限一个空间。平台、应用标识、企业作用域和经验证的外部主体共同确定身份。每个应用单独使用密钥，密钥变量名以 `FUNFLEET_CHANNEL_` 开头。保留别名与应用标识再轮换密钥，可以继续核对原有绑定。环境变量缺失时没有可用应用。旧版 `telegram_bindings` 只用于原有命名空间，团队账号需要重新配对。

### Telegram

- 申请独立测试 Bot，在 BotFather 配置 HTTPS Mini App 和菜单入口 `https://fleet.example.com/channels/telegram/?app=tg`。`app_id` 填 Bot 的数字 ID，密钥填完整 Bot Token。Webhook 使用另外生成的 32 到 256 位字母、数字、下划线或连字符。通过官方 [setWebhook](https://core.telegram.org/bots/api#setwebhook) 为该 Bot 配置 `https://fleet.example.com/callbacks/telegram/tg`，将同一回调密钥设为 `secret_token`，只接收 `message`。不要给同一 Bot 同时配置旧版回调。
- 在和 Bot 的私聊中发送 `/start`，从按钮打开小程序。Hub 按 [Mini App 身份规范](https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app) 核对 `initData` 的签名、时间和用户 ID。每次打开小程序只申请一次配对码。配对过期、退出或需要新码时，关闭小程序后从 Bot 重新打开。超过五分钟、签名不符或已使用的登录参数不能再次发起配对。
- 启用 `push` 仍需用户逐群授权。只有确已开启平台私聊话题功能的 Bot 才配置 `topics: true`。用户可为完整文本路由填写已核实的数字话题 ID，同一连接内话题不能指向两个群。引用已投递消息时，以连接、私聊和消息编号查回执。无引用时只接受已登记的完整文本话题。引用不可用、目标冲突或普通自由文本都会等待用户在 Mini App 选群、预览和确认。
- `/stop` 停止该私聊的新投递并清除对应路由和待确认订阅。按平台消息时间和同一私聊内的编号判断启停先后，迟到的旧指令不能覆盖新的决定。停用话题后，旧话题和相关引用需要重新选群。要解除账号关联，在登录后的网页解绑。正文区分真人、AI 和已审阅摘要，关闭网页链接预览。文件、图片降级为通用提醒，任务卡片不投递。撤回时按平台能力尝试删除旧副本。

### 微信小程序

- 工程在 `apps/funfleet-client/channels/wechat/`。将 `project.config.json` 的演示 AppID 换成获准的小程序 AppID，同时更新 Hub 的 `app_id`，在 `app.js` 配置 `origin` 和 `app` 别名。登记 HTTPS 合法请求域名，核对主体、地区、备案、类目、隐私指引和分享权限。校验合法域名的开关保持启用。
- 通过 [wx.login](https://developers.weixin.qq.com/miniprogram/dev/framework/open-ability/login.html) 取得临时代码，Hub 使用小程序密钥换取 OpenID。前端收不到 `session_key`。群主可创建十分钟邀请卡片，卡片只携带随机邀请标识。接受前显示群名、可读起点、AI 和外发范围。
- 尚无 FunFleet 账号的用户从邀请卡片进入后，可主动点击「复制群邀请码」，在自己的浏览器打开对应 Hub，将代码粘贴到登录页「邀请码」栏，完成 Casdoor 登录。只有空间所有者或管理员签发的群邀请可以为新用户开通空间访客身份。其他群主的邀请仅供已有空间成员使用。用户另行输入配对码关联微信，最后决定是否入群。两个码都应保密，勿转发或粘贴到外部聊天。已有账号可先登录再配对。钉钉和 Telegram 的 H5 页面收到有效格式的邀请链接时也提供同一复制入口。
- 未审批模板时保留 `push: false`。获准后仅支持能用一个短文本字段展示“群聊有新消息”的模板，设置 `"push": true, "template": "已获批模板ID", "field": "thing1"`，按实际模板替换字段编号。缺少必填字段或类目不符时不要开启。用户在所选群点击申请提醒，核对目标后调用 [requestSubscribeMessage](https://developers.weixin.qq.com/miniprogram/dev/framework/open-ability/subscribe-message.html)。一次同意仅用于该群后续的一次提醒尝试。微信独立核实授权次数。拒绝、用尽或没有模板时仍可前台聊天。
- 微信设备通过 `/preview` 展示提醒范围，平台弹窗返回后直接调用 `/consent`。Hub 在同一事务核对原订阅、设备、群权限与模板，消费一次性预览并记录选择。重复提交、替换订阅或更换模板后须重新申请。升级前没有记录模板 ID 的授权自动失效。微信返回 `43101` 时取消本次提醒，新同意可用于之后的消息，无需补发被拒的旧提醒。点击提醒只进入 `pages/index/index`，重新验证会话和可见群。无需读取微信的个人窗口，不保证后台逐条送达。

### 钉钉

- 使用企业内部应用。登记工作台地址 `https://fleet.example.com/channels/dingtalk/?app=ding&corp_id=dingCorpExample`，配置安全域名及可见范围。`app_id` 填 AppKey，`tenant` 填授权企业的 CorpID，密钥为相应 AppSecret。H5 在钉钉环境申请免登码，由 Hub 用企业应用的访问凭据换取员工 ID。不同企业即使员工编号相同也分别绑定。
- 仅在获准使用应用机器人时设置 `robot_code`。选择 [HTTP 接收消息](https://open.dingtalk.com/document/orgapp/robot-receive-message)，地址为 `https://fleet.example.com/callbacks/dingtalk/ding`。同一应用不再开启 Stream 收件。核对请求的 `timestamp`、`sign`、企业、机器人和单聊发送者。机器人收到的文本进入待选群列表。有效短期会话地址只用来回复通用选群提示，Hub 限定官方 HTTPS 地址并预留请求时限。过期后仍可从工作台选群。
- 仅在应用获得主动单聊权限后设 `push: true`。应用机器人使用企业员工 ID 投递，接口接受请求不表示收件人已读。无相应权限时保留 H5 前台收发。企业撤销授权时，管理员立即暂停并撤销该应用，清理设备和路由，保留企业员工 ID 与原账号的绑定。当前需由管理员执行，未联调企业授权变更事件自动同步。

## 用户操作和接口

配对分两次确认。平台页面先显示脱敏外部账号和五分钟配对码。用户在本人已登录的 Web 渠道设置里输入配对码，核对所属应用与账号，确认后回到发起设备，再核对 FunFleet 名称和稳定用户 ID。账号不符时取消。绑定、解绑和应用管理要求近期 Web 认证。重复扫码不会将账号迁移给其他用户。重新登录同一连接会替换原设备会话，保留原有群偏好和未过期的待选群草稿，清除旧回复映射、预览和微信授权。旧路由回执不明的记录仍可核对或取消，无法再补投，也不会堵塞新设备的通知。解绑会撤销该设备，删除路由、短期草稿和外部映射。重新绑定采用新连接，默认关闭通知。

Telegram、钉钉和微信用户在群聊列表查看定向邀请。核对群名、会话 ID、邀请人和用户 ID、预计可读起点、AI 讨论与外发范围及截止时间后，选择「确认加入」或「拒绝邀请」。邀请仅授予群成员资格。分享卡片上的「暂不加入」只在本机关闭预览。进入后台时清空页面，回到前台重新核对成员代次与消息可见范围。失去成员资格或可见范围缩小时，清除待重试正文并返回列表。

下表路径相对 `/api/v2/channels`，除首行和待选群查询外均用 POST JSON。带账号操作复用团队会话。Web 使用同源 Cookie，移动端使用短期 Bearer 和 `X-FunFleet-Space`。设备凭据只保存在内存中。配对发起端只提交平台代码、一次凭证和用户确认，身份由服务端解析。

同一用户可以从本人已登录的 Web 查看全部绑定。各平台设备仅可管理本连接的订阅，也只能看到本连接的待发送草稿和投递异常。管理员从渠道设备登录时也遵循此限制。处理跨用户投递、暂停应用、撤销应用和解绑仍需近期 Web 认证。

| 操作 | 请求 | 成功结果与限制 |
| --- | --- | --- |
| GET 根路径 | 无参数 | 应用能力、本人的连接与偏好、脱敏投递异常和管理权限 |
| `/pair/start` | `app, code` | 换取短码 `code` 和发起端独享的 `proof`，平台登录材料只能使用一次 |
| `/pair/preview`、`/pair/approve` | 依次提交 `code`、`id` | 锁定原 Web 会话，预览后批准 |
| `/pair/check`、`/pair/finish` | `proof`、`proof, confirm` | 待批准或可确认，确认成功后只返回一次 `token`、`connection_id`、`space` 和本人标识 |
| `/preview`、`/confirm` | `connection_id, room_id, mode, thread?`、`id` | 展示目标群、账号和内容样例，三分钟内核对后提交。成员代次、群设置或原订阅变化都需重新预览 |
| `/consent` | `preview_id, connection_id, room_id, template, accepted` | 仅对应微信设备使用 `notice` 预览返回的 `id` 一次性确认或拒绝。此流程跳过单独的 `/confirm` |
| GET `/pending` | 无参数 | 待选群草稿，仅原身份可见，十分钟到期 |
| `/pending/preview`、`/pending/confirm` | `id, room_id`、`id` | 选择目标，核对原文后只提交一次。重新入群的成员代次不能沿用旧授权 |
| `/unlink` | `connection_id` | 仅本人近期 Web 登录可解绑 |
| `/admin` | `app, paused, revoke?` | 本空间管理员暂停或恢复。同时设置 `paused: true` 和 `revoke: true` 会撤销设备、订阅、待配对请求及 Bot 启动授权，保留身份归属。恢复后原用户需重新配对并逐群订阅。只有本人通过 `/unlink` 解绑后，其他账号才可重新验证并绑定 |
| `/resolve` | `id, decision` | 管理员核对异常后选择 `sent`、`cancel` 或 `retry` |

## 四端核对同一个群

1. 准备两个同名群。目标群关联项目，允许 AI 讨论和通用提醒，添加助手「老王」。两名测试用户都可进入这两个群。项目所有者使用 Telegram 和 Flutter Web，项目开发者使用钉钉和微信。Telegram、钉钉和微信显示完整会话 ID，Flutter 会话列表显示 ID 前八位。请先向群主核对 ID，同名群不能仅凭名称或列表位置区分。
2. 在 Telegram Mini App 发一条消息，在钉钉 H5 引用回复，再由微信补充。微信先拒绝订阅，确认还能聊天。随后在目标群点击「申请一次提醒」，核对微信账号、群名和会话 ID，再点击「继续授权」。
3. 在 Telegram Bot 和钉钉应用机器人私聊分别发一条无引用、无话题的文字。打开各自的应用，在「尚未发送」区域选择另一个同名群，核对预览后点「重新选群」。选中正确 ID，检查原文后点「确认发送」。核对两个平台的消息各出现一次，另一个群没有新消息。
4. 微信提醒只包含通用文字。从后台打开提醒时页面先向 Hub 核对会话和可见群。若设备登录已撤销，历史应保持清空。重新获取配对码并在原账号确认，再进入目标群。
5. 在 Telegram Mini App 的提及列表选择「老王」，请它总结两条规则。按[团队部署步骤](010-team-setup.md#从消息到受审阅的摘要)只选择这两条已确认消息，提交给项目内部群处理。委托人在 Flutter Web 的「任务」中查看结果，点「审阅并发布摘要」，根据短 ID 选择接收群，填写对外文字。点击「预览发布」后核对完整群 ID、成员和摘要，再点击「确认发布」。
6. 四端核对同一群的八条消息，包括三条直接发言、两条经选群确认的私聊、一条提及、一次 AI 回复和一条已审阅摘要。核对作者、顺序与引用关系，确认内部卡片和执行结果未进入该群。

## 投递核对和恢复

消息和投递意图在同一 SQLite 事务提交。投递记录只保留消息引用、路由、内容版本和状态。在平台取访问凭据后再次检查账号、绑定、群成员和消息版本。待选群草稿在选择前短时保存文本，确认、过期或解绑后清理。旧成员退出后停止其待投递通知。没有办法收回收件人已经复制的内容。

| 观察到的状态 | 操作 |
| --- | --- |
| `retry` | 按平台限流建议和带抖动的退避等待。最多六次尝试。同一路由按序处理，其他群可以继续收发 |
| `failed` | 核对应用权限、凭据和收件人状态，永久拒绝不自动重试。修正后再决定取消或补投 |
| `unknown` | 超时、缺少可验证回执、发送中重启都可能产生。先在平台或收件端核对。确认已送达选 `sent`，确认未送达且授权仍有效才选 `retry`，无法判断则保留记录待核对 |
| `copied` | 平台不支持撤回、删除失败或删除结果不明。向受影响人员说明外部副本可能仍可见 |

暂停应用会阻止平台回调、新投递和已配对设备对群消息的直接读写，保留连接和偏好。暂停期间仍能退出当前设备，其他会话继续有效。已经在途的请求仍可能到达平台。补投只处理原消息，不能重新创建任务或触发 Agent。恢复数据库前关闭入口及出站权限，恢复后按[单 Hub 恢复](007-deployment.md#备份与恢复)核对最新撤销和外部回执。不能用恢复前的旧队列直接重发。回执映射和回调去重记录的常规有效窗口为七天。

## 复验清单

- GitHub Actions 的 `team` 作业用临时数据库、回环 OIDC、模拟平台和无工具讨论替身运行 `test/team.py` 与 `test/team_channels.py`。仅显式调试测试模式使用 `FUNFLEET_CHANNEL_TEST_URL`，目标必须是带端口的 `http://127.0.0.1`，缺失时拒绝切到真实平台。
- [团队验收证据](project/project-governance/011-team-evidence.md)列出对应提交和作业。独立的 `team` 场景允许正文外发，确认钉钉和 Telegram 回环端收到带有「已审阅摘要」及发布人署名的核准文本。重复发布没有再次投递。
- `isolation (team)` 用同一个临时 Hub 运行上面的四端流程。由 `apps/funfleet-client/channels/test/clients.cjs` 驱动 Chromium 中的 Flutter Web、Telegram 和钉钉入口，并在 Node 中运行微信 Page 逻辑。回环签发服务和平台替身提供登录材料及重复回调。模型替身返回固定答复，验证提及、身份和投递，不评估总结质量。任务创建、审批与执行报告由测试脚本调用业务 API 完成，审阅、选择同名目标和确认发布通过 Flutter 界面操作。
- 同一作业验证微信邀请恢复、先拒绝后同意订阅、通用提醒内容和页面路径。模拟设备登录被撤销后回前台，核对重新配对前无历史。另验证丢回执重试、暂停清屏、项目降权、成员移除和退出。微信从后台恢复后还会读取 66 条正文合计超过 1 MiB 的消息，逐页翻到最早一条再返回最新一条。每次 `setData` 传入的 JSON 按 UTF-8 计均小于 1 MiB。微信原生通知点击、真机渲染和真实机器人收发仍待验证。
- [Actions 52564658575 的 team 作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52564658575/job/162641339626) 验证同账号不同平台不能互相代办草稿和订阅。暂停期间直连设备不能读取或写入群消息，也不能代其他设备退出。恢复后要重新核对用户、成员资格和连接。
- [Actions 52567552704 的 team 作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52567552704/job/162651348710) 覆盖回调密钥轮换、模板变更拒绝旧同意、微信拒绝后重新订阅、企业身份范围变化、钉钉单人限流和 Telegram 启停乱序。停用话题后，旧话题和引用均转为人工选群。
- [Actions 52607850662 的 team 作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52607850662/job/162790838198) 验证同账号替换设备后，旧引用转为选群，迟到限流不会重发，回执不明的旧消息不能补投且不阻塞新通知。微信订阅被替换、模板变更或一次性预览用过后，原弹窗结果均不能再用于授权。[同轮四端作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52607850662/job/162791099944) 覆盖按 ID 区分同名群的定向邀请、微信邀请分页和后台项目降权后清除未确认的重试正文。
- 核对微信重复扫码和账号冲突、跨企业同员工编号、Bot 引用消息 81 与 82、话题映射冲突、无上下文人工选群、群内 AI 身份、撤回与退群、限流与回执丢失、发送时重启、解绑及应用撤权。
- 真机验收逐项登记日期、应用和账号类型、客户端版本、实际授权范围、平台回执、禁用与撤销传播时间。四端核对相同消息 ID、作者和顺序。邀请老王总结，人工确认可发布内容，核对内部资料和外部摘要边界。真实应用资质和实测结果登记在[状态表](001-overview.md)，回环通过不能替代该记录。
