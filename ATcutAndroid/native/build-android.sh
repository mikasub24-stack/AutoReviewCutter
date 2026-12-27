#!/usr/bin/env bash
# Builds the pronunciation library for every phone type and puts it where Gradle picks it up.
set -euo pipefail
cd "$(dirname "$0")/g2p"
NDK=${ANDROID_NDK_LATEST_HOME:-${ANDROID_NDK_HOME:-$ANDROID_HOME/ndk/$(ls "$ANDROID_HOME/ndk" | sort -V | tail -1)}}
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
# Phones with 16 KB memory pages need the library laid out for them.
export RUSTFLAGS="-C link-arg=-Wl,-z,max-page-size=16384"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER=$BIN/aarch64-linux-android29-clang
export CARGO_TARGET_ARMV7_LINUX_ANDROIDEABI_LINKER=$BIN/armv7a-linux-androideabi29-clang
export CARGO_TARGET_X86_64_LINUX_ANDROID_LINKER=$BIN/x86_64-linux-android29-clang
for pair in aarch64-linux-android:arm64-v8a armv7-linux-androideabi:armeabi-v7a x86_64-linux-android:x86_64; do
  # At full optimisation LLVM spends a quarter of an hour on the 32-bit ARM build; a light setting is plenty there.
  level=3 lto=true
  if [ "${pair%:*}" = armv7-linux-androideabi ]; then level=1 lto=off; fi
  CARGO_PROFILE_RELEASE_OPT_LEVEL=$level CARGO_PROFILE_RELEASE_LTO=$lto cargo build --release --locked --target "${pair%:*}"
  mkdir -p "../../app/src/main/jniLibs/${pair#*:}"
  cp "target/${pair%:*}/release/libatcutg2p.so" "../../app/src/main/jniLibs/${pair#*:}/"
done
