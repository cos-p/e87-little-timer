#!/usr/bin/env bash
# Downloads build inputs only; no root, system config changes or device writes.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
out="$root/timer/build"
research="$root/vendor/jieli-ble-badge-research"
sdkrel=tools/community-re/jieli-sdks/e_badge_707_sdk_200
research_rev=1802a8860d87f02c4c8562721f49ee85f1031dce
sdk_rev=d0167685d032d745d88fe50233302edd46941622
mkdir -p "$out" "$root/vendor"
if [[ ! -d "$research/.git" ]]; then
    git clone https://github.com/ElectronicCats/jieli-ble-badge-research "$research"
    git -C "$research" checkout "$research_rev"
fi
[[ "$(git -C "$research" rev-parse HEAD)" == "$research_rev" ]] || {
    echo 'Research checkout differs from pinned revision; leaving it untouched.' >&2; exit 1;
}
git -C "$research" submodule update --init --depth 1 "$sdkrel"
[[ "$(git -C "$research/$sdkrel" rev-parse HEAD)" == "$sdk_rev" ]]
if [[ ! -f "$out/upstream/lvgl_main.c" ]]; then
    "$research/scripts/setup-badge-build.sh" --skip-toolchain --skip-postbuild --chipkey none
fi

fetch_verified() {
    local url="$1" dest="$2" sha="$3"
    if [[ ! -f "$dest" ]]; then
        curl -fL --connect-timeout 20 --max-time 300 "$url" -o "$dest.partial"
        mv "$dest.partial" "$dest"
    fi
    printf '%s  %s\n' "$sha" "$dest" | sha256sum -c -
}

# JieLi's endpoint is rolling. Fail closed if its bytes change; do not silently
# accept a new compiler. The observed archive is 20260730.1 (clang 4.0.1).
fetch_verified https://pkgman.jieliapp.com/s/linux-toolchain \
    "$out/jieli-toolchain.tar.xz" a1545cddbc451a06bac43eb5cd96d831470c42a97c5c0b1f98879a20fc7647bd
mkdir -p "$out/toolchain"
if [[ ! -x "$out/toolchain/pi32v2/bin/clang" ]]; then
    tar -xJf "$out/jieli-toolchain.tar.xz" -C "$out/toolchain" --strip-components=1
fi
"$out/toolchain/pi32v2/bin/clang" --version

# The native tests require only a C compiler. Preview additionally needs a
# wasm32-capable clang and wasm-ld. On this Arch host, extract lld locally;
# it uses the host's matching libLLVM 23.1. No package is installed system-wide.
if [[ "${1:-}" != "--firmware-only" ]]; then
    fetch_verified https://geo.mirror.pkgbuild.com/extra/os/x86_64/lld-23.1.5-1-x86_64.pkg.tar.zst \
        "$out/lld.pkg.tar.zst" 48f8e5b8c14b30bfb8a22a67303b1fa4204535f0793a386432a57227d3d2ecb2
    mkdir -p "$out/lld"
    tar -xf "$out/lld.pkg.tar.zst" -C "$out/lld"
    LD_LIBRARY_PATH="$out/lld/usr/lib:${LD_LIBRARY_PATH:-}" "$out/lld/usr/bin/wasm-ld" --version
    make -C "$root/timer" all
fi
printf 'Build inputs ready. Firmware: bash timer/scripts/build_firmware.sh\n'
