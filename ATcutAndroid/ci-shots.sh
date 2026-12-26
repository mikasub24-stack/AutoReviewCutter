#!/usr/bin/env bash
# Screenshots taken by the device tests, as short annotation lines (very long lines stall the runner).
i=0
for shot in $(find app/build/outputs -name "[0-9]-*.jpg" | sort); do
  name=$(basename "$shot" .jpg)
  part=0
  for chunk in $(base64 -w0 "$shot" | fold -w 3800); do
    i=$((i+1)); part=$((part+1))
    level=notice
    [ $i -gt 10 ] && level=warning
    [ $i -gt 20 ] && level=error
    [ $i -le 30 ] && echo "::$level title=shot-$name-$(printf %02d $part)::$chunk"
  done
done
echo "screenshot pieces: $i"
