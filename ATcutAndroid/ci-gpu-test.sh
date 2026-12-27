#!/usr/bin/env bash
# Compiles each picture program on the emulator's graphics driver and posts what it says.
set -o pipefail
stop_emulator() { timeout 30 adb emu kill >/dev/null 2>&1; sleep 5; pkill -9 -f qemu-system >/dev/null 2>&1; true; }
trap stop_emulator EXIT
adb logcat -c || true
timeout 900 gradle --no-daemon :app:connectedDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=app.atcut.editor.ShaderTest 2>&1 | tee gpu.log | tail -20
status=$?
timeout 60 adb logcat -d -s ATCUT:I | grep -o "shader .*" | while IFS= read -r line; do echo "::warning title=shader::${line:0:900}"; done
if [ $status -ne 0 ]; then
  grep -E "^e: |What went wrong|^   > |FAILED" gpu.log | head -20 | while IFS= read -r line; do echo "::error::${line:0:600}"; done
fi
exit $status
