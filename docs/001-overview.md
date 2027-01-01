# HAPI 迁移验收

固定版本为 [tiann/hapi 6e73bb13](https://github.com/tiann/hapi/tree/6e73bb13ed180c1a3de376c1e80f07caf346dc4f)。已核对全部 4427 个上游文件及模式。当前仅完成 [SQLite 占用查询](002-architecture.md) 的三层迁移及 Web 验收。Web、iOS、Android 的页面和协议沿用原版。完整功能等价性仍待逐项验收。

| 范围 | 已验证 | 未验证 |
| --- | --- | --- |
| Hub 和设置 | 存储查询的原版对照、命名空间、失败、并发、Web 图表 | 其他设置、用量、功能发现、登录方式、身份隔离的完整组合 |
| CLI、Runner 和 Agent | 本机 CLI 单元套件 | 真机注册、各模型实调、会话启动和恢复、进程退出竞态、权限、排队、取消及多机重连 |
| Web 和 CLI 交互 | Web 单元套件、Chrome 登录和存储页 | 全页面和命令逐项对照、文件、Git、终端、附件、语音、搜索、分享、离线恢复及浏览器全套端到端 |
| 协议、设备和网络 | Shared 与 Relay 单元套件 | fixtures 再生成、原生端一致性、真机推送、渠道、隧道、跨机 TLS 与旧客户端兼容 |
| 交付 | 本地 Web 和 Hub 构建、临时实例冒烟 | 单文件构建、移动端包、升级和回滚演练、正式发布、旧部署替换 |

[执行证据](project/project-governance/006-tracking.md) · [验收队列](project/project-governance/005-collaboration-backlog.md)。暂不引入旧版 Casdoor、团队权限、Flutter/Rust 实现或其他自有扩展。
