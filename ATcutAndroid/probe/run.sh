#!/usr/bin/env bash
set -o pipefail
stop_emulator() { timeout 30 adb emu kill >/dev/null 2>&1; sleep 5; pkill -9 -f qemu-system >/dev/null 2>&1; true; }
trap stop_emulator EXIT
timeout 30 adb shell settings put global hide_error_dialogs 1 || true
adb logcat -G 4M || true
adb logcat -c || true
timeout 1000 gradle --no-daemon :app:connectedDebugAndroidTest -PatcutAbi=x86_64 \
  -Pandroid.testInstrumentationRunnerArguments.class=app.atcut.editor.TouchTest#slidersChangeThePausedPicture 2>&1 | tail -60
status=$?
echo "---- result $status"
timeout 60 adb logcat -d -s ATCUT:* TestRunner:* | cut -c1-900 | grep -E "main thread|at failure|preview stuck|preview failed|TestRunner" | tail -30
timeout 60 adb logcat -d | grep -E "ANR in|FATAL EXCEPTION|Skipped [0-9]+ frames|Davey" | tail -8 | cut -c1-300
python3 - <<'PY'
import glob, xml.etree.ElementTree as ET
for f in glob.glob('app/build/outputs/androidTest-results/**/*.xml', recursive=True):
    for case in ET.parse(f).getroot().iter('testcase'):
        for bad in case.findall('failure'):
            text = (bad.text or bad.get('message') or '').split('\n')
            print('\n'.join(l.strip()[:200] for l in text[:4] + [l for l in text[4:] if 'app.atcut' in l][:12]))
PY
exit $status
