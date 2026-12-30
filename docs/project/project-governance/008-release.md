# 008 · 个人版安装与恢复

适用于 Linux x64 和 macOS，单一可信所有者、单 Hub、可信执行机和同源 Flutter Web。[FunFleet v0.2.0 正式发布页](https://github.com/farfarfun/funfleet/releases/tag/v0.2.0)的发行附件只有轻量包和对应的单行校验文件。**运行 Hub、Web、CLI 和常规只读 Runner 均不需要 Docker 镜像。** 只有显式开启受控写入的执行机才需要同版隔离镜像，获取条件见[取得同版构件](#取得同版构件)。

## 安装正式版本

### macOS 个人版

Apple Silicon 下载 `funfleet-macos-arm64.tar.gz`，Intel 下载 `funfleet-macos-x64.tar.gz`，同时取得对应的 `.sha256`。在原生终端运行下列首次安装命令。Apple Silicon 上使用 Rosetta 终端时，先切回原生终端。用[同版记录](013-release.md#版本与构件)独立核对归档摘要。程序未做 Apple Developer ID 签名和公证，请遵循本机安全策略。

```bash
set -euo pipefail
umask 077
case "$(uname -m)" in
  arm64) name=funfleet-macos-arm64 ;;
  x86_64) name=funfleet-macos-x64 ;;
  *) exit 1 ;;
esac
base=https://github.com/farfarfun/funfleet/releases/download/v0.2.0
mkdir -m 700 "$HOME/funfleet-home"
cd "$HOME/funfleet-home"
for file in "$name.tar.gz" "$name.sha256"; do
  curl -fL --proto '=https' --proto-redir '=https' "$base/$file" -o "$file"
done
shasum -a 256 "$name.tar.gz" | tee /dev/stderr | cmp - "$name.sha256"
tar -xzf "$name.tar.gz"
./funfleet --version
openssl rand -hex 32 > owner.token
openssl rand -hex 32 > local.token
export FUNFLEET_TOKEN="$(cat owner.token)"
export FUNFLEET_RUNNERS="$(printf '{"local":"%s"}' "$(cat local.token)")"
export FUNFLEET_CODEX_ONLY=1 FUNFLEET_PORT=8820
./funfleet hub
```

访问 `http://127.0.0.1:8820`，用 `owner.token` 登录。重启时在同一目录仅重复最后三行 export 和启动命令。安装 Git 和 Codex CLI 并完成登录后，在独立终端启动只读 Runner。将最后一个参数换为实际授权的仓库路径。

```bash
cd "$HOME/funfleet-home" || exit 1
export FUNFLEET_URL=http://127.0.0.1:8820 FUNFLEET_CODEX_ONLY=1
export FUNFLEET_RUNNER_TOKEN="$(cat local.token)"
./funfleet runner start-sync /absolute/path/to/repo
```

Mac 本机不运行隔离写入或团队执行机。升级和回退前停服，备份整个私有目录。将已验证的新包解压到另一个空目录，成套替换 `funfleet`、`web`、`artifacts.json`，保留数据库、附件和令牌。回退前在数据副本上确认旧版兼容。下文的 GNU 工具、Docker 和版本目录示例适用于 Linux。


### 通过 FunDeploy 安装

使用包含 [Mac 接入提交](https://github.com/farfarfun/fundeploy/commit/0cf47d247fbc83c4ed7de4b0f04fcd5d842278c3) 的 FunDeploy 源码构建，可在 Mac 和 Linux 上执行以下命令。此前发布的 FunDeploy 可能只支持 Linux。历史 Linux v0.1.0 安装证据见[一期记录](009-personal-release.md)。未取得新版管理工具时请使用上方 Mac 步骤或下方 [Linux 手动安装](#下载并校验-v020)。

```bash
fundeploy service funfleet install --version 0.2.0
fundeploy service funfleet config
fundeploy service funfleet config --show
fundeploy service funfleet hub start
fundeploy service funfleet hub token
```

安装器下载轻量包并校验 SHA-256。首次在向导中选 Hub，接受默认端口 **8820**，保留自动生成的所有者令牌和独立的 `local` 机器令牌。用可信交互终端显示所有者令牌，在本机打开 <http://127.0.0.1:8820> 登录。`config --show` 只读预览两端配置并隐藏凭据。远程访问须另配受限的同源 HTTPS 入口和 SSE 转发，填写访问地址不会改变回环监听。

同机执行时，先安装 Git 和 Codex CLI，准备已有的 Git 仓库。在 Runner 向导中选本机 Hub 地址、`local`、仓库根目录和并发数。机器令牌可按回车沿用。使用已登录的本机 Codex，或指定独立的 Responses 网关、密钥和默认模型。

```bash
fundeploy service funfleet runner config
fundeploy service funfleet runner start
fundeploy service funfleet status
```

在另一台执行机安装同版程序时，只启动 Runner。先在现有 Hub 上执行 `fundeploy service funfleet hub config --runner build` 并重启 Hub，用 `fundeploy service funfleet hub token build` 取得该机专用令牌。在执行机填写受限 HTTPS 地址、机器名 `build`、机器令牌及授权仓库。需要私有 CA 时填写证书绝对路径。

- 托管 Runner 只读，每台登记一个仓库。更换项目时先处理旧队列和在途任务，停止 Runner，给新仓库登记新机器名。改 Hub 端口前也要先停本机 Runner，重启 Hub 后更新 Runner 地址再启动。
- `~/.farfarfun/funfleet/` 下的 `hub.json` 与 `runner.json` 含凭据。程序在 `app/`，SQLite 数据在 `data/`，日志在 `log/`。升级和回退前先停 Runner 和 Hub，完成[数据备份](#升级备份与恢复)。使用 FunDeploy 的 `upgrade` 或 `rollback 版本号` 切换程序，数据库不会随程序回退。`uninstall` 保留数据、日志和配置。
- 其余参数见 [FunDeploy 配置说明](https://github.com/farfarfun/fundeploy#funfleet)。下面的目录切换命令只适用于手动部署。

### 下载并校验 v0.2.0

| 正式附件 | SHA-256 |
| --- | --- |
| [funfleet-linux-x64.tar.gz](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/funfleet-linux-x64.tar.gz) | `f66565e76f3b8336ada1bf04d1bcbc98f1ddecec784303591808e0e295f47d6a` |
| [SHA256SUMS](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/SHA256SUMS) | `469973024d3fd7849253969d7b55d5c2814a773650274ba6ce7c801281da9f95` |

程序和 Web 来自 [Actions 52666971251](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251) 第 1 次尝试，工作区提交为 [4c7a63b](https://github.com/farfarfun/funfleet-dev/tree/4c7a63ba3d5d092c904ae9fcb02e374681457f6a)，版本目录为 `526669712510011`。完整构件内嵌的安装示例为回退用的 v0.1.0。安装 v0.2.0 时请使用本节摘要和单行校验清单。

用可信的普通用户在同一 Bash 会话执行。先核对校验文件自身，再用它校验压缩包。任一步失败都停止安装。

```bash
set -euo pipefail
umask 077
[[ "$(id -u)" != 0 ]]
base=https://github.com/farfarfun/funfleet/releases/download/v0.2.0
archive=funfleet-linux-x64.tar.gz
download="$(mktemp -d "$HOME/.funfleet-download.XXXXXXXX")"
(
  cd "$download"
  for file in SHA256SUMS "$archive"; do
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 -o "$file" "$base/$file"
  done
  printf '%s  SHA256SUMS\n' '469973024d3fd7849253969d7b55d5c2814a773650274ba6ce7c801281da9f95' |
    sha256sum --check --strict
  sha256sum --check --strict SHA256SUMS
)
```

### 在私有目录安装或升级

轻量包顶层是 `funfleet`、`web/` 和 `artifacts.json`。首次试用也可按[产品 README](https://github.com/farfarfun/funfleet#linux-x64-与-macos-个人版)在新的私有目录直接解包，用 `./funfleet hub` 启动。该布局的 `web/` 是实际目录。下文采用版本目录，便于同时切换程序和 Web。两种布局请分开管理，迁移时先停服、备份，在新的私有目录安装后恢复数据，保留原目录。

**升级前先完成[停服与备份](#升级备份与恢复)的前两步。** 以下示例需要 GNU tar、coreutils 和 jq。只在可信账号独占的绝对路径中操作。同一时刻只运行一次安装。已有同名版本目录、非私有目录或未知链接时，先核对来历，不要覆盖或删除。升级到其他版本时，从该版本的发布记录重新取得下载地址、校验值、工作区 SHA 和数字版本号。

```bash
export FUNFLEET_HOME="${FUNFLEET_HOME:-$HOME/.local/share/funfleet}"
version=526669712510011
(
  set -euo pipefail
  umask 077
  [[ "$FUNFLEET_HOME" == /* && ! -L "$FUNFLEET_HOME" ]]
  mkdir -p -- "$FUNFLEET_HOME"
  cd "$FUNFLEET_HOME"
  [[ -O . && "$(stat -c %a .)" == 700 && ! -e "$version" && ! -L "$version" ]]
  if [[ -L current ]]; then
    old="$(readlink current)"
    [[ "$old" =~ ^[0-9]+$ && -d "$old" && ! -L "$old" ]]
    printf '请记录旧版本目录 %s\n' "$old"
  else
    [[ ! -e current ]]
  fi
  if [[ -L web ]]; then
    [[ "$(readlink web)" == current/web ]]
  else
    [[ ! -e web ]]
  fi
  stage="$(mktemp -d .install.XXXXXXXX)"
  mkdir "$stage/release"
  tar --no-same-owner --no-same-permissions -xzf "$download/$archive" -C "$stage/release"
  [[ -x "$stage/release/funfleet" && -f "$stage/release/web/index.html" ]]
  jq -e --arg version "$version" '
    .role == "candidate" and .version == $version and
    .workspace == "4c7a63ba3d5d092c904ae9fcb02e374681457f6a"
  ' "$stage/release/artifacts.json" >/dev/null
  mv -T -- "$stage/release" "$version"
  ln -s "$version" "$stage/next"
  if [[ ! -L web ]]; then ln -sT current/web web; fi
  mv -Tf -- "$stage/next" current
  rmdir "$stage"
  ./current/funfleet --help
)
```

保留 `$download` 内的原包和校验文件，同时保留安装根目录下的旧版本。`current` 指向 `$FUNFLEET_HOME` 下的数字目录，`web → current/web` 跟随版本切换。始终在 `$FUNFLEET_HOME` 内启动 Hub，让数据库留在安装根目录。首次启动请继续阅读[启动只读版](#启动只读版)。升级后先在受限入口只读复核健康、Hub ID、会话、附件、机器和任务，再恢复调度和外发。

FunDeploy 使用轻量包，Hub 默认入口为 `127.0.0.1:8820`。手动部署可显式设置 `FUNFLEET_PORT=8820`，未设置沿用 7310。Hub 只允许回环监听。反向代理上游、本机 CLI 和本机 Runner 的 `FUNFLEET_URL` 应与所选端口一致，远程客户端使用受限 HTTPS 入口。FunDeploy 有独立的数据目录和服务管理命令，请勿对它的安装目录套用上面的手动切换步骤。不同安装方式之间迁移须先备份和恢复，避免两个 Hub 共用一份库。

## 取得同版构件

本节供有构件读取权限、需要核验历史候选或配置隔离写入的管理员使用。**含镜像的完整候选仅在 GitHub Actions 保存 30 天，正式发布页不提供镜像或完整 ZIP。** 一般安装无需保存镜像，Actions 构件按原期限过期。若无法取得匹配的可信归档，保持只读。

在 `farfarfun/funfleet-dev` 选择成功的 **FunFleet release candidate** 运行，核对仓库、分支、运行 ID、尝试次数和完整工作区 SHA。v0.2.0 对应上文的运行和工作区提交。构件名为 `funfleet-candidate-<工作区 SHA>`，`funfleet-baseline-…` 只供回退演练。不要使用产品入口仓库的提交、普通 CI 调试包或其他运行中的镜像。相同提交重新构建后仍须核对运行、摘要和镜像。

需要 Linux x64、Python 3.11+、Git 和具有构件只读权限的 GitHub CLI，示例环境为 Ubuntu 24.04。先设置 `RUN_ID`、`SHA` 和 `SUMS_SHA256`。最后一个值须从受信任的该次 Actions 运行摘要的 **candidate** 行独立取得，它是完整候选内部 `SHA256SUMS` 文件的 SHA-256。切勿使用上文正式附件的单行校验文件摘要。不要执行未经校验的包内脚本。

```bash
set -euo pipefail
umask 077
bundle="$(mktemp -d)"
gh run download "$RUN_ID" --repo farfarfun/funfleet-dev \
  --name "funfleet-candidate-$SHA" --dir "$bundle"
(
  cd "$bundle"
  printf '%s  SHA256SUMS\n' "$SUMS_SHA256" | sha256sum --check --strict
  sha256sum --check --strict SHA256SUMS
)
```

已有同版轻量安装、只需导入镜像时，保留已核验的 `$bundle`，直接按[显式开启受控写入](#显式开启受控写入)操作。需要安装完整候选时，首次使用独立私有目录，升级前先停服、备份，再执行随包安装器。

```bash
export FUNFLEET_HOME="${FUNFLEET_HOME:-$HOME/.local/share/funfleet}"
python3 -B "$bundle/release_install.py" "$bundle" "$SHA"
"$FUNFLEET_HOME/current/funfleet" --help
```

完整候选的 `artifacts.json` 记录工作区、五个组件提交、Actions 运行与尝试次数、Rust、Flutter、CLI、客户端、Codex 版本、构建机的镜像 ID、文件系统层摘要和两个 ZIP 摘要。另附 `Cargo.lock`、本次解析的 `pubspec.lock`、安装脚本、写入镜像和当时的说明。历史安装器核对文件清单、提交和 ZIP 摘要，解包程序与 Web，最后切换 `current`。其数字目录只有 `funfleet` 和 `web/`，`artifacts.json` 留在候选构件中。安装根目录的 `web` 链接和数据库位置与上述手动版本目录布局相同。

## 启动只读版

1. 只在可信设备使用。Hub 单独注入 `FUNFLEET_TOKEN` 和 `FUNFLEET_RUNNERS`。后者为机器名与独立随机令牌的 JSON 对象。每个令牌使用至少 32 个随机字节，分别存入受限凭据存储。Hub 与 Runner 均设置 `FUNFLEET_CODEX_ONLY=1`。在 Hub 的 `$FUNFLEET_HOME` 内以普通用户启动 `./current/funfleet hub`，默认监听 `127.0.0.1:7310`。
2. 用唯一的受限 HTTPS 入口服务 `web`，将 `/api/` 和 `/health` 转发到回环 Hub。限制源地址、域名和证书，覆盖外来转发头。关闭 SSE 上游缓冲，设置读取超时覆盖心跳。禁止目录索引，Web 根外保存数据库、配置和日志。仅记录允许的字段，省略查询参数、正文、Authorization 和 Cookie。
3. 在可信执行机安装 Node.js 24、Git 和 `npm install --global --ignore-scripts @openai/codex@0.154.0`，按授权独立配置 Codex。Runner 进程仅使用该机器的 `FUNFLEET_RUNNER_TOKEN` 和 `FUNFLEET_URL` 连接 Hub，后者指向同一 HTTPS 入口。私有签发机构另设 `FUNFLEET_CA_CERT` 指向其 PEM 根证书。先运行 `funfleet doctor` 核对健康和机器认证，再运行 `funfleet runner start-sync /已授权仓库绝对路径`。命令使用已安装的 `current/funfleet`。浏览器用所有者令牌登录，核对机器、目录、Codex 及只读标记。
4. 使用 CLI 时另开所有者终端，配置同一 `FUNFLEET_URL` 和证书信任。通过 `funfleet auth login` 输入所有者令牌。若要用 `funfleet codex` 在本机启动或恢复会话，还需本机的 `FUNFLEET_RUNNER_TOKEN`。请勿将所有者令牌放入 Runner 的启动环境。

## 显式开启受控写入

只用于已验证 Docker 隔离的 Linux x64 单槽 Runner。保留专用凭据，确保模型接收方与所选文件已获授权。仅由可信管理员在 Runner 主机按[取得同版构件](#取得同版构件)核验完整候选及摘要后导入本次镜像。下文的 `$bundle` 是已核验的候选目录，`$SHA` 是对应的完整工作区提交号。导入时使用运行 Runner 的可信账号，确认该账号有权通过 `/usr/bin/docker` 访问本机默认 Docker 服务。确认该账号的 Docker 配置未将当前上下文持久设为远程服务。安装器和 Runner 均清除 Docker 子进程的环境变量，临时指定的 `DOCKER_HOST`、`DOCKER_CONTEXT` 或 `DOCKER_CONFIG` 不会生效。不要向模型或非可信系统账号授予 Docker 权限。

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

1. 关闭新入口、调度和外发，等待在途任务核对完成，保全未确认退出任务及副本。用 `readlink "$FUNFLEET_HOME/current"` 记录旧数字目录名，直接解包的安装则记录原目录和版本。另记 Hub ID、各空间清单、待核对任务及构件摘要。停止 Runner 和 Hub。盘点执行机工作目录、写入副本和 Codex 原生历史，按独立权限保全。Hub 备份不会携带这些执行机文件。
2. 以私有权限保存每个 `funfleet*.sqlite`，用 SQLite 一致性备份 API，或安装 sqlite3 命令行工具后在数据库所在目录执行 `sqlite3 funfleet.sqlite ".backup 'snapshot.sqlite'"`。为每个库和每次升级选择不同的快照名。校验 `PRAGMA integrity_check` 返回 ok，`PRAGMA foreign_key_check` 为空，记录 SHA-256。当前消息与草稿附件都在 SQLite 中。核对附件内容、配置、Skill 和数据版本，保存加密异机副本。密钥及吊销记录独立管理。常规升级完成备份后，回到[安装正式版本](#安装正式版本)切换同版程序和 Web，保留旧数字目录。
3. 恢复时隔离现有库及其 WAL、SHM，保留故障前后的增量数据。在干净目录还原同组快照，复核摘要、完整性和访问权限。在受限环境配置新的管理员与各机令牌，重新签发证书并核对信任链。先仅启动 Hub，保持新写入关闭，验证旧令牌、旧登录会话、旧机器凭据失效。用新凭据核对健康、Hub ID、历史、附件内容和任务代次。在确认原执行机状态前，禁止重发有副作用的操作。缺失原生历史时保留 Hub 记录并新建会话。
4. 回退前再次停止入口和进程，备份升级后的最新数据库，在隔离副本上确认旧程序可读。若数据库结构不兼容或有未确认任务，保持受限，先对账修复。**禁止直接用升级前的快照覆盖新数据。** 手动版本目录安装可将 `OLD_VERSION` 设为第 1 步记录并复核的旧数字目录名，按下方命令切换程序和 Web。直接解包的安装需保留原程序及同版 Web，在独立私有目录中按第 3 步恢复经核验的数据副本。

```bash
(
  set -euo pipefail
  umask 077
  [[ "$(id -u)" != 0 && "$FUNFLEET_HOME" == /* && ! -L "$FUNFLEET_HOME" ]]
  cd "$FUNFLEET_HOME"
  [[ -O . && "$(stat -c %a .)" == 700 && -L current && -L web ]]
  [[ "$(readlink current)" =~ ^[0-9]+$ && "$(readlink web)" == current/web ]]
  [[ "$OLD_VERSION" =~ ^[0-9]+$ && -d "$OLD_VERSION" && ! -L "$OLD_VERSION" ]]
  [[ -x "$OLD_VERSION/funfleet" && -f "$OLD_VERSION/web/index.html" ]]
  ln -sT "$OLD_VERSION" .switch
  mv -Tf -- .switch current
  readlink current
)
```

先仅启动旧版 Hub，复核新旧会话、附件和升级后新增的记录。恢复 Runner 前逐一核对任务代次和执行机副本。需要切回新版时再次停服、备份，按同样步骤切换到已核验的新版目录并核对写入状态。

## 演练范围

`test/release.py` 在 Actions 临时运行机对本机专用 `funfleet.test` 签发短期证书，Nginx 仅监听 `127.0.0.1:8443`。核对不可信 CA、伪造来源、错误主机、错误令牌、SSE 事件及断线重放。另用 v0.1.0 的 `ce6ad8a8a9e43198a4c55797b7bfef1f5eeed46c` 重建旧版做升级和回退。恢复耗时自复制快照起，至 Hub 可读、凭据及样本核对完成止。记录以具体 Actions 运行结果为准。

该演练只用临时测试凭据和回环模型，未覆盖公网 DNS、真实外网负载、长期证书续期、异机备份基础设施和生产恢复时间。线上限额模型验证单独执行。正式投用前依实际容量确定可接受的数据损失和恢复时限。
