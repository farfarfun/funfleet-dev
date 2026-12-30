#!/usr/bin/env bash
set -euo pipefail
device=$(xcrun simctl list devices available -j | python3 -c '
import json,sys
print(next(device["udid"] for runtime,devices in json.load(sys.stdin)["devices"].items() if "iOS-" in runtime for device in devices if device["name"].startswith("iPhone")))
')
source test/maestro.sh
export MAESTRO_DRIVER_STARTUP_TIMEOUT=300000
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
    retryTapIfNoChange: true
# iOS 26 can report a successful accessibility tap while SpringBoard still shows the prompt.
- runFlow:
    when:
      visible: "(?s).*Open in .*Funfleet Client.*"
    commands:
      - tapOn:
          point: "68%,54%"
- extendedWaitUntil:
    visible: "(?s).*${mode/cold/hub}[.]example.*"
    timeout: 90000
- assertVisible: "填入配对码"
- waitForAnimationToEnd
# A successful XCTest tap can leave the dialog open on a busy simulator.
- assertVisible: "取消"
- repeat:
    times: 3
    while:
      visible: "取消"
    commands:
      - tapOn:
          text: "取消"
          retryTapIfNoChange: true
      - waitForAnimationToEnd
- extendedWaitUntil:
    notVisible: "填入配对码"
    timeout: 15000
- assertVisible: "连接 Hub"
EOF
  if ! "$RUNNER_TEMP/maestro/bin/maestro" --device "$device" test "$RUNNER_TEMP/pairing.yaml" || ! pid=$(app_pid) || [[ -z $pid ]]; then
    mkdir -p "$RUNNER_TEMP/ios-link"
    # This flow uses only the dummy invitation. Preserve Maestro's failure screen before simulator diagnostics.
    find "$HOME/.maestro/tests" -name '*.png' -exec cp {} "$RUNNER_TEMP/ios-link/" \; || true
    xcrun simctl io "$device" screenshot "$RUNNER_TEMP/ios-link/screen.png" || true
    ps -axww -o pid=,comm= | grep -F "$executable" || true
    xcrun simctl spawn "$device" log show --last 1m --info --style compact \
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
export PATH="$(brew --prefix openssl@3)/bin:$PATH"
source test/pairing-ca.sh
xcrun simctl keychain "$device" add-root-cert ca.crt
node "$GITHUB_WORKSPACE/test/mobile-bind.cjs" "$device" "$bundle" "$RUNNER_TEMP/maestro/bin/maestro" "$binary"
