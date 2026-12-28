#!/usr/bin/env bash
set -euo pipefail
apk=mobile/build/app/outputs/flutter-apk/app-debug.apk
package=$(apkanalyzer manifest application-id "$apk")
adb install -r "$apk"
source test/maestro.sh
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
  "$RUNNER_TEMP/maestro/bin/maestro" test "$RUNNER_TEMP/pairing.yaml"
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
"$RUNNER_TEMP/maestro/bin/maestro" test "$RUNNER_TEMP/denied.yaml"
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
  "$RUNNER_TEMP/maestro/bin/maestro" test "$RUNNER_TEMP/share.yaml"
done

# The preview APK was already uploaded. Only this disposable build trusts the test CA.
(source test/pairing-ca.sh)
# adb cannot encode an ArrayList<Uri>. Only the test APK assembles the two
# shell-granted MediaStore URIs into Android's EXTRA_STREAM and ClipData.
host=mobile/android/app/src/main/kotlin/com/farfarfun/funfleet_client/MainActivity.kt
sed -i '/^        super.onNewIntent(intent)/i\
        if (intent.action == Intent.ACTION_SEND_MULTIPLE && intent.hasExtra("fixture")) {\
            val first = Uri.parse(requireNotNull(intent.getStringExtra("fixture")))\
            val second = requireNotNull(intent.data)\
            intent.putParcelableArrayListExtra(Intent.EXTRA_STREAM, arrayListOf(first, second))\
            intent.clipData = android.content.ClipData.newRawUri("duplicate", first)\
        }' "$host"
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
