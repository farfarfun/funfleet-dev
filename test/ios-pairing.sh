#!/usr/bin/env bash
set -euo pipefail
device=$(xcrun simctl list devices available -j | python3 -c '
import json,sys
print(next(device["udid"] for runtime,devices in json.load(sys.stdin)["devices"].items() if "iOS-" in runtime for device in devices if device["name"].startswith("iPhone")))
')
xcrun simctl boot "$device"
trap 'xcrun simctl shutdown "$device"' EXIT
xcrun simctl bootstatus "$device" -b
app=mobile/build/ios/iphonesimulator/Runner.app
bundle=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Info.plist")
xcrun simctl install "$device" "$app"
installed=$(xcrun simctl get_app_container "$device" "$bundle" app)
executable=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$installed/Info.plist")
# Simulator applications are host processes. Match the installed container, not a generic Runner.
app_pid() {
  ps -axww -o pid=,comm= | awk -v path="$installed/$executable" 'index($0,path) {print $1}'
}
[[ -z $(app_pid) ]]
link='funfleet://bind?hub=https%3A%2F%2Fhub.example&code=ffpair1.00000000-0000-4000-8000-000000000000.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
for mode in cold warm; do
  xcrun simctl openurl "$device" "$link"
  echo "Waiting for $bundle on $mode launch"
  for attempt in {1..30}; do
    sleep 2
    pid=$(app_pid)
    if [[ -n $pid ]]; then break; fi
  done
  if [[ -z $pid ]]; then
    xcrun simctl spawn "$device" log show --last 3m --predicate "process == '$executable' OR eventMessage CONTAINS '$bundle'" | tail -40
    exit 1
  fi
  if [[ $mode == cold ]]; then
    cold_pid=$pid
  else
    [[ $pid == "$cold_pid" ]]
  fi
  echo "Opened pairing URI on $mode launch"
done
