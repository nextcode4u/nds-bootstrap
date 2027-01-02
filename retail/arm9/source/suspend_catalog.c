// SPDX-License-Identifier: GPL-3.0-only
// HOP5 metadata layout and stamp adapted from KO Studios' Porchlight
// e2ac2264, retail/common/include/home_hop.h and homehop/source/hoprule.h.
#include "suspend_catalog.h"
#include <stdio.h>
#include <errno.h>
#include <string.h>

enum { SECTOR = 512, FILE_SECTORS = 13568, MEMORY_SECTORS = 12472 };
#define HOP5 0x35504f48u

static uint32_t le32(const unsigned char *p) {
    return p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}

static void stamp(uint32_t *a, uint32_t *b, uint32_t v) {
    *a = (((*a >> 13) | (*a << 19)) ^ v) * 0x030004bbu;
    *b = (((*b >> 19) | (*b << 13)) + v + 1u) * 0xc2b2ae3du;
}

static int copyPath(char dst[256], const unsigned char *src) {
    for (unsigned i = 0; i < 256; ++i) {
        if (!src[i]) return 1;
        if (src[i] < 32 || src[i] == 127) return 0;
        dst[i] = (char)src[i];
    }
    return 0;
}

static NdsbsState inspect(FILE *f, NdsbsSession *out) {
    unsigned char buf[SECTOR];
    if (fseek(f, 0, SEEK_END)) return NDSBS_IO_ERROR;
    long size = ftell(f);
    if (size < 0) return NDSBS_IO_ERROR;
    if (size != FILE_SECTORS * SECTOR) return NDSBS_INVALID;
    if (fseek(f, 0, SEEK_SET) || fread(buf, 1, SECTOR, f) != SECTOR) return NDSBS_IO_ERROR;
    if (!le32(buf)) {
        for (unsigned i = 4; i < SECTOR; ++i)
            if (buf[i]) return NDSBS_INVALID;
        return NDSBS_EMPTY;
    }
    if (le32(buf) != HOP5) return NDSBS_INVALID;
    const uint32_t state = le32(buf+12), done = le32(buf+8);
    if (state == 2) return NDSBS_RUNNING;
    if (state != 1 || done != MEMORY_SECTORS) return NDSBS_INVALID;
    const uint32_t expectedA = le32(buf+40), expectedB = le32(buf+44);
    out->turn = le32(buf+4);
    out->refusal = le32(buf+228);
    uint32_t a = HOP5, b = HOP5;
    for (unsigned sector = 1; sector <= 6; ++sector) {
        if (fread(buf, 1, SECTOR, f) != SECTOR) return NDSBS_IO_ERROR;
        for (unsigned i = 0; i < SECTOR; i += 4) stamp(&a, &b, le32(buf+i));
        if (sector == 5 && (!copyPath(out->game, buf) || !out->game[0] ||
                            !copyPath(out->save, buf+256))) return NDSBS_INVALID;
    }
    stamp(&a, &b, done);
    if (a != expectedA || b != expectedB) return NDSBS_INVALID;
    return out->refusal ? NDSBS_REFUSED : NDSBS_WAITING;
}

NdsbsState ndsbsInspect(const char *file, NdsbsSession *out) {
    memset(out, 0, sizeof(*out));
    FILE *f = fopen(file, "rb");
    if (!f) return errno == ENOENT ? NDSBS_MISSING : NDSBS_IO_ERROR;
    NdsbsState state = inspect(f, out);
    if (fclose(f)) state = NDSBS_IO_ERROR;
    if (state != NDSBS_WAITING && state != NDSBS_REFUSED) memset(out, 0, sizeof(*out));
    return state;
}

NdsbsState ndsbsSlot(unsigned slot, NdsbsSession *out) {
    if (slot < 1 || slot > NDSBS_SLOT_COUNT) {
        memset(out, 0, sizeof(*out));
        return NDSBS_INVALID;
    }
    char path[] = "sd:/_nds/nds-bootstrap/home/wait1.bin";
    path[sizeof(path)-6] = (char)('0'+slot);
    return ndsbsInspect(path, out);
}

const char *ndsbsStateName(NdsbsState state) {
    static const char *const names[] = {
        "missing", "empty", "running", "waiting", "refused", "invalid", "I/O error"
    };
    return (unsigned)state < sizeof(names)/sizeof(names[0]) ? names[state] : "unknown";
}
