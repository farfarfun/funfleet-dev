# FunFleet
- 本地仅编辑、格式化和静态检查。所有编译、可执行测试与打包只在 GitHub Actions 运行。
- apps 下是独立仓库，先提交并推送组件，再更新工作区指针。
- Flutter 客户端只使用 Rust 业务 API。API 独立裁决身份、权限、任务生命周期。Core 只提供可复用技术能力。
- 对标 HAPI v0.37.5，所有未验证能力在 docs/001-overview.md 显式标出。
