#!/usr/bin/env bash
# Build the Steam Linux depot inside the Steam Linux Runtime 3 "sniper" SDK,
# the environment Valve asks Linux games to be built in (it runs on the Steam
# Deck and on any distribution with Steam).
#
#   packaging/steam/build-linux.sh                     # with docker (or podman)
#   packaging/steam/build-linux.sh --inside            # already inside the SDK (CI)
#   packaging/steam/build-linux.sh --inside --desktop  # the desktop build for Linux instead
#
# Result: dist/BVB/ (the depot: BVB + _internal/) and
#         dist/BVB-<version>-steam-linux.tar.gz
# With --desktop: packaging/BVB.spec, packed as dist/BVB-<version>-linux-x86_64.tar.gz (the
# release's Linux build). Built here it runs on the old glibc of the SDK (2.31) and newer, not
# only on the glibc of the machine that built it.
set -euo pipefail
cd "$(dirname "$0")/../.."

IMAGE=registry.gitlab.steamos.cloud/steamrt/sniper/sdk:latest

if [ "${1:-}" != "--inside" ]; then
    engine=$(command -v docker || command -v podman)
    exec "$engine" run --rm -v "$PWD":/src -w /src "$IMAGE" packaging/steam/build-linux.sh --inside "$@"
fi
desktop=false
if [ "${2:-}" = "--desktop" ]; then desktop=true; fi

# The SDK's own Python is too old: a standalone CPython 3.12 (glibc 2.17+) via uv
if ! command -v uv >/dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi
uv venv --python 3.12 /tmp/bvb-venv
# shellcheck disable=SC1091
. /tmp/bvb-venv/bin/activate
uv pip install -r requirements.txt pygame-ce numpy pyinstaller

if $desktop; then
    pyinstaller --noconfirm packaging/BVB.spec
    version=$(dist/BVB/BVB --version | cut -d' ' -f2)
    python tools/smoke_test_binary.py dist/BVB/BVB --windowed
    name="BVB-${version}-linux-x86_64"
    rm -rf "dist/$name" && mkdir "dist/$name"
    cp -R dist/BVB/. "dist/$name/"
    cp README.md config.sample.yml hardmode.yml "dist/$name/"
    tar -C dist -czf "dist/$name.tar.gz" "$name"
    echo "Built dist/$name.tar.gz"
    exit 0
fi
pyinstaller --noconfirm packaging/steam/BVB-Steam.spec
version=$(dist/BVB/BVB --version | cut -d' ' -f2)
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 10 dist/BVB/BVB --bot expert --speed 8 >/dev/null 2>&1 || [ $? -eq 124 ]
cp README.md media/fonts/LICENSE-DejaVu.txt dist/BVB/
tar -C dist -czf "dist/BVB-${version}-steam-linux.tar.gz" BVB
echo "Built dist/BVB/ and dist/BVB-${version}-steam-linux.tar.gz"
