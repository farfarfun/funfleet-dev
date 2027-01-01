# FunFleet 登录与启动

## 本地启动

开发 Mac 使用 Bun 1.4.4。在仓库根目录运行，安装与构建仅在首次启动或代码更新后需要。

```sh
(cd hapi && bun install --frozen-lockfile --ignore-scripts && bun run build)
```

### 已有 Casdoor 站点

保留私有 Rust 身份服务及其数据库，继续由它持有 Casdoor 客户端密钥、一次性绑定码和内部用户映射。新 Hub 仅通过回环 HTTP 访问该服务。现有实例已绑定时，无需重填绑定码。下面的示例假设 Rust 身份服务监听 18820，已在私有环境中注入单个 FUNFLEET_RUNNER_TOKEN 或包含一项的 FUNFLEET_RUNNERS。

```sh
export FUNFLEET_LOGIN=casdoor
export FUNFLEET_TEAM_ORIGIN=https://funfleet.farfarfun.com
export FUNFLEET_IDENTITY_URL=http://127.0.0.1:18820
export FUNFLEET_PORT=8820
./funfleet hub
```

启动时校验登录模式和对外地址。浏览器必须从配置的对外地址进入，直接访问 8820 不能接收 HTTPS 的安全 Cookie。接入时反向代理需将同一站点的 Web、API、SSE、WebSocket 与 CLI 转给新 Hub，保留请求头、Cookie 和查询串。关闭回调与凭据日志。开发 Mac 上已由 launchd 管理这三个服务，无需重复启动。不要让身份服务指向新 Hub 自身。新 Hub 使用独立业务数据库。

### 独立令牌模式

使用独立的终端会话，不设置 FUNFLEET_LOGIN。仅供本机临时测试，重启时如需复用令牌请用私有配置管理。

```sh
export FUNFLEET_TOKEN=$(openssl rand -hex 32)
export FUNFLEET_RUNNER_TOKEN=$(openssl rand -hex 32)
export FUNFLEET_PORT=7310
./funfleet hub
```

在浏览器打开 http://127.0.0.1:7310 并使用 FUNFLEET_TOKEN。Hub 默认端口 7310，仅监听 127.0.0.1。使用 FUNFLEET_HOME 指定数据目录，默认 ~/.funfleet-hapi。hub 和 runner 分目录保存，禁止将 DB_PATH 指向旧版库。

### Runner

另一个终端仅注入对应的 FUNFLEET_RUNNER_TOKEN。机器令牌与 Web 令牌必须不同。远端使用可信 HTTPS 地址。与 Hub 同机且使用相同端口时可省略 FUNFLEET_URL。

```sh
export FUNFLEET_URL=http://127.0.0.1:7310
./funfleet runner start /absolute/path/to/trusted/repository
```

两个命令均在前台运行，可用 Ctrl+C 结束。工作区参数传给 HAPI 的 --workspace-root。启动适配器仅接受一组机器凭据，不会把多台旧机器的权限合并为一个令牌。机器 ID 沿用 HAPI 的注册机制。原生 HAPI 仍可从 hapi/ 按上游方式单独启动。

## 登录和权限边界

```text
Web → Hub 业务 API → Rust 身份 API → Casdoor
               ↓ 验证内部身份、会话和控制台授权
               HAPI default 命名空间
Runner → CLI 接口与机器 Socket.IO → HAPI 注册
```

- Web 先读取 capabilities 与 me。首次绑定输入一次性绑定码，已有绑定直接登录，/?join=1 输入邀请码。只通过 POST 提交绑定码或邀请码。回调保持 /api/v2/auth/oidc/callback，OIDC state、PKCE 和 Cookie 由 Rust 管理。
- Hub 只转发身份相关的六条 v2 路径。Rust 持有用户、成员与资源授权，Hub 仅对默认工作区且有 console 授权的所有者发放 Web 会话。普通成员不能进入控制台。团队协作页尚未迁移。
- Web 使用 HttpOnly Cookie，内存 JWT 绑定当前会话 ID。受保护请求重新检查身份。未登录返回 401，无权限返回 403，身份服务异常返回 503。SSE、终端及语音连接每 15 秒复核，断开时释放定时器。上游身份提供方的撤权传播另受 Rust 服务检查周期影响。
- Casdoor 模式禁用共享令牌、Telegram 绑定及 Passkey 入口。设置中的退出只注销本机浏览器会话。页面里的登录状态不裁决访问权限。
- 本阶段没有迁移旧会话数据、多机令牌映射、Codex 专用运行开关、原生端统一登录或旧团队工作区。上线仍需真实 HTTPS 回调、撤权、跨机及恢复演练。

## 复验

在仓库根目录执行 `node scripts/login-smoke.mjs`。需要本机 Playwright Chromium 或设置 CHROME_BIN。测试使用临时账号与目录、模拟 Rust 身份接口、实际构建的 Hub、Chrome 和真实 HAPI Runner。结束后清理进程和临时目录。

若本机有旧版调试构件 target/debug/funfleet、Python cryptography 和备份提交的历史，另运行 `python3 scripts/rust-login-smoke.py`。此测试在临时目录启动真实 Rust 身份服务并复用备份版的本地签名 OIDC 提供方。调试服务要求回调域名等于自身地址，测试客户端使用该 Origin，将请求实际发往新 Hub。不会读取或修改现有账号。

## 本机 Runner

launchd 调用 `~/funfleet-hapi-home/bin/start-runner`。启动参数为 `./current/funfleet runner start "$HOME/workspace"`。工作根由机器接口的 workspaceRoots 核对。

本机 Codex 的认证和模型服务配置来自已有的 ~/.codex。交互式 shell 的函数不参与 launchd 启动。FunFleet 专用 bin 目录排在 Runner 的 PATH 首位，其中 codex 指向 codex-funfleet，HAPI_CODEX_APP_SERVER_BIN 也指向这个入口。入口执行 `/opt/homebrew/bin/codex -c 'model_provider="custom"' "$@"`，使用已配置的 ai.farfarfun.com，保留会话选择的模型和权限。无需更改全局 Codex 配置或给 Hub 配置代理。

排查无回复时先检查消息的 invoked_at、会话 thinking 和 Runner 心跳。已交付但长期无回复时，继续核对模型服务提供方和 app-server 的网络告警。修改启动环境后已有子进程需重新启动。不要自动重发已交付的指令。
