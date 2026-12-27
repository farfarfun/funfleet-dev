# FunFleet

FunFleet 是面向多台开发机的 Agent 会话控制台。此工作区固定 Rust 与 Flutter 各组件版本，统一运行 GitHub Actions 集成验证。当前为单用户开发预览。

## 快速开始

从 [Actions](https://github.com/farfarfun/funfleet-dev/actions/workflows/ci.yml) 的同一次成功运行下载 Linux x64 和 Web 构件。将前者解压至空目录、后者解压至该目录的 web/，确认 web/index.html 存在。不要在 web/ 内放入私有文件。仅在可信环境使用。

    chmod +x funfleet
    umask 077
    export FUNFLEET_TOKEN=$(openssl rand -hex 32)
    export FUNFLEET_RUNNER_TOKEN=$(openssl rand -hex 32)
    export FUNFLEET_RUNNERS="{\"alpha\":\"$FUNFLEET_RUNNER_TOKEN\"}"
    ./funfleet hub

先在安全位置保存这两个随机令牌。浏览器访问 http://127.0.0.1:7310 并使用 FUNFLEET_TOKEN 登录。另开终端，只设置对应机器的 FUNFLEET_RUNNER_TOKEN，确保已登录的 codex 或 claude 在 PATH 中。

    ./funfleet runner start /path/to/trusted/git/repository

每台机器使用不同的随机令牌，在 Hub 的 FUNFLEET_RUNNERS JSON 对象中添加机器名与令牌。远端 Runner 需设置 FUNFLEET_URL 为指向 Hub 的可信 HTTPS 反向代理地址。不要把工作目录当作安全沙箱。提示和结果保存在 Hub 当前目录的 funfleet.sqlite，需保护文件及备份。

## 仓库

| 组件 | 职责 |
| --- | --- |
| apps/funfleet | 产品说明和下载入口 |
| apps/funfleet-core | Rust 进程与资源限制 |
| apps/funfleet-api | Rust Hub 与 Runner 业务规则 |
| apps/funfleet-cli | Linux 命令行服务入口 |
| apps/funfleet-client | Flutter Web 客户端 |

使用 git clone --recurse-submodules https://github.com/farfarfun/funfleet-dev.git 获取源码。仅在 GitHub Actions 编译和打包。

## 关于组织

由 FarFarFun 维护，更多项目见 https://github.com/farfarfun 。
