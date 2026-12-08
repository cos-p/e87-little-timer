#!/usr/bin/env bash
# Builds a reference-board CANDIDATE only. No Bluetooth commands or flashing.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
research="$root/vendor/jieli-ble-badge-research"
sdk="$research/tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK"
compiler="$root/timer/build/toolchain/pi32v2/bin"
out="$root/timer/build"
[[ -x "$compiler/clang" && -f "$sdk/Makefile" ]] || {
    echo 'Run timer/scripts/setup.sh first.' >&2; exit 1;
}
# A failed rebuild must not leave an older image looking like its result.
rm -f "$out/candidate-manifest.json" "$out/little-timer-reference-app.bin" \
    "$out/little-timer-reference-CANDIDATE.ufw"
make -C "$root/timer" test
python3 "$root/timer/scripts/apply_firmware.py"
ulimit -n 65536
# Clean on each build: the SDK does not track changed configuration defines or
# header dependencies reliably. Keeps font/feature changes out of stale objects.
make -C "$sdk" MENU=1 BOARD=e87 TOOL_DIR="$compiler" clean > "$out/clean.log" 2>&1
make -C "$sdk" MENU=1 BOARD=e87 TOOL_DIR="$compiler" > "$out/firmware-build.log" 2>&1 || {
    tail -60 "$out/firmware-build.log" >&2; exit 1;
}
app="$sdk/cpu/br35/tools/app.bin"
[[ -s "$app" ]] || { echo 'Build produced no app.bin' >&2; exit 1; }
cp "$app" "$out/little-timer-reference-app.bin"
python3 "$research/tools/ufw-repack/swap_app.py" \
    "$research/firmware/custom-fw-ac707n.ufw" "$app" \
    "$out/little-timer-reference-CANDIDATE.ufw" > "$out/package.log" 2>&1 || {
    cat "$out/package.log" >&2; exit 1;
}
python3 "$root/timer/scripts/build_manifest.py"
printf 'Built reference-board candidate; NOT validated for our badge.\n%s\n' "$out/little-timer-reference-CANDIDATE.ufw"
