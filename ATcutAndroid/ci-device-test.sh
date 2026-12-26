#!/usr/bin/env bash
# Runs the on-device tests and turns failures into annotations.
set -o pipefail
adb logcat -c || true
if gradle --no-daemon :app:connectedDebugAndroidTest 2>&1 | tee device.log; then
  names=$(find app/build/outputs/androidTest-results -name "*.xml" -exec cat {} + | grep -o '<testcase name="[^"]*"' | cut -d'"' -f2 | tr '\n' ' ')
  echo "::notice::device tests run: ${names:-none}"
  test -n "$names" || exit 1
  i=0
  for shot in $(find app/build/outputs -name "[0-9]-*.jpg" | sort); do
    i=$((i+1))
    [ $i -le 6 ] && echo "::notice title=shot-$(basename "$shot" .jpg)::$(base64 -w0 "$shot")"
  done
  # the optimised APK that people install must start too
  adb install -r app/build/outputs/apk/release/app-release.apk >/dev/null 2>&1 || gradle --no-daemon :app:installRelease >release.log 2>&1
  adb logcat -c || true
  adb shell am start -W -n app.atcut.editor/.MainActivity
  sleep 8
  if adb shell pidof app.atcut.editor >/dev/null && ! adb logcat -d | grep -q "FATAL EXCEPTION"; then
    echo "::warning::release build starts fine"
    exit 0
  fi
  adb logcat -d | grep -A20 "FATAL EXCEPTION" | head -25 | while IFS= read -r line; do echo "::error::$line"; done
  exit 1
fi
grep -E "FAILED|AssertionError|What went wrong|^   > " device.log | head -20 | while IFS= read -r line; do echo "::error::$line"; done
for report in app/build/outputs/androidTest-results/connected/debug/*.xml app/build/outputs/androidTest-results/connected/*.xml; do
  [ -f "$report" ] && grep -A14 "<failure>" "$report" | head -30 | while IFS= read -r line; do echo "::error::$line"; done
done
adb logcat -d | grep -E "FATAL EXCEPTION|AndroidRuntime: |ExportException|CompositionPlayer.*(Error|Exception)|Caused by" | head -30 | while IFS= read -r line; do echo "::error::$line"; done
exit 1
