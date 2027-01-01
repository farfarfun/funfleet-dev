# FunFleet · HAPI 迁移分支

本分支从 [tiann/hapi main](https://github.com/tiann/hapi/tree/6e73bb13ed180c1a3de376c1e80f07caf346dc4f) 的完整源码开始。可直接修改的工作树在 [hapi/](hapi/README.md)，包含 CLI、Hub、Web、iOS、Android、Relay、协议、文档和上游测试。保留 [AGPL-3.0](hapi/LICENSE) 和原作者声明。上游工作流留在 hapi/.github 下，避免在本仓库误触发上游发布。

## 本机开发

使用上游指定的 Bun 1.4.4，在隔离的测试账号和数据目录运行。不要将旧 FunFleet 数据库指向 HAPI。

```sh
cd hapi
bun install --frozen-lockfile
bun run typecheck
bun run test
```

[功能验收](docs/001-overview.md) · [迁移计划](docs/project/project-governance/001-overview.md) · [执行记录](docs/project/project-governance/006-tracking.md)

## 恢复旧版

工作区和原五个组件的远端备份分支均为 `backup/pre-hapi-20270101`。在独立目录检出旧版，不影响迁移工作树。

```sh
git fetch origin backup/pre-hapi-20270101
git worktree add --detach ../funfleet-before-hapi FETCH_HEAD
git -C ../funfleet-before-hapi submodule update --init --recursive
```

备份保存 Git 跟踪的源码和组件指针。运行数据、机器凭据和已部署的程序不随源码提交。
