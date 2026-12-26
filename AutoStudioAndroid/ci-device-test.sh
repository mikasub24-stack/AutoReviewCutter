#!/usr/bin/env bash
# Runs the on-device tests and turns failures into annotations.
set -o pipefail
adb logcat -c || true
if gradle --no-daemon :app:connectedDebugAndroidTest 2>&1 | tee device.log; then
  names=$(find app/build/outputs/androidTest-results -name "*.xml" -exec cat {} + | grep -o '<testcase name="[^"]*"' | cut -d'"' -f2 | tr '\n' ' ')
  echo "::notice::device tests run: ${names:-none}"
  test -n "$names"
  exit
fi
grep -E "FAILED|AssertionError|What went wrong|^   > " device.log | head -20 | while IFS= read -r line; do echo "::error::$line"; done
for report in app/build/outputs/androidTest-results/connected/debug/*.xml app/build/outputs/androidTest-results/connected/*.xml; do
  [ -f "$report" ] && grep -A14 "<failure>" "$report" | head -30 | while IFS= read -r line; do echo "::error::$line"; done
done
adb logcat -d | grep -E "FATAL EXCEPTION|AndroidRuntime: |ExportException|CompositionPlayer.*(Error|Exception)|Caused by" | head -30 | while IFS= read -r line; do echo "::error::$line"; done
exit 1
