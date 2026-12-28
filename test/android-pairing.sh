#!/usr/bin/env bash
set -euo pipefail
apk=mobile/build/app/outputs/flutter-apk/app-debug.apk
package=$(apkanalyzer manifest application-id "$apk")
adb install -r "$apk"
adb shell am force-stop "$package"
link='funfleet://bind?hub=https%3A%2F%2Fhub.example&code=ffpair1.00000000-0000-4000-8000-000000000000.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
for mode in cold warm; do
  result=$(adb shell "am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d '$link'")
  grep -F 'Status: ok' <<<"$result"
  grep -F "Activity: $package/" <<<"$result"
  sleep 3
  adb shell pidof "$package" | grep -E '[0-9]+'
  adb shell input keyevent KEYCODE_HOME
  echo "Opened pairing URI on $mode launch"
done
