#!/usr/bin/env bash
set -o pipefail
stop_emulator() { timeout 30 adb emu kill >/dev/null 2>&1; sleep 5; pkill -9 -f qemu-system >/dev/null 2>&1; true; }
trap stop_emulator EXIT
timeout 30 adb shell settings put global hide_error_dialogs 1 || true
adb logcat -G 4M || true
adb logcat -c || true
timeout 1000 gradle --no-daemon :app:connectedDebugAndroidTest -PatcutAbi=x86_64 \
  -Pandroid.testInstrumentationRunnerArguments.class=app.atcut.editor.ExportTest#laysVideoOverVideo,app.atcut.editor.TouchTest#slidersChangeThePausedPicture 2>&1 | tail -60
status=$?
echo "---- result $status"
timeout 60 adb logcat -d -s ATCUT:* | cut -c1-200 | tail -60
exit $status
