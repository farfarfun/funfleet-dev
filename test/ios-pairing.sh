#!/usr/bin/env bash
set -euo pipefail
device=$(xcrun simctl list devices available -j | python3 -c '
import json,sys
print(next(device["udid"] for runtime,devices in json.load(sys.stdin)["devices"].items() if "iOS-" in runtime for device in devices if device["name"].startswith("iPhone")))
')
curl -fsSL --retry 3 https://github.com/mobile-dev-inc/Maestro/releases/download/cli-2.14.0/maestro.zip -o "$RUNNER_TEMP/maestro.zip"
echo "8ec4d45b57d8fe1cabac5063fba93fe8badd1b0768a01918be2c192b28b96500  $RUNNER_TEMP/maestro.zip" | shasum -a 256 -c -
unzip -q "$RUNNER_TEMP/maestro.zip" -d "$RUNNER_TEMP"
export MAESTRO_CLI_NO_ANALYTICS=1
xcrun simctl boot "$device"
trap 'xcrun simctl shutdown "$device"' EXIT
xcrun simctl bootstatus "$device" -b
app=mobile/build/ios/iphonesimulator/Runner.app
bundle=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Info.plist")
xcrun simctl install "$device" "$app"
# Wait for SpringBoard registration and prove the installed application can launch.
for attempt in {1..12}; do
  if launched=$(xcrun simctl launch "$device" "$bundle"); then break; fi
  sleep 5
done
[[ $launched == "$bundle: "* ]]
installed=$(xcrun simctl get_app_container "$device" "$bundle" app)
executable=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$installed/Info.plist")
# Simulator applications are host processes. Match the installed container, not a generic Runner.
app_pid() {
  ps -axww -o pid=,args= | awk -v path="$installed/$executable" '$2 == path || $2 == "/private" path {print $1}'
}
echo "Preflight $launched"
ps -ww -p "${launched##* }" -o pid=,comm=
[[ $(app_pid) == "${launched##* }" ]]
xcrun simctl terminate "$device" "$bundle"
for attempt in {1..10}; do
  if [[ -z $(app_pid) ]]; then break; fi
  sleep 1
done
[[ -z $(app_pid) ]]
link='funfleet://bind?hub=https%3A%2F%2Fhub.example&code=ffpair1.00000000-0000-4000-8000-000000000000.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
for mode in cold warm; do
  if [[ $mode == warm ]]; then link=${link/hub.example/warm.example}; fi
  xcrun simctl openurl "$device" "$link"
  echo "Waiting for $bundle on $mode launch"
  cat > "$RUNNER_TEMP/pairing.yaml" <<EOF
appId: $bundle
---
- tapOn:
    text: "Open"
    optional: true
- extendedWaitUntil:
    visible: "(?s).*${mode/cold/hub}[.]example.*"
    timeout: 45000
- assertVisible: "填入配对码"
- waitForAnimationToEnd
- tapOn:
    text: "取消"
    retryTapIfNoChange: true
- extendedWaitUntil:
    notVisible: "填入配对码"
    timeout: 15000
- assertVisible: "连接 Hub"
EOF
  if ! "$RUNNER_TEMP/maestro/bin/maestro" --device "$device" test "$RUNNER_TEMP/pairing.yaml" || ! pid=$(app_pid) || [[ -z $pid ]]; then
    mkdir -p "$RUNNER_TEMP/ios-link"
    xcrun simctl io "$device" screenshot "$RUNNER_TEMP/ios-link/screen.png" || true
    ps -axww -o pid=,comm= | grep -F "$executable" || true
    xcrun simctl spawn "$device" log show --last 4m --info --style compact \
      --predicate "process == '$executable' OR eventMessage CONTAINS[c] 'funfleet' OR (process IN {'SpringBoard','runningboardd','lsd'} AND eventMessage CONTAINS[c] 'openurl')" \
      > "$RUNNER_TEMP/ios-link/launch.log"
    grep -Ei 'openurl|denied|crash|exited|failed|terminate' "$RUNNER_TEMP/ios-link/launch.log" | tail -60 || true
    exit 1
  fi
  if [[ $mode == cold ]]; then
    cold_pid=$pid
  else
    [[ $pid == "$cold_pid" ]]
  fi
  echo "Opened pairing URI on $mode launch"
done

binary=$PWD/target/debug/funfleet
mkdir -p "$RUNNER_TEMP/binding"
cd "$RUNNER_TEMP/binding"
export PATH="$(brew --prefix openssl@3)/bin:$PATH"
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -days 1 -subj '/CN=FunFleet simulator CA' -addext 'basicConstraints=critical,CA:TRUE'
openssl req -newkey rsa:2048 -nodes -keyout server.key -out server.csr -subj '/CN=127.0.0.1'
printf '%s\n' 'subjectAltName=IP:127.0.0.1' 'extendedKeyUsage=serverAuth' 'basicConstraints=CA:FALSE' > server.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.crt -days 1 -sha256 -extfile server.ext
xcrun simctl keychain "$device" add-root-cert ca.crt
node "$GITHUB_WORKSPACE/test/ios-bind.cjs" "$device" "$bundle" "$RUNNER_TEMP/maestro/bin/maestro" "$binary"
