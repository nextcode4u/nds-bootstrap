"""Rebuild the pinned Porchlight loader in isolation, without installing it."""
import argparse
import os
import tempfile
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
REV = 'e2ac2264f0bf291596eede30502fa47761cd1194'
BASE = '3791a9e6ceb03ed0c06463bf205a60583afa3e14'
IMAGE = 'devkitpro/devkitarm@sha256:a998edf6b06416b5c053edbcd879abfa22b1b88e9cd3f267f5c4ee9fec71a93a'
PREFIX = f'Porchlight-{REV}/source/'
FLAGS = """HOME_EXPERIMENT=0 HOME_RESIDENT_PROOF=1 HOME_DISPLAY_PROOF=1 HOME_THEMED=1
HOME_SWITCH=1 HOME_ADMIT_CLONEBOOT=1 HOME_CATALOGUE_IO=1 HOME_SERVED_READ=1
HOME_GUEST=1 HOME_AUDIO_PROBE=1 HOME_DSP_CLOCK=1 HOME_HARDWARE=1 HOME_LID_STOP=1
HOME_PLAY_COUNTS=1 HOME_PREPARE=1 HOME_HUD=1 HOME_KEEPER=1 KPR_CHECK=0 HOME_HOP=1"""

def add(out, name, content, mode=0o644):
    if name.startswith('/') or '..' in Path(name).parts:
        raise ValueError(name)
    info = tarfile.TarInfo(name)
    info.size = len(content)
    info.mode = mode
    out.addfile(info, io.BytesIO(content))

def prepare(source, out, lab):
    with tarfile.open(source, 'r:gz') as src:
        version = src.extractfile(PREFIX+'VERSION').read().decode().strip()
        sums = src.extractfile(PREFIX+'build/loader-files.SHA256SUMS').read().decode()
        for entry in src:
            if entry.isfile() and entry.name.startswith(PREFIX+'loader/'):
                name = entry.name[len(PREFIX+'loader/'):]
                data = src.extractfile(entry).read()
                if lab and name == lab.SOURCE:
                    data = lab.adapt(data.decode()).encode()
                add(out, name, data, entry.mode & 0o755)
        if lab:
            for name in ('retail/arm9/source/suspend_catalog.c','retail/arm9/include/suspend_catalog.h'):
                add(out, name, (ROOT/name).read_bytes())
    expected = {line[66:].removeprefix('./'):line[:64] for line in sums.splitlines()}
    if len(expected) != 1437:
        raise ValueError('Unexpected input manifest')
    base = subprocess.check_output(['git','archive',BASE], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(base)) as src:
        for path, digest in expected.items():
            data = src.extractfile(path).read()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError('Input mismatch: '+path)
            add(out,path,data)
    print('Verified',len(expected),'upstream inputs for',version,flush=True)
    return version

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source',help='https://codeload.github.com/KOStudiosLLC/Porchlight/tar.gz/'+REV)
    parser.add_argument('--lab',action='store_true',help='Also test the independent guest and SD layout')
    parser.add_argument('--keep-image',action='store_true',help='Keep a new local lab image for emulator work')
    args = parser.parse_args()
    if args.keep_image and not args.lab:
        parser.error('--keep-image requires --lab')
    import lab as adapter
    lab = adapter if args.lab else None
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w') as out:
        version = prepare(args.source,out,lab)
        # Compile our own compressor from source instead of running a downloaded binary.
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            exe = Path(tmp)/'lzss'
            subprocess.run(['gcc','-static','-O2','lzss.c','-o',exe],cwd=ROOT,check=True,env={**os.environ,'TMPDIR':tmp})
            add(out,'tools/local-lzss',exe.read_bytes(),0o755)
    script = """
tar -xf -
mkdir -p retail/nitrofiles_dec retail/bin
make -j1 -C retail all LZSS=/work/tools/local-lzss "$@" >log 2>&1 || { tail -30 log >&2; exit 1; }
make -B -C retail/homehop HOP_TEST="" >>log 2>&1 || { tail -30 log >&2; exit 1; }
test -s retail/bin/nds-bootstrap.nds && test -s retail/homehop/homehop.bin || exit 1
wc -c retail/bin/nds-bootstrap.nds retail/homehop/homehop.bin >&2
"""
    if lab:
        script += """
make -B -C retail/homeguest/hwstandin >>log 2>&1 || { tail -30 log >&2; exit 1; }
grep -aFq "Session build changed." retail/arm9/nds-bootstrap.elf
tar -cf - retail/bin/nds-bootstrap.nds retail/homehop/homehop.bin retail/homeguest/hwstandin/hwstandin.hgi
"""
    result = subprocess.run(['docker','run','--rm','-i','--network','none','--platform','linux/amd64',
                    '--tmpfs','/work:exec,size=1g','-w','/work',IMAGE,'sh','-ec',script,'sh',
                    *FLAGS.split(),'GIT_VER=porchlight-'+version],input=buf.getvalue(),stdout=subprocess.PIPE,check=True)
    if lab:
        lab.check_image(result.stdout, args.keep_image)

if __name__ == '__main__':
    main()
