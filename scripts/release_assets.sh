#!/usr/bin/env bash
# 仅供 Actions 在验证通过后从同一份安装目录和候选构件生成发布附件。
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
umask 077
candidate="$RUNNER_TEMP/candidate"
release="$RUNNER_TEMP/release"
check="$(mktemp -d "$RUNNER_TEMP/release-check.XXXXXX")"
mkdir "$release" "$check/light" "$check/bundle"
version="$(jq -er 'select(.role == "candidate" and .workspace == env.GITHUB_SHA and
  (.run | tostring) == env.GITHUB_RUN_ID) | .version' "$candidate/artifacts.json")"
[[ "$version" =~ ^[0-9]+$ && "$(readlink "$FUNFLEET_HOME/current")" == "$version" ]]
installed="$FUNFLEET_HOME/$version"

# current 是安装器管理的版本指针。实际归档只接受目录和无硬链接的普通文件。
invalid="$(find "$installed" "$candidate" ! \( -type d -o \( -type f -links 1 \) \) -print -quit)"
[[ -z "$invalid" ]] || { echo "拒绝归档链接或特殊文件 $invalid" >&2; exit 1; }
state="$(find "$installed" \( -iname '*.sqlite*' -o -iname '*.db*' -o -name 'write-image.tar.gz' \) -print -quit)"
[[ -z "$state" ]] || { echo "安装目录含运行数据或镜像 $state" >&2; exit 1; }

# 完整包平铺保存原文件，重解后逐文件比较，再按内层清单重新安装到空目录。
full="$release/funfleet-linux-x64-bundle.zip"
shopt -s dotglob
zip -q0jX "$full" "$candidate"/*
unzip -q "$full" -d "$check/bundle"
diff -qr --no-dereference "$candidate" "$check/bundle"
(cd "$check/bundle" && sha256sum --check --strict SHA256SUMS)
FUNFLEET_HOME="$check/clean" python3 -B scripts/release_install.py "$check/bundle" "$GITHUB_SHA"
clean="$check/clean/$version"
diff -qr --no-dereference "$installed" "$clean"

light="$release/funfleet-linux-x64.tar.gz"
tar --sort=name --owner=0 --group=0 --numeric-owner --mode='u=rwX,go=rX' \
    -czf "$light" -C "$installed" funfleet web -C "$candidate" artifacts.json
tar -xzf "$light" -C "$check/light"
test -x "$check/light/funfleet"
reported="$("$check/light/funfleet" --version)"
jq -e --arg reported "$reported" '.cli == $reported and .client == $reported' "$check/light/artifacts.json" >/dev/null
printf 'Validated installed CLI and client version %s\n' "$reported"
cp "$candidate/artifacts.json" "$clean/artifacts.json"
diff -qr --no-dereference "$clean" "$check/light"

cd "$release"
sha256sum funfleet-linux-x64.tar.gz funfleet-linux-x64-bundle.zip | tee SHA256SUMS
sha256sum --check --strict SHA256SUMS
{
    printf '\n### 发布附件 %s\n\n```text\n' "$GITHUB_SHA"
    cat SHA256SUMS
    printf '```\n'
} >> "$GITHUB_STEP_SUMMARY"

# Publish only the light file. Keep the image within the expiring artifacts.
mkdir "$RUNNER_TEMP/public"
cp "$light" "$RUNNER_TEMP/public/"
cd "$RUNNER_TEMP/public"
sha256sum funfleet-linux-x64.tar.gz > SHA256SUMS
sha256sum --check --strict SHA256SUMS
