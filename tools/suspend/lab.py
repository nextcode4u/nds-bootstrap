"""Build-only adapter for the pinned Porchlight loader. No install to live media."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'retail/arm9/source/conf_sd.cpp'

def adapt(data):
    def replace(old, new):
        nonlocal data
        if data.count(old) != 1:
            raise ValueError('Unexpected reference revision: '+old)
        data = data.replace(old, new)
    replace('#include "configuration.h"', '#include "configuration.h"\n#include "suspend_catalog.h"')
    replace('\thomeStartFile();','\t// Lab requests come from the launcher only.')
    replace('\tload_conf(conf, ini);', '''\tload_conf(conf, ini);
    const std::string action = easysave::ini(ini).fetch("NDS-BOOTSTRAP", "SUSPEND_ACTION", "");
    const bool restoring = action == "RESUME";
    if ((!restoring && action != "START") || !isDSiMode() || !conf->sdFound ||
        conf->bootstrapOnFlashcard || conf->consoleModel != 0 || conf->b4dsMode ||
        strncmp(conf->ndsPath, "sd:/", 4) || strncmp(conf->savPath, "sd:/", 4) ||
        !strcasecmp(conf->ndsPath, conf->savPath) || !conf->quitPath ||
        strncmp(conf->quitPath, "sd:/", 4) || access(conf->quitPath, F_OK) != 0)
        startStops(conf, "Lab requires DSi SD, START or RESUME, and QUIT_PATH.");
    unsigned requested = 0;
    for (unsigned i = 1; i <= NDSBS_SLOT_COUNT; ++i) {
        NdsbsSession session;
        NdsbsState state = ndsbsSlot(i, &session);
        if (state == NDSBS_EMPTY) continue;
        if (!restoring || requested || state != NDSBS_WAITING ||
            strcasecmp(conf->ndsPath, session.game) || strcasecmp(conf->savPath, session.save))
            startStops(conf, "Slot occupied or incompatible.");
        requested = i;
    }
    if (restoring && !requested) startStops(conf, "No matching suspended game.");''')
    replace('if (homeStarts) homePlaceChosen(conf->ndsPath, conf->savPath);',
            'if (!known) startStops(conf, "Unsupported game or guest.");')
    replace('homeMenuInstead(conf->quitPath, conf->menuGround, homePlaceAsked);',
            'startStops(conf, "Session needs review.");')
    replace('if (known) hopPlace = homePlaceTake(conf->ndsPath, conf->savPath, software);\n\t\t\telse homePlaceNone();',
            '''if (restoring && !labMatch(requested, software))
                startStops(conf, "Session build changed.");
            hopPlace = homePlaceTake(conf->ndsPath, conf->savPath, software);
            if (!hopPlace || (restoring && ((unsigned)hopPlace != requested || !homePlaceGoesOn())))
                startStops(conf, "Session unavailable.");''')
    replace('static bool saveKept(const char* path) {','''static bool labMatch(unsigned slot, const unsigned software[2]) {
    char path[] = HOP_SPOT_PATH;
    path[sizeof(path)-1-HOP_DIGIT] = '0'+slot;
    HopHead h;
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    const bool ok = fread(&h,1,sizeof(h),f) == sizeof(h) && h.magic == HOP_HEAD_MAGIC &&
        h.state == HOP_WAITS && !h.refused && h.tries < 9 &&
        h.software[0] == software[0] && h.software[1] == software[1];
    fclose(f);
    return ok;
}
static bool saveKept(const char* path) {''')
    return data

def check_image(bundle, keep=False):
    """Exercise provisioning on a fresh, disposable, partitioned FAT32 test image."""
    import io
    import os
    import re
    import struct
    import subprocess
    import tarfile
    import tempfile

    with tempfile.TemporaryDirectory(dir=ROOT) as d, tarfile.open(fileobj=io.BytesIO(bundle)) as src:
        tmp = Path(d)
        image = tmp/'test.img'
        first, sectors = 2048, 256*1024
        with image.open('xb') as f:
            f.truncate((first+sectors)*512)
            f.seek(446)
            f.write(struct.pack('<B3xB3xII',0,0x0c,first,sectors))
            f.seek(510)
            f.write(b'\x55\xaa')
        def tool(cmd, *args):
            return subprocess.check_output([cmd,'-i',f'{image}@@{first*512}',*args],
                                           env=dict(os.environ,TMPDIR=d))
        tool('mformat','-F','-H',str(first),'::')
        base = '::/_nds/nds-bootstrap/home'
        tool('mmd','::/_nds','::/_nds/nds-bootstrap',base)
        def put(path, data):
            file = tmp/'input'
            file.write_bytes(data)
            tool('mcopy',file,path)
            chain = tool('mshowfat',path).decode().strip()
            if not re.fullmatch(r'[^<>]+<\d+(?:-\d+)?>',chain):
                raise ValueError('Fragmented: '+chain)
            if tool('mtype',path) != data:
                raise ValueError('Readback mismatch: '+path)
            print(chain,len(data))
        loader = src.extractfile('retail/bin/nds-bootstrap.nds').read()
        guest = src.extractfile('retail/homeguest/hwstandin/hwstandin.hgi').read()
        hop = src.extractfile('retail/homehop/homehop.bin').read()
        if not loader or guest[:4]!=b'HGI1' or len(hop)!=32768:
            raise ValueError('Missing or invalid lab component')
        put('::/_nds/nds-bootstrap-nightly.nds',loader)
        put(base+'/guest.hgi',guest)
        put(base+'/homehop.bin',hop)
        for n in range(1,8):
            put(f'{base}/wait{n}.bin',bytes(13568*512))

        if keep:
            import shutil
            dest = ROOT/'bin/suspend-lab.img'
            dest.parent.mkdir(exist_ok=True)
            with dest.open('xb') as out, image.open('rb') as source:
                shutil.copyfileobj(source,out)
            print(dest)
