#!/bin/bash
set -euo pipefail
[[ "$GITHUB_ACTIONS" == true && "$(uname -m)" == "$ARCH" ]]
[[ "$(lipo -archs target/release/funfleet)" == "$ARCH" ]]
stage="$RUNNER_TEMP/stage"
public="$RUNNER_TEMP/public"
check="$RUNNER_TEMP/check"
bundle="$RUNNER_TEMP/candidate"
mkdir "$stage" "$public" "$check"
install -m 755 target/release/funfleet "$stage/funfleet"
version="$("$stage/funfleet" --version)"
# Reuse the exact Web archive. Linux image and CLI metadata do not apply to macOS.
jq -e --arg version "$version" --arg rust "$(rustc --version)" '
  select(.role=="candidate" and .workspace==env.GITHUB_SHA and
    (.run|tostring)==env.GITHUB_RUN_ID and .cli==$version and .client==$version)
  | del(.image,.layers,.codex)
  | .platform=env.PLATFORM | .rust=$rust
  | .artifacts |= map(select(.name=="funfleet-web"))
' "$bundle/artifacts.json" > "$stage/artifacts.json"
digest="$(jq -er '.artifacts[0].digest | capture("^sha256:(?<hash>[a-f0-9]{64})$").hash' "$stage/artifacts.json")"
(cd "$bundle" && printf '%s  funfleet-web.zip\n' "$digest" | shasum -a 256 -c -)
unzip -q "$bundle/funfleet-web.zip" -d "$stage/web"
name="funfleet-$PLATFORM"
export COPYFILE_DISABLE=1
tar -czf "$public/$name.tar.gz" -C "$stage" funfleet web artifacts.json
(cd "$public" && shasum -a 256 "$name.tar.gz" > "$name.sha256" && shasum -a 256 -c "$name.sha256")
tar -xzf "$public/$name.tar.gz" -C "$check"
diff -qr "$stage" "$check"
test -s "$check/web/index.html"
test -s "$check/web/main.dart.js"
python3 test/mac_team_login.py "$check/funfleet"
python3 test/desktop.py "$check/funfleet"
