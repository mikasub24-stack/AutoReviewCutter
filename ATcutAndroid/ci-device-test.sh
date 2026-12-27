#!/usr/bin/env bash
# Runs the on-device tests and turns results, screenshots and failures into annotations.
set -o pipefail
# After a failed run the emulator sometimes refuses to shut down and holds the job until it times out.
stop_emulator() { timeout 30 adb emu kill >/dev/null 2>&1; sleep 5; pkill -9 -f qemu-system >/dev/null 2>&1; true; }
trap stop_emulator EXIT
# The emulator's own launcher sometimes stops answering, and its dialog then covers the app under test.
timeout 30 adb shell settings put global hide_error_dialogs 1 || true
timeout 30 adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null 2>&1 || true
adb logcat -G 4M || true
adb logcat -c || true
timeout 1200 gradle --no-daemon :app:connectedDebugAndroidTest 2>&1 | tee device.log
status=$?
log=$(timeout 60 adb logcat -d -s ATCUT:I | grep -o "export .*" | cut -c1-200 | tr '\n' ';')
echo "::notice title=exports::${log:-none}"
sliders=$(timeout 60 adb logcat -d -s ATCUT:I | grep -o "sliders slider .*" | tail -1 | cut -c1-600)
[ -n "$sliders" ] && echo "::notice title=sliders::$sliders"
names=$(find app/build/outputs/androidTest-results -name "*.xml" -exec cat {} + | grep -o '<testcase name="[^"]*"' | cut -d'"' -f2 | tr '\n' ' ')
echo "::notice::device tests run: ${names:-none}"
report=$(find app/build/outputs -name report.txt | head -1)
[ -n "$report" ] && echo "::notice title=parts::$(cat "$report")"
if [ $status -ne 0 ]; then
  # for reading in the job log: what the app, the players and the codecs said
  echo "---- logcat ----"
  timeout 60 adb logcat -d -s ATCUT:* TestRunner:* ExoPlayerImpl:* ExoPlayerImplInternal:* MediaCodecVideoRenderer:* MediaCodecAudioRenderer:* CCodec:W Codec2Client:W MediaCodec:W | cut -c1-260 | tail -700
  echo "codecs: $(timeout 30 adb logcat -d | grep -oE "c2\.[a-z0-9.]+\.(decoder|encoder)|OMX\.[A-Za-z0-9.]+\.(decoder|encoder)" | sort | uniq -c | tr '\n' ' ')"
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
  # which test each line came from, then what lay under a failed preview
  trace=$(timeout 60 adb logcat -d -s ATCUT:* TestRunner:* | grep -oE "preview.*|started: [a-zA-Z]+" | cut -c1-90 | tail -50 | tr '\n' ';')
  echo "::warning title=preview::${trace:-nothing}"
  why=$(timeout 60 adb logcat -d -s ATCUT:* | grep -A80 "preview failed" | sed -E 's/^.* ATCUT *: ?//' | grep -E "Caused by|Exception: " | sort -u | head -8 | cut -c1-300 | tr '\n' ' ' | cut -c1-1700)
  [ -n "$why" ] && echo "::warning title=preview-causes::$why"
  broke=$(timeout 60 adb logcat -d -s ATCUT:* | grep -A40 "preview failed" | sed -E 's/^.* ATCUT *: ?//' | grep -E "Exception|Error|Caused by|at androidx.media3|at app.atcut" | head -24 | tr '\n' ' ' | cut -c1-1700)
  [ -n "$broke" ] && echo "::warning title=preview-error::$broke"
  # what the graphics driver said about a picture program (its own lines, not Java's)
  driver=$(timeout 60 adb logcat -d -s ATCUT:* | grep -E "(ERROR|WARNING): [0-9]+:|GlException" | sed -E 's/^.* ATCUT *: ?//' | sort -u | head -8 | tr '\n' ' ' | cut -c1-900)
  [ -n "$driver" ] && echo "::warning title=preview-driver::$driver"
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
