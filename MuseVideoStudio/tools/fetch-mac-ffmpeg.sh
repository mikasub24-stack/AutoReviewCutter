#!/usr/bin/env bash
# Downloads the static macOS ffmpeg + ffprobe (eugeneware/ffmpeg-static b6.0) that get bundled into the .app, and checks pinned SHA-256 sums.
set -euo pipefail
cd "$(dirname "$0")/.."
base="https://github.com/eugeneware/ffmpeg-static/releases/download/b6.0"
# macOS ships bash 3.2 (no associative arrays), so use a case statement.
expected() {
  case "$1-$2" in
    ffmpeg-arm64) echo a90e3db6a3fd35f6074b013f948b1aa45b31c6375489d39e572bea3f18336584 ;;
    ffprobe-arm64) echo bb2db6f5d8cef919da12fbf592119a987202a8c060a886f3cab091f9cab90b64 ;;
    ffmpeg-x64) echo cfe20936c83ecf5d68e424b87e8cc45b24dd6be81787810123bb964a0df686f9 ;;
    ffprobe-x64) echo 30391ba3d662a6fac1c2f7c21fdd3120422377892a090e654936a0aaedba0c53 ;;
    *) echo unknown ;;
  esac
}
for arch in arm64 x64; do
  mkdir -p "build/ffmpeg/$arch"
  for tool in ffmpeg ffprobe; do
    out="build/ffmpeg/$arch/$tool"
    curl -fsSL --retry 4 --retry-delay 3 "$base/$tool-darwin-$arch.gz" | gunzip > "$out"
    got="$(shasum -a 256 "$out" | awk '{print $1}')"
    want="$(expected "$tool" "$arch")"
    if [ "$got" != "$want" ]; then echo "Checksum mismatch for $tool ($arch): $got" >&2; exit 1; fi
    chmod 755 "$out"
    echo "ok $tool $arch $(wc -c < "$out") bytes"
  done
done
