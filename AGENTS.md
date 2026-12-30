# FunFleet
- 所有者已授权这台开发 Mac 本地编译、测试、打包及部署修复。其他本机仅编辑、格式化和静态检查。正式发布验证仍使用 GitHub Actions。
- apps 下是独立仓库，先提交并推送组件，再更新工作区指针。
- Flutter 客户端只使用 Rust 业务 API。API 独立裁决身份、权限、任务生命周期。Core 只提供可复用技术能力。
- 工作区统一按团队建模，默认一人团队。登录只映射内部用户 ID，成员、资源授权和 Runner 机器凭据分别管理。
- 对标 HAPI v0.37.5，所有未验证能力在 docs/001-overview.md 显式标出。
- 后续开发遵循 docs/project/project-governance/001-overview.md。先读同目录 006-tracking.md，按 004、005 任务单从首个未验收项接续，逐项记录证据，调整计划先更新文档。
