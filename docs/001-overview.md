# HAPI 迁移验收

固定版本为 [tiann/hapi 6e73bb13](https://github.com/tiann/hapi/tree/6e73bb13ed180c1a3de376c1e80f07caf346dc4f)。已核对全部 4427 个上游文件及模式。已完成 [SQLite 占用查询](002-architecture.md) 的三层迁移及 Web 验收，按所有者要求提前恢复 [FunFleet 登录与启动](003-login-startup.md)。iOS 和 Android 沿用原版。完整功能等价性仍待逐项验收。

| 范围 | 已验证 | 未验证 |
| --- | --- | --- |
| FunFleet 登录与启动 | 真实 Rust 绑定和重复登录、本地签名 OIDC 回调、模拟撤权后终端及 SSE 断开、退出、单机注册 | 真实公网 Casdoor 回调、跨机、身份服务重启及授权传播时延、语音撤权、原生端统一登录、多机凭据和仅 Codex 模式 |
| Hub 和设置 | 存储查询的原版对照、命名空间、失败、并发、Web 图表 | 其他设置、用量、功能发现、登录方式、身份隔离的完整组合 |
| CLI、Runner 和 Agent | 本机 CLI 单元套件、Codex 真实启动、消息往返和停止后恢复、已有线程的提供方校正 | 其他模型实调、跨机启动和恢复、进程退出竞态、权限、排队、取消及多机重连 |
| [会话历史](004-history.md) | 无 Runner 读取、会话版本校验、220 条重入、Chrome 425 条同步与离线搜索、模拟拒绝和超时 | 原 HAPI 站点卡顿根因、跨公网 FRP 实际耗时、超大历史配额和多标签压力、真实撤权传播、原生端离线恢复、机器原始日志导入 |
| Web 和 CLI 交互 | Web 单元套件、Chrome 登录和存储页 | 全页面和命令逐项对照、文件、Git、终端、附件、语音、搜索、分享、离线恢复及浏览器全套端到端 |
| 协议、设备和网络 | Shared 与 Relay 单元套件 | fixtures 再生成、原生端一致性、真机推送、渠道、隧道、跨机 TLS 与旧客户端兼容 |
| 交付 | 本地 Web 和 Hub 构建、8820 部署、HTTPS 登录跳转及本机 Runner 心跳 | 单文件构建、移动端包、升级和回滚演练、正式发布 |

[执行证据](project/project-governance/006-tracking.md) · [验收队列](project/project-governance/005-collaboration-backlog.md)。Casdoor 沿用已有 Rust 身份与授权接口，旧团队页面、会话和机器记录未迁移。
