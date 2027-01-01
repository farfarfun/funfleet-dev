# HAPI 原版优先迁移计划

[架构规范](https://github.com/farfarfun-skill/engineering/blob/f98a42de2b49d3ec15cfcd8526ec0cdfa4a40357/skills/app-architecture/SKILL.md)要求 Client → 业务 API → 通用 Core。保留现有 TypeScript、Swift、Kotlin 与 Bun 工作区，先迁职责，语言与产品扩展另议。Hub 持有业务规则和对外契约，CLI 中的本机执行与界面按实际职责分开审查。共享协议包属于 API 契约，不能整体当作技术核心。

验收顺序见 [004](004-codex-backlog.md) 与 [005](005-collaboration-backlog.md)。逐用例固定原版样例、记录调用图和状态归属、迁移、对照、验收。读请求可以在隔离样本上双跑。写请求任何时候只允许一个实现执行。出现差异先回退该用例。原版全功能保留是目标，不能以源码完整代替功能验收。

2027-01-01 起唯一开发主线为 master，以 hapi/ 内源码为基础。旧版工作区和组件仅供只读参考。新增功能、缺陷修复和部署验证均沿用 HAPI 主线。
