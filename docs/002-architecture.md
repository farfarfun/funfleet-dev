# M02 · 查看 Hub SQLite 占用

按 [app-architecture](project/project-governance/001-overview.md) 先迁职责。保留原来的 Bun 工作区、HTTP 契约和各客户端，避免同时引入语言、部署和协议变化。下图只覆盖已迁移用例。API 和 Core 在同一 Hub 进程内，不新增端口、服务或跨语言绑定。

```text
用户进入设置或手动刷新
  ↓
Client  Web settings/storage.tsx → api/client.ts
        iOS UsageEndpoints.swift 和 Android HapiApi.kt 沿用同一接口
  ↓ GET /api/storage/sqlite + Bearer JWT
Hub 业务 API
  web/server.ts → middleware/auth → web/routes/storage.ts
  → api/storageUsage.ts 判断命名空间、选择文件和缺失策略、计算总量
  ↓ fileSize(path, missing)
Hub Core  core/fileSize.ts → node:fs/promises.stat → Hub 主机文件系统
  ↑ 字节数或技术异常 → API 映射 HTTP 响应 → Client 显示图表或错误
```

## 状态与权限

| 状态 | 唯一写入方与范围 | 恢复与失效 |
| --- | --- | --- |
| 页面状态与查询缓存 | Web 当前视图，查询键含命名空间和 Hub 地址 | 重新打开或手动刷新。失败不自动重试，切回窗口和重连不触发刷新 |
| 请求身份 | Hub 鉴权中间件从有效令牌写入当前请求上下文 | 每次重新验证。客户端隐藏入口只影响显示 |
| 数据库路径 | Hub 启动时注入，作用域为该实例 | 重启重新读取配置，请求不能指定路径 |
| 文件实际大小 | Hub 上的 SQLite 存储引擎管理数据库及附属文件 | 以本次文件系统结果为准，查询不改数据库 |
| 用量响应 | API 按请求生成，无共享可变状态 | 请求结束即丢弃，重新查询可得到新值 |

## 行为和生命周期

- 无有效身份返回 401。API 在调用 Core 之前拒绝非 default 命名空间，返回 403，保留原错误文本且不披露路径。
- 所有者请求并行读取主文件、WAL 和 SHM。后两者仅在 ENOENT 时计零。返回 200，保留 path、databaseBytes、walBytes、shmBytes、totalBytes。统计不提供一致性快照，写入期间三个读数可能来自不同时间点。
- 主文件缺失或任一文件访问失败时返回 500，不返回部分合计。保留原版 Error.message 和非 Error 的兜底文本。200 和 500 均携带 no-store。原版允许所有者看到主机路径，需要在后续对外部署评审中考虑。
- 查询无任务 ID、持久写入或补偿。客户端超时可重新 GET。没有单独取消接口，已发出的 stat 会自然结束，调用方不持有文件句柄。单次读取失败后其余读取可能仍在进行。
- 本机验证由 scripts/storage-smoke.mjs 启动临时 Hub，仅监听回环地址。用 401 探测服务就绪，临时密钥换取令牌。关闭浏览器后向 Hub 发送 SIGTERM，5 秒后仍未退出则强制停止，等待退出后清理临时目录。现有常驻部署保持原状。跨机访问、TLS 和故障恢复另行验收。

## 边界与回退

上游 storage.ts 直接引用文件系统并处理授权。现由 HTTP 适配器传入受信身份，业务 API 调用通用文件大小函数。共享类型属于对外契约。scripts/check-migration.mjs 校验固定源码树、允许变动的路径及三个模块的直接导入。它不能验证所有业务判断或动态依赖。

**尚未通过整库分层审查。** 例如 hub/src/web/routes/codexExtras.ts 仍直接读取消息、复制消息、调用引擎删除会话、删除存储记录并更新时间（814、891、923–945 行）。后续先覆盖授权、部分失败和重复请求，再把合并及删除的决策移入业务 API。任何写操作只允许一条执行路径。

原版对照可用 `git worktree add --detach ../hapi-original 18fa0a3`。回退本用例可在独立分支 `git revert 5148258`，保留 HTTP 样例，复跑原版路由测试。回退时同步对齐检查脚本和 CI 的模块清单。无需数据迁移。
