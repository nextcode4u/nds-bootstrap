// SPDX-License-Identifier: GPL-3.0-only
#ifndef NDSBS_SUSPEND_CATALOG_H
#define NDSBS_SUSPEND_CATALOG_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define NDSBS_SLOT_COUNT 7
typedef enum {
    NDSBS_MISSING, NDSBS_EMPTY, NDSBS_RUNNING, NDSBS_WAITING,
    NDSBS_REFUSED, NDSBS_INVALID, NDSBS_IO_ERROR
} NdsbsState;

typedef struct {
    uint32_t turn, refusal;
    char game[256], save[256];
} NdsbsSession;

// Caller supplies a non-null output. WAITING describes metadata only, never
// authorization to restore. No writes, no title launch and no heap ownership.
NdsbsState ndsbsInspect(const char *file, NdsbsSession *out);
NdsbsState ndsbsSlot(unsigned slot, NdsbsSession *out);
const char *ndsbsStateName(NdsbsState state);

#ifdef __cplusplus
}
#endif
#endif
