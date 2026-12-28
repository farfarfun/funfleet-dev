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
link='funfleet://bind?hub=https%3A%2F%2Fhub.example&code=ffpair1.00000000-0000-4000-8000-000000000000.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
for mode in cold warm; do
  xcrun simctl openurl "$device" "$link"
  echo "Waiting for $bundle on $mode launch"
  for attempt in {1..30}; do
    sleep 2
    processes=$(xcrun simctl spawn "$device" launchctl list)
    if awk -v bundle="$bundle" 'index($0,bundle) && $1 ~ /^[0-9]+$/ {print; found=1} END {exit !found}' <<<"$processes"; then
      break
    fi
    if [[ $attempt == 30 ]]; then
      grep -F "$bundle" <<<"$processes" || true
      xcrun simctl spawn "$device" log show --last 2m --predicate 'process == "Runner"' | tail -30
      exit 1
    fi
  done
  echo "Opened pairing URI on $mode launch"
done
