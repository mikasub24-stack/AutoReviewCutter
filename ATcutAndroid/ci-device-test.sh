#!/usr/bin/env bash
# Runs the on-device tests and turns results, screenshots and failures into annotations.
set -o pipefail
# After a failed run the emulator sometimes refuses to shut down and holds the job until it times out.
stop_emulator() { timeout 30 adb emu kill >/dev/null 2>&1; sleep 5; pkill -9 -f qemu-system >/dev/null 2>&1; true; }
trap stop_emulator EXIT
adb logcat -G 4M || true
adb logcat -c || true
timeout 1200 gradle --no-daemon :app:connectedDebugAndroidTest 2>&1 | tee device.log
status=$?
log=$(timeout 60 adb logcat -d -s ATCUT:I | grep -o "export .*" | cut -c1-200 | tr '\n' ';')
echo "::notice title=exports::${log:-none}"
names=$(find app/build/outputs/androidTest-results -name "*.xml" -exec cat {} + | grep -o '<testcase name="[^"]*"' | cut -d'"' -f2 | tr '\n' ' ')
echo "::notice::device tests run: ${names:-none}"
report=$(find app/build/outputs -name report.txt | head -1)
[ -n "$report" ] && echo "::notice title=parts::$(cat "$report")"
if [ $status -ne 0 ]; then
  grep -E "FAILED|What went wrong|^   > " device.log | head -6 | while IFS= read -r line; do echo "::error::$line"; done
  python3 - <<'PY'
import glob, xml.etree.ElementTree as ET
for f in glob.glob('app/build/outputs/androidTest-results/**/*.xml', recursive=True):
    for case in ET.parse(f).getroot().iter('testcase'):
        for bad in case.findall('failure'):
            text = (bad.text or bad.get('message') or '').strip().split('\n')
            keep = text[:3] + [l for l in text[3:] if 'app.atcut' in l][:4]
            print('::error title=%s::%s' % (case.get('name'), ' | '.join(l.strip() for l in keep)[:900]))
PY
  trace=$(timeout 60 adb logcat -d -s ATCUT:* | grep -o "preview.*" | cut -c1-160 | tail -30 | tr '\n' ';')
  echo "::warning title=preview::${trace:-nothing}"
  timeout 60 adb logcat -d | grep -E "FATAL EXCEPTION|ExportException|MuxerWrapper|TransformerInternal|Caused by|VideoFrameProcessingException|GlException|MediaCodec.*(rror|xception)" | head -12 | cut -c1-600 | while IFS= read -r line; do echo "::warning::$line"; done
  exit 1
fi
test -n "$names" || exit 1
echo "::notice::device tests passed"
# the optimised APK that people install must start too (each step has a limit: a hung device must not eat the whole job)
timeout 60 adb uninstall app.atcut.editor >/dev/null 2>&1
timeout 180 adb install -r app/build/outputs/apk/release/app-release.apk >install.log 2>&1 || { echo "::error::release install failed: $(tail -3 install.log | tr '\n' ' ' | cut -c1-600)"; exit 1; }
timeout 30 adb logcat -c || true
timeout 60 adb shell am start -W -n app.atcut.editor/.MainActivity --ez check_cutout true
sleep 15
# the optimiser must not have broken the person finder in the APK people install
finder=$(timeout 60 adb logcat -d -s ATCUT:I | grep -o "person finder .*" | head -1 | cut -c1-600)
echo "::warning::release ${finder:-person finder: no answer}"
case "$finder" in "person finder works"*) ;; *) exit 1 ;; esac
if timeout 30 adb shell pidof app.atcut.editor >/dev/null && ! timeout 60 adb logcat -d | grep -q "FATAL EXCEPTION"; then
  echo "::warning::release build starts fine"
  exit 0
fi
timeout 60 adb logcat -d | grep -A20 "FATAL EXCEPTION" | head -12 | while IFS= read -r line; do echo "::error::${line:0:600}"; done
exit 1
