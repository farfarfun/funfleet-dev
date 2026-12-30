# 013 · FunFleet v0.2.0

[正式下载](https://github.com/farfarfun/funfleet/releases/tag/v0.2.0) · [个人安装](008-release.md) · [团队试用](../../010-team-setup.md) · [未验证项](../../001-overview.md)

Linux x64 和 macOS 默认使用个人模式。团队功能限受控试用，真实 Casdoor、团队模型、微信、钉钉、Telegram 与手机真机仍待联调。升级前按[灾备手册](../../009-team-operations.md)备份。与 [RC.1](012-rc.md) 相比，新增 macOS 个人版分发和单次 Actions 发布验证，保持业务逻辑和数据格式不变。

## 版本与构件

- funfleet `8ef90603aa9d9081ee82a95eac53c6a7b4669944`
- funfleet-api `018c75e335c473ef45b6e62865d09e6bf475c11a`
- funfleet-cli `b76a5b886f36cf1cf0c798c2923fc642faf30f63`
- funfleet-client `c2f6516b579bfc5b123e5d1c5f20a468a5bd87c9`
- funfleet-core `afcd60c89e300fb68376855656f24beac083c6a3`

[候选构建与验收](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251)第 1 次尝试，安装目录 `526669712510011`。CLI 和客户端均为 `0.2.0`，Rust 1.101.0、Flutter 3.50.4、Codex 0.154.0。

```sh
workspace=4c7a63ba3d5d092c904ae9fcb02e374681457f6a
candidate_run=52666971251
```

| 文件 | 字节或用途 | SHA-256 |
| --- | --- | --- |
| funfleet-linux-x64.tar.gz | 24,327,528 | `f66565e76f3b8336ada1bf04d1bcbc98f1ddecec784303591808e0e295f47d6a` |
| SHA256SUMS | 92，仅列 Linux 包 | `469973024d3fd7849253969d7b55d5c2814a773650274ba6ce7c801281da9f95` |
| [funfleet-macos-arm64.sha256](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/funfleet-macos-arm64.sha256) | 94 | `61c48215ee8d9af376eb37874b5dddcaa360f6448288537110253e7dda300ca7` |
| [funfleet-macos-arm64.tar.gz](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/funfleet-macos-arm64.tar.gz) | 23,617,403 | `e63a4f134b166731687ef24538821f9a914a64e1870949fdeb2a834fd69d637b` |
| [funfleet-macos-x64.sha256](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/funfleet-macos-x64.sha256) | 92 | `e1ca5a613c1d6969b4dcd09520a6f1f0daa2e46bc6a412473da5443e299e39fd` |
| [funfleet-macos-x64.tar.gz](https://github.com/farfarfun/funfleet/releases/download/v0.2.0/funfleet-macos-x64.tar.gz) | 24,044,990 | `55cadf751c445be5f5663ebe8778425a0a7bf533f8b96e762d6bad17711b033b` |
| funfleet-linux-x64-bundle.zip | 仅限专用执行机 | `3db1412ca5641c54602612c0300cb6a94647698834df1242d1b0a8597de6cc78` |

[Linux 公开附件](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/artifacts/18206282374)不含镜像。[完整构件](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/artifacts/18206871701)的校验清单另外包含 ZIP，预计 2027-01-29 11:05（上海时间）过期。届时须重建并重新验收。轻量包共 93 个条目，已核对清单中的五个组件提交，两个 H5 入口及三个共用脚本和样式文件均与客户端提交一致。

## 验收记录

[候选验证](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/job/162990055719)覆盖全新安装、受限 HTTPS、团队入口白名单、离线写入、备份恢复、从 v0.1.0 升级及回退。

[集成检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251)通过 12/12 项。完整团队流程用调试构建、官方 Casdoor 临时实例、合成用户与回环服务验证。生产身份接入、真实发信和线上付费模型未在本次运行。

[双浏览器检查](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/job/162990055821)通过 Chromium、Firefox 快捷键及浏览器读取检查。该作业读取[原始候选](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/artifacts/18206193071)，内部清单的 SHA-256 为 `dbfa3eb5d7f8b76045c4e353f8a0bf613214a3040b504baf1cb3e5132aecb47f`。程序与 Web 主文件的摘要分别为 `d2d33101dd767ff5d5a309d07ba787fde6d79b89d6e60120fcedaf45b5e293a0` 和 `1fd771de1188d67f87a87f8840983c3d4912b569e6ac8348d0f2adebde8acdc6`，与轻量包一致。

[Apple Silicon](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/job/162990055915) 和 [Intel](https://github.com/farfarfun/funfleet-dev/actions/runs/52666971251/job/162990055906) 分别在 macOS 15 上原生运行工作区测试、安装器校验和版本切换。从轻量包启动 Hub，检查 Web 首页、合成 Codex 命令下的只读 Runner 注册、任务附加及后台任务完成。Mac 未做 Developer ID 签名、公证或真实模型测试。受控写入仍需 Linux 执行机。

2026-12-30 11:13（上海时间），单次工作流 18/18 通过，产品标签 `v0.2.0` 已更新为 Latest。从正式页重新取得六个附件，逐字节与 Actions 输出一致。核对了 Linux ELF、两种 Mach-O 架构、五组件提交及所有 Web 文件。三个平台均不附带镜像。

[FunDeploy 主线接入](https://github.com/farfarfun/fundeploy/commit/0cf47d247fbc83c4ed7de4b0f04fcd5d842278c3) 使用同一候选包在 [Apple Silicon](https://github.com/farfarfun/fundeploy/actions/runs/52668997480/job/162995403698) 与 [Intel](https://github.com/farfarfun/fundeploy/actions/runs/52668997480/job/162995403924) 实测通过。覆盖架构与摘要检查、解包、回环端口 8820、Hub 重启和数据保留、Runner 注册、停止和进程归属保护。未发布 FunDeploy 新版本。

## 后续发布

推送涉及构建的 master 变更或在 master 手动启动一次 `candidate.yml`。同一次运行并行执行平台构建、安装、同包集成及浏览器检查。确认全部通过后校验三个 `funfleet-public-*` 构件，在产品仓库对清单所列提交打标签并发布。发布需独立授权，工作流没有产品仓库写权限。旧版 `online.yml` 的一期候选模型检查仍限定于已合并删除的开发分支，未改为自动调用。
