# FunFleet · HAPI 迁移

- 先读 docs/project/project-governance/006-tracking.md 和 001-overview.md，再按 004、005 接续。先更新计划再调整范围，证据写入 006，未验能力列在 docs/001-overview.md。
- 所有者已授权这台开发 Mac 本地编译、测试、打包及部署修复。其他本机仅编辑、格式化和静态检查。按所有者最新要求在开发 Mac 本地测试，不自动触发 GitHub Actions。
- 2027-01-01 起按所有者最新要求以 HAPI 源码为基线。保留上游模块、界面、协议、许可和测试。逐用例按 app-architecture 迁移，前端只调用业务 API，核心保持业务无关。按所有者要求优先对齐旧版登录和启动，其他扩展等待原版等价性验收。开发 Mac 已部署新版。
- 在 hapi/ 内同时遵循其开发约定。不得向 tiann/hapi 推送或使用上游发布凭据。
- master 是唯一开发主线，后续均基于 hapi/ 改动。archive/legacy-master-20270101 和 backup/pre-hapi-20270101 是只读历史参考，不在其上开发或合回旧实现。
