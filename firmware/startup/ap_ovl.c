/*
 * ap_ovl.c -- core A's overlays (services/ovl.h): each one's header and table of entry points,
 * which firmware_ap.ld places in the overlay, and the resident gates in front of them.
 *
 *   usbdac  the USB DAC (UAC2): drivers/usb_uac_rknanoc.c and the session (startup/ap_ui.c)
 *   usbout  USB-C earphones, the player as USB host: drivers/usb_out_rknanoc.c; and the Custom EQ
 *           editor (ui/eq_page.c), which must never evict them
 *   dev     the Developer tests: DAC test, USB console (drivers/usb_cdc_rknanoc.c), USB-C probe,
 *           USB detect, BT listen (drivers/bt_jieli.c bt_listen), Panel TE (drivers/panel_io_rknanoc.c
 *           panel_te_probe), SD card test (services/sd_selftest.c) -- startup/ap_ui.c
 *   npx     Now Playing's Lyrics and Up Next views (ui/np_extra.c) and the lyrics reader
 *           (services/lyrics.c): only while one of those views is on screen
 *   stage   player layout, PCM views and Gothic tabs in the phase window
 *   layb    built-in layout, full-screen cover and key lock in the same window
 *   fsw     the file-system writer's cold half (services/fs_write_ext.c: exFAT writes, long names,
 *           mkdir, rename), in its own window (OVL_FS): loaded at its first use, never evicted
 *
 * Which code goes in which overlay is firmware_ap.ld's list (by object, and by function section
 * for a file that is partly resident), not this file's. The callers keep the drivers' own names:
 * the link wraps them (ap.mk AP_OVL_WRAP: with -Wl,--wrap=usb_out_start every call from another
 * object reaches __wrap_usb_out_start here), and each table holds the real ones (__real_...), so
 * the drivers and their callers are the same source as when they were resident. A gate that
 * loads (ovl_get) runs from the main loop; the others (ovl_if) only reach an overlay already in
 * the window and give its mode's "off" answer otherwise.
 */
#include <stddef.h>
#include <stdint.h>

#include "services/ovl.h"
#include "services/cover.h"
#include "services/queue.h"
#include "services/smart.h"
#include "drivers/clock.h"
#include "drivers/display.h"
#include "services/log.h"
#include "drivers/usb_msc.h"
#include "drivers/usb_out.h"
#include "audio/audio.h"
#include "ui/frame.h"
#include "ui/nav.h"
#include "ui/gothic_tabs.h"
#include "services/fs_target_int.h"
#include "services/lib.h"
#include "services/fs_target.h"
#include "ui/np_extra.h"
#include "ui/layout.h"
#include "services/config.h"
#include "ui/words.h"
#include "ui/ui.h"
#include "theme/theme.h"
#include "theme/theme_priv.h"

extern const char __ovl_abi[];       /* absolute: this link's ABI (Makefile) */

/* The header every overlay starts with; tools/ovl_pack.py sets len and crc in the stored copy. */
#define OVL_HEADER(name, id, api) \
    const ovl_hdr_t ovl_hdr_##name __attribute__((section(".ovl_hdr." #name), used)) = \
        { OVL_MAGIC, (uint32_t)__ovl_abi, (id), 0, 0, (api) }
#define OVL_API(name) __attribute__((section(".ovl." #name ".api")))

/* A call into the window, held while it runs (ovl_hold: nothing replaces the overlay under it).
 * get: ovl_get (load it) or ovl_if (only if it is in); dflt when it is not there. */
#define GATE(get, id, T, dflt, call) ({ const T *a_ = get(id); __typeof__(dflt) r_ = (dflt); \
        if (a_) { ovl_hold(1); r_ = a_->call; ovl_hold(-1); } r_; })
#define GATE_V(get, id, T, call) do { const T *a_ = get(id); \
        if (a_) { ovl_hold(1); a_->call; ovl_hold(-1); } } while (0)

static void usbout_stop(void);

const ovl_desc_t ovl_desc[OVL_COUNT] = {
    [OVL_USBDAC] = { "ov_dac", "USB DAC", NULL },
    [OVL_USBOUT] = { "ov_uout", "USB-C out", usbout_stop },
    [OVL_DEV]    = { "ov_dev", "Developer test", NULL },
    [OVL_FSW]    = { "ov_fsw", "File writer", NULL, 2 },
    [OVL_LIB]    = { "ov_lib", "Library", NULL, 1 },
    [OVL_LIBTAG] = { "ov_ltag", "Tags", NULL, 0 },
    [OVL_LWALK]  = { "ov_lwalk", "Library", NULL, 3 },
    [OVL_LBUILD] = { "ov_lbld", "Library", NULL, 3 },
    [OVL_NPX]    = { "ov_npx", "Lyrics", NULL, 0 },
    [OVL_VIZ]    = { "ov_viz", "Spectrum", NULL, 0 },
    [OVL_LAY]    = { "ov_lay", "Layout", NULL, 0 },
    [OVL_LAYB]   = { "ov_layb", "Layout", NULL, 3 },
    [OVL_STAGE]  = { "ov_stage", "Player", NULL, 3 },
    [OVL_QSAVE]  = { "ov_qsave", "Queue", NULL, 3 },
    [OVL_ART]    = { "ov_art", "Artwork", NULL, 3 },
    [OVL_PRG]    = { "ov_prg", "Programs", NULL, 3 },
};

/* The USB interrupt goes wherever usb_irq_hook points (drivers/usb_msc_rknanoc.c): the USB DAC's
 * and the host's handlers are in their overlays and clear it when their mode ends. */
void *volatile *const ovl_hooks[] = { (void *volatile *)&usb_irq_hook, NULL };

/* A refused overlay, on the screen: what the user asked for is not there (the log has why). */
static void refused(unsigned id)
{
    const char *why = ovl_why(id);

    if (g_cfg.russian)
        nav_toast(ICON_WARN, TOAST_WARN, "%s", why && *why == 'b' ? ui_words.busy_module : ui_words.no_module);
    else
        nav_toast(ICON_WARN, TOAST_WARN, "%s: %s", ovl_desc[id].what, why ? why : "unavailable");
}

/* The tab transition can enter Player while executing from stage in this
 * same window. Consume the pending reference only after nav_tick returns. */
typedef struct {
    int (*load)(const fs_ref_t *track);
    int (*grid)(grid_art_t *tile);
    void (*save)(void);
} art_api_t;
int cover_grid(grid_art_t *tile);
int cover_load(const fs_ref_t *track);
void cover_save(void);
static const art_api_t k_art OVL_API(art) = { cover_load, cover_grid, cover_save };
OVL_HEADER(art, OVL_ART, &k_art);

void ap_cover_poll(int screen)
{
    static uint8_t enabled = 1;
    grid_art_t *tile = NULL;
    if (enabled != g_cfg.embedded_art) {
        audio_status_t st;
        enabled = g_cfg.embedded_art;
        for (int i = 0; i < 4; i++)
            g_grid_art[i].state = GRID_EMPTY;
        audio_status(&st);
        g_np.cover = 0;
        if (st.seq && st.seq == g_np.seq)
            g_cover_pending = st.track.ref;
        ui_invalidate_all();
        goto cancel;
    }
    if (!screen || g_lib.busy)
        goto cancel;
    if (g_cover_pending.size)
        g_art_save = 0;      /* A new track supersedes any deferred thumbnail. */
    if (g_art_save) {
        if (g_gothic_motion || !cover_save_ready() || !audio_write_ok())
            return;
        const art_api_t *a = ovl_get(OVL_ART);
        if (a)
            a->save();
        else
            g_art_save = 0;
        return;
    }
    if (!g_cover_pending.size) {
        if (!enabled || !nav_top() || nav_top()->kind != PK_GRID)
            goto cancel;
        for (int i = 0; i < 4; i++) {
            grid_art_t *item = &g_grid_art[i];
            if (item->state == GRID_PENDING && item->generation == g_lib.changed) {
                tile = item;
                break;
            }
        }
        if (!tile)
            goto cancel;
    }
    if (g_gothic_motion || !audio_write_ok())
        return;
    const art_api_t *a = ovl_get(OVL_ART);
    int got = !a ? 0 : tile ? a->grid(tile) : a->load(&g_cover_pending);
    if (got < 0)
        return;
    if (tile)
        tile->state = got ? GRID_READY : GRID_MISS;
    else {
        g_np.cover = (uint8_t)got;
        g_cover_pending.size = 0;
    }
    if (got)
        ui_invalidate_all();
cancel:
    if (!screen || g_lib.busy || !enabled)
        g_art_save = 0;
    if (g_art_file) {
        fs_close(g_art_file);
        g_art_file = NULL;
    }
}

/* ---- usbdac: the USB DAC ---------------------------------------------------------------------- */

typedef struct {
    void (*session)(int mobile);           /* the whole session: returns when it ends */
    void (*key)(int key);            /* a media key to the host (drivers/usb_uac.h) */
} usbdac_api_t;

void usb_dac_session(int mobile);          /* startup/ap_ui.c */
void __real_usb_uac_key(int key);

static const usbdac_api_t k_usbdac OVL_API(usbdac) = { usb_dac_session, __real_usb_uac_key };
OVL_HEADER(usbdac, OVL_USBDAC, &k_usbdac);

void ap_run_dac(int mobile)
{
    if (!ovl_get(OVL_USBDAC)) {
        refused(OVL_USBDAC);
        return;
    }
    GATE_V(ovl_if, OVL_USBDAC, usbdac_api_t, session(mobile));
}

void __wrap_usb_uac_key(int key)     /* startup/ap_bt.c: the earphones' keys, during a session */
{
    GATE_V(ovl_if, OVL_USBDAC, usbdac_api_t, key(key));
}

/* ---- usbout: USB-C earphones (the player as USB host) ------------------------------------------ */

typedef struct {
    int (*active)(void);
    const usb_out_status_t *(*status)(void);
    int (*start)(int supply, uint32_t budget_ma);
    void (*stop)(void);
    int (*poll)(void);
    int (*set_format)(uint32_t rate, uint32_t bits);
    void (*stream_start)(void);
    void (*stream_stop)(void);
    void (*release)(void);
    int (*streaming)(void);
    void (*pause)(int on);
    int (*set_volume)(int db);
    void (*eq)(int a, int i);        /* Settings > Playback > EQ > Custom (ui/eq_page.c), here as well */
} usbout_api_t;

int __real_usb_out_active(void);
const usb_out_status_t *__real_usb_out_status(void);
int __real_usb_out_start(int supply, uint32_t budget_ma);
void __real_usb_out_stop(void);
int __real_usb_out_poll(void);
int __real_usb_out_set_format(uint32_t rate, uint32_t bits);
void __real_usb_out_stream_start(void);
void __real_usb_out_stream_stop(void);
void __real_usb_out_release(void);
int __real_usb_out_streaming(void);
void __real_usb_out_pause(int on);
int __real_usb_out_set_volume(int db);
void eq_page(int a, int i);          /* ui/eq_page.c */

static const usbout_api_t k_usbout OVL_API(usbout) = {
    __real_usb_out_active, __real_usb_out_status, __real_usb_out_start, __real_usb_out_stop,
    __real_usb_out_poll, __real_usb_out_set_format, __real_usb_out_stream_start,
    __real_usb_out_stream_stop, __real_usb_out_release, __real_usb_out_streaming, __real_usb_out_pause,
    __real_usb_out_set_volume, eq_page,
};
OVL_HEADER(usbout, OVL_USBOUT, &k_usbout);

static usb_out_status_t s_out_off;   /* what usb_out_status() says with the host's code not in */

int __wrap_usb_out_active(void);
void __wrap_usb_out_stop(void);

/* Before another overlay takes the window: host mode off and the music back to the jack, as
 * startup/ap_ui.c usb_out_off() does before a USB device mode. (usb_out_tick starts it again.)
 * The gates by their own names: ld's cross-reference check does not follow --wrap for a call
 * from the object that defines the __wrap_ symbol (the call itself does go to the gate). */
static void usbout_stop(void)
{
    if (__wrap_usb_out_active()) {
        __wrap_usb_out_stop();
        audio_set_output(0);
    }
}

int __wrap_usb_out_start(int supply, uint32_t budget_ma)   /* startup/ap_ui.c usb_out_tick */
{
    static int s_told;
    int r = GATE(ovl_get, OVL_USBOUT, usbout_api_t, -1, start(supply, budget_ma));

    if (!ovl_if(OVL_USBOUT) && !s_told) {   /* (it asks every pass while the setting is on) */
        s_told = 1;
        refused(OVL_USBOUT);
    }
    return r;
}

int __wrap_usb_out_active(void)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, 0, active());
}

const usb_out_status_t *__wrap_usb_out_status(void)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, (const usb_out_status_t *)&s_out_off, status());
}

void __wrap_usb_out_stop(void)
{
    GATE_V(ovl_if, OVL_USBOUT, usbout_api_t, stop());
}

int __wrap_usb_out_poll(void)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, (int)USB_OUT_OFF, poll());
}

int __wrap_usb_out_set_format(uint32_t rate, uint32_t bits)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, -1, set_format(rate, bits));
}

void __wrap_usb_out_stream_start(void)
{
    GATE_V(ovl_if, OVL_USBOUT, usbout_api_t, stream_start());
}

void __wrap_usb_out_stream_stop(void)
{
    GATE_V(ovl_if, OVL_USBOUT, usbout_api_t, stream_stop());
}

void __wrap_usb_out_release(void)
{
    GATE_V(ovl_if, OVL_USBOUT, usbout_api_t, release());
}

int __wrap_usb_out_streaming(void)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, 0, streaming());
}

void __wrap_usb_out_pause(int on)
{
    GATE_V(ovl_if, OVL_USBOUT, usbout_api_t, pause(on));
}

int __wrap_usb_out_set_volume(int db)
{
    return GATE(ovl_if, OVL_USBOUT, usbout_api_t, -1, set_volume(db));
}

/* The Custom EQ editor (ui/screens.c pg_eq, ui/eq_page.c) is in the usbout overlay: USB-C earphones
 * keep it in the window while they are on, so the editor never evicts them (any other overlay would,
 * at every main-loop pass). Refused (damaged: ovl.c logs why): the page stays blank; BACK held leaves it. */
void ap_eq(int a, int i)             /* the page's act; its draw with a = -1; the Headphone EQ's files
                                      * with a = EQ_HP_* (ui/eq_page.c eq_file) */
{
    int n;

    if (a == -1)                           /* (its layout first: lay shares the window with usbout) */
        lay_screen_els(LS_EQ, &n);
    GATE_V(ovl_get, OVL_USBOUT, usbout_api_t, eq(a, i));
}

/* ---- dev: the Developer tests (Settings > Developer, ui/screens.c) ------------------------------ */

enum { DEV_DAC_TEST, DEV_USB_CONSOLE, DEV_USB_PROBE, DEV_USB_DETECT, DEV_BT_LISTEN, DEV_TE_PROBE, DEV_HIFI_PROBE,
       DEV_SELFTEST };

void dac_test_run(void), usb_console_run(void), usb_probe_menu(void), usb_detect_test(void),
     bt_listen_test(void), te_probe_test(void);   /* startup/ap_ui.c */
void hifi_probe_test(void);                       /* audio/hifi_probe.c */
void selftest_run(void);                          /* services/selftest.c */

/* (the SD card test is the viz overlay's: ap_sd_test below, room this window no longer has) */
static void (*const k_dev[])(void) OVL_API(dev) = {
    [DEV_DAC_TEST] = dac_test_run, [DEV_USB_CONSOLE] = usb_console_run, [DEV_USB_PROBE] = usb_probe_menu,
    [DEV_USB_DETECT] = usb_detect_test, [DEV_BT_LISTEN] = bt_listen_test, [DEV_TE_PROBE] = te_probe_test,
    [DEV_HIFI_PROBE] = hifi_probe_test, [DEV_SELFTEST] = selftest_run,
};
OVL_HEADER(dev, OVL_DEV, k_dev);

static void dev_run(unsigned n)
{
    if (!ovl_get(OVL_DEV)) {
        refused(OVL_DEV);
        return;
    }
    ovl_run(OVL_DEV, n);
}

void ap_dac_test(void) { dev_run(DEV_DAC_TEST); }
void ap_usb_console(void) { dev_run(DEV_USB_CONSOLE); }
void ap_usb_probe(void) { dev_run(DEV_USB_PROBE); }
void ap_usb_detect(void) { dev_run(DEV_USB_DETECT); }
void ap_bt_listen(void) { dev_run(DEV_BT_LISTEN); }
void ap_te_probe(void) { dev_run(DEV_TE_PROBE); }
void ap_hifi_probe(void) { dev_run(DEV_HIFI_PROBE); }
void ap_self_test(void) { dev_run(DEV_SELFTEST); }

/* ---- prg: the program loader (services/programs.c, docs/PROGRAMS.md), in the phase window ------ */

void programs_run(void);
static void (*const k_prg[])(void) OVL_API(prg) = { programs_run };
OVL_HEADER(prg, OVL_PRG, k_prg);

void ap_programs(void)               /* Settings > System > Programs */
{
    if (!ovl_get(OVL_PRG)) {
        refused(OVL_PRG);
        return;
    }
    ovl_run(OVL_PRG, 0);
}

/* ---- fsw: the file-system writer's cold half (services/fs_write_ext.c), its own window ------ */

int fsx_create(vol_t *v, const char *leaf, size_t n, uint8_t attr, uint32_t clus);
int fsx_grow(struct fs_file *f);
int fsx_close(struct fs_file *f);
int fsx_open(struct fs_file *f, int append);
int fsx_path(int op, const char *a, const char *b, fs_stat_t *st);
int fsx_clean(vol_t *v);

static const fsx_api_t k_fsw OVL_API(fsw) = {
    fsx_create, fsx_grow, fsx_close, fsx_open, fsx_path, fsx_clean,
};
OVL_HEADER(fsw, OVL_FSW, &k_fsw);

/* services/fs_target.c: the writer's entry points, NULL when the overlay was refused (then exFAT
 * stays read-only and FAT takes 8.3 names only, as before it existed). No hold: its window
 * is never evicted. */
const fsx_api_t *fsx_api(void)
{
    return ovl_get(OVL_FSW);
}

/* ---- lib: the music library (services/lib.h; the library's own window, never replaced) -------- */

lib_status_t g_lib;                  /* resident: the overlay and the screens read it */

typedef struct {
    void (*boot)(void);
    int (*step)(void);
    void (*volume)(int vol, int ev);
    void (*open)(int playlists);
    int (*home_value)(char *out, int n);
    void (*np)(int what);
    int (*np_fav)(void);
    void (*data_changed)(void);
    int (*entry)(const queue_source_t *src, int i, fs_ref_t *r, int *kind);
} lib_api_t;

static const lib_api_t k_lib OVL_API(lib) = {
    lib_boot, lib_step, lib_vol_event, lib_ui_open, lib_ui_home_value, lib_ui_np, lib_ui_np_fav, lib_data_changed,
    lib_ui_entry,
};
OVL_HEADER(lib, OVL_LIB, &k_lib);

#define LIB_CALL(T, dflt, call) ({ const lib_api_t *a_ = ovl_if(OVL_LIB); a_ ? a_->call : (dflt); })
#define LIB_CALL_V(call) do { const lib_api_t *a_ = ovl_if(OVL_LIB); if (a_) a_->call; } while (0)

int ap_lib_entry(const queue_source_t *src, int i, fs_ref_t *r, int *kind)
{
    return LIB_CALL(int, -1, entry(src, i, r, kind));
}

static void lib_state(void)          /* what the volumes are now, for the library */
{
    for (int v = 0; v < 2; v++) {
        g_lib.mounted[v] = fs_target_type(v) != NULL;
        g_lib.writable[v] = (uint8_t)fs_target_writable(v);
    }
}

void ap_lib_boot(void)
{
    const lib_api_t *a;

    lib_state();
    if ((a = ovl_get(OVL_LIB)) != NULL)
        a->boot();
}

int ap_smart(int op, int vol, const fs_ref_t *heard)
{
    const queue_api_t *a = ovl_if(OVL_LIB) ? ovl_get(OVL_QSAVE) : NULL;
    return a ? a->smart(op, vol, heard) : -2;
}

/* Count only frames actually heard. A nonzero seek base is a continuation
 * of this listen, a new track or repeat starts a fresh counter. */
static void track_listen(int storage_idle)
{
    static uint32_t last, seq, previous, heard;
    static fs_ref_t ref;
    static int counted;
    audio_status_t st;
    uint32_t now = time_ms();

    if (now - last < 200)
        return;
    last = now;
    audio_status(&st);
    if (!st.seq || !st.track.rate || st.err)
        return;
    if (st.seq != seq) {
        if (!st.track.base || ref.clus != st.track.ref.clus || ref.vol != st.track.ref.vol)
            heard = counted = 0;
        previous = st.track.base;
        seq = st.seq;
        ref = st.track.ref;
    }
    if (counted)
        return;
    if (st.frames > previous)
        heard += st.frames - previous;
    previous = st.frames;
    if ((heard >= 10u * st.track.rate || (st.track.frames && heard >= st.track.frames / 2u)) &&
        storage_idle && audio_write_ok() && g_lib.mounted[ref.vol] && g_lib.writable[0]) {
        counted = 1;
        ap_smart(SMART_HEARD, ref.vol, &ref);
    }
}

void ap_lib_poll(void)
{
    if (!g_gothic_motion && ovl_if(OVL_LIB))
        track_listen(!LIB_CALL(int, 1, step()));
}

void ap_lib_volume(int vol, int ev)
{
    lib_state();
    LIB_CALL_V(volume(vol, ev));
}

void ap_lib_open(int playlists)
{
    const lib_api_t *a = ovl_get(OVL_LIB);

    if (!a)
        refused(OVL_LIB);
    else
        a->open(playlists);
}

int ap_lib_home_value(char *out, int n)
{
    out[0] = 0;
    return LIB_CALL(int, 0, home_value(out, n));
}

void ap_lib_np(int what)
{
    const lib_api_t *a = ovl_get(OVL_LIB);

    if (!a)
        refused(OVL_LIB);
    else
        a->np(what);
}

int ap_lib_np_fav(void)
{
    return LIB_CALL(int, 0, np_fav());
}

void ap_lib_data_changed(void)
{
    LIB_CALL_V(data_changed());
}

/* ---- lwalk, lbuild: the library job's walk and build, by turns in the phase window (lib_job.c's
 * gate loads the one its job is in; nothing resident calls them) ---- */

static const lib_phase_api_t k_lwalk OVL_API(lwalk) = { scan_start, scan_step, scan_abort, NULL };
OVL_HEADER(lwalk, OVL_LWALK, &k_lwalk);
static const lib_phase_api_t k_lbuild OVL_API(lbuild) = { build_start, build_step, build_abort, build_forget };
OVL_HEADER(lbuild, OVL_LBUILD, &k_lbuild);

/* ---- libtag: the library's extended tag reader, in the modes' window (lib_tags.c) ------------- */

typedef int (*libtag_read_t)(uint32_t (*rd)(void *, uint32_t, void *, uint32_t), void *u, uint32_t size, int kind,
                             void *out);
int tags_read_ext(uint32_t (*rd)(void *, uint32_t, void *, uint32_t), void *u, uint32_t size, int kind, void *out);
static const libtag_read_t k_libtag OVL_API(libtag) = tags_read_ext;
OVL_HEADER(libtag, OVL_LIBTAG, &k_libtag);

/* The window is the USB-C earphones' while they are on: the walk then reads the basic tags. */
int ap_lib_tags_ok(void)
{
    const char *why = ovl_why(OVL_LIBTAG);

    return !(ovl_current() == OVL_USBOUT && __wrap_usb_out_active()) && (!why || why[0] == 'b');   /* ("busy") */
}

/* The library's walk (services/lib_scan.c): a file's tags, album artist, genre, disc, year and
 * duration too; -2 when the window cannot be had now (the walk falls back, reads it again later). */
int ap_lib_tags(uint32_t (*rd)(void *, uint32_t, void *, uint32_t), void *u, uint32_t size, int kind, void *out)
{
    const libtag_read_t *a;
    int r;

    if (!ap_lib_tags_ok() || !(a = ovl_get(OVL_LIBTAG)))
        return -2;
    ovl_hold(1);
    r = (*a)(rd, u, size, kind, out);
    ovl_hold(-1);
    return r;
}

/* ---- npx: Now Playing's Lyrics and Up Next views (ui/np_extra.h), in the modes' window -------- */

void npx_draw(int v);
void npx_tick(void);
int npx_splash(void);
static const npx_api_t k_npx OVL_API(npx) = { npx_draw, npx_tick, npx_splash, rg_read };
OVL_HEADER(npx, OVL_NPX, &k_npx);
static const queue_api_t k_qsave OVL_API(qsave) = {
    .snapshot = npx_queue, .mode = q_mode, .open = q_player, .walk = q_walk, .insert = q_insert, .smart = smart_step,
    .mp4 = mp4_info,
};
OVL_HEADER(qsave, OVL_QSAVE, &k_qsave);

typedef struct {
    void (*draw)(int);
    void (*tick)(int);
    int (*tabs)(int, int);
    int (*np)(int);
} stage_api_t;
static const stage_api_t k_stage OVL_API(stage) = { viz_draw, viz_tick, gothic_tabs, lay_np };
OVL_HEADER(stage, OVL_STAGE, &k_stage);

void nav_grid_draw(void), idle_draw(void), bsi_media_read(void);
typedef struct {
    void (*media)(void);
    void (*grid)(void);
    int (*theme_scan)(char (*names)[THEME_NAME_MAX], int max);    /* theme/theme_store.c */
    int (*theme_load)(int i, const char *name, theme_t *out);
    int (*gilb_move)(int vol);                                    /* services/gilb_move.c */
    int (*cpuclk_log)(void);                                      /* services/cpuclk.c: the self-test's log */
    void (*sd_test)(void);                                        /* services/sd_selftest.c */
    void (*clock)(void);                                          /* services/clock_set.c: the time of day */
    void (*idle)(void);                                           /* ui/idle.c: the idle screen */
} viz_api_t;
int gilb_move(int vol), cpuclk_log_selftest(void);
void sd_selftest(void);
static const viz_api_t k_viz OVL_API(viz) = { bsi_media_read, nav_grid_draw, theme_store_scan, theme_store_load,
                                              gilb_move, cpuclk_log_selftest,
                                              sd_selftest, npx_clock, idle_draw };

/* Settings > Developer > SD card test: here rather than with the other tests (the dev overlay is full);
 * it runs to its end inside the call, as they do. */
void ap_sd_test(void)
{
    if (!ovl_get(OVL_VIZ)) {
        refused(OVL_VIZ);
        return;
    }
    GATE_V(ovl_get, OVL_VIZ, viz_api_t, sd_test());
}

static int npx_ok(void);

/* The themes (theme/theme.c): the built-in table, the folder's files and their parser are this
 * overlay's. Not while USB-C earphones hold the window (the theme stays as it is). */
int ap_theme_scan(char (*names)[THEME_NAME_MAX], int max)
{
    return npx_ok() ? GATE(ovl_get, OVL_VIZ, viz_api_t, -1, theme_scan(names, max)) : -1;
}

/* RECHORD/ and RECHORD.CFG under the firmware's new name, GILB (services/gilb_move.c). */

int ap_cpuclk_log(void)
{
    return npx_ok() ? GATE(ovl_get, OVL_VIZ, viz_api_t, -1, cpuclk_log()) : -1;
}

int ap_gilb_move(int vol)
{
    return npx_ok() ? GATE(ovl_get, OVL_VIZ, viz_api_t, -1, gilb_move(vol)) : -1;
}

int ap_theme_load(int i, const char *name, theme_t *out)
{
    return npx_ok() ? GATE(ovl_get, OVL_VIZ, viz_api_t, -1, theme_load(i, name, out)) : -1;
}

/* Library > Albums' cover grid (ui/nav.c PK_GRID), drawn in this overlay: 0 = draw it as a list. */
int ap_grid_draw(void)
{
    if (!npx_ok())
        return 0;
    GATE_V(ovl_get, OVL_VIZ, viz_api_t, grid());
    return ovl_current() == OVL_VIZ;
}
OVL_HEADER(viz, OVL_VIZ, &k_viz);

/* ---- lay: layouts (ui/layout.c, docs/LAYOUTS.md), in the modes' window ---------------------------- */

typedef struct {
    unsigned (*year)(void);
    int (*scan)(char (*names)[LAY_NAME], int max);
    int (*load)(void);
    int (*cfg)(void);                    /* services/config.c config_load */
    int (*screen)(int id);
    int (*look)(void);                   /* services/config.c config_look_file (GILB/LOOK.TXT) */
} lay_api_t;
unsigned retro_year(void);
static const lay_api_t k_lay OVL_API(lay) = { retro_year, lay_scan, lay_load, config_load, lay_screen, config_look_file };
OVL_HEADER(lay, OVL_LAY, &k_lay);

/* Only while mounting Internal, before playback or after USB disk mode. */
void bsi_media_scan(void)
{
    if (npx_ok())
        GATE_V(ovl_get, OVL_VIZ, viz_api_t, media());
}

int ap_lay_np(int band)
{
    if ((g_lay_key < 0 || !g_lay_n) && !ap_lay_load())
        return 0;
    /* Like the tab renderer, this runs in the phase window. Holding the
     * modes window here would prevent a custom year field from loading
     * the tag reader. ap_layout_year keeps USB host ownership intact. */
    const stage_api_t *a = ovl_get(OVL_STAGE);
    return a ? a->np(band) : 0;
}

unsigned ap_layout_year(void)
{
    return npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, 0, year()) : 0;
}

/* The Look's layout parsed (ui/nav.c, before a list: the lists are drawn from it by main memory's code).
 * Not while the window is busy (a mode's code runs in it): the lists keep the layout they have. */
int ap_lay_load(void)
{
    return npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, 0, load()) : 0;
}

/* layb: built-in layouts and infrequently visited screens. These
 * synchronous handlers share the tabs' phase window so they cannot evict
 * USB-C audio in the mode window. Only copied row data survives the call. */
extern const char k_lay_modern[];
void diag_row(int i, row_t *r), batt_row(int i, row_t *r);
#ifndef RECHORD_SIM  /* sim_hw.c supplies its own static Bluetooth page. */
void bt_row(int i, row_t *r), bt_act(int a, int i);
#endif
typedef struct {
    const char *modern;
    void (*full)(int);
    void (*tick)(void);
    int (*format)(char *text, unsigned long cap);
    void (*diag)(int i, row_t *r);
    void (*battery)(int i, row_t *r);
    void (*bt_row)(int i, row_t *r);
    void (*bt_act)(int a, int i);
} layb_api_t;
static const layb_api_t k_layb OVL_API(layb) = {
    k_lay_modern, stage_draw, stage_tick, config_format, diag_row, batt_row,
#ifndef RECHORD_SIM
    bt_row, bt_act,
#endif
};
OVL_HEADER(layb, OVL_LAYB, &k_layb);

void ap_diag_row(int i, row_t *r)
{
    const layb_api_t *a = ovl_get(OVL_LAYB);
    if (a)
        a->diag(i, r);
}

void ap_batt_row(int i, row_t *r)
{
    const layb_api_t *a = ovl_get(OVL_LAYB);
    if (a)
        a->battery(i, r);
}

#ifndef RECHORD_SIM
void ap_bt_row(int i, row_t *r)
{
    const layb_api_t *a = ovl_get(OVL_LAYB);
    if (a)
        a->bt_row(i, r);
}

void ap_bt_act(int act, int i)
{
    const layb_api_t *a = ovl_get(OVL_LAYB);
    if (a)
        a->bt_act(act, i);
    else
        refused(OVL_LAYB);
}
#endif

const char *ap_lay_builtin(void)
{
    const layb_api_t *a = (const layb_api_t *)ovl_get(OVL_LAYB);

    return a ? a->modern : NULL;
}

static void open_tab(int tab)
{
    extern const page_t pg_set;

    nav_home();
    switch (tab) {
    case GOTHIC_HOME:      g_idle = 1; break;
    case GOTHIC_PLAYER:    nav_push(&pg_np, 0); break;
    case GOTHIC_LIBRARY:   ap_lib_open(0); break;
    case GOTHIC_PLAYLISTS: ap_lib_open(1); break;
    case GOTHIC_SETTINGS:  nav_push(&pg_set, 0); break;  /* G_ROOT */
    }
}

void ap_gothic_tabs(int operation, int tab)
{
    const stage_api_t *a = ovl_get(OVL_STAGE);

    if (a) {
        int requested = a->tabs(operation, tab);
        if (requested)
            open_tab(requested);
    } else
        g_gothic_motion = 0;
}

int ap_config_format(char *text, unsigned long cap)
{
    const layb_api_t *a = ovl_get(OVL_LAYB);

    return a ? a->format(text, cap) : -1;
}

/* A screen's section of the layout (ui/nav.c lay_screen_els: when it is shown). */
int ap_lay_screen(int id)
{
    return npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, 0, screen(id)) : 0;
}

/* GILB/LOOK.TXT applied and deleted (after a USB disk session: GILB's Land's selection). The theme names
 * are listed already (theme_relist, before). */
int ap_config_look(void)
{
    int result = npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, 0, look()) : 0;
    ui_language_load();
    if (g_cfg.portrait != BSI_PORTRAIT) {
        display_rotate(g_cfg.portrait);
        /* SETTINGS.TXT alone may have changed during the USB session. */
        g_lay_key = -1;
        g_lscr_id = 0;
        ap_lay_load();
        frame_invalidate();
        list_reload();
        ui_invalidate_all();
    }
    return result;
}

/* GILB.CFG read (services/config.c: boot, and after a USB disk session). */
int ap_config_load(void)
{
    (void)theme_count();   /* (the theme names: the store's overlay cannot load while lay's runs) */
    int result = npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, -1, cfg()) : -1;
    display_rotate(g_cfg.portrait);
    ui_language_load();
    return result;
}

int ap_lay_scan(char (*names)[LAY_NAME], int max)
{
    return npx_ok() ? GATE(ovl_get, OVL_LAY, lay_api_t, -1, scan(names, max)) : -1;
}

/* Not while USB-C earphones hold the window (loading the views would stop them), as for libtag;
 * not when the overlay was refused ("busy" passes: a moment, not a refusal). */
static int npx_ok(void)
{
    const char *why = ovl_why(OVL_NPX);

    return !(ovl_current() == OVL_USBOUT && __wrap_usb_out_active()) && (!why || why[0] == 'b');
}

static uint8_t s_npv;                /* Now Playing's view (NPV_*): kept across tracks */

void ap_npx_next(void)
{
    /* Lyrics and Up Next need the modes window. Leave active USB audio there. */
    int next = (s_npv + 1) % NPV_COUNT;
    ap_npx_set(next && next < NPV_SPECTRUM && !npx_ok() ? NPV_SPECTRUM : next);
}

void ap_npx_set(int view)
{
    s_npv = (uint8_t)view;
    if (s_npv && s_npv < NPV_SPECTRUM && !npx_ok()) {
        refused(OVL_NPX);            /* "Lyrics: unavailable" (USB-C earphones, or why in the log) */
        s_npv = NPV_COVER;
    }
    ui_invalidate_all();
}

int ap_stage_special(int locked)
{
    int view = locked ? NPV_LOCK : s_npv;
    if (view < NPV_FULL)
        return 0;
    /* nav_draw returns directly so the callbacks stay loaded through flush. */
    GATE_V(ovl_get, OVL_LAYB, layb_api_t, full(view));
    return ovl_if(OVL_LAYB) != NULL;
}

int ap_npx_view(void)                   /* a view is on, and can be had (ui/screens.c np_draw) */
{
    return s_npv >= NPV_SPECTRUM || npx_ok() ? s_npv : 0;
}

int ap_npx_draw(void)
{
    const npx_api_t *a;

    if (!ap_npx_view() || s_npv >= NPV_FULL)
        return 0;
    {                                    /* (parse first: lay shares the window with npx, and built-ins with stage) */
        int n;

        lay_screen_els(s_npv == NPV_LYRICS ? LS_LYRICS : s_npv == NPV_NEXT ? LS_NEXT : LS_SPECTRUM, &n);
    }
    if (s_npv >= NPV_SPECTRUM) {
        GATE_V(ovl_get, OVL_STAGE, stage_api_t, draw(s_npv));
        return ovl_if(OVL_STAGE) != NULL;
    }
    if (!(a = ovl_get(OVL_NPX)))
        return 0;
    ovl_hold(1);
    a->draw(s_npv);
    ovl_hold(-1);
    return 1;
}

/* From the poll: only when the views are in the window already (never a load every pass; out of
 * it, the next second's redraw of the band brings them back). */
/* The boot splash, from the overlay (refused: the panel stays black until the first frame). */
int ap_npx_splash(void)
{
    return GATE(ovl_get, OVL_NPX, npx_api_t, KEY_NONE, splash());
}

/* ReplayGain (audio/audio.h): a queued track's gains, by the overlay's tag reader; none while the
 * window cannot be had (USB-C earphones streaming, a test running). */
void audio_rg_read(const fs_ref_t *ref, int kind, int32_t g[2])
{
    if (npx_ok())
        GATE_V(ovl_get, OVL_NPX, npx_api_t, rg(ref, kind, g));
}

/* The idle screen (ui/idle.c, the viz overlay; its [idle] section parsed first: lay shares the window):
 * 1 when drawn, 0 when the window can't be had (USB-C earphones streaming): Home shows instead. */
int ap_idle_draw(void)
{
    int n;

    if (!npx_ok())
        return 0;
    lay_screen_els(LS_IDLE, &n);
    GATE_V(ovl_get, OVL_VIZ, viz_api_t, idle());
    return ovl_current() == OVL_VIZ;
}

/* The time of day: the clock chip, or Echo Library's TIME.TXT (services/clock_set.c, in the viz overlay:
 * the npx overlay needs its room for Look: Retro's Lyrics and Up Next). */
void ap_npx_clock(void)
{
    if (npx_ok())
        GATE_V(ovl_get, OVL_VIZ, viz_api_t, clock());
}

long ap_npx_queue(int op)
{
    const queue_api_t *fn = ovl_get(OVL_QSAVE);
    return fn ? fn->snapshot(op) : -9L;
}

void ap_npx_tick(void)
{
    if (s_npv == NPV_LYRICS)
        GATE_V(ovl_if, OVL_NPX, npx_api_t, tick());
    else if (s_npv >= NPV_SPECTRUM) {
        /* During an incremental decode give ART several passes in its
         * window. Reload the view to tick its model, never to force a
         * full repaint just because its code was evicted. */
        static uint32_t last;
        uint32_t now = time_ms();
        if (g_art_file && now - last < 100u)
            return;
        last = now;
        if (s_npv == NPV_FULL)
            GATE_V(ovl_get, OVL_LAYB, layb_api_t, tick());
        else
            GATE_V(ovl_get, OVL_STAGE, stage_api_t, tick(s_npv));
    }
}
