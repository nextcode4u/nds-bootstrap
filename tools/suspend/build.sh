#!/usr/bin/env bash
# Test the staged tree including new files, with the upstream CI toolchain.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d "$PWD/.build.XXXXXXXX")
trap 'find "$work" -depth -delete' EXIT
export TMPDIR="$work"
gcc -static -O2 lzss.c -o "$work/lzss"
image=devkitpro/devkitarm@sha256:a998edf6b06416b5c053edbcd879abfa22b1b88e9cd3f267f5c4ee9fec71a93a
tree=$(git write-tree)
echo "Building index $tree" >&2
(git archive "$tree"; tar -C "$work" -cf - lzss) |
docker run --rm -i --network none --platform linux/amd64 --tmpfs /work:exec,size=1g -w /work "$image" bash -ec '
tar -ix
export PATH=/work:$PATH
make package-nightly >build.log 2>&1 || { tail -35 build.log >&2; exit 1; }
grep -aFq "HOP5 sessions" retail/arm9/nds-bootstrap.elf
wc -c bin/*.nds >&2
tar -cf - bin/nds-bootstrap-nightly.nds bin/nds-bootstrap-hb-nightly.nds
' > "$work/build.tar"
if [[ ${1:-} == --keep ]]; then
    mkdir -p bin
    tar -xf "$work/build.tar" --keep-old-files
fi
