/* Run the production overlay loader against synthetic slots, without executing ARM code. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ovl.h"
#include "modules.h"
#include "fw_update.h"
#include "log.h"
#include "drivers/clock.h"

#define WINDOW(name, size) \
    uint8_t __ovl_##name##_start[size] __attribute__((aligned(8))); \
    __asm__(".global __ovl_" #name "_end\n.set __ovl_" #name "_end, __ovl_" #name "_start+" #size)
WINDOW(win, 14336);
WINDOW(lib, 26624);
WINDOW(fs, 8192);
WINDOW(lph, 12288);
const char __ovl_abi[1] = {0};
void *volatile *const ovl_hooks[] = { NULL };
const ovl_desc_t ovl_desc[OVL_COUNT] = {
    [OVL_BSI] = { "ov_bsi", "BSI", NULL, 3 },
    [OVL_USBOUT] = { "ov_uout", "USB", NULL, 0 },
    [OVL_LWALK] = { "ov_lwalk", "Walk", NULL, 3 },
    [OVL_LBUILD] = { "ov_lbld", "Build", NULL, 3 },
    [OVL_LAYB] = { "ov_layb", "Layout", NULL, 3 },
    [OVL_PRG] = { "ov_prg", "Programs", NULL, 3 }
};

uint64_t time_us(void) { return 0; }
void log_printf(const char *fmt, ...) { (void)fmt; }
static unsigned reads[2], bad_slots;

int module_load_slot(unsigned slot, const char *name, void *dst, uint32_t max)
{
    unsigned id;
    for (id = 1; id < OVL_COUNT; ++id)
        if (ovl_desc[id].module && !strcmp(ovl_desc[id].module, name))
            break;
    assert(id < OVL_COUNT && slot < 2);
    assert(max == (id == OVL_USBOUT ? 14336 : 12288));
    ovl_hdr_t h = { OVL_MAGIC, (uint32_t)(uintptr_t)__ovl_abi, id, sizeof h, 0, &ovl_desc[id] };
    h.crc = fwu_crc(0, (const uint8_t *)&h, sizeof h);
    if (id == OVL_BSI) {
        ++reads[slot];
        if (bad_slots & (1u << slot))
            h.crc ^= 1;
    }
    memcpy(dst, &h, sizeof h);
    return sizeof h;
}

int main(void)
{
    assert(ovl_get(OVL_USBOUT) == &ovl_desc[OVL_USBOUT]);
    const unsigned phases[] = { OVL_LWALK, OVL_LBUILD, OVL_LAYB, OVL_PRG };
    for (unsigned i = 0; i < sizeof phases / sizeof phases[0]; ++i) {
        assert(ovl_get(OVL_BSI) == &ovl_desc[OVL_BSI]);
        assert(ovl_get(OVL_BSI) == ovl_if(OVL_BSI));
        assert(reads[0] == i + 1);
        assert(ovl_get(phases[i]) == &ovl_desc[phases[i]]);
        assert(!ovl_if(OVL_BSI) && ovl_current() == OVL_USBOUT);
    }
    ovl_take(1);
    assert(!ovl_get(OVL_BSI) && ovl_if(OVL_PRG));
    ovl_take(0);
    bad_slots = 1;
    assert(ovl_get(OVL_BSI) && reads[1] == 1);
    assert(ovl_get(OVL_LAYB));
    bad_slots = 3;
    assert(!ovl_get(OVL_BSI) && reads[1] == 2);
    assert(!strcmp(ovl_why(OVL_BSI), "damaged (CRC)"));
    assert(!ovl_get(OVL_BSI) && !ovl_if(OVL_BSI) && reads[1] == 2);
    assert(ovl_get(OVL_LWALK));
    puts("BSI overlay: switching, cache, program ownership, backup and CRC refusal passed");
    return 0;
}
