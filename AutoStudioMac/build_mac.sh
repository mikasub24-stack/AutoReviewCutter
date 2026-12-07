#!/usr/bin/env bash
# Dong goi Auto Studio cho macOS (PyInstaller -> AutoStudio.app -> dmg). Chay tren Mac (CI: GitHub macos runner).
#   ARCH=arm64|x64 bash build_mac.sh        # mac dinh theo may dang chay
# Can Python 3.12 co Tk (python.org). Ket qua: dist/AutoStudio.app va dist/AutoStudio-<phien ban>-Mac-<arch>.dmg
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
ARCH="${ARCH:-$(uname -m)}"; [ "$ARCH" = "x86_64" ] && ARCH=x64
VER="$($PY -c 'import appinfo;print(appinfo.VERSION)')"
echo "== Auto Studio $VER macOS ($ARCH), $($PY --version)"

# --- thu vien
$PY -m pip install --upgrade pip
$PY -m pip install -r requirements.txt pyinstaller
grep -v -i nvidia requirements-ai.txt | grep -v '^#' | grep -v '^$' > /tmp/req-ai-mac.txt || true
$PY -m pip install -r /tmp/req-ai-mac.txt || echo "[canh bao] khong cai duoc thu vien AI cua SmartCut"
EXTRA=()
$PY -c "import faster_whisper" 2>/dev/null && EXTRA+=(--collect-all faster_whisper --collect-all ctranslate2 --collect-all av --collect-all huggingface_hub --collect-all tokenizers)
$PY -c "import fastembed" 2>/dev/null && EXTRA+=(--collect-all fastembed)
$PY -c "import yt_dlp" 2>/dev/null && EXTRA+=(--collect-submodules yt_dlp)
$PY -c "import yt_dlp_ejs" 2>/dev/null && EXTRA+=(--collect-all yt_dlp_ejs)
$PY -c "import Cryptodome" 2>/dev/null && EXTRA+=(--collect-all Cryptodome)
$PY -c "import edge_tts" 2>/dev/null && EXTRA+=(--collect-all edge_tts --collect-all certifi)

# --- ffmpeg / ffprobe di kem (eugeneware/ffmpeg-static b6.0, kiem SHA-256)
mkdir -p build/ffmpeg
bash tools_mac/fetch_ffmpeg.sh "$ARCH" build/ffmpeg

# --- icon .icns tu PNG
rm -rf build/icon.iconset && mkdir -p build/icon.iconset
for s in 16 32 64 128 256 512; do
  sips -z $s $s autostudio_icon.png --out build/icon.iconset/icon_${s}x${s}.png >/dev/null
  sips -z $((s*2)) $((s*2)) autostudio_icon.png --out build/icon.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns build/icon.iconset -o build/autostudio.icns

# --- nhan dan tab Edit: ve san ra edit_assets/stickers (di kem bang --add-data)
EXTRA+=(--exclude-module edit_tab --exclude-module edit_smoke)

# --- PyInstaller
rm -rf dist build_pi AutoStudio.spec
$PY -m PyInstaller --noconfirm --clean --windowed --icon build/autostudio.icns --osx-bundle-identifier com.autostudio.bilibili \
  --distpath dist --workpath build_pi --name AutoStudio \
  --collect-all pycapcut --collect-all pymediainfo --collect-all rapidocr_onnxruntime --collect-all onnxruntime --collect-all playwright \
  --collect-submodules capcut_tts_api --collect-submodules subvoice --collect-submodules smartcut --collect-submodules ninhdon \
  --collect-submodules datahub --collect-submodules selfupdate --collect-submodules ytdl --collect-data ytdl \
  --add-data "ninhdon/ref:ninhdon/ref" \
  --hidden-import cv2 --hidden-import yaml --hidden-import shapely --hidden-import pyclipper --hidden-import osx \
  "${EXTRA[@]}" \
  app.py
APP=dist/AutoStudio.app
test -x "$APP/Contents/MacOS/AutoStudio"

# --- tep di kem canh chuong trinh (giong ban Windows: Voice.json, ffmpeg... nam canh exe)
MACOS="$APP/Contents/MacOS"
cp Voice.json device.json.example NOTICE.txt README.txt autostudio_icon.png "$MACOS/"
cp "build/ffmpeg/ffmpeg" "build/ffmpeg/ffprobe" "$MACOS/"
chmod 755 "$MACOS/ffmpeg" "$MACOS/ffprobe"

# --- ky ad-hoc (Apple Silicon bat buoc co chu ky; khong co Apple Developer ID nen Gatekeeper van hoi lan dau)
codesign --force --sign - "$MACOS/ffmpeg" "$MACOS/ffprobe"
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
echo "== app xong: $(du -sh "$APP" | cut -f1)"

# --- dmg (co lien ket Applications)
STAGE=build/dmg; rm -rf "$STAGE" && mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/AutoStudio Bilibili.app"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/DOC-TRUOC-KHI-MO.txt" <<'TXT'
Auto Studio cho Mac - mo lan dau
1. Keo AutoStudio Bilibili vao Applications. Ban nay co tab Lay sub Bilibili va khong co Edit.
2. macOS se chan lan dau vi ung dung chua co chu ky Apple Developer. Vao Cai dat he thong > Quyen rieng tu & Bao mat,
   keo xuong bam "Van mo" (Open Anyway) cho AutoStudio. Hoac mo Terminal go:
      xattr -cr "/Applications/AutoStudio Bilibili.app"
   roi mo lai. Chi can lam mot lan.
3. Ma may tren Mac khac may Windows: xin key theo ma may hien trong ung dung (tab Ban quyen).
4. Tien ich quet cookie / quet bo Douyin: giai nen YT_Cookie_Exporter_2.5.7.zip (cung thu muc nay), dat vao Documents, mo
   chrome://extensions, bat Developer mode, bam "Load unpacked" va chon thu muc YT_Cookie_Exporter. Xem HUONG_DAN.txt ben trong.
5. Quet cookie bang nut trong Auto Studio (the Tai video): macOS se hoi quyen chuoi khoa (Keychain) cua trinh duyet -> nhap mat khau may
   va bam "Luon cho phep". Safari can bat "Truy cap toan bo o dia" cho AutoStudio.
TXT
cp tools_mac/YT_Cookie_Exporter_*.zip "$STAGE/"
DMG="dist/AutoStudio-$VER-Mac-Bilibili-$ARCH.dmg"
# hdiutil hay bao "Resource busy" tren may Mac Intel cua CI: thu lai, doi he thong tap tin, roi moi bo cuoc
rm -f "$DMG"
made=0
for try in 1 2 3 4 5 6; do
  FS=""; [ "$try" -ge 3 ] && FS="-fs HFS+"
  if hdiutil create -volname "Auto Studio $VER Bilibili" -srcfolder "$STAGE" -ov $FS -format UDZO "$DMG"; then made=1; break; fi
  echo "hdiutil that bai (lan $try), doi roi thu lai"
  hdiutil info | grep -i "image-path" || true
  sleep $((try * 10))
done
if [ "$made" != "1" ] || [ ! -s "$DMG" ]; then
  echo "KHONG TAO DUOC DMG sau 6 lan" >&2
  exit 1
fi
ls -la dist
echo "$DMG"
