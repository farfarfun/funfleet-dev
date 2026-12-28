# FunFleet 功能验收

对标 [HAPI v0.37.5](https://github.com/tiann/hapi/tree/35ef4effbd90f2db81d1204a0b414938f0fb19b8)，当前是单用户开发预览。核对范围包括[使用指南](https://github.com/tiann/hapi/tree/v0.37.5/docs/guide)、[客户端契约](https://github.com/tiann/hapi/tree/v0.37.5/docs/api/client-contract)和 [Hub 路由](https://github.com/tiann/hapi/tree/v0.37.5/hub/src/web/routes)。本表按功能归类，尚未完成逐个命令、协议字段和平台的等价性验收。未单列的能力均未验证。

## 已有证据

[Actions 52207923070](https://github.com/farfarfun/funfleet-dev/actions/runs/52207923070) 在 Linux x64 使用临时 SQLite 和模拟 CLI，覆盖旧记录迁移、凭据隔离、机器路由、幂等提交、Codex 续聊参数、跨机拒绝、运行时输出、取消、未来任务暂缓、Claude 结果回传、改名、置顶、搜索、归档和恢复。该次 Web 构件仅覆盖原单轮界面。

## 差距与验收条件

| 范围 | 已有实现 | 未验证或缺失的验收项 |
| --- | --- | --- |
| Hub 与 Runner | 独立令牌，机器心跳，机器内串行执行 | 真实多机、断网重连、Runner 服务管理、任意工作区选择、并行分配、跨版本升级 |
| Agent | Codex exec 和 Claude Code 非交互 JSON，按原生 ID 续聊 | 真实模型、Codex app-server、Claude 双向控制、本地终端和远程接管、持久恢复、权限模式切换 |
| 更多 Agent | 未接入 | Cursor、Grok Build、GitHub Copilot、Kimi、OpenCode、DeepSeek Harness、Antigravity、Pi 的 ACP、RPC、兼容模式与能力矩阵 |
| 会话列表 | 搜索标题及内容、置顶、归档、改名、分页 | 分组和解散、过滤偏好、匹配定位、删除、已读和回执、未读排序、分享目标 |
| 会话历史 | 按轮次保存输入和结果，历史翻页 | 导入本地历史、去重、Codex Desktop 共享、分支、回退、跨机迁移、接管 |
| 消息 | 排队、定时、取消、轮询阶段性文本 | 定时到点投递、离线补偿、排队编辑、转向、逐 token 事件、SSE 重放与游标、工具调用展示、交互问答、权限审批 |
| 输入与展示 | 纯文本 | 模型、推理强度、快速模式、上下文与速率、快捷键、斜杠命令、会话和文件引用、技能、附件上传、生成图像、Markdown、数学公式、精简视图 |
| 项目与协作 | 启动时绑定本地目录 | Git 状态与差异、文件浏览、worktree、多根目录、GitHub 凭据、远程终端、会话间检查和消息、任务图、后台 job、草稿清单 |
| 身份与安全 | 单用户 Bearer，区分控制台与机器 | 命名空间、多用户与所有者权限、设备绑定、Cloudflare Access、Passkey、会话可见性、跨租户隔离 |
| 客户端 | Flutter Web | 浏览器真机、PWA 安装与分享、iOS、Android、原生 companion、Telegram、推送通知、语音助手与听写 |
| 运维与协议 | Linux x64 与 Web 构件 | CLI 命令全量兼容、安装升级、诊断、隧道与远程部署、设置、存储、用量与配额、活动记录、REST 错误契约、跨平台发行 |

## 使用限制

升级前停止 Hub 并备份 funfleet.sqlite。首次启动会在事务中升级表结构。旧任务仍可阅读，缺少原生会话 ID 的记录不能续聊。每个机器令牌只绑定一个可信工作区，勿在其他目录复用。Agent 会在执行机保存原生会话，Hub 保存明文提示和输出。保持受限工具配置，勿把工作目录当作沙箱。

控制台每 3 秒刷新，Runner 约每 2 秒轮询。停止请求在 Runner 下一次成功轮询时生效，无法撤销已发生的操作，断线或子进程存活时不能保证立即终止。每轮最长 300 秒，单路进程输出上限 1 MiB，回传正文上限 192 KiB。队列超过可执行时间 10 分钟会中断。
