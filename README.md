# FunFleet · HAPI 主线

默认分支 `master` 从 [tiann/hapi main](https://github.com/tiann/hapi/tree/6e73bb13ed180c1a3de376c1e80f07caf346dc4f) 的完整源码开始。可直接修改的工作树在 [hapi/](hapi/README.md)，包含 CLI、Hub、Web、iOS、Android、Relay、协议、文档和上游测试。保留 [AGPL-3.0](hapi/LICENSE) 和原作者声明。上游工作流留在 hapi/.github 下，避免在本仓库误触发上游发布。

## FunFleet 启动

[登录配置和启动指南](docs/003-login-startup.md) 覆盖 `./funfleet hub`、`./funfleet runner start /absolute/workspace`、独立令牌模式和复用 Rust 身份服务的 Casdoor 模式。原版 HAPI 可按下文直接运行。

## 本机开发

使用上游指定的 Bun 1.4.4，在隔离的测试账号和数据目录运行。不要将旧 FunFleet 数据库指向 HAPI。

```sh
cd hapi
bun install --frozen-lockfile
bun run typecheck
bun run test
```

[功能验收](docs/001-overview.md) · [迁移计划](docs/project/project-governance/001-overview.md) · [执行记录](docs/project/project-governance/006-tracking.md)

## 旧版只读参考

旧 master 固定在 `archive/legacy-master-20270101`。工作区和原五个组件的旧开发版备份分支均为 `backup/pre-hapi-20270101`。在独立目录检出旧版，不影响迁移工作树。

```sh
git fetch origin backup/pre-hapi-20270101
git worktree add --detach ../funfleet-before-hapi FETCH_HEAD
git -C ../funfleet-before-hapi submodule update --init --recursive
```

备份保存 Git 跟踪的源码和组件指针。运行数据、机器凭据和已部署的程序不随源码提交。

## 首个迁移用例

[存储统计的调用图和状态归属](docs/002-architecture.md)。安装依赖后从工作区根目录执行，源码对照需要包含基线提交的 Git 历史。

```sh
bun scripts/check-migration.mjs
sh scripts/test-storage-contract.sh
(cd hapi && bun run build)
(cd hapi && bunx playwright install chromium)
node scripts/storage-smoke.mjs
```

也可设置 CHROME_BIN 指向本机 Chrome 可执行文件，省略浏览器安装。迁移工作流仅做检查，不发布。

2027-01-01 起的 FunFleet 修改包括 Hub 存储统计分层和两个 CLI 测试环境修正。保留上游版权及许可。分发和网络提供修改版前，按 AGPL-3.0 履行许可及对应源码提供义务，包括向远程交互用户提供获取对应源码的显著入口。
