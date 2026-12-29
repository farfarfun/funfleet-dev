# 008 · 个人版安装与恢复

适用范围为 Linux x64、单一所有者、单 Hub、可信执行机和同源 Flutter Web。正式附件由 `farfarfun/funfleet-dev` 的 `.github/workflows/candidate.yml` 构建和重解核对，按版本发布到 [FunFleet Releases](https://github.com/farfarfun/funfleet/releases)。验收进度见工作区 `docs/project/project-governance/006-tracking.md`。

## 安装正式版本

轻量包 `funfleet-linux-x64.tar.gz` 内含 `funfleet`、`web/` 和 `artifacts.json`，可直接在新建的私有目录解包使用。完整包额外包含隔离镜像、锁文件和版本切换安装器。二者采用同一份已验收程序和 Web。安装完整包需要 Python 3.11+ 和 unzip。由正式发布说明取得完整包 SHA-256、工作区完整提交 SHA 和包内清单 SHA-256，分别设置 `BUNDLE_SHA256`、`SHA`、`SUMS_SHA256`。不要把产品入口仓库的提交当作工作区 SHA。首次安装示例如下，升级前须先停服和备份。

```bash
set -euo pipefail
umask 077
export FUNFLEET_HOME="$HOME/.local/share/funfleet"
bundle="$(mktemp -d)"
archive=funfleet-linux-x64-bundle.zip
curl -fL --retry 3 -o "$archive" "https://github.com/farfarfun/funfleet/releases/download/v0.1.0/$archive"
printf '%s  %s\n' "$BUNDLE_SHA256" "$archive" | sha256sum --check --strict
unzip -q "$archive" -d "$bundle"
(
  cd "$bundle"
  printf '%s  SHA256SUMS\n' "$SUMS_SHA256" | sha256sum --check --strict
  sha256sum --check --strict SHA256SUMS
  python3 -B release_install.py . "$SHA"
)
"$FUNFLEET_HOME/current/funfleet" --help
```

FunDeploy 接入使用轻量包，Hub 入口为 `127.0.0.1:8820`。手动部署时可显式设置 `FUNFLEET_PORT=8820`，未设置沿用 7310。Hub 只允许回环监听。反向代理上游、本机 CLI 和本机 Runner 的 `FUNFLEET_URL` 应与选择的端口一致，远程客户端使用受限 HTTPS 入口。不同安装方式的数据目录独立，切换前按下文备份和恢复，避免两个 Hub 共用一份库。

## 取得同版构件

选定成功的 **FunFleet release candidate** 运行，核对仓库、分支、运行 ID、尝试次数和完整工作区 SHA。构件名为 `funfleet-candidate-<工作区 SHA>`，保存 30 天。另一个 `funfleet-baseline-…` 只供回退演练。不要混用普通 CI 的调试包或从不同运行拼接文件。

运行摘要中的 candidate 行给出 `SHA256SUMS` 文件自身的 SHA-256。先从受信任的 GitHub Actions 页面独立取得此值，再执行以下命令。需要 Linux x64、Python 3.11+、Git、GitHub CLI 的构件只读权限，示例环境为 Ubuntu 24.04。先设置 `RUN_ID`、`SHA` 和 `SUMS_SHA256`。重复安装前按下文停服备份。

```bash
set -euo pipefail
umask 077
export FUNFLEET_HOME="$HOME/.local/share/funfleet"
bundle="$(mktemp -d)"
gh run download "$RUN_ID" --repo farfarfun/funfleet-dev \
  --name "funfleet-candidate-$SHA" --dir "$bundle"
(
  cd "$bundle"
  printf '%s  SHA256SUMS\n' "$SUMS_SHA256" | sha256sum --check --strict
  sha256sum --check --strict SHA256SUMS
  python3 -B release_install.py . "$SHA"
)
"$FUNFLEET_HOME/current/funfleet" --help
```

`artifacts.json` 记录工作区、五个组件提交、Actions 运行与尝试次数、Rust、Flutter、CLI、客户端、Codex 版本、构建机的镜像 ID、文件系统层摘要和两个 ZIP 摘要。构件附带 `Cargo.lock`、本次解析的 `pubspec.lock`、安装脚本、写入镜像和本说明。安装器核对文件清单、提交和 ZIP 摘要，解包到私有版本目录，最后切换 `current`。Web 跟随 `web → current/web`。数据库位于安装根目录。相同提交重新构建后需重新核对运行、摘要和镜像，保留已验证构件及其独立摘要。

## 启动只读版

1. 只在可信设备使用。Hub 单独注入 `FUNFLEET_TOKEN` 和 `FUNFLEET_RUNNERS`。后者为机器名与独立随机令牌的 JSON 对象。每个令牌使用至少 32 个随机字节，分别存入受限凭据存储。Hub 与 Runner 均设置 `FUNFLEET_CODEX_ONLY=1`。在 Hub 的 `$FUNFLEET_HOME` 内以普通用户启动 `./current/funfleet hub`，默认监听 `127.0.0.1:7310`。
2. 用唯一的受限 HTTPS 入口服务 `web`，将 `/api/` 和 `/health` 转发到回环 Hub。限制源地址、域名和证书，覆盖外来转发头。关闭 SSE 上游缓冲，设置读取超时覆盖心跳。禁止目录索引，Web 根外保存数据库、配置和日志。仅记录允许的字段，省略查询参数、正文、Authorization 和 Cookie。
3. 在可信执行机安装 Node.js 24、Git 和 `npm install --global --ignore-scripts @openai/codex@0.154.0`，按授权独立配置 Codex。Runner 进程仅使用该机器的 `FUNFLEET_RUNNER_TOKEN` 和 `FUNFLEET_URL` 连接 Hub，后者指向同一 HTTPS 入口。私有签发机构另设 `FUNFLEET_CA_CERT` 指向其 PEM 根证书。先运行 `funfleet doctor` 核对健康和机器认证，再运行 `funfleet runner start-sync /已授权仓库绝对路径`。命令使用已安装的 `current/funfleet`。浏览器用所有者令牌登录，核对机器、目录、Codex 及只读标记。
4. 使用 CLI 时另开所有者终端，配置同一 `FUNFLEET_URL` 和证书信任。通过 `funfleet auth login` 输入所有者令牌。若要用 `funfleet codex` 在本机启动或恢复会话，还需本机的 `FUNFLEET_RUNNER_TOKEN`。请勿将所有者令牌放入 Runner 的启动环境。

## 显式开启受控写入

只用于已验证 Docker 隔离的 Linux x64 单槽 Runner。保留专用凭据，确保模型接收方与所选文件已获授权。仅由可信管理员在核验上述摘要后导入本次镜像。导入时使用运行 Runner 的可信账号，确认该账号有权通过 `/usr/bin/docker` 访问本机默认 Docker 服务。确认该账号的 Docker 配置未将当前上下文持久设为远程服务。安装器和 Runner 均清除 Docker 子进程的环境变量，临时指定的 `DOCKER_HOST`、`DOCKER_CONTEXT` 或 `DOCKER_CONFIG` 不会生效。不要向模型或非可信系统账号授予 Docker 权限。

```bash
image="$(python3 -B "$bundle/release_install.py" "$bundle" "$SHA" --load-write-image)"
export FUNFLEET_WRITE_IMAGE="$image"
```

Docker 的镜像存储方式可能使不同主机为同一份归档分配不同 ID。安装器重新核对归档摘要，再导入唯一镜像并比对本机 ID、Linux amd64 平台及全部有序文件系统层。将核验成功后输出的完整 ID 用于本机 Runner，不要照抄构建机 ID 或改用标签。命令失败时保持只读。

Hub 和 Runner 均显式设置 `FUNFLEET_WRITES=1`。Runner 使用单槽配置 `FUNFLEET_PARALLEL=1`（默认值），另设 `FUNFLEET_PROJECT=1`、`FUNFLEET_WRITE_ROOT`、`FUNFLEET_WRITE_MODEL_URL` 和 `FUNFLEET_WRITE_MODEL_KEY`。副本根目录和任一登记仓库不得互相包含，使用执行用户拥有的绝对路径，权限 0700，路径不超过 57 字节。模型端点使用受信任的 HTTPS Responses 地址，密钥由 Runner 单独注入。核对机器上报 `writeIsolation=1` 后再发起单文件确认。仅 Codex exec 支持此路径，app-server 保持只读。保留副本不会自动合并、推送或发布。隔离失败时关闭写入，禁止绕过探测。

模型地址需以 `/v1/responses` 结尾。容器没有直接外网权限，Runner 只转发一次模型请求。副本根目录禁止软链接、冒号和逗号。一次选择一个已纳入 Git 的 UTF-8 文件，最大 32 KiB，扩展名限 rs、dart、py、ts、js、go、java、c、cpp、h、md 和 txt。路径中不允许隐藏目录、隐藏文件及链接。请事先排除凭据和不允许发送到模型的内容。文件识别无法检查所有秘密。

### 从申请到处置

在 Web 中进入已有的 Codex 会话，选择“单次写入”。若使用命令行，则先用所有者凭据连接同一 HTTPS 入口，在仓库外的私有目录准备指令文件。以下示例使用已安装的 `funfleet`，`THREAD` 为 FunFleet 会话 ID，`MODEL` 为本次模型 ID。

```bash
umask 077
funfleet codex write request "$THREAD" src/main.rs --model "$MODEL" < instruction.txt > request.json
cat request.json
```

核对机器、工作目录、文件、HEAD、摘要、指令和模型，特别注意未提交的修改。15 分钟内确认后方可领取。仅在决定批准后执行下一段，`ID` 和 `GENERATION` 分别取自原回执的 id 和 generation。请保护回执和输出，避免进入共享日志。

```bash
funfleet codex write approve "$ID" --confirm < request.json
funfleet codex write get "$ID"
```

- 申请或确认超时时先用 `funfleet codex write list "$THREAD"` 核对。重复确认使用原回执。需要中止时用 `funfleet codex write stop "$ID" "$GENERATION"`。停止中或失联时不清理副本，先恢复同一 Runner 的原镜像、目录和权限，等到 Hub 核对退出。
- 状态为 review 后，用 `funfleet codex write diff "$ID"` 查看差异。若 drift 为 true，请先核对原文件的后续修改。没有差异也应核对停止原因。保留使用 `funfleet codex write keep "$ID" "$GENERATION"`。候选文件在执行机 `$FUNFLEET_WRITE_ROOT/<任务 ID>/candidate`，基线为同目录的 base。若执行中断，可能只有基线。保留副本后由所有者负责后续使用和清理。
- 确认不需要时使用 `funfleet codex write discard "$ID" "$GENERATION"`。丢弃不可撤销。回执丢失时仅可重试原决定。遇到额外文件或归属不明时清理会被拒绝，先保全并核对副本。待处理任务应在归档会话或解散关联会话组之前处理完毕。

## 升级、备份与恢复

1. 关闭新入口、调度和外发，等待在途任务核对完成，保全未确认退出任务及副本。记录 `readlink "$FUNFLEET_HOME/current"` 的旧版本、Hub ID、各空间清单、待核对任务及构件摘要。停止 Runner 和 Hub。盘点执行机工作目录、写入副本和 Codex 原生历史，按独立权限保全。Hub 备份不会携带这些执行机文件。
2. 以私有权限保存每个 `funfleet*.sqlite`，用 SQLite 一致性备份 API，或安装 sqlite3 命令行工具后执行 `sqlite3 funfleet.sqlite ".backup 'snapshot.sqlite'"`。校验 `PRAGMA integrity_check` 返回 ok，`PRAGMA foreign_key_check` 为空，记录 SHA-256。当前消息与草稿附件都在 SQLite 中。核对附件内容、配置、Skill 和数据版本，保存加密异机副本。密钥及吊销记录独立管理。按前文安装同版程序和 Web。
3. 恢复时隔离现有库及其 WAL、SHM，保留故障前后的增量数据。在干净目录还原同组快照，复核摘要、完整性和访问权限。在受限环境配置新的管理员与各机令牌，重新签发证书并核对信任链。先仅启动 Hub，保持新写入关闭，验证旧令牌、旧登录会话、旧机器凭据失效。用新凭据核对健康、Hub ID、历史、附件内容和任务代次。在确认原执行机状态前，禁止重发有副作用的操作。缺失原生历史时保留 Hub 记录并新建会话。
4. 回退前再次停止入口和进程，备份升级后的最新数据库并确认旧程序可读。只在安装根目录内对已核验的旧版本数字目录执行 `ln -s "$OLD_VERSION" .switch && mv -Tf .switch current`。复核新旧会话、附件和新增记录，再按相同步骤切回候选核对写入状态。若数据库结构不兼容或有未确认任务，保持受限，先对账修复。禁止直接用升级前的快照覆盖新数据。

## 演练范围

`test/release.py` 在 Actions 临时运行机对本机专用 `funfleet.test` 签发短期证书，Nginx 仅监听 `127.0.0.1:8443`。核对不可信 CA、伪造来源、错误主机、错误令牌、SSE 事件及断线重放。另用 1A10 的 `bfe16cd017c1663a77bfe00bc2ad9f993650b6d9` 重建旧版做升级和回退。恢复耗时自复制快照起，至 Hub 可读、凭据及样本核对完成止。记录以具体 Actions 运行结果为准。

该演练只用临时测试凭据和回环模型，未覆盖公网 DNS、真实外网负载、长期证书续期、异机备份基础设施和生产恢复时间。线上限额模型验证单独执行。正式投用前依实际容量确定可接受的数据损失和恢复时限。
