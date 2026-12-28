#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo '目前仅支持 Linux x64。' >&2
    exit 1
fi
home=${FUNFLEET_HOME:-"$HOME/.local/share/funfleet"}
home=$(realpath -m -- "$home")
repo=farfarfun/funfleet-dev
api="repos/$repo/actions"
run=$(gh api --hostname github.com "$api/workflows/ci.yml/runs?branch=master&event=push&status=success&per_page=1" --jq '.workflow_runs[0].id')
[[ $run =~ ^[0-9]+$ ]] || { echo '找不到已通过的集成构建。' >&2; exit 1; }
mkdir -p -- "$home"
stage=$(mktemp -d "$home/.download.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
gh api --hostname github.com "$api/runs/$run/artifacts" > "$stage/artifacts.json"
for name in funfleet-linux-x64 funfleet-web; do
    id=$(jq -er --arg name "$name" '.artifacts[] | select(.name==$name and (.expired|not)) | .id' "$stage/artifacts.json")
    [[ $id =~ ^[0-9]+$ ]] || exit 1
    gh api --hostname github.com "$api/artifacts/$id/zip" > "$stage/$name.zip"
done
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -c 'import sys, pathlib, artifacts; artifacts.activate(pathlib.Path(sys.argv[1]), int(sys.argv[2]))' "$stage" "$run"
if [[ ! -e "$home/web" && ! -L "$home/web" ]]; then ln -s current/web "$home/web"; fi
echo "已安装 GitHub Actions $run，请使用 $home/current/funfleet。"
