/*
 * sim_ovl.c -- overlays without a window: every overlay's code is linked in, so ovl_get() hands
 * back its entry-point table straight from the header startup/ap_ovl.c defines. The "modes'
 * window" is still tracked (ovl_current) so the UI sees the same mode changes as on the device.
 */
#include <stddef.h>
#include <stdlib.h>

#include "sim.h"
#include "services/ovl.h"

extern const ovl_hdr_t ovl_hdr_usbdac, ovl_hdr_usbout, ovl_hdr_dev, ovl_hdr_fsw, ovl_hdr_lib,
    ovl_hdr_libtag, ovl_hdr_lwalk, ovl_hdr_lbuild, ovl_hdr_npx, ovl_hdr_viz, ovl_hdr_lay, ovl_hdr_layb, ovl_hdr_art, ovl_hdr_qsave, ovl_hdr_stage;

static const ovl_hdr_t *const k_hdr[OVL_COUNT] = {
    [OVL_USBDAC] = &ovl_hdr_usbdac, [OVL_USBOUT] = &ovl_hdr_usbout, [OVL_DEV] = &ovl_hdr_dev,
    [OVL_FSW] = &ovl_hdr_fsw,       [OVL_LIB] = &ovl_hdr_lib,       [OVL_LIBTAG] = &ovl_hdr_libtag,
    [OVL_LWALK] = &ovl_hdr_lwalk,   [OVL_LBUILD] = &ovl_hdr_lbuild, [OVL_NPX] = &ovl_hdr_npx, [OVL_VIZ] = &ovl_hdr_viz,
    [OVL_LAY] = &ovl_hdr_lay,       [OVL_LAYB] = &ovl_hdr_layb, [OVL_ART] = &ovl_hdr_art, [OVL_QSAVE] = &ovl_hdr_qsave, [OVL_STAGE] = &ovl_hdr_stage,
};

static unsigned s_cur;                 /* the modes' window (win 0) */
static int s_hold;
static unsigned s_phase;
static int s_usbout;

/* Only the ownership of the overlay window is emulated. PCM stays on SDL. */
void sim_usbout(int on)
{
    __atomic_store_n(&s_usbout, !!on, __ATOMIC_RELEASE);
    sim_log("USBOUT %s", on ? "connected" : "disconnected");
}

int sim_usbout_active(void) { return __atomic_load_n(&s_usbout, __ATOMIC_ACQUIRE); }

const void *ovl_get(unsigned id)
{
    if (id == OVL_NONE || id >= OVL_COUNT)
        return NULL;
    if (ovl_desc[id].win == 3 && s_phase != id) {
        if (getenv("BSI_TRACE_OVERLAYS"))
            sim_log("phase %u %s", sim_now_ms(), ovl_desc[id].module);
        s_phase = id;
    }
    if (ovl_desc[id].win == 0 && sim_usbout_active() && id != OVL_USBOUT) {
        sim_log("USBOUT collision with %s", ovl_desc[id].module);
        return NULL;
    }
    if (ovl_desc[id].win == 0 && s_cur != id) {
        if (s_hold)
            return NULL;               /* code in the window still runs */
        if (s_cur && ovl_desc[s_cur].stop)
            ovl_desc[s_cur].stop();
        s_cur = id;
    }
    return k_hdr[id]->api;
}

const void *ovl_if(unsigned id)
{
    if (id == OVL_NONE || id >= OVL_COUNT)
        return NULL;
    if ((ovl_desc[id].win == 0 && ovl_current() != id) || (ovl_desc[id].win == 3 && s_phase != id))
        return NULL;
    return k_hdr[id]->api;
}

void ovl_run(unsigned id, unsigned n)
{
    void (*const *api)(void) = ovl_get(id);

    if (!api)
        return;
    ovl_hold(1);
    api[n]();
    ovl_hold(-1);
}

unsigned ovl_current(void) { return sim_usbout_active() ? OVL_USBOUT : s_cur; }
const char *ovl_why(unsigned id) { return NULL; }
void ovl_hold(int d) { s_hold += d; }
