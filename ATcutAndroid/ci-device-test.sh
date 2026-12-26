#!/usr/bin/env bash
# Runs the on-device tests and turns results, screenshots and failures into annotations.
set -o pipefail
adb logcat -G 4M || true
adb logcat -c || true
timeout 1200 gradle --no-daemon :app:connectedDebugAndroidTest 2>&1 | tee device.log
status=$?
log=$(adb logcat -d -s ATCUT:I | grep -o "export .*" | cut -c1-200 | tr '\n' ';')
echo "::notice title=exports::${log:-none}"
names=$(find app/build/outputs/androidTest-results -name "*.xml" -exec cat {} + | grep -o '<testcase name="[^"]*"' | cut -d'"' -f2 | tr '\n' ' ')
echo "::notice::device tests run: ${names:-none}"
report=$(find app/build/outputs -name report.txt | head -1)
[ -n "$report" ] && echo "::notice title=parts::$(cat "$report")"
i=0
for shot in $(find app/build/outputs -name "[0-9]-*.jpg" | sort); do
  i=$((i+1))
  [ $i -le 6 ] && echo "::notice title=shot-$(basename "$shot" .jpg)::$(base64 -w0 "$shot")"
done
if [ $status -ne 0 ]; then
  grep -E "FAILED|What went wrong|^   > " device.log | head -6 | while IFS= read -r line; do echo "::error::$line"; done
  for xml in $(find app/build/outputs/androidTest-results -name "*.xml"); do
    grep -A3 "<failure>" "$xml" | head -8 | while IFS= read -r line; do echo "::error::${line:0:900}"; done
  done
  adb logcat -d | grep -E "FATAL EXCEPTION|ExportException|MuxerWrapper|TransformerInternal|Caused by|VideoFrameProcessingException|GlException|MediaCodec.*(rror|xception)" | head -12 | cut -c1-600 | while IFS= read -r line; do echo "::warning::$line"; done
  exit 1
fi
test -n "$names" || exit 1
# the optimised APK that people install must start too
adb install -r app/build/outputs/apk/release/app-release.apk >/dev/null 2>&1 || gradle --no-daemon :app:installRelease >release.log 2>&1
adb logcat -c || true
adb shell am start -W -n app.atcut.editor/.MainActivity
sleep 8
if adb shell pidof app.atcut.editor >/dev/null && ! adb logcat -d | grep -q "FATAL EXCEPTION"; then
  echo "::warning::release build starts fine"
  exit 0
fi
adb logcat -d | grep -A20 "FATAL EXCEPTION" | head -12 | while IFS= read -r line; do echo "::error::$line"; done
exit 1
