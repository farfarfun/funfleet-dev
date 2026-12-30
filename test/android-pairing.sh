#!/usr/bin/env bash
set -euo pipefail
apk=mobile/build/app/outputs/flutter-apk/app-debug.apk
package=$(apkanalyzer manifest application-id "$apk")
adb install -r "$apk"
source test/maestro.sh
run_android_flow() {
  "$RUNNER_TEMP/maestro/bin/maestro" test "$1"
  timeout 30 adb wait-for-device
}
adb shell pm revoke "$package" android.permission.CAMERA
adb shell pm set-permission-flags "$package" android.permission.CAMERA user-fixed
adb shell am force-stop "$package"
link='funfleet://bind?hub=https%3A%2F%2Fhub.example&code=ffpair1.00000000-0000-4000-8000-000000000000.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
for mode in cold warm; do
  if [[ $mode == warm ]]; then link=${link/hub.example/warm.example}; fi
  result=$(adb shell "am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d '$link'")
  grep -F 'Status: ok' <<<"$result"
  grep -F "Activity: $package/" <<<"$result"
  cat > "$RUNNER_TEMP/pairing.yaml" <<EOF
appId: $package
---
- extendedWaitUntil:
    visible: "(?s).*${mode/cold/hub}[.]example.*"
    timeout: 45000
- assertVisible: "填入配对码"
- tapOn: "取消"
- extendedWaitUntil:
    visible: "连接 Hub"
    timeout: 20000
EOF
  run_android_flow "$RUNNER_TEMP/pairing.yaml"
  pid=$(adb shell pidof "$package")
  [[ -n $pid ]]
  if [[ $mode == cold ]]; then
    cold_pid=$pid
    adb shell input keyevent KEYCODE_HOME
  else
    [[ $pid == "$cold_pid" ]]
  fi
  echo "Opened pairing URI on $mode launch"
done

cat > "$RUNNER_TEMP/denied.yaml" <<EOF
appId: $package
---
- tapOn: "扫描配对二维码"
- extendedWaitUntil:
    visible: "(?s).*相机不可用.*"
    timeout: 20000
- back
- assertVisible: "连接 Hub"
EOF
run_android_flow "$RUNNER_TEMP/denied.yaml"
adb shell am force-stop "$package"
for launch in cold warm; do
  adb shell am start -W -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT "share-$launch" -p "$package" | grep -F "Activity: $package/"
  cat > "$RUNNER_TEMP/share.yaml" <<EOF_FLOW
appId: $package
---
- extendedWaitUntil:
    visible: "(?s).*已收到分享.*"
    timeout: 30000
- assertNotVisible: "(?s).*share-$launch.*"
- tapOn: "(?s).*点击忽略.*"
- assertNotVisible: "(?s).*已收到分享.*"
- assertVisible: "连接 Hub"
EOF_FLOW
  run_android_flow "$RUNNER_TEMP/share.yaml"
done

# The preview APK was already uploaded. Only this disposable build trusts the test CA.
(source test/pairing-ca.sh)
# The sender owns its MediaStore files and shares them across application UIDs.
cp -R test/android-sender mobile/android/sender
echo 'include(":sender")' >> mobile/android/settings.gradle.kts
(cd mobile/android && ./gradlew :sender:assembleDebug)
adb install -r mobile/build/sender/outputs/apk/debug/sender-debug.apk
cat > mobile/lib/pairing_test.dart <<EOF_DART
import 'dart:convert';
import 'dart:io';
import 'main.dart' as app;

void main() {
  SecurityContext.defaultContext.setTrustedCertificatesBytes(
    base64Decode('$(base64 -w0 "$RUNNER_TEMP/binding/ca.crt")'),
  );
  app.main();
}
EOF_DART
(cd mobile && flutter build apk --debug --no-pub -t lib/pairing_test.dart)
adb uninstall "$package"
adb install -r "$apk"
adb shell pm grant "$package" android.permission.RECORD_AUDIO
cd "$RUNNER_TEMP/binding"
# Produce a decodable JPEG with the JDK already used by the Android job.
cat > ShareImage.java <<'EOF_JAVA'
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;
class ShareImage {
    public static void main(String[] args) throws Exception {
        ImageIO.write(new BufferedImage(8, 8, BufferedImage.TYPE_INT_RGB), "jpeg", new File("sample.jpg"));
    }
}
EOF_JAVA
java -Djava.awt.headless=true ShareImage.java
node "$GITHUB_WORKSPACE/test/mobile-bind.cjs" android "$package" "$RUNNER_TEMP/maestro/bin/maestro" "$GITHUB_WORKSPACE/target/debug/funfleet"
