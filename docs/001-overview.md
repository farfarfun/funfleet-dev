# FunFleet 功能验收

对标 [HAPI v0.37.5](https://github.com/tiann/hapi/tree/35ef4effbd90f2db81d1204a0b414938f0fb19b8)，当前是单用户开发预览。核对范围包括[使用指南](https://github.com/tiann/hapi/tree/v0.37.5/docs/guide)、[客户端契约](https://github.com/tiann/hapi/tree/v0.37.5/docs/api/client-contract)和 [Hub 路由](https://github.com/tiann/hapi/tree/v0.37.5/hub/src/web/routes)。本表按功能归类，尚未完成逐个命令、协议字段和平台的等价性验收。未单列的能力均未验证。

## 已有证据

[Actions 52207923070](https://github.com/farfarfun/funfleet-dev/actions/runs/52207923070) 在 Linux x64 使用临时 SQLite 和模拟 CLI，覆盖旧记录迁移、凭据隔离、机器路由、幂等提交、Codex 续聊参数、跨机拒绝、运行时输出、取消、未来任务暂缓、Claude 结果回传、改名、置顶、搜索、归档和恢复。该次 Web 构件仅覆盖原单轮界面。

[Actions 52209176800](https://github.com/farfarfun/funfleet-dev/actions/runs/52209176800) 覆盖 Flutter 选中历史会话、继续发送、另开会话，Hub 未读筛选、拒绝删除未归档会话和归档后删除。[Actions 52209549077](https://github.com/farfarfun/funfleet-dev/actions/runs/52209549077) 使用模拟 OpenCode 检查 ACP 初始化、会话创建与加载、消息分片、仅允许一次、拒绝、错误请求 ID 及 Runner 越权审批。

[Actions 52209792146](https://github.com/farfarfun/funfleet-dev/actions/runs/52209792146) 使用 Codex 0.154.0、Claude Code 2.1.358 和 Pi 1.12.0 真实 CLI。模型服务为 CI 内回环地址的测试替身，逐个检查第二轮请求携带首轮回复，含模型和推理强度参数。未访问线上模型，未覆盖真实登录、计费、配额或厂商故障。

[Actions 52210101633](https://github.com/farfarfun/funfleet-dev/actions/runs/52210101633) 检查控制台凭据订阅 SSE、初始快照通知和机器上线通知。断线后重新拉取快照，未验证代理缓冲和浏览器重连。

## 差距与验收条件

| 范围 | 已有实现 | 未验证或缺失的验收项 |
| --- | --- | --- |
| Hub 与 Runner | 独立令牌，机器心跳，机器内串行执行 | 真实多机、断网重连、Runner 服务管理、任意工作区选择、并行分配、跨版本升级 |
| Agent | Codex exec、Claude Code JSON 和 Pi RPC，按原生 ID 续聊 | 真实模型、Codex app-server、Claude 双向控制、本地终端和远程接管、持久恢复、权限模式切换 |
| 更多 Agent | 可选 ACP 客户端，已验证模拟 OpenCode | Cursor、Grok Build、GitHub Copilot、Kimi、OpenCode、DeepSeek Harness、Antigravity 的实际 ACP 启动、授权、兼容模式与能力矩阵 |
| 会话列表 | 搜索标题及内容、置顶、归档、改名、分页、未读与活动筛选、归档后删除 | 分组和解散、过滤偏好、匹配定位、自动已读和回执、未读排序、分享目标 |
| 会话历史 | 按轮次保存输入和结果，历史翻页 | 导入本地历史、去重、Codex Desktop 共享、分支、回退、跨机迁移、接管 |
| 消息 | 排队、定时、取消、阶段性文本、ACP 单次审批、SSE 刷新通知 | 定时到点投递、离线补偿、排队编辑、转向、逐 token 事件、SSE 重放与游标、工具调用展示、交互问答、跨 Agent 权限审批与策略 |
| 输入与展示 | 纯文本、模型 ID、低中高推理强度 | 模型发现、完整强度选项、快速模式、上下文与速率、快捷键、斜杠命令、会话和文件引用、技能、附件上传、生成图像、Markdown、数学公式、精简视图 |
| 项目与协作 | 启动时绑定本地目录，CLI 支持创建、查找、检查和排队发送（待 CI） | Git 状态与差异、文件浏览、worktree、多根目录、GitHub 凭据、远程终端、会话间检查和消息、任务图、后台 job、草稿清单 |
| 身份与安全 | 单用户 Bearer，区分控制台与机器 | 命名空间、多用户与所有者权限、设备绑定、Cloudflare Access、Passkey、会话可见性、跨租户隔离 |
| 客户端 | Flutter Web | 浏览器真机、PWA 安装与分享、iOS、Android、原生 companion、Telegram、推送通知、语音助手与听写 |
| 运维与协议 | Linux x64 与 Web 构件 | CLI 命令全量兼容、安装升级、诊断、隧道与远程部署、设置、存储、用量与配额、活动记录、REST 错误契约、跨平台发行 |

## 使用限制

升级前停止 Hub 并备份 funfleet.sqlite。首次启动会在事务中升级表结构。旧任务仍可阅读，缺少原生会话 ID 的记录不能续聊。每个机器令牌只绑定一个可信工作区，勿在其他目录复用。Agent 会在执行机保存原生会话，Hub 保存明文提示和输出。保持受限工具配置，勿把工作目录当作沙箱。

控制台收到变更通知后刷新，断线时每 3 秒轮询，Runner 约每 2 秒轮询。停止请求在 Runner 下一次成功轮询时生效，无法撤销已发生的操作，断线或子进程存活时不能保证立即终止。每轮最长 300 秒，单路进程输出上限 1 MiB，回传正文上限 192 KiB。队列超过可执行时间 10 分钟会中断。
