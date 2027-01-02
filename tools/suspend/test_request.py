"""Run the fork's actual INI dispatch function against host-side platform stubs."""
from pathlib import Path
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ARM9 = ROOT/'retail/arm9'
source = (ARM9/'source/conf_sd.cpp').read_text()
handler = source[source.index('static bool handleSuspendRequest('):source.index('static bool load_conf(')]
stubs = r'''
#include <string>
#include <cstring>
#include <cassert>
#include <cstdio>
#include "suspend_catalog.h"
struct configuration { bool sdFound, bootstrapOnFlashcard; };
namespace easysave {
struct ini {
    const char *action;
    std::string fetch(const char *group, const char *key, const char *fallback) {
        assert(!strcmp(group,"NDS-BOOTSTRAP") && !strcmp(key,"SUSPEND_ACTION"));
        return action ? action : fallback;
    }
};
}
unsigned calls, slots;
bool dsi;
bool isDSiMode() { return dsi; }
void myConsoleDemoInit() { ++calls; }
#define iprintf printf
NdsbsState ndsbsSlot(unsigned n, NdsbsSession *out) {
    ++slots;
    assert(n == slots);
    strcpy(out->game, "sd:/test.nds");
    return NDSBS_WAITING;
}
const char *ndsbsStateName(NdsbsState state) { assert(state == NDSBS_WAITING); return "waiting"; }
'''
checks = r'''
int main() {
    configuration c = {true, false};
    easysave::ini i = {nullptr};
    assert(!handleSuspendRequest(&c,i));
    i.action = "OFF"; assert(!handleSuspendRequest(&c,i));
    assert(!calls && !slots);
    i.action = "RESUME"; assert(handleSuspendRequest(&c,i));
    i.action = "LIST"; assert(handleSuspendRequest(&c,i));
    dsi = true; c.sdFound = false; assert(handleSuspendRequest(&c,i));
    c.sdFound = true; c.bootstrapOnFlashcard = true; assert(handleSuspendRequest(&c,i));
    assert(calls == 4 && !slots);
    c.bootstrapOnFlashcard = false; assert(handleSuspendRequest(&c,i));
    assert(calls == 5 && slots == 7);
}
'''
with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
    exe = Path(tmp)/'dispatch'
    subprocess.run(['c++','-std=c++11','-Wall','-Wextra','-Werror','-x','c++','-I',ARM9/'include',
                    '-o',exe,'-'],input=stubs+handler+checks,text=True,env=dict(os.environ,TMPDIR=tmp),check=True)
    output = subprocess.check_output([exe],text=True)
    if output.count('test.nds') != 7 or output.count('Unsupported suspend action') != 1:
        raise RuntimeError(output)
    print('Dispatch passed: default, OFF, unsupported action, three unavailable environments, LIST')
