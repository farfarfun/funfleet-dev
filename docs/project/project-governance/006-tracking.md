# 迁移执行记录

2027-01-01，所有者要求停止旧版开发。M01 已将工作区 9c1bdc1 和各 gitlink 对应提交备份到六个仓库的 backup/pre-hapi-20270101。保留旧部署。上游 main 固定于 6e73bb13ed180c1a3de376c1e80f07caf346dc4f，目录 hapi/ 的 4427 个文件及文件模式对应 Git tree 360b40b660b2e6c02024636e3ba5e0cbf0181f25。下一项 M02，先采集原版行为。

## 2027-01-01 · M01 完成，M02 Web 路径验收完成

- 远端备份已核对。工作区 9c1bdc1、funfleet 8ef9060、funfleet-api b6d8377、funfleet-cli b76a5b8、funfleet-client 7faf370、funfleet-core afcd60c。旧版运行数据、密钥和本机部署未切换。
- 108b532 更新迁移计划。18fa0a3 导入原版。用 git rev-parse 18fa0a3:hapi 复核上游 tree。105a69c 在改造前固定原版 HTTP 行为。5148258 抽离业务 API 与通用 Core。详见[架构记录](../../002-architecture.md)。
- e3f5620 仅调整两个 CLI 测试准备步骤。macOS 默认平台会走 lsof，Linux 样例显式指定 linux。Runner 的控制端先于机器连接就绪，测试需等连接完成再模拟子进程退出。未改 CLI 产品代码，真实连接前退出场景仍未验。使用隔离 HOME、清空继承的 HAPI 变量并解析 HOME/TMPDIR 的真实路径后，受影响的 5 个文件 132 项通过。
- 开发 Mac，Bun 1.4.4，冻结锁文件安装。bun run typecheck 四项通过。分别执行 test:cli、test:hub、test:web、test:shared、test:relay。CLI 7164 通过、42 跳过，Hub 3048 通过、3 跳过，Web 6534 通过、1 预期失败，Shared 811 通过，Relay 118 通过。跳过项含 Windows、PowerShell、真实 Agent 和外部运行时集成。bun run build 通过，覆盖 CLI 类型检查、Web 和 Hub 构建。
- e7b5a49 加入自动检查。sh scripts/test-storage-contract.sh 对原版执行 5 项，对迁移版执行相同 5 项和新增 4 项，均通过。复查修正临时目录清理，再跑后无残留。bun scripts/check-migration.mjs 通过。node scripts/storage-smoke.mjs 用本机 Chrome 验证匿名 401、其他命名空间 403、所有者 200、no-store、总量与图表路径。无真实账号或外部模型调用。
- 下一项是 M03 第 1 组 features。其他未验能力见[验收表](../../001-overview.md)。尚未发布或替换旧实例。
- [Ubuntu Actions 53077958911](https://github.com/farfarfun/funfleet-dev/actions/runs/53077958911) 在 e7b5a49 上通过源码与导入检查、类型检查、存储对照、两组 CLI 测试、构建及 Chrome 冒烟。该工作流不发布。
