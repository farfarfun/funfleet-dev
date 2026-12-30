# 014 · 统一工作区开发分支验证

[验收范围](../../001-overview.md) · [执行记录](006-tracking.md) · [上一正式版](013-release.md)

2026-12-30，`optimize/workspace` 从 `b6a5d33` 接续。所有构建、运行和打包在 GitHub Actions 完成。本轮没有切换站点、发布附件或更新正式版本。

## 版本与复现

- [真实模型](https://github.com/farfarfun/funfleet-dev/actions/runs/52726762164)使用工作区 `185d986`、API `54d265f`、客户端 `26606e4`。之后 API 把 SQLite 初始化和迁移移到 `hub/database.rs`，客户端拆出 `usage.dart` 并显示站点锁等待。后续用隔离服务回归，未在候选包上重复计费。
- [集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52727650120) `46928e7`、[候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621) `9fb1c9a`、Windows 复验 `070c440`、身份复验 `1255743` 与独立测量 `a1d4ab6` 均固定 API `b6d8377`、客户端 `50135c0`、产品 `8ef9060`、CLI `b76a5b8`、Core `afcd60c`。后四个版本的差异限于测试、工作流和记录。
- 工作区 `95cd003` 固定客户端 `074c624`，其他组件保持不变。iOS 收起键盘按钮按输入焦点显示，窄屏输入框在 Scaffold 布局前读取键盘高度。[候选流程](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939)通过 18/18。移动模拟器独立运行。
- Rust 1.101.0 使用工作区锁文件。Flutter 3.50.4 按客户端提交的 `pubspec.lock` 校验依赖，后续构建和测试禁用自动解析。回退基线 `ce6ad8a` 没有 Flutter 锁，保留历史解析方式。构建工具、第三方下载和云主机镜像仍可能变化。
- 完整 Linux 候选及写入镜像预计于 2027-01-29 过期。过期后在对应工作区提交上重新运行 `candidate.yml`，核对五个组件提交、工具版本和构件清单，再用新构件做同包回归。新运行有独立编号和摘要，旧校验值不可沿用。

## 身份与授权

所有者在此前部署上已确认首次 Casdoor 登录成功。以下使用隔离网络、合成账号和新建目录，不读取本人会话。

| 任务 | 作业与结果 |
| --- | --- |
| 2A02–03 | [官方 Casdoor v4.38.0](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221/job/163197840898)验证原团队和统一工作区两种入口、PKCE、签名、邀请、回调重放和独立设备。所有者的三台设备各有会话，受邀成员不能使用所有者控制台 |
| 2A04 | 同一作业下，统一入口单设备和全设备退出分别耗时 0.129、0.130 秒。通过临时实例的管理接口停用受邀成员，读回状态并收到签名退出。0.056 秒时两台设备的资料和订阅均返回 401，所有者仍可用。[`95cd003` 复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163214557237)对应结果为 0.128、0.126、0.060 秒。时长含请求与检查 |
| 2A04 无通知 | [模拟签发者](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196225013)停用后等待 61 秒再查个人资料，两个会话失效。活跃统一工作区的资料请求在上次成功校验超过 60 秒后触发重验。普通重验不广播全站刷新。无请求或上游故障时仍受会话期限限制 |
| 2A05–08、5A01–05、6A03–07 | [团队集成](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196225013)覆盖同一助手跨项目、访客、退出和归档、在途降权、旧审批失效和迟到回报。[四端交互](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196808177)使用回环平台和合成成员 |

## 模型与单文件修改

本轮共向真实模型发出 7 个请求，含排错。没有读取账单，无法确认总金额。

| 工作区与作业 | 请求 | 结果 |
| --- | ---: | --- |
| [主线只读](https://github.com/farfarfun/funfleet-dev/actions/runs/52724655354) | 1 | Codex 返回 200，随机标识和用量核对通过 |
| [`9d66e40`](https://github.com/farfarfun/funfleet-dev/actions/runs/52725610346) | 2 | 两次 200，讨论通过，Runner 拒绝修改结果。补齐转发层的结构化输出要求 |
| [`faf32ed`](https://github.com/farfarfun/funfleet-dev/actions/runs/52726097147) | 2 | 两次 200，正文符合预期，额外的 `response.metadata` 导致 Runner 拒绝。API `f696beb` 过滤该事件，仍拒绝工具调用、缺失结果和重复完成 |
| [`185d986`](https://github.com/farfarfun/funfleet-dev/actions/runs/52726762164/job/163185905191) | 2 | 两次 200，讨论和单文件修改分别消耗 48、135 tokens。确认、隔离执行、差异与审阅摘要通过 |

[手动测试](../../../test/workspace_online.py)只转发核对过的合成短问题和一行测试函数。真实模型 `gpt-5.6-luna` 把副本中的 `41` 改为 `42`。批准前没有发送文件，重复确认只有一个任务，原文件不变，重复提交审阅摘要只出现一条。生产域名直连、真实仓库、多文件修改、直接写回与自动合并均未验收。

## 负载与恢复

[八名合成用户](../../../test/team_capacity.py)每半秒并发写入一批，共 64 批。统计首个请求到响应的时间，另验重复请求去重、序号连续和跨空间刷新。锁平均值取计数和等待总量的差分，峰值按 Hub 进程统计。

| 作业 | 512 条耗时 | P50 | P95 | 最慢请求 | 平均等锁 | 最长等锁 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [`46928e7`](https://github.com/farfarfun/funfleet-dev/actions/runs/52727650120/job/163189557792) | 32.01 s | 16.26 ms | 38.55 ms | 1433.67 ms | 3.31 ms | 887.00 ms |
| [`9fb1c9a`](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196225013) | 31.53 s | 18.10 ms | 115.18 ms | 1429.57 ms | 4.60 ms | 861.22 ms |
| [`1255743`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221/job/163197840899) | 31.76 s | 19.48 ms | 91.44 ms | 1170.11 ms | 3.55 ms | 505.41 ms |
| [`a1d4ab6`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730645627/job/163199614521) | 31.55 s | 23.61 ms | 35.00 ms | 39.33 ms | 1.68 ms | 16.73 ms |
| [`95cd003`](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163214557406) | 31.53 s | 17.55 ms | 28.21 ms | 1013.76 ms | 1.25 ms | 33.57 ms |

前三次同机并行运行多个测试 Hub。后两次在其他用例结束后单独运行，事务最长分别为 4、27 毫秒，超过 500 毫秒的写请求分别为 0、1 条。单次请求最长耗时与进程最长等锁时间可能来自不同请求。独立测量仍出现过 1 秒以上的请求，需要继续分段测量身份重验、任务调度和存储等待。每次都是独立的云主机，不能用这些短样本估计生产容量。

- [统一工作区](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163196225013)停机复制控制台与团队两库，完整性检查、重新登录与历史读取通过。旧 Cookie 失效。同一外部身份在两套安装的内部 ID 不同，混库被拒绝。相同内部 ID 的不同快照仍需人工核对同一备份点。
- 独立团队库从快照到重新授权读写，`9fb1c9a` 同机 1.112 秒，[另一台虚拟机](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163197038642) 1.366 秒。`95cd003` 复验[同机](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163214557406) 1.213 秒、[异机](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163215604386) 1.453 秒。均按预设丢失快照后已确认的一条消息，旧凭据和已撤回授权未恢复。单库[运维脚本](../../009-team-operations.md)不支持统一工作区双库。尚未做生产切换或断电演练。

## 客户端与构件

- `95cd003` 的 [Flutter](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994345) 分析和 130 项测试通过。新增 iOS 组字、失焦、草稿和单次发送的回归检查。[Linux 安装回退](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994054)、[原生套接字](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163214557290)、[双浏览器](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994202)、[Apple Silicon](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994238) 和 [Intel](https://github.com/farfarfun/funfleet-dev/actions/runs/52734460939/job/163213994298) 复验通过。
- [`1255743`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730122221) 和 [`a1d4ab6`](https://github.com/farfarfun/funfleet-dev/actions/runs/52730645627) 集成各通过 12/12。Flutter 129 项，Linux Rust 58 项，常规测试跳过的桌面套接字用例在[原生作业](https://github.com/farfarfun/funfleet-dev/actions/runs/52730645627/job/163199614515)单独通过。
- [候选 18/18](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621)通过。[Chromium 和 Firefox](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163195763176)、[Apple Silicon](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163195763068) 和 [Intel](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163195763015)使用同一 Web 构件。macOS 15 从解包后的二进制验证启动、授权发起、重复实例拒绝、离线锁、重启和桌面任务。未做公证、签名或 Mac 本机写入。
- [Linux x64](https://github.com/farfarfun/funfleet-dev/actions/runs/52728701621/job/163195762714)验证全新安装、受限 HTTPS、证书替换、从 v0.1.0 升级、个人控制台备份恢复、凭据轮换、切回旧版和再升级，另验同包离线写入。完整身份和团队流程使用调试构建。
- [Windows 2025 首次探测](https://github.com/farfarfun/funfleet-dev/actions/runs/52728092295/job/163190393489)在读取健康响应时超时。改为 15 秒内重试拒绝连接和读取超时，[复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52729419158/job/163194879932)中 2.68 秒就绪，50 项 Rust 测试、会话和进程监视通过。该构件仅供预览，未验签名、服务托管与正式升级。
- [Android 35](https://github.com/farfarfun/funfleet-dev/actions/runs/52728708085/job/163192475730)模拟器通过冷、热启动、单次码配对、重放拒绝、分享草稿、五个附件手动发送、回环 Runner 回复及确认后转写。未做真机安装、商店签名或系统推送。
- 客户端 `074c624` 的 Android 复验先后在[复制文本附件](https://github.com/farfarfun/funfleet-dev/actions/runs/52734455474/job/163211910837)和[驱动卸载后](https://github.com/farfarfun/funfleet-dev/actions/runs/52736359630/job/163218375271)遇到 ADB 离线。每次 Maestro 结束后等待设备、核对应用进程并恢复端口转发。[`c97c1c5` 复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52738618809/job/163225924992)通过以上全部场景，核对只提交一个请求、Runner 实收五个附件及回复展示。
- [iOS 首轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52728708085/job/163192475199)已通过配对和重放拒绝，随后自动化未找到收起键盘的控件。点击发送后未观察到提交请求。[第二轮](https://github.com/farfarfun/funfleet-dev/actions/runs/52734455474/job/163211910341)热启动后取消弹窗未消失。自动化改为按控件可见状态操作，[`c97c1c5` 复验](https://github.com/farfarfun/funfleet-dev/actions/runs/52738618809/job/163225924492)通过冷、热启动、取消、配对和重放拒绝。收起键盘后保留草稿，发送产生一次 HTTP 200，Runner 领取、回报、Hub 历史及模拟器回复显示一致。未验证真机、移动端 Casdoor 实站登录、录音、签名或系统推送。
