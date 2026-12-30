/*
 * screens.c -- the screen tree of DESIGN.md 1.2 on the templates of 2.2 (nav.c, frame.c):
 * Home, Folders and the folder browser, Now Playing (and the USB DAC session on its template),
 * Options, Queue, Track info, Settings with its groups, the choice list, the slider, the
 * questions (cable, power menu, restore defaults) and the viewers (About, Diagnostics, Battery,
 * the USB disk session). Bluetooth's screen is startup/ap_bt.c.
 *
 * The Library's own screens are in the library overlay (ui/lib_ui.c); its Home row, Now Playing's
 * favourite / playlist rows and the Library data setting are here; the EQ's Custom bands are in
 * ui/eq_page.c.
 * Not built yet, so not in the tree (no dead rows): volume limit, sleep timer,
 * Visualizer, Key guide.
 */
#include "ui/words.h"
#include <stdio.h>
#include <string.h>
#include <strings.h>

#include "nav.h"
#include "bsi_brand.h"
#include "gothic_tabs.h"
#include "ui.h"
#include "audio/audio.h"
#include "drivers/board.h"
#include "services/wallclock.h"
#include "drivers/bt_jieli.h"
#include "drivers/clock.h"
#include "drivers/panel_io.h"
#include "drivers/usb_uac.h"
#include "drivers/usb_out.h"
#include "services/config.h"
#include "services/dirlist.h"
#include "services/fs.h"
#include "services/log.h"
#include "services/power.h"
#include "services/queue.h"
#include "services/lib.h"
#include "ui/np_extra.h"
#include "ui/cover_render.h"
#include "ui/layout.h"
#include "player.h"
#include "services/ovl.h"              /* OVL_TEXT: functions in overlays */

/* ap_ui.c */
void ap_later(void (*fn)(void));
int ap_cable(void);
void ap_usb_disk(void), ap_usb_dac(void), ap_mobile_dac(void), ap_dac_test(void), ap_usb_console(void), ap_usb_probe(void);
void ap_self_test(void);              /* startup/ap_ovl.c: services/selftest.c */
void ap_programs(void);               /* startup/ap_ovl.c: services/programs.c */
void ap_usb_detect(void), ap_bt_listen(void), ap_te_probe(void), ap_hifi_probe(void), ap_update(void), ap_power_off(void), ap_screen(int on);
void ap_sd_test(void);
void ap_cable_choice(int c);
const char *ap_keys_text(void);
int ap_diag_count(void);
void ap_diag_row(int i, row_t *r);
void ap_batt_row(int i, row_t *r);
const char *player_source(void);
int player_from_lib(void);
extern const page_t pg_bt;
const char *bt_state_text(bt_state_t st);   /* ap_bt.c */

#define MINUS "\xE2\x88\x92"
#define DOT " \xC2\xB7 "

/* ---- key tables (DESIGN.md 3.2) ---------------------------------------------------------------- */

#define LIST_MOVE { KEY_LIST_UP, IG_DOWN, A_UP, KL_UP }, { KEY_LIST_UP, IG_REPEAT, A_UP, KL_NONE }, \
                  { KEY_LIST_DN, IG_DOWN, A_DOWN, KL_DOWN }, { KEY_LIST_DN, IG_REPEAT, A_DOWN, KL_NONE }
const keydef_t k_list[] = {
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_VERB }, { KEY_SELECT, IG_HOLD, A_OPEN_HOLD, KL_VERB },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING }, { KEY_MENU, IG_HOLD, A_OPTIONS, KL_OPTIONS },
    { KEY_BACK, IG_TAP, A_BACK, KL_BACK }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
static const keydef_t k_menu[] = {       /* lists that are not music (Settings and its pages): PLAY held =
                                          * Now Playing (user request 2026-10-18; DEFAULT when nothing plays) */
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_VERB }, { KEY_SELECT, IG_HOLD, A_GO_NP, KL_VERB },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING }, { KEY_MENU, IG_HOLD, A_OPTIONS, KL_OPTIONS },
    { KEY_BACK, IG_TAP, A_BACK, KL_BACK }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
static const keydef_t k_home[] = {
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_VERB }, { KEY_SELECT, IG_HOLD, A_GO_NP, KL_VERB },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING }, { KEY_MENU, IG_HOLD, A_OPTIONS, KL_OPTIONS },
    { 0 }
};
const keydef_t k_opts[] = {
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_CHOOSE },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING }, { KEY_MENU, IG_HOLD, A_CLOSE, KL_CLOSE },
    { KEY_BACK, IG_TAP, A_CLOSE, KL_CLOSE }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
static const keydef_t k_choice[] = {
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_CHOOSE },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING },
    { KEY_BACK, IG_TAP, A_CANCEL, KL_BACK }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
const keydef_t k_question[] = {
    LIST_MOVE,
    { KEY_SELECT, IG_TAP, A_OPEN, KL_CHOOSE },
    { KEY_BACK, IG_TAP, A_SAFE, KL_VERB },
    { 0 }
};
static const keydef_t k_np[] = {
    { KEY_VOL_UP, IG_DOWN, A_VOL_UP, KL_VOL_UP }, { KEY_VOL_UP, IG_REPEAT, A_VOL_UP, KL_NONE },
    { KEY_VOL_DN, IG_DOWN, A_VOL_DN, KL_VOL_DOWN }, { KEY_VOL_DN, IG_REPEAT, A_VOL_DN, KL_NONE },
    { KEY_UP, IG_HOLD, A_SEEK, KL_NONE }, { KEY_DOWN, IG_HOLD, A_SEEK, KL_NONE },     /* 2x+hold: seek */
    { KEY_UP, IG_RELEASE, A_SEEK_GO, KL_NONE }, { KEY_DOWN, IG_RELEASE, A_SEEK_GO, KL_NONE },
    { KEY_SELECT, IG_TAP, A_PLAY, KL_VERB }, { KEY_SELECT, IG_HOLD, A_PLAY_HOLD, KL_VERB },
    { KEY_SELECT, IG_END, A_PLAY_END, KL_NONE },
    { KEY_MENU, IG_TAP, A_NP, KL_LIBRARY }, { KEY_MENU, IG_HOLD, A_OPTIONS, KL_OPTIONS },
    { KEY_BACK, IG_TAP, A_VIEW, KL_VIEW }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },   /* (back: MENU) */
    { 0 }
};
static const keydef_t k_dac[] = {
    { KEY_VOL_UP, IG_DOWN, A_VOL_UP, KL_VOL_UP }, { KEY_VOL_UP, IG_REPEAT, A_VOL_UP, KL_NONE },
    { KEY_VOL_DN, IG_DOWN, A_VOL_DN, KL_VOL_DOWN }, { KEY_VOL_DN, IG_REPEAT, A_VOL_DN, KL_NONE },
    { KEY_SELECT, IG_TAP, A_PLAY, KL_PAUSE }, { KEY_SELECT, IG_HOLD, A_PLAY_HOLD, KL_NEXT },
    { KEY_SELECT, IG_END, A_PLAY_END, KL_NONE },
    { KEY_MENU, IG_TAP, A_NOP, KL_NONE },
    { KEY_BACK, IG_TAP, A_END, KL_END }, { KEY_BACK, IG_HOLD, A_END, KL_NONE },
    { 0 }
};
static const keydef_t k_slider[] = {
    { KEY_VOL_UP, IG_DOWN, A_VOL_UP, KL_PLUS }, { KEY_VOL_UP, IG_REPEAT, A_VOL_UP, KL_NONE },
    { KEY_VOL_DN, IG_DOWN, A_VOL_DN, KL_MINUS }, { KEY_VOL_DN, IG_REPEAT, A_VOL_DN, KL_NONE },
    { KEY_SELECT, IG_TAP, A_DONE, KL_DONE }, { KEY_SELECT, IG_HOLD, A_DEFAULT, KL_DEFAULT },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING },
    { KEY_BACK, IG_TAP, A_CANCEL, KL_CANCEL }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
static const keydef_t k_view[] = {          /* paged: VOL turns pages */
    { KEY_LIST_UP, IG_DOWN, A_UP, KL_VERB }, { KEY_LIST_DN, IG_DOWN, A_DOWN, KL_VERB },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING }, { KEY_MENU, IG_HOLD, A_OPTIONS, KL_OPTIONS },
    { KEY_BACK, IG_TAP, A_BACK, KL_BACK }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
static const keydef_t k_session[] = {        /* the USB disk session: storage is the computer's */
    { KEY_BACK, IG_HOLD, A_NOP, KL_END },
    { 0 }
};

/* ---- small helpers ------------------------------------------------------------------------------ */

static void fmt_time(char *o, int cap, uint32_t s)
{
    if (s >= 3600u)
        snprintf(o, (unsigned)cap, "%u:%02u:%02u", (unsigned)(s / 3600u), (unsigned)(s / 60u % 60u), (unsigned)(s % 60u));
    else
        snprintf(o, (unsigned)cap, "%u:%02u", (unsigned)(s / 60u), (unsigned)(s % 60u));
}

static void fmt_db(char *o, int cap, int db)
{
    snprintf(o, (unsigned)cap, db < 0 ? MINUS "%d" : "%d", db < 0 ? -db : db);
}

/* len bytes of src into dst (cap), NUL-terminated. (The libc's printf has no "%.*s".) */
static void cpy(char *dst, int cap, const char *src, int len)
{
    if (len > cap - 1)
        len = cap - 1;
    memcpy(dst, src, (size_t)len);
    dst[len] = 0;
}

/* A file name as a row: the extension dropped (audio), a leading track number apart ("13. Name"). */
static int split_name(const char *name, int audio, char *out, int cap)
{
    const char *p = name, *dot = audio ? strrchr(name, '.') : NULL;
    int num = 0, nd = 0, len;

    while (*p >= '0' && *p <= '9' && nd < 3)
        num = num * 10 + (*p++ - '0'), nd++;
    if (audio && nd && (*p == '.' || *p == ' ' || *p == '-' || *p == '_') && p[1] && p != dot) {
        while (*p == '.' || *p == ' ' || *p == '-' || *p == '_')
            p++;
    } else {
        p = name;
        num = 0;
    }
    len = dot && dot > p ? (int)(dot - p) : (int)strlen(p);
    cpy(out, cap, p, len);
    return num;
}

static int playing_clus(uint32_t *clus)
{
    audio_status_t st;

    audio_status(&st);
    *clus = st.track.ref.clus;
    return st.seq != 0;
}

int np_loaded(void)
{
    uint32_t c;

    return playing_clus(&c);
}

static const char *const k_modes[] = { ui_words.normal, ui_words.shuffle, ui_words.repeat_one, ui_words.repeat_all };

static int mode_icon(void)
{
    switch (queue_mode()) {
    case Q_SHUFFLE:    return ICON_SHUFFLE;
    case Q_REPEAT_ONE: return ICON_REPEAT1;
    case Q_REPEAT_ALL: return ICON_REPEAT;
    default:           return NO_ICON;
    }
}

/* ---- the header (nav_tick, every pass) --------------------------------------------------------- */

extern const page_t pg_dac;

void nav_header(hdr_t *h)
{
    const page_t *p = nav_top();
    const power_battery_t *b = power_battery();
    audio_status_t st;
    int ps = player_get_state();

    audio_status(&st);
    h->icon = p ? p->icon : NO_ICON;
    h->mode_icon = NO_ICON;
    if (p == &pg_np) {
        h->np = 1;
        snprintf(h->title, sizeof h->title, "%u / %u", st.seq ? (unsigned)st.track.index + 1u : 0u,
                 (unsigned)queue_count());
        h->mode_icon = (uint8_t)mode_icon();
        h->play = ps == PLAYER_PLAYING ? 1 : ps == PLAYER_PAUSED ? 2 : 0;   /* (Look: Retro shows it: ui/frame.c) */
    } else if (p) {
        if (p->title_fn)
            p->title_fn(h->title, sizeof h->title);
        else
            snprintf(h->title, sizeof h->title, "%s", p->title ? p->title : "");
        if (st.seq && (ps == PLAYER_PLAYING || ps == PLAYER_PAUSED) && p != g_dac_page) {
            h->play = ps == PLAYER_PLAYING ? 1 : 2;
            fmt_time(h->elapsed, sizeof h->elapsed, (uint32_t)(player_get_position_ms() / 1000));
        }
    }
    if (bt_routed()) {
        memcpy(h->vol, "BT ", 3);
        fmt_db(h->vol + 3, sizeof h->vol - 3, player_get_volume());
    } else {
        fmt_db(h->vol, sizeof h->vol, player_get_volume());
    }
    h->out = bt_state() == BT_CONNECTED ? ICON_BT : audio_output_usb() ? ICON_USBC : ICON_SPEAKER;
    h->lock = (uint8_t)g_locked;
    h->batt = (uint8_t)(b->pct10 / 10u > 100u ? 100u : b->pct10 / 10u);
    h->charging = b->vbus && !b->full;
    wallclock_text(h->clock, sizeof h->clock);
}

/* ---- Home --------------------------------------------------------------------------------------- */

enum { H_NP, H_FOLDERS, H_LIB, H_LISTS, H_QUEUE, H_BT, H_USB, H_SETTINGS, H_N };
extern const page_t pg_vols, pg_queue, pg_set;
enum { G_ROOT, G_PLAYBACK, G_DISPLAY, G_POWER, G_USB, G_SYSTEM, G_DEV };

static int home_ids(uint8_t *ids)
{
    int n = 0, loaded = np_loaded();

    for (int i = 0; i < H_N; i++)
        if (i == H_LISTS ? !strcmp(T->name, THEME_GOTHIC) : ((i != H_NP && i != H_QUEUE) || loaded))
            ids[n++] = (uint8_t)i;
    return n;
}

static int home_count(void)
{
    uint8_t ids[H_N];

    return home_ids(ids);
}

static void np_title(char *o, int cap);

static void home_row(int i, row_t *r)
{
    static const uint8_t icons[H_N] = {
        ICON_PLAY, ICON_FOLDER, ICON_LIBRARY, ICON_NOTE, ICON_QUEUE, ICON_BT, ICON_USB, ICON_GEAR
    };
    static const char *const names[H_N] = {
        ui_words.now_playing, ui_words.folders, ui_words.library, ui_words.playlists, ui_words.queue, "Bluetooth", "USB", ui_words.settings
    };
    uint8_t ids[H_N];
    int id;

    home_ids(ids);
    id = ids[i];
    r->id = (uint16_t)id;
    r->icon = icons[id];
    r->flags = R_CHEV;
    snprintf(r->text, sizeof r->text, "%s", names[id]);
    switch (id) {
    case H_NP:
        np_title(r->value, sizeof r->value);
        break;
    case H_LIB:
        ap_lib_home_value(r->value, sizeof r->value);
        break;
    case H_QUEUE: {
        audio_status_t st;

        audio_status(&st);
        snprintf(r->value, sizeof r->value, "%u / %u", (unsigned)st.track.index + 1u, (unsigned)queue_count());
        break;
    }
    case H_BT:
        if (bt_state() == BT_CONNECTED)
            snprintf(r->value, sizeof r->value, "%s", bt_peer()->name[0] ? bt_peer()->name : ui_words.connected);
        else
            snprintf(r->value, sizeof r->value, "%s", bt_state_text(bt_state()));
        break;
    case H_USB:
        snprintf(r->value, sizeof r->value, "%s", audio_output_usb() ? ui_words.usb_c_earphones : ap_cable() ? ui_words.cable_in :
                 ui_words.no_cable);
        break;
    }
}

static void home_act(int a, int i)
{
    uint8_t ids[H_N];

    if (a != A_OPEN || i >= home_ids(ids))
        return;
    switch (ids[i]) {
    case H_NP:       nav_push(&pg_np, 0); break;
    case H_FOLDERS:  nav_push(&pg_vols, 0); break;
    case H_LIB:      ap_lib_open(0); break;
    case H_LISTS:    ap_lib_open(1); break;
    case H_QUEUE:    nav_push(&pg_queue, 0); break;
    case H_BT:       nav_push(&pg_bt, 0); break;
    case H_USB:      nav_push(&pg_set, G_USB); break;
    case H_SETTINGS: nav_push(&pg_set, G_ROOT); break;
    }
}

static void home_enter(int first)
{
    if (first)
        nav_set_cursor(np_loaded() ? 0 : 0);   /* Now Playing when loaded, else Folders: both row 0 */
}

static const char *home_verb(int i, int hold) { return hold ? (np_loaded() ? "PLAYING" : "") : "OPEN"; }

const page_t pg_home = {
    .name = "home", .kind = PK_LIST, .icon = ICON_HOME, .live = 1, .keys = k_home, .title = BSI_NAME,
    .count = home_count, .row = home_row, .act = home_act, .enter = home_enter, .verb = home_verb,
};

/* ---- Folders: the volumes, then the folder browser ---------------------------------------------- */

static char s_path[256];                  /* the deepest browser level on the stack */
static char s_vols[2][16];
static int s_nvols;
extern const page_t pg_br, pg_br_opts;

static void vols_scan(void)
{
    fs_dirent_t e;
    uint32_t got, total;

    s_nvols = 0;
    for (uint32_t i = 0; i < 2; i++)
        if (fs_list_dir("/", i, &e, 1, &got, &total) == 0 && got)
            snprintf(s_vols[s_nvols++], sizeof s_vols[0], "%s", e.name);
}

static int vols_count(void)
{
    vols_scan();
    return s_nvols < 2 ? s_nvols + 1 : s_nvols;     /* no card: its row greyed */
}

static void vols_row(int i, row_t *r)
{
    int sd = i >= s_nvols || strcmp(s_vols[i], "Internal");

    r->id = (uint16_t)sd;
    r->icon = sd ? ICON_SD : ICON_CHIP;
    r->flags = R_CHEV;
    snprintf(r->text, sizeof r->text, "%s", sd ? ui_words.sd_card : ui_words.internal);
    if (i >= s_nvols) {
        r->flags = R_OFF;
        snprintf(r->value, sizeof r->value, "%s", ui_words.no_card);
    }
}

/* Keep the offset of each open folder across a visit to a child or Now Playing.
 * The navigation stack holds at most 16 levels (nav.c). */
static int s_br_skip[16], s_br_n;
static uint32_t s_br_gen;
static uint8_t s_br_more;
#define BR_SKIP s_br_skip[nav_arg() & 15]

static void br_load(int skip)
{
    int more, n = dirlist_load(s_path, NULL, skip, &more);

    if (n < 0)
        log_printf("browser: list '%s' failed (%d)", s_path, n);
    BR_SKIP = skip;
    s_br_n = n < 0 ? 0 : n;
    s_br_more = n > 0 && more;
    s_br_gen = dirlist_gen();
}

static int br_find(const char *name)
{
    for (;;) {
        for (int i = 0; i < s_br_n; i++)
            if (!strcmp(dirlist_name(i), name))
                return i;
        if (!s_br_more)
            return -1;
        br_load(BR_SKIP + s_br_n);
    }
}

/* Open the browser at path (a folder on a volume) and cursor: each level pushed with its cursor
 * on the next one down. */
static void browse_to(const char *path, int cursor)
{
    const char *p = path + 1, *q;
    int vi;

    q = strchr(p, '/');
    for (vi = 0; vi < s_nvols; vi++)
        if ((int)strlen(s_vols[vi]) == (q ? (int)(q - p) : (int)strlen(p)) && !strncmp(s_vols[vi], p, strlen(s_vols[vi])))
            break;
    if (vi == s_nvols)
        return;
    nav_set_cursor(vi);
    snprintf(s_path, sizeof s_path, "/%s", s_vols[vi]);
    nav_push(&pg_br, 1);
    while (q) {
        char name[FS_NAME_MAX];
        int k;

        p = q + 1;
        q = strchr(p, '/');
        cpy(name, sizeof name, p, q ? (int)(q - p) : (int)strlen(p));
        if ((k = br_find(name)) < 0 || !dirlist_is_dir(k)) {
            br_load(0);
            nav_set_cursor(0);
            return;
        }
        nav_set_cursor(k);
        {
            size_t l = strlen(s_path);

            if (l + strlen(name) + 2 > sizeof s_path)
                return;
            snprintf(s_path + l, sizeof s_path - l, "/%s", name);
        }
        nav_push(&pg_br, nav_arg() + 1);
    }
    if (nav_cursor() == 0 && cursor > 0) {
        while (s_br_more && cursor >= BR_SKIP + s_br_n)
            br_load(BR_SKIP + s_br_n);
        nav_set_cursor(cursor - BR_SKIP);
    }
}

static void vols_enter(int first)
{
    vols_scan();
    if (first && g_cfg.browse[0] == '/' && g_cfg.browse[1]) {
        char path[sizeof g_cfg.browse];         /* br_enter updates g_cfg on each push */

        memcpy(path, g_cfg.browse, sizeof path);
        browse_to(path, g_cfg.cursor);
    }
}

/* PLAY on a track or a folder: Now Playing at once, named from the row (DESIGN 4.1: within 100 ms);
 * the queue and the decoder start after that frame (nav_after()), as tags and format fill in. */
static struct { uint8_t kind, later; uint32_t old_seq; char path[300]; int (*fn)(void); } s_pend;
enum { PEND_FILE = 1, PEND_TREE, PEND_FN };

static void np_pending(const char *name);

static void play_later(int kind, const char *path, const char *name)
{
    audio_status_t st;

    audio_status(&st);
    snprintf(s_pend.path, sizeof s_pend.path, "%s", path);
    s_pend.kind = (uint8_t)kind;
    s_pend.later = 0;
    s_pend.old_seq = st.seq;
    if (nav_find(&pg_np) < 0)
        nav_push(&pg_np, 0);
    else
        nav_pop_to(nav_find(&pg_np) + 1);
    np_pending(name);
}

/* The library's way to play (ui/lib_ui.c): Now Playing named at once, the queue made by fn after
 * the frame, as a folder's is (PLAYER_OK or not). */
OVL_TEXT(lib) void np_play_fn(const char *name, int (*fn)(void))
{
    play_later(PEND_FN, "", name);
    s_pend.fn = fn;
}

static long s_seek_go = -1;                /* a seek to start after the frame (np_act A_SEEK_GO), ms */

void nav_after(void)
{
    int k = s_pend.kind, rc;

    if (s_seek_go >= 0) {                     /* (after the band's frame: key->px stays the band's) */
        if (player_seek(s_seek_go) != PLAYER_OK)
            nav_toast(ICON_WARN, TOAST_WARN, ui_words.seek_failed);
        s_seek_go = -1;
    }

    if (!k)
        return;
    if (!s_pend.later) {                      /* the pass that put Now Playing on the panel ends there; the
                                               * track starts in the next: frame and start in one pass were
                                               * 13 + 90 ms on the device ("worst pass 103 ms on player: draw
                                               * 13, start 90", round 1), 8 + 47 in QEMU on the DMA path */
        s_pend.later = 1;
        return;
    }
    s_pend.kind = 0;
    rc = k == PEND_FILE ? player_open(s_pend.path) : k == PEND_TREE ? player_open_tree(s_pend.path) : s_pend.fn();
    if (rc == PLAYER_OK) {
        if (audio_paused())                   /* else player_play() resumes the old track, not the pick */
            player_stop();                    /* (not player_get_state(): its audio_status() marks the
                                               * old track heard, moving the queue back onto it) */
        rc = player_play();
    }
    if (rc != PLAYER_OK) {
        const char *n = strrchr(s_pend.path, '/');

        log_printf("browser: play '%s' failed (%d)", n ? n + 1 : s_pend.path, rc);
        log_flush("error");
        s_pend.old_seq = 0xFFFFFFFFu;
        if (nav_top() == &pg_np)
            nav_pop();
        nav_toast(ICON_WARN, TOAST_DANGER, rc == PLAYER_ERR_EMPTY ? ui_words.nothing_to_play_here : ui_words.cannot_play_d, rc);
    }
}

static void vols_act(int a, int i)
{
    char path[24];

    if (i >= s_nvols) {
        nav_toast(ICON_SD, TOAST_WARN, ui_words.no_sd_card);
        return;
    }
    snprintf(path, sizeof path, "/%s", s_vols[i]);
    if (a == A_OPEN) {
        snprintf(s_path, sizeof s_path, "%s", path);
        nav_push(&pg_br, 1);
    } else if (a == A_OPEN_HOLD) {
        play_later(PEND_TREE, path, s_vols[i]);
    }
}

static const char *vols_verb(int i, int hold) { return hold ? "PLAY ALL" : "OPEN"; }

const page_t pg_vols = {
    .name = "folders", .kind = PK_LIST, .icon = ICON_FOLDER, .live = 1, .keys = k_list, .title = ui_words.folders,
    .count = vols_count, .row = vols_row, .act = vols_act, .enter = vols_enter, .verb = vols_verb,
};

static int br_count(void) { return s_br_n + (s_br_more || BR_SKIP); }

static void br_row(int i, row_t *r)
{
    uint32_t clus;
    int dir;

    r->id = (uint16_t)i;
    if (i >= s_br_n) {
        r->icon = ICON_FOLDER;
        r->flags = R_CHEV;
        snprintf(r->text, sizeof r->text, s_br_more ? ui_words.more_files_from_d : ui_words.back_to_the_first_files,
                 BR_SKIP + s_br_n + 1);
        return;
    }
    if (s_br_gen != dirlist_gen())
        return;                            /* br_tick reloads any listing replaced by the queue */
    dir = dirlist_is_dir(i);
    r->icon = dir ? ICON_FOLDER : ICON_NOTE;
    r->flags = dir ? R_CHEV : 0;
    r->num = (uint16_t)split_name(dirlist_name(i), !dir, r->text, sizeof r->text);
    if (r->num)
        r->flags |= R_NUM;
    if (!dir && playing_clus(&clus) && dirlist_ref(i)->clus == clus)
        r->flags |= R_PLAYING;
}

static void br_title(char *o, int cap)
{
    const char *s = strrchr(s_path, '/');

    snprintf(o, (unsigned)cap, "%s", nav_arg() == 1 && !strcmp(s_path, "/SD") ? ui_words.sd_card : s ? s + 1 : s_path);
}

/* The playing track's row in this folder, -1. */
static int br_playing(void)
{
    uint32_t clus;

    if (!playing_clus(&clus))
        return -1;
    for (int i = 0; i < s_br_n; i++)
        if (!dirlist_is_dir(i) && dirlist_ref(i)->clus == clus)
            return i;
    return -1;
}

static void br_enter(int first)
{
    int k;

    br_load(first ? 0 : BR_SKIP);
    if ((k = br_playing()) >= 0 && (first || nav_below() != &pg_br))
        nav_set_cursor(k);                /* the library opens at the playing track */
    snprintf(g_cfg.browse, sizeof g_cfg.browse, "%s", s_path);
}

static void br_leave(void)
{
    char *s = strrchr(s_path, '/');

    if (s && s != s_path)
        *s = 0;
}

static void br_sync(void)
{
    if (s_br_gen != dirlist_gen()) {
        br_load(BR_SKIP);
        list_reload();
    }
}

static void br_tick(void)
{
    br_sync();
    if (!strcmp(g_cfg.browse, s_path))
        g_cfg.cursor = (uint16_t)(BR_SKIP + nav_cursor());
}

static int br_join(char *out, int cap, const char *name)
{
    return snprintf(out, (unsigned)cap, "%s/%s", s_path, name) < cap ? 0 : -1;
}

static void br_act(int a, int i)
{
    char full[300];

    br_sync();
    if (i >= s_br_n) {
        if (a == A_OPEN) {
            br_load(s_br_more ? BR_SKIP + s_br_n : 0);
            nav_set_cursor(0);             /* also refreshes the visible rows */
        }
        return;
    }
    if (br_join(full, sizeof full, dirlist_name(i)))
        return;
    if (a == A_OPEN && dirlist_is_dir(i)) {
        if (strlen(full) < sizeof s_path) {
            strcpy(s_path, full);
            nav_push(&pg_br, nav_arg() + 1);
        }
    } else if (a == A_OPEN) {
        play_later(PEND_FILE, full, dirlist_name(i));
    } else if (a == A_OPEN_HOLD && dirlist_is_dir(i)) {
        play_later(PEND_TREE, full, dirlist_name(i));
    } else if (a == A_OPEN_HOLD) {                     /* the folder from its first track */
        for (int k = 0; k < s_br_n; k++)
            if (!dirlist_is_dir(k)) {
                if (!br_join(full, sizeof full, dirlist_name(k)))
                    play_later(PEND_FILE, full, dirlist_name(k));
                break;
            }
    }
}

static const char *br_verb(int i, int hold)
{
    if (i >= s_br_n || s_br_gen != dirlist_gen())
        return hold ? "" : "OPEN";
    return hold ? "PLAY ALL" : dirlist_is_dir(i) ? "OPEN" : "PLAY";
}

const page_t pg_br = {
    .name = "browser", .kind = PK_LIST, .icon = ICON_FOLDER, .keys = k_list, .title_fn = br_title,
    .count = br_count, .row = br_row, .act = br_act, .enter = br_enter, .leave = br_leave, .tick = br_tick,
    .verb = br_verb, .options = &pg_br_opts,
};

/* MENU on Now Playing with nothing under it: the playing track's album in the Library when the queue
 * came from there (issue 2: the folder instead was a surprise), else (or not found) its folder. */
void np_library(void)
{
    const char *src = player_source();

    if (player_from_lib()) {
        ap_lib_np(LIB_NP_ALBUM);
        if (nav_top() != &pg_np)
            return;
    }
    if (!src || src[0] != '/')
        return;
    nav_pop();
    snprintf(g_cfg.browse, sizeof g_cfg.browse, "%s", src);
    g_cfg.cursor = 0;
    nav_push(&pg_vols, 0);
}

/* ---- Now Playing (2.2 N) ------------------------------------------------------------------------ */

static const uint16_t k_hues[8] = {     /* the monogram tile's hues (content, not theme: tools/ui_mockups.py) */
    0x7A7A, 0x2C70, 0xC287, 0x3B78, 0xAA2B, 0x5C65, 0xB3C3, 0x4AF5
};

cover_draw_t g_cover_draw;
np_now_t g_np;                        /* (ui/np_extra.h: the npx overlay's views read it too) */
#define N g_np

/* Now Playing's layout, parsed by the lay overlay (ui/layout.c, docs/LAYOUTS.md); here so the second's
 * redraw finds its rectangles without the overlay. s_lay_on: the cover view on screen came from it. */
lay_el_t g_lay[LAY_MAX];
uint8_t g_lay_n;
char g_lay_str[LAY_STR];
int32_t g_lay_key = -1;
lay_el_t g_lrow[LROW_MAX];
uint8_t g_lrow_n, g_lrow_h = 21;
lay_el_t g_lhdr[LHDR_MAX];
uint8_t g_lhdr_n;
lay_el_t g_lscr[LSCR_MAX];
char g_lscr_str[LSCR_STR];
uint8_t g_lscr_n, g_lscr_id, g_lscr_row = 18;
int32_t g_lscr_key = -1;
static uint8_t s_lay_on;
np_scroll_t g_scroll[3];

/* One pixel per UI tick at most. Never catch up after audio pressure,
 * a dark screen or a transition. Only moving rows need to be flushed. */
void np_scroll_tick(uint32_t now)
{
    static const uint8_t intervals[] = { 60, 40, 25 };
    static uint32_t last;

    if (!g_cfg.scroll_motion || !s_lay_on || now - last < intervals[g_cfg.text_speed] || !audio_write_ok())
        return;
    last = now;
    for (unsigned i = 0; i < 3; i++) {
        np_scroll_t *r = &g_scroll[i];

        if (!r->direction)
            continue;
        if (r->hold) {
            r->hold--;
            continue;
        }
        r->offset += r->direction;
        if (!r->offset || r->offset == r->limit) {
            r->direction = -r->direction;
            r->hold = 25;
        }
        ui_invalidate(r->x, r->y0, r->x + r->width - 1, r->y1);
    }
}

uint16_t lay_color(unsigned c, uint16_t dflt)
{
    const theme_t *t = T;

    if (c == LCOL_PANEL)
        return ui_mix(t->background, t->text, 36);
    return c < sizeof(theme_t) / 2u ? ((const uint16_t *)t)[c] : dflt;
}

/* What changes on the layout's screen: each second its times and progress bars; a pause, its covers'
 * marks (the rows a text's font may reach, generously). */
static void lay_inval(int pause)
{
    for (int i = 0; i < g_lay_n; i++) {
        const lay_el_t *e = &g_lay[i];

        if (pause) {
            if (e->kind == LK_COVER && (e->flags & LG_PAUSE))
                ui_invalidate(e->x + e->w - 22, e->y + e->w - 22, e->x + e->w - 5, e->y + e->w - 5);
        } else if (e->kind == LK_BAR && e->field == LF_PROGRESS) {
            ui_invalidate(e->x - 1, e->y - 2, e->x + e->w, e->y + e->h + 1);
        } else if (e->kind == LK_TEXT && (e->field == LF_ELAPSED || e->field == LF_REMAIN)) {
            ui_invalidate(e->x, e->y - 30, e->x + e->w - 1, e->y + 6);   /* (any font's ink: d28 the tallest) */
        }
    }
}

#define COVER_W 56
uint16_t g_np_cover[COVER_W * COVER_W];
fs_ref_t g_np_cover_hi, g_cover_pending;
#define s_cover g_np_cover

/* The seek (VOL+ 2x+hold forward, VOL- 2x+hold back; DESIGN 2.2 N's Seek band): the target moves
 * 2 s every 100 ms held, 10 s after 2 s; the release goes there. Not part of N: a seek outlives
 * np_load(), and the volume before the presses is kept across them. */
static struct {
    uint8_t on, key;
    int8_t dir;
    uint32_t t0, from, to;           /* the hold's time, the position then, the target (ms) */
} K;
static int s_vol0;                   /* the volume before a VOL multi-press (its first press) */

static void np_title(char *o, int cap)
{
    track_info_t ti;

    player_get_track(&ti);
    split_name(ti.title, !ti.artist[0], o, cap);
}

static void initials(const char *s, char *o)
{
    const char *last = NULL, *p;
    int n = 0;

    for (p = s; *p; p++)
        if ((p == s || p[-1] == ' ') && ((*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') || (*p >= '0' && *p <= '9')))
            last = p;
    for (p = s; *p && !n; p++)
        if ((p == s || p[-1] == ' ') && ((*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') || (*p >= '0' && *p <= '9')))
            o[n++] = (char)(*p >= 'a' && *p <= 'z' ? *p - 32 : *p);
    if (last && n && last != p - 1)
        o[n++] = (char)(*last >= 'a' && *last <= 'z' ? *last - 32 : *last);
    o[n] = 0;
}

OVL_TEXT(qsave) void np_preview(const fs_ref_t *ref, uint32_t ms)
{
    void player_preview_tags(const fs_ref_t *, track_info_t *);
    track_info_t ti;

    N.cover = 0;
    g_cover_pending.size = 0;
    N.pos = ms / 1000u;
    N.clus = ref->clus;
    if (fs_ref_check(ref) != 0) {
        /* Keep the reference for a fresh check on PLAY after SD insertion. */
        strcpy(N.title, ui_words.track_unavailable);
        return;
    }
    player_preview_tags(ref, &ti);
    split_name(ti.title, !ti.artist[0], N.title, sizeof N.title);
    snprintf(N.artist, sizeof N.artist, "%s", ti.artist);
    g_cover_pending = *ref;
}

static void np_load(const audio_status_t *st)
{
    static const char *const codecs[] = { "", "FLAC", "WAV", "MP3", "AIFF", "AAC", "ALAC", "OGG", "OPUS", "WAV",
                                          "AIFF", "WV", "DSD", "APE", "WMA", "WMA", "WMA" };
    track_info_t ti;
    const char *album;
    unsigned h = 0, r = st->track.rate;

    memset(g_scroll, 0, sizeof g_scroll);
    g_cover_pending.size = 0;
    memset(&N, 0, sizeof N);
    N.seq = st->seq;
    if (!st->seq)
        return;
    N.clus = st->track.ref.clus;
    g_cover_pending = st->track.ref;
    player_get_track(&ti);
    split_name(ti.title, !ti.artist[0], N.title, sizeof N.title);
    snprintf(N.artist, sizeof N.artist, "%s", ti.artist);
    snprintf(N.album, sizeof N.album, "%s", ti.album);
    N.dur = ti.duration_ms > 0 ? (uint32_t)(ti.duration_ms / 1000) : 0;
    album = N.album[0] ? N.album : N.title;
    initials(album, N.init);
    for (const char *p = album; *p; p++)
        h += (uint8_t)*p;
    N.hue = (uint8_t)(h % 8u);
    snprintf(N.codec, sizeof N.codec, "%s", st->track.codec < 17u ? codecs[st->track.codec] : "?");
    if (r % 1000u)
        snprintf(N.fmt, sizeof N.fmt, "%u/%u.%u", (unsigned)st->track.bits, r / 1000u, r % 1000u / 100u);
    else
        snprintf(N.fmt, sizeof N.fmt, "%u/%u", (unsigned)st->track.bits, r / 1000u);
    N.hires = st->track.bits > 16u || r > 48000u;
    {   /* the facts line: bit rate (the file's, or the MP3 frame's) and size */
        uint32_t sz = st->track.ref.size, kb = st->track.kbps ? st->track.kbps :
                      N.dur ? (uint32_t)((uint64_t)sz * 8u / 1000u / N.dur) : 0u;

        if (kb)
            snprintf(N.facts, sizeof N.facts, "%u KBPS \xC2\xB7 %u.%u MB", (unsigned)kb, (unsigned)(sz >> 20),
                     (unsigned)((sz & 0xFFFFFu) * 10u >> 20));
        else
            snprintf(N.facts, sizeof N.facts, "%u.%u MB", (unsigned)(sz >> 20), (unsigned)((sz & 0xFFFFFu) * 10u >> 20));
    }
    {
        int nx = queue_next_pos();
        char name[FS_NAME_MAX];

        if (nx >= 0 && queue_ref(nx) && fs_ref_name(queue_ref(nx), name, sizeof name) == 0) {
            int ascii = 1;

            split_name(name, 1, N.next, sizeof N.next);
            for (char *p = N.next; *p; p++) {
                ascii &= (uint8_t)*p < 0x80u;
                if (*p >= 'a' && *p <= 'z')
                    *p = (char)(*p - 32);
            }
            if (!ascii)
                N.next[0] = 0;
        }
    }
}

/* DESIGN 2.2 N, revision 2 (no key bar): the tile 112 px at (6, 24), the text column x 126..312,
 * badges y 108..118, the facts line at baseline 130, the band y 138..169. */
#define BAND_Y (BSI_PORTRAIT ? 270 : 138)
#define ART_X (BSI_PORTRAIT ? 29 : 6)
#define ART_Y (BSI_PORTRAIT ? 36 : 24)
#define ART_S 112
#define TX (BSI_PORTRAIT ? 8 : 126)
#define TW (BSI_PORTRAIT ? 154 : 186)
#define BADGE_Y (BSI_PORTRAIT ? 248 : 108)
#define PAUSE_X (ART_X + ART_S - 22)
#define PAUSE_Y (ART_Y + ART_S - 22)

static void np_inval_band(void)
{
    int y = ap_npx_view() >= NPV_FULL ? DISPLAY_H - 62 : BAND_Y;
    ui_invalidate(0, y, DISPLAY_W - 1, DISPLAY_H - 1);
}

void np_band_off(void)                    /* (the chord took back the VOL press that showed it) */
{
    if (N.band == 1 && nav_top() == &pg_np) {
        N.band = 0;
        np_inval_band();
    }
}

static int head_x(void)
{
    return N.dur ? 8 + (int)((DISPLAY_W - 16u) * (N.pos < N.dur ? N.pos : N.dur) / N.dur) : 8;
}

static void np_pending(const char *name)
{
    g_cover_pending.size = 0;
    memset(&N, 0, sizeof N);
    N.seq = 0xFFFFFFFFu;                  /* (not a track yet: np_poll() takes the new one when it comes) */
    split_name(name, 1, N.title, sizeof N.title);
    initials(N.title, N.init);
    ui_invalidate(0, BODY_Y, DISPLAY_W - 1, DISPLAY_H - 1);
}

/* The seek's target after `held` ms of the hold: 2 s at once and every 100 ms, 10 s a step after
 * 2 s; within the track (to 1 s before its end). Stock MINIV390 also moves only the shown time while
 * the key is held and seeks once at the release (seg27 0x307e15e/0x307e21c, the release 0x307e2aa ->
 * 0x03088390: mailbox ch 1 cmd 0xB DECODE_SEEK, ms), in flat 8 s steps a repeat (~80 ms, mov r1,#8000
 * at 0x307e19a); here finer first, faster later (the user's ask). */
static uint32_t seek_target(uint32_t held)
{
    uint32_t d = held < 2000u ? 2000u * (1u + held / 100u) : 40000u + 10000u * (1u + (held - 2000u) / 100u);
    int64_t to = (int64_t)K.from + (K.dir > 0 ? (int64_t)d : -(int64_t)d);
    int64_t end = N.dur ? (int64_t)N.dur * 1000 - 1000 : to;

    if (to > end)
        to = end;
    return to < 0 ? 0u : (uint32_t)to;
}

/* DESIGN 2.2 N, Seek: the target marker (3 x 12) and the fill in accent, the target time (M13), the
 * delta centred, the total on the right. */
static void seek_band(void)
{
    const theme_t *t = T;
    char a[12], d[16];
    uint32_t to = K.to / 1000u, from = K.from / 1000u, dd = to > from ? to - from : from - to;
    int x = N.dur ? 8 + (int)((DISPLAY_W - 16u) * (to < N.dur ? to : N.dur) / N.dur) : 8;

    ui_fill(8, BAND_Y + 4, DISPLAY_W - 16, 4, t->bar_track);
    ui_fill(8, BAND_Y + 4, x - 8, 4, t->accent);
    ui_fill(x - 1, BAND_Y, 3, 12, t->accent);
    fmt_time(a, sizeof a, to);
    ui_text(&font_m13, 8, BAND_Y + 25, 62, 0, a, t->text, BAND_Y + 12, DISPLAY_H - 1);
    memcpy(d, to >= from ? "+" : MINUS, to >= from ? 2 : 4);
    fmt_time(d + strlen(d), (int)(sizeof d - strlen(d)), dd);
    ui_text(&font_b13, BSI_PORTRAIT ? 53 : 72, BAND_Y + 25, BSI_PORTRAIT ? 64 : 156, 1, d, t->accent, BAND_Y + 12, DISPLAY_H - 1);
    if (N.dur) {
        fmt_time(a, sizeof a, N.dur);
        ui_text(&font_b13, DISPLAY_W - 88, BAND_Y + 25, 80, 2, a, t->text_dim, BAND_Y + 12, DISPLAY_H - 1);
    }
}

void np_seek_cancel(void)
{
    s_seek_go = -1;
    if (K.on) {
        K.on = 0;
        log_printf("ui: seek cancelled");
        if (N.band == 2) {
            N.band = 0;
            if (nav_top() == &pg_np)
                np_inval_band();
        }
    }
}

static void np_poll(void)
{
    audio_status_t st;
    int paused = player_get_state() == PLAYER_PAUSED;
    uint32_t pos;

    audio_status(&st);
    if (st.seq != N.seq && !(N.seq == 0xFFFFFFFFu && (s_pend.kind || st.seq == s_pend.old_seq))) {
        if (N.seq && N.seq != 0xFFFFFFFFu && st.seq && st.track.ref.clus == N.clus) {
            N.seq = st.seq;                   /* the same file again (a seek): nothing to redraw */
        } else {
            uint8_t band = N.band;
            uint32_t until = N.until;

            np_load(&st);
            N.band = band;                    /* (the volume band stays its 1.5 s) */
            N.until = until;
            ui_invalidate_all();
        }
    }
    if (K.on) {                               /* the seek's target follows the time held */
        if (!input_held_ms(K.key)) {          /* (its release never came: another key took the ladder) */
            const input_event_t *e = g_ev;

            g_ev = NULL;
            np_act(A_SEEK_GO, 0);
            g_ev = e;
        } else {
            uint32_t to = seek_target(time_ms() - K.t0);

            if (to != K.to) {
                K.to = to;
                np_inval_band();
            }
        }
    }
    if (paused != N.paused) {
        N.paused = (uint8_t)paused;
        if (ap_npx_view() >= NPV_FULL)
            np_inval_band();
        else if (s_lay_on)
            lay_inval(1);
        else
            ui_invalidate(PAUSE_X, PAUSE_Y, PAUSE_X + 17, PAUSE_Y + 17);
    }
    if (N.band == 1 && (int32_t)(time_ms() - N.until) >= 0) {
        N.band = 0;
        np_inval_band();
    }
    pos = s_seek_go >= 0 ? N.pos : (uint32_t)(player_get_position_ms() / 1000);   /* (a seek about to go: its target) */
    if (g_locked) {
        N.pos = pos;
        return;
    }
    ap_npx_tick();
    if (ap_npx_view() >= NPV_FULL) {
        N.pos = pos;
        return;
    }
    if (pos != N.pos) {
        int a = head_x();

        N.pos = pos;
        if (!N.band) {
            int b = head_x();

            if (s_lay_on) {
                lay_inval(0);
            } else {
                ui_invalidate((a < b ? a : b) - 1, BAND_Y + 2, (a > b ? a : b) + 1, BAND_Y + 9);
                ui_invalidate(8, BAND_Y + 11, 70, DISPLAY_H - 1);
                ui_invalidate(DISPLAY_W - 88, BAND_Y + 11, DISPLAY_W - 8, DISPLAY_H - 1);
            }
        }
    }
}

static void cover_band(const display_band_t *b)          /* s_cover at 2x over the tile */
{
    for (int y = b->ya; y <= b->yb; y++) {
        uint16_t *dst = b->band + (y - b->band_y) * DISPLAY_W;

        for (int x = b->cx0; x <= b->cx1; x++) {
            uint16_t p = cover_thumbnail(s_cover, x - ART_X, y - ART_Y, ART_S);

            dst[x] = b->arg ? display_gray(p) : p;
        }
    }
}

static void art(const char *init, int hue, int paused, int cover)
{
    int gothic = !strcmp(T->name, THEME_GOTHIC);
    uint16_t c = gothic ? T->surface : k_hues[hue & 7], dark = ui_mix(c, 0, 90);

    if (cover)
        display_custom(ART_X, ART_Y, ART_X + ART_S - 1, ART_Y + ART_S - 1, cover_band, (uint32_t)gothic, 1);
    else
        for (int k = 0; k < 4; k++)
            ui_fill(ART_X, ART_Y + k * (ART_S / 4), ART_S, ART_S / 4, ui_mix(c, dark, k * 85));
    if (init[0] && !cover) {
        int w = text_width(&font_d28, init, -1);

        ui_text(&font_d28, ART_X + (ART_S - w) / 2, ART_Y + ART_S / 2 + 10, w, 0, init,
                0xFFFF, ART_Y, ART_Y + ART_S - 1);
    }
    if (paused) {
        ui_fill(PAUSE_X, PAUSE_Y, 18, 18, ui_mix(T->background, 0, 77));
        ui_icon(ICON_PAUSE, PAUSE_X + 3, PAUSE_Y + 3, 0xFFFF);
    }
}

static int badge(int x, const char *s, uint16_t bg, uint16_t fg, int outline)
{
    int w = text_width(&font_s8, s, -1) + 6;

    if (outline) {
        ui_frame_rect(x, BADGE_Y, w, 11, bg);
    } else {
        ui_fill(x + 1, BADGE_Y, w - 2, 11, bg);
        ui_fill(x, BADGE_Y + 1, 1, 9, bg);
        ui_fill(x + w - 1, BADGE_Y + 1, 1, 9, bg);
    }
    ui_text(&font_s8, x + 3, BADGE_Y + 9, w - 6, 0, s, fg, BADGE_Y, BADGE_Y + 10);
    return x + w + 4;
}

/* Title (T17, two lines), artist, album at x 114..312. */
static void text_col(const char *title, const char *artist, const char *album)
{
    const theme_t *t = T;
    text_line_t ln[2];
    const font_t *f = &font_t17;
    int n = text_wrap(f, title, -1, TW, 2, ln), yb = (BSI_PORTRAIT ? 130 : 0) + (n == 2 ? 42 : 48);
    char b[100];

    for (int i = 0; i < n; i++) {
        cpy(b, sizeof b, title + ln[i].off, ln[i].len);
        ui_text(f, TX, yb + 20 * i, TW, 0, b, t->text, BODY_Y + 2, BADGE_Y - 1);
    }
    yb = (BSI_PORTRAIT ? 130 : 0) + (n == 2 ? 82 : 70);
    ui_text(&font_b13, TX, yb, TW, 0, artist, t->text, BODY_Y + 2, BADGE_Y - 1);
    ui_text(&font_b13, TX, yb + 18, TW, 0, album, t->text_dim,
            BODY_Y + 2, BADGE_Y - 1);
}

static void vol_band(int db, int bt)
{
    const theme_t *t = T;
    char v[16];
    int width = DISPLAY_W - 100, w = (db + 60) * width / 60;

    w = w < 0 ? 0 : w > width ? width : w;
    ui_icon(bt ? ICON_BT : ICON_SPEAKER, 8, BAND_Y + 9, t->accent);
    ui_fill(26, BAND_Y + 12, width, 6, t->bar_track);
    ui_fill(26, BAND_Y + 12, w, 6, t->bar_fill);
    if (bt) {
        memcpy(v, "BT ", 3);
        fmt_db(v + 3, sizeof v - 3, db);
    } else {
        fmt_db(v, sizeof v - 3, db);
        memcpy(v + strlen(v), " dB", 4);
    }
    ui_text(&font_m13, DISPLAY_W - 70, BAND_Y + 22, 62, 2, v, t->text, BAND_Y, DISPLAY_H - 1);
}

/* Does a pending redraw reach the band's rows? (A view's band from the layout costs an overlay swap:
 * not for the Spectrum's 25 redraws a second of its own box.) */
static int band_dirty(void)
{
    int y0, y1;

    for (int i = 0; i < ui_dirty_band_count(); i++)
        if (ui_dirty_band(i, &y0, &y1) && y1 >= BAND_Y)
            return 1;
    return 0;
}


/* Now Playing: the Look's layout (ui/layout.c, docs/LAYOUTS.md) draws the cover view and, for the
 * views (the npx and viz overlays), the band's rows first: what the layout queues is the UI's own
 * drawing, so the view's overlay may take the window after it. When the layout overlay cannot be had
 * (USB-C earphones hold the window): the tile and the text column by hand, no band. */
static void np_draw(void)
{
    const theme_t *t = T;

    ui_fill(0, BODY_Y, DISPLAY_W, DISPLAY_H - BODY_Y, t->background);
    if (!N.seq) {
        ui_text(&font_b13, 0, 92, DISPLAY_W, 1, ui_words.nothing_playing, t->text_dim, BODY_Y, BAND_Y);
        return;
    }
    if (N.seq != 0xFFFFFFFFu && ap_npx_view()) {
        if (!N.band && band_dirty())
            s_lay_on = (uint8_t)(ap_lay_np(2) > 0);
        if (ap_npx_draw())
            goto band;
    }
    if (ap_lay_np(N.band != 0)) {
        s_lay_on = 1;
        goto band;
    }
    s_lay_on = 0;
    art(N.init, N.hue, N.paused, N.cover & 1);   /* (no overlay: the 56 x 56 one) */
    text_col(N.title, N.seq == 0xFFFFFFFFu ? "" : N.artist, N.seq == 0xFFFFFFFFu ? "" : N.album);
band:
    np_controls();
}

void np_controls(void)
{
    if (N.band == 1)
        vol_band(player_get_volume(), bt_routed());
    else if (N.band == 2)
        seek_band();
}

static void skip_track(int previous, int before_taps)
{
    int rc = previous ? player_prev() : player_next();

    if (rc == PLAYER_ERR_EMPTY) {
        /* The first tap toggled pause before we knew this was a skip. */
        if (before_taps == PLAYER_PLAYING && player_get_state() == PLAYER_PAUSED)
            player_play();
        else if (before_taps == PLAYER_PAUSED && player_get_state() == PLAYER_PLAYING)
            player_pause();
        nav_toast(ICON_QUEUE, TOAST_TEXT, previous ? ui_words.beginning_of_the_queue : ui_words.end_of_the_queue);
    } else if (rc != PLAYER_OK)
        nav_toast(ICON_WARN, TOAST_WARN, ui_words.cannot_play_track);
    else if (player_get_state() == PLAYER_PAUSED)
        player_play();
}

void np_act(int a, int i)
{
    const input_event_t *ev = g_ev;

    if (K.on && ev && ev->key != K.key && a != A_SEEK_GO)
        np_act(A_SEEK_GO, 0);                /* another key: the seek held so far goes first */
    switch (a) {
    case A_VOL_UP:
    case A_VOL_DN: {
        int n = ev && ev->gesture == IG_REPEAT ? ev->steps : 1, v = player_get_volume() + (a == A_VOL_UP ? n : -n);

        /* single presses stay instant; a second press held becomes the seek at its hold (no
         * repeat first), and the seek then takes the presses' steps back (s_vol0) */
        if (K.on || (ev && ev->gesture == IG_REPEAT && ev->taps >= 2))
            break;
        if (!ev || ev->taps <= 1)
            s_vol0 = player_get_volume();

        player_set_volume(v < -90 ? -90 : v > 0 ? 0 : v);
        if (ev && ev->gesture == IG_DOWN && ev->taps == 1 && (ev->key == KEY_VOL_UP || ev->key == KEY_VOL_DN))
            log_printf("ui: %s %d -> %d dB", input_key_name(ev->key), s_vol0, player_get_volume());
        N.band = 1;
        N.until = time_ms() + 1500u;
        if (nav_top() == &pg_np)
            np_inval_band();
        break;
    }
    case A_PLAY:                          /* the first tap at once; 2x / 3x when the window closes */
        if (ev->taps <= 1) {
            int st = player_get_state();

            N.win = (uint8_t)(st + 1);   /* nonzero until IG_END, also remembers the first tap */
            if (st == PLAYER_PLAYING)
                player_pause();
            else
                log_printf("ui: play: %d", player_play());
        }
        break;
    case A_PLAY_END:
        if (ev->taps == 2 || ev->taps == 3)
            skip_track(ev->taps == 3, N.win - 1);
        N.win = 0;
        break;
    case A_PLAY_HOLD:
        if (ev->taps <= 1)
            skip_track(0, -1);
        break;
    case A_SEEK:                              /* VOL 2x (or 3x) + hold */
        if (!ev || ev->taps < 2 || K.on || !np_loaded())
            break;
        if (player_get_volume() != s_vol0) {
            log_printf("ui: volume back to %d dB (the seek's presses)", s_vol0);
            player_set_volume(s_vol0);
            N.band = 0;
        }
        if (!player_seekable()) {
            nav_toast(ICON_WARN, TOAST_WARN, player_get_state() == PLAYER_STOPPED ?
                      ui_words.start_playback_first : ui_words.can_t_seek_in_s, N.codec[0] ? N.codec : ui_words.this_format);
            if (nav_top() == &pg_np)
                np_inval_band();
            break;
        }
        K.on = 1;
        K.key = ev->key;
        K.dir = nav_direction_key(ev->key) == KEY_VOL_UP ? 1 : -1;
        K.t0 = ev->t_ms;
        K.from = (uint32_t)player_get_position_ms();
        K.to = seek_target(0);
        N.band = 2;
        log_printf("ui: seek %s from %u ms", K.dir > 0 ? "forward" : "back", (unsigned)K.from);
        if (nav_top() == &pg_np)
            np_inval_band();
        break;
    case A_SEEK_GO:
        if (!K.on)
            break;
        if (ev && ev->key == K.key && ev->gesture == IG_RELEASE)
            K.to = seek_target(ev->t_ms - K.t0);     /* (the release's own time: exact, screen off too) */
        K.on = 0;
        N.band = 0;
        log_printf("ui: seek to %u ms (%c%u s)", (unsigned)K.to, K.to >= K.from ? '+' : '-',
                   (unsigned)((K.to >= K.from ? K.to - K.from : K.from - K.to) / 1000u));
        s_seek_go = (long)K.to;               /* (nav_after: once the band is gone from the panel) */
        N.pos = K.to / 1000u;
        if (nav_top() == &pg_np)
            np_inval_band();
        break;
    case A_VIEW:
        ap_npx_next();
        break;
    }
}

/* A gapless change can happen with the Player tab out of sight. */
void np_home_track(const audio_status_t *st)
{
    if (st->seq && st->seq != N.seq && !s_pend.kind && !(N.seq == 0xFFFFFFFFu && st->seq == s_pend.old_seq)) {
        np_load(st);
        ui_invalidate_all();
    }
}

static const char *np_verb(int i, int hold)
{
    if (N.win)
        return hold ? "3x PREV" : "2x NEXT";
    return hold ? "NEXT" : player_get_state() == PLAYER_PLAYING ? "PAUSE" : "PLAY";
}

static void np_enter(int first)
{
    audio_status_t st;

    audio_status(&st);
    if (N.seq == 0xFFFFFFFFu && (s_pend.kind || st.seq == s_pend.old_seq))
        return;                           /* (starting: np_pending() has it) */
    /* Returning from Home should not decompress the same cover again. */
    if (!st.seq || N.seq != st.seq || N.clus != st.track.ref.clus)
        np_load(&st);
    N.paused = player_get_state() == PLAYER_PAUSED;
    N.pos = (uint32_t)(player_get_position_ms() / 1000);
}

extern const page_t pg_np_opts;

const page_t pg_np = {
    .name = "player", .kind = PK_CUSTOM, .tab = GOTHIC_PLAYER, .keys = k_np, .act = np_act, .enter = np_enter, .draw = np_draw,
    .tick = np_poll, .verb = np_verb, .options = &pg_np_opts,
};

/* ---- the USB DAC session (Now Playing's template; ap_ui.c runs it) -----------------------------
 * The page lives in the usbdac overlay (core A cleanup item 4, 2026-11-30: ~950 B out of resident code):
 * only usb_dac_session (that overlay) pushes it, and the window stays held for the whole session
 * (usb_uac_run), which pops it before it ends. Resident code never names pg_dac (NOCROSSREFS): it
 * compares with g_dac_page, which the session sets while the page can be on the stack (NULL else). */

usb_uac_status_t g_uac;
int g_uac_mobile;
int g_uac_leave;
const page_t *g_dac_page;
static usb_uac_status_t s_uac_shown;

OVL_TEXT(usbdac) static void dac_lines(char *a, char *b, int cap)
{
    const usb_uac_status_t *u = &g_uac;

    if (!u->configured)
        snprintf(a, (unsigned)cap, "%s", g_uac_mobile ? ui_words.unlock_phone_usb_c : ui_words.waiting_for_the_host);
    else if (!u->bits)
        snprintf(a, (unsigned)cap, ui_words.s_speed_idle, u->high_speed ? ui_words.high : ui_words.full);
    else
        snprintf(a, (unsigned)cap, "PCM %u bit" DOT "%u.%u kHz", (unsigned)u->bits, (unsigned)(u->rate / 1000u),
                 (unsigned)(u->rate % 1000u / 100u));
    if (g_uac_mobile && !u->configured)
        snprintf(b, (unsigned)cap, "%s", ui_words.waiting_up_to_60_s_back);
    else if (u->mute)
        snprintf(b, (unsigned)cap, ui_words.host_muted_late_u, (unsigned)u->underruns);
    else
        snprintf(b, (unsigned)cap, ui_words.host_d_d_db_late_u_lost_u, (int)(u->volume_256db / 256),
                 (int)((u->volume_256db < 0 ? -u->volume_256db : u->volume_256db) % 256 * 10 / 256),
                 (unsigned)u->underruns, (unsigned)(u->dropped + u->missed));
}

OVL_TEXT(usbdac) static void dac_draw(void)
{
    const theme_t *t = T;
    char a[48], b[48], f[12];

    ui_fill(0, BODY_Y, DISPLAY_W, DISPLAY_H - BODY_Y, t->background);
    art("DAC", 3, 0, 0);
    dac_lines(a, b, sizeof a);
    text_col(g_uac_mobile ? ui_words.mobile_dac : ui_words.computer_audio, a, b);
    snprintf(f, sizeof f, "%u/%u", (unsigned)g_uac.bits, (unsigned)(g_uac.rate / 1000u));
    if (g_uac.bits) {
        int hi = g_uac.bits > 16u || g_uac.rate > 48000u;
        int x = badge(TX, "PCM", hi ? t->hires : t->badge_bg, hi ? 0 : t->badge_text, 0);

        x = badge(x, f, hi ? t->hires : t->badge_bg, hi ? t->hires : t->text_dim, 1);
        badge(x, "UAC2", t->divider, t->text_dim, 1);
    }
    vol_band(player_get_volume(), bt_routed());
}

OVL_TEXT(usbdac) static void dac_tick(void)
{
    if (memcmp(&g_uac, &s_uac_shown, sizeof g_uac)) {
        usb_uac_status_t now = g_uac;
        char a[48], b[48], c[48], d[48];

        dac_lines(a, b, sizeof a);
        g_uac = s_uac_shown;              /* (what is on the panel, in the same words) */
        dac_lines(c, d, sizeof c);
        g_uac = now;
        if (strcmp(a, c) || strcmp(b, d))
            ui_invalidate(TX, BODY_Y, 312, BADGE_Y - 1);
        if (g_uac.bits != s_uac_shown.bits || g_uac.rate != s_uac_shown.rate || g_uac.high_speed != s_uac_shown.high_speed)
            ui_invalidate(TX, BADGE_Y, 312, BADGE_Y + 10);
        s_uac_shown = g_uac;
    }
}

OVL_TEXT(usbdac) static void dac_act(int a, int i)
{
    const input_event_t *ev = g_ev;

    switch (a) {
    case A_VOL_UP:
    case A_VOL_DN: {
        int n = ev->gesture == IG_REPEAT ? ev->steps : 1, v = player_get_volume() + (a == A_VOL_UP ? n : -n);

        player_set_volume(v < -90 ? -90 : v > 0 ? 0 : v);
        np_inval_band();
        break;
    }
    case A_PLAY_END:                      /* the host's transport once the taps are counted: one key each */
        usb_uac_key(ev->taps >= 3 ? USB_UAC_PREV : ev->taps == 2 ? USB_UAC_NEXT : USB_UAC_PLAY_PAUSE);
        break;
    case A_PLAY_HOLD:
        usb_uac_key(USB_UAC_NEXT);
        break;
    case A_END:
        g_uac_leave = 1;
        break;
    }
}

OVL_TEXT(usbdac) static void dac_enter(int first)
{
    memset(&s_uac_shown, 0, sizeof s_uac_shown);
}

OVL_RODATA(usbdac) const page_t pg_dac = {
    .name = "usbdac", .kind = PK_CUSTOM, .icon = ICON_DAC, .keys = k_dac, .title = ui_words.usb_dac,
    .act = dac_act, .enter = dac_enter, .draw = dac_draw, .tick = dac_tick,
};

/* ---- Options (MENU hold): the thing's verbs, then the listening rows ---------------------------- */

enum { O_PREV, O_QUEUE, O_INFO, O_FOLDER, O_PLAYF, O_SHUF, O_LOCK, O_MODE, O_LFAV, O_LADD, O_FULL, O_VIZ };
static const uint8_t k_np_o[] = { O_PREV, O_QUEUE, O_INFO, O_FOLDER, O_LFAV, O_LADD, O_LOCK, O_MODE, O_FULL, O_VIZ };
static const uint8_t k_br_o[] = { O_PLAYF, O_SHUF, O_LOCK, O_MODE };
static const uint8_t k_gen_o[] = { O_LOCK, O_MODE };
extern const page_t pg_info;

static const uint8_t *opt_ids(int *n)
{
    const page_t *p = nav_top();

    if (p == &pg_np_opts) {
        *n = sizeof k_np_o;
        return k_np_o;
    }
    if (p == &pg_br_opts) {
        *n = sizeof k_br_o;
        return k_br_o;
    }
    *n = sizeof k_gen_o;
    return k_gen_o;
}

static int opt_count(void)
{
    int n;

    opt_ids(&n);
    return n;
}

static void opt_row(int i, row_t *r)
{
    static const char *const names[] = { ui_words.previous_track, ui_words.queue, ui_words.track_info, ui_words.go_to_folder, ui_words.play_folder,
                                         ui_words.shuffle_folder, ui_words.lock_keys, ui_words.play_mode, ui_words.add_to_favourites,
                                         ui_words.add_to_playlist, ui_words.art_full, ui_words.visuals };
    static const uint8_t icons[] = { ICON_PREV, ICON_QUEUE, ICON_INFO, ICON_FOLDER, ICON_PLAY, ICON_SHUFFLE,
                                     ICON_LOCK, ICON_REPEAT, ICON_CHECK, ICON_QUEUE, ICON_ALBUM, ICON_EQ };
    int n, id = opt_ids(&n)[i];

    r->id = (uint16_t)id;
    r->icon = icons[id];
    snprintf(r->text, sizeof r->text, "%s", id == O_LFAV && ap_lib_np_fav() ? ui_words.remove_from_favourites : names[id]);
    if (id == O_QUEUE || id == O_INFO || id == O_FOLDER || id == O_LADD)
        r->flags = R_CHEV;
    if (id == O_MODE)
        snprintf(r->value, sizeof r->value, "%s", k_modes[queue_mode() % 4]);
    if (id == O_QUEUE)
        snprintf(r->value, sizeof r->value, "%u", (unsigned)queue_count());
}

static void opt_title(char *o, int cap)
{
    char t[96];

    t[0] = 0;
    if (nav_below() == &pg_np)
        np_title(t, sizeof t);
    else if (nav_below() == &pg_br) {
        br_title(t, sizeof t);
    }
    snprintf(o, (unsigned)cap, t[0] ? ui_words.options_s : ui_words.options, t);
}

static void opt_act(int a, int i)
{
    int n, id = opt_ids(&n)[i];
    char full[300];

    if (a != A_OPEN)
        return;
    switch (id) {
    case O_PREV:
        nav_pop();
        skip_track(1, -1);
        break;
    case O_QUEUE:
        nav_push(&pg_queue, 0);
        break;
    case O_INFO:
        nav_push(&pg_info, 0);
        break;
    case O_FOLDER:
        nav_pop_to(1);
        if (player_source() && player_source()[0] == '/') {
            snprintf(g_cfg.browse, sizeof g_cfg.browse, "%s", player_source());
            nav_push(&pg_vols, 0);
        }
        break;
    case O_PLAYF:
    case O_SHUF:
        nav_pop();                        /* (the browser again, its listing reloaded) */
        i = nav_cursor();
        if (i >= s_br_n)
            break;
        if (id == O_SHUF && queue_mode() != Q_SHUFFLE) {
            queue_set_mode(Q_SHUFFLE);
            g_cfg.play = Q_SHUFFLE;
            config_save_later();
        }
        br_join(full, sizeof full, dirlist_is_dir(i) ? dirlist_name(i) : "");
        if (!dirlist_is_dir(i))
            full[strlen(full) - 1] = 0;   /* (the folder itself) */
        play_later(PEND_TREE, full, strrchr(full, '/') ? strrchr(full, '/') + 1 : full);
        break;
    case O_LOCK:
        nav_pop();
        g_locked = 1;
        nav_toast(ICON_LOCK, TOAST_TEXT, ui_words.keys_locked);
        break;
    case O_FULL:
    case O_VIZ:
        nav_pop();
        ap_npx_set(id == O_FULL ? NPV_FULL : NPV_SPECTRUM);
        break;
    case O_MODE:
        nav_toast(mode_icon() == NO_ICON ? ICON_REPEAT : mode_icon(), TOAST_TEXT, ui_words.play_mode_s,
                  k_modes[player_cycle_mode() % 4]);
        list_row_changed(i);
        break;
    case O_LFAV:
    case O_LADD:
        ap_lib_np(id == O_LFAV ? LIB_NP_FAV : LIB_NP_ADDPL);
        break;
    }
}

#define OPTS(nm) { .name = "options", .kind = PK_LIST, .icon = ICON_GEAR, .keys = k_opts, .title_fn = opt_title, \
                   .count = opt_count, .row = opt_row, .act = opt_act }
const page_t pg_np_opts = OPTS(np), pg_br_opts = OPTS(br), pg_opts = OPTS(gen);

/* ---- Queue -------------------------------------------------------------------------------------- */

static void q_title(char *o, int cap)
{
    audio_status_t st;

    audio_status(&st);
    snprintf(o, (unsigned)cap, ui_words.queue_u_u, st.seq ? (unsigned)st.track.index + 1u : 0u, (unsigned)queue_count());
}

static void q_row(int i, row_t *r)
{
    char name[FS_NAME_MAX];
    audio_status_t st;

    audio_status(&st);
    r->id = (uint16_t)i;
    r->num = (uint16_t)(i + 1);
    r->flags = st.seq && (int)st.track.index == i ? R_PLAYING : R_NUM;
    if (queue_ref(i) && fs_ref_name(queue_ref(i), name, sizeof name) == 0)
        split_name(name, 1, r->text, sizeof r->text);
}

static void q_enter(int first)
{
    audio_status_t st;

    audio_status(&st);
    if (first && st.seq)
        nav_set_cursor((int)st.track.index);
}

static void q_act(int a, int i)
{
    if (a == A_OPEN && i < queue_count()) {
        int rc = audio_play(i);

        log_printf("ui: queue: play %d: %d", i, rc);
        if (rc) {
            nav_toast(ICON_WARN, TOAST_DANGER, ui_words.cannot_play_d, rc);
            return;
        }
        if (nav_find(&pg_np) >= 0)
            nav_pop_to(nav_find(&pg_np) + 1);
        else
            nav_push(&pg_np, 0);
    }
}

static const char *q_verb(int i, int hold) { return hold ? "" : "PLAY"; }

const page_t pg_queue = {
    .name = "queue", .kind = PK_LIST, .icon = ICON_QUEUE, .keys = k_list, .title_fn = q_title,
    .count = queue_count, .row = q_row, .act = q_act, .enter = q_enter, .verb = q_verb,
};

/* ---- viewers (2.2 V): label / value lines, VOL turns pages -------------------------------------- */

#define VIEW_LINES 8                      /* DESIGN 2.2 V rev. 2: 8 lines, baselines 36 + 18 i */
#define VIEW_Y 36
static uint32_t s_view_sig[VIEW_LINES];

/* The viewer's lines from the layout's [info]: a line's elements, moved down its pitch (row) a line.
 * The refresh check and the synchronous draw run on separate passes over the rows. */
static row_t s_vr;

static const char *view_words(const lay_el_t *e, char *b, int cap)
{
    return e->field == LF_LABEL ? s_vr.text : e->field == LF_VALUE ? s_vr.value : "";
}

static int view_line_y(int *row)          /* the first line's baseline (its first element's), the pitch */
{
    int n;
    const lay_el_t *e = lay_screen_els(LS_INFO, &n);

    *row = g_lscr_row;
    return n ? e->y : VIEW_Y;
}

static void view_draw(void)
{
    const theme_t *t = T;
    const page_t *p = nav_top();
    int base = nav_arg() * VIEW_LINES, n = p->count(), row;
    lay_ctx_t x = { view_words, 0, 0, 0, NO_ICON, 0, 0 };

    view_line_y(&row);
    ui_fill(0, BODY_Y, DISPLAY_W, DISPLAY_H - BODY_Y, t->background);
    for (int i = 0; i < VIEW_LINES && base + i < n; i++) {
        memset(&s_vr, 0, sizeof s_vr);
        p->row(base + i, &s_vr);
        x.tone = s_vr.flags & R_OFF ? t->warn : t->text;
        lay_screen_draw(LS_INFO, &x, row * i);
    }
}

static void view_tick(void)
{
    static uint32_t last;
    const page_t *p = nav_top();
    int base = nav_arg() * VIEW_LINES, n = p->count();

    if (time_ms() - last < 500u)
        return;
    last = time_ms();
    for (int i = 0; i < VIEW_LINES; i++) {
        uint32_t h = 2166136261u;

        memset(&s_vr, 0, sizeof s_vr);
        if (base + i < n)
            p->row(base + i, &s_vr);
        for (const char *s = s_vr.value; *s; s++)
            h = (h ^ (uint8_t)*s) * 16777619u;
        for (const char *s = s_vr.text; *s; s++)
            h = (h ^ (uint8_t)*s) * 16777619u;
        if (h != s_view_sig[i]) {
            int row, y = view_line_y(&row) + row * i;

            s_view_sig[i] = h;
            ui_invalidate(0, y - 15, DISPLAY_W - 1, y + (BSI_PORTRAIT ? 21 : 4));
        }
    }
}

static void view_enter(int first) { memset(s_view_sig, 0, sizeof s_view_sig); }

static int view_pages(void) { return (nav_top()->count() + VIEW_LINES - 1) / VIEW_LINES; }

static void view_act(int a, int i)
{
    int pg = nav_arg() + (a == A_DOWN ? 1 : a == A_UP ? -1 : 0), n = view_pages();
    const page_t *p = nav_top();

    if (n < 2 || (a != A_UP && a != A_DOWN))
        return;
    pg = (pg + n) % n;
    nav_pop();                            /* (the same viewer again on its new page) */
    nav_push(p, pg);
}

static const char *view_verb(int i, int hold) { return view_pages() > 1 ? (hold ? "" : "PAGE") : ""; }

static void view_title(char *o, int cap, const char *name)
{
    if (view_pages() > 1)
        snprintf(o, (unsigned)cap, "%s  %d / %d", name, nav_arg() + 1, view_pages());
    else
        snprintf(o, (unsigned)cap, "%s", name);
}

#define VIEWER(nm, ttl, ic, cnt, rw) \
    static void nm##_title(char *o, int cap) { view_title(o, cap, ttl); } \
    const page_t pg_##nm = { .name = #nm, .kind = PK_CUSTOM, .icon = ic, .keys = k_view, .title_fn = nm##_title, \
        .count = cnt, .row = rw, .act = view_act, .enter = view_enter, .draw = view_draw, .tick = view_tick, \
        .verb = view_verb }

static void pair(row_t *r, const char *l, const char *v) { snprintf(r->text, sizeof r->text, "%s", l); snprintf(r->value, sizeof r->value, "%s", v); }

/* Track info */
static int info_count(void) { return 7; }
static void info_row(int i, row_t *r)
{
    static const char *const l[] = { ui_words.title, ui_words.artist, ui_words.album, ui_words.file, ui_words.format, ui_words.length, ui_words.queue };
    track_info_t ti;
    audio_status_t st;
    char v[64];

    audio_status(&st);
    player_get_track(&ti);
    v[0] = 0;
    switch (i) {
    case 0: snprintf(v, sizeof v, "%s", N.seq ? N.title : ti.title); break;
    case 1: snprintf(v, sizeof v, "%s", ti.artist[0] ? ti.artist : MINUS); break;
    case 2: snprintf(v, sizeof v, "%s", ti.album[0] ? ti.album : MINUS); break;
    case 3: snprintf(v, sizeof v, "%s", st.track.name); break;
    case 4: snprintf(v, sizeof v, "%s" DOT "%u bit" DOT "%u.%u kHz" DOT "%u ch", N.codec, (unsigned)st.track.bits,
                     (unsigned)(st.track.rate / 1000u), (unsigned)(st.track.rate % 1000u / 100u), (unsigned)st.track.channels); break;
    case 5: fmt_time(v, sizeof v, (uint32_t)(ti.duration_ms / 1000)); break;
    case 6: snprintf(v, sizeof v, "%u / %u", (unsigned)st.track.index + 1u, (unsigned)queue_count()); break;
    }
    pair(r, l[i], v);
}
VIEWER(info, ui_words.track_info, ICON_INFO, info_count, info_row);

/* About */
static int about_count(void) { return 6; }
static void about_row(int i, row_t *r)
{
    char v[48];
    uint32_t s = time_ms() / 1000u;

    switch (i) {
    case 0: pair(r, ui_words.firmware, BSI_NAME " " BSI_VERSION); break;
    case 1: pair(r, ui_words.board, BOARD == BOARD_8G ? "8 GB (HIFIEC)" : "512 MB (MINIV)"); break;
    case 2: pair(r, ui_words.battery, power_battery_text()); break;
    case 3: snprintf(v, sizeof v, ui_words.u_h_02u_min, (unsigned)(s / 3600u), (unsigned)(s / 60u % 60u)); pair(r, ui_words.uptime, v); break;
    case 4: pair(r, ui_words.display, panel_io_path()); break;
    case 5: pair(r, ui_words.built, __DATE__); break;
    }
}
VIEWER(about, ui_words.about, ICON_INFO, about_count, about_row);

/* Battery (RECHO's Debug > Power page) */
static int batt_count(void) { return 6; }
OVL_TEXT(layb) void batt_row(int i, row_t *r)
{
    const power_battery_t *b = power_battery();
    char v[48];

    v[0] = 0;
    switch (i) {
    case 0:
        if (b->mv)
            snprintf(v, sizeof v, "%u.%u %%" DOT "%u mV", b->pct10 / 10u, b->pct10 % 10u, b->mv);
        else
            snprintf(v, sizeof v, "%s", ui_words.measuring);
        pair(r, ui_words.charge, v);
        break;
    case 1: pair(r, ui_words.power, !b->vbus ? ui_words.battery_format : b->full ? ui_words.cable_full : ui_words.cable_charging); break;
    case 2:
        if (b->rate_ok)
            snprintf(v, sizeof v, ui_words.d_mv_min, b->mv_min);
        else
            snprintf(v, sizeof v, "%s", b->vbus ? ui_words.on_battery_only : ui_words.after_90_s);
        pair(r, ui_words.rate, v);
        break;
    case 3:
        snprintf(v, sizeof v, "%d.%u" DOT "%d.%u" DOT "%d.%u", b->pct_h10[0] / 10,
                 (unsigned)(b->pct_h10[0] < 0 ? -b->pct_h10[0] : b->pct_h10[0]) % 10u, b->pct_h10[1] / 10,
                 (unsigned)(b->pct_h10[1] < 0 ? -b->pct_h10[1] : b->pct_h10[1]) % 10u, b->pct_h10[2] / 10,
                 (unsigned)(b->pct_h10[2] < 0 ? -b->pct_h10[2] : b->pct_h10[2]) % 10u);
        pair(r, ui_words.h_1_5_30_min, v);
        break;
    case 4:
        if (b->left_min)
            snprintf(v, sizeof v, ui_words.u_h_02u_min, b->left_min / 60u, b->left_min % 60u);
        else
            snprintf(v, sizeof v, "%s", ui_words.not_yet);
        pair(r, ui_words.time_left, v);
        break;
    case 5:
        snprintf(v, sizeof v, "A %u MHz" DOT "B %u MHz", (unsigned)(clock_core_hz() / 1000000u),
                 (unsigned)(clock_core_b_hz() / 1000000u));
        pair(r, ui_words.clocks, v);
        break;
    }
}
VIEWER(batt, ui_words.battery, ICON_CHARGE, batt_count, ap_batt_row);

/* Diagnostics (Developer): ap_ui.c's numbers */
VIEWER(diag, ui_words.diagnostics, ICON_BUG, ap_diag_count, ap_diag_row);

/* The USB disk session (ap_ui.c pushes it, then the session holds the loop) */
static int disk_count(void) { return 4; }
static void disk_row(int i, row_t *r)
{
    static const char *const l[][2] = { { ui_words.status, ui_words.connected_to_a_computer }, { "", "" },
                                        { ui_words.to_finish, ui_words.eject_on_the_computer }, { "", ui_words.or_press_power_here } };
    pair(r, l[i][0], l[i][1]);
}
const page_t pg_usbdisk = { .name = "usbdisk", .kind = PK_CUSTOM, .icon = ICON_USB, .keys = k_session,
    .title = ui_words.usb_disk, .count = disk_count, .row = disk_row, .draw = view_draw };

/* ---- Settings (groups of rows that are data) --------------------------------------------------- */

enum { S_CYCLE, S_CHOICE, S_SLIDER, S_THEME, S_OPEN, S_DO, S_INFO, S_LAYOUT, S_LOOK, S_CABLE };
typedef struct {
    uint8_t icon, kind;
    union {
        uint8_t n;
        uint8_t arg;                     /* S_OPEN: destination group */
    };
    uint8_t def;
    const char *label;
    uint8_t *field;
    union {
        const char *const *names;
        const page_t *open;              /* S_OPEN: destination page */
    };
    void (*fn)(void);                    /* S_DO/S_CABLE: run later, otherwise apply */
} set_t;

extern const page_t pg_eq;
static void apply_play(void)
{
    queue_set_mode(g_cfg.play);
    audio_queue_changed();
}
static void open_eq(void) { nav_push(&pg_eq, 0); }
void ap_eq(int a, int i);                /* startup/ap_ovl.c */
static void open_hp(void);
static void apply_eq(void)
{
    if (g_cfg.eq == 8)                     /* Headphone: its file read (core B told), then the files' list */
        ap_eq(-3, 0), ap_later(open_hp);
    audio_eq();
    if (g_cfg.eq == 7)                     /* Custom: its bands, once the list has closed */
        ap_later(open_eq);
}
static void apply_bright(void) { power_brightness_changed(); }
static void restore_q(void);

/* Display > Refresh themes: GILB/THEMES/ (in Retro, GILB/THEMES/RETRO/) read again (a theme added or edited on the PC); the current
 * theme found again by its name and loaded again (its new colours), else Classic. */
void theme_apply(void)
{
    g_lay_key = -1, g_lscr_id = 0;                       /* the Look's layout parsed again (or before the next list) */
    ap_lay_load();
    if (theme_load_index(g_cfg.theme) != 0)
        theme_load_index(0);
}

static void look_set(void)
{
    theme_apply();
    frame_invalidate();
    ui_invalidate_all();
}

/* Display > Layout: the selected layout (g_cfg.layout): Built-in, or a GILB/LAYOUTS/ file, listed
 * when the picker opens (the lay overlay reads the folder). */
char g_lay_names[LAY_FILES + 1][LAY_NAME];   /* (also the Headphone EQ's list: ui/eq_page.c) */
uint8_t g_lay_cnt, g_lay_pick;
uint8_t g_lay_own;                       /* (ui/layout.h: set by the lay overlay) */

static void lay_list(void)
{
    int r = ap_lay_scan(g_lay_names, LAY_FILES + 1);   /* (no overlay: an empty list) */

    g_lay_cnt = (uint8_t)(r > 0 ? r : 0);
    g_lay_pick = (uint8_t)(r > 0 ? r >> 8 : 0);
}

static const set_t *s_edit;              /* (the choice list's setting: below) */
extern const page_t pg_choice;
/* EQ > Headphone: GILB/EQ/'s files (Echo Library writes them) in the Layout picker's list */
/* (the list, the pick and its toasts: ui/eq_page.c eq_file, in the usbout overlay) */
static void hp_apply(void) { ap_eq(-4, 0); }
static const set_t k_hp = { ICON_EQ, S_LAYOUT, { 0 }, 0, ui_words.headphone, &g_lay_pick, { 0 }, hp_apply };

static void open_hp(void)
{
    ap_eq(-2, 0);
    if (g_lay_cnt) {
        s_edit = &k_hp;
        nav_push(&pg_choice, 0);
    }
}

static void lay_apply(void)
{
    char *cur = g_cfg.layout;

    cur[0] = 0;
    if (g_lay_pick && g_lay_pick < g_lay_cnt)
        memcpy(cur, g_lay_names[g_lay_pick], LAY_NAME);
    g_lay_key = -1, g_lscr_id = 0;
    ap_lay_load();
    frame_invalidate();                       /* (parsed again at the next draw) */
}

/* Entry zero is Modern. Bundles pair a theme with its namesake layout. */
static uint8_t s_bun[LAY_FILES], s_bun_n, s_original_theme;

static void look_list(void)
{
    s_bun_n = 0;
    lay_list();
    for (int i = 0; theme_name(i) && s_bun_n < LAY_FILES; i++)
        for (int k = 1; k < g_lay_cnt; k++)
            if (!strcasecmp(theme_name(i), g_lay_names[k])) {
                s_bun[s_bun_n++] = (uint8_t)i;
                break;
            }
}

static int bundle_of(int theme)
{
    for (int k = 0; k < s_bun_n; k++)
        if (s_bun[k] == theme)
            return k + 1;
    return 0;
}

static void look_pick(int e)
{
    g_cfg.theme = e ? s_bun[e - 1] : bundle_of(s_original_theme) ? 0 : s_original_theme;
    look_set();
}

static void theme_refresh(void)
{
    char nm[THEME_NAME_MAX];
    int n, i;

    snprintf(nm, sizeof nm, "%s", theme_name(g_cfg.theme) ? theme_name(g_cfg.theme) : "");
    n = theme_rescan();
    g_lay_key = -1, g_lscr_id = 0;                       /* (and the layout file: read again at the next draw) */
    i = theme_index(nm);

    g_cfg.theme = (uint8_t)(i < 0 ? 0 : i);
    theme_apply();
    config_save_later();
    nav_toast(ICON_CHECK, TOAST_TEXT, ui_words.themes_d, n);
}
extern const page_t pg_restore;

static const char *const n_resume[] = { ui_words.off, ui_words.folder, ui_words.last_track };
static const char *const n_show[] = { ui_words.file_names, ui_words.tags };
static const char *const n_screen[] = { ui_words.time_10_s, ui_words.time_30_s, ui_words.time_1_min, ui_words.time_5_min, ui_words.never };
static const char *const n_auto[] = { ui_words.time_5_min, ui_words.time_15_min, ui_words.time_30_min, ui_words.never };
static const char *const n_speed[] = { ui_words.slow, ui_words.normal, ui_words.fast };
static const char *const n_offon[] = { ui_words.off, ui_words.on };
static const char *const n_cpu[] = { ui_words.automatic, ui_words.max };
static const char *const n_usb[CFG_USB_COUNT] = { ui_words.ask, ui_words.usb_disk, ui_words.usb_dac, ui_words.charge_only, ui_words.mobile_dac };
static const char *const n_vbus[] = { ui_words.port, "GPIO2.1" };
static const char *const n_dacp[] = { ui_words.battery, ui_words.charge, ui_words.power_only };
static void apply_dacp(void)          /* boards whose charging cannot be switched off (the 8 GB, one of the
                                       * 512 MB boards): it stays Charge, shown as such (testers, 2026-11-29) */
{
    if (!board_usb_switchable())
        g_cfg.dac_charge = CFG_DAC_CHARGE;
}
static const char *const n_rg[] = { ui_words.off, ui_words.track, ui_words.album };
static const char *const n_clock[] = { ui_words.time_12_hour, ui_words.time_24_hour, ui_words.off };
static const char *const n_grid[] = { ui_words.cover_year, ui_words.cover_name_year };
static const char *const n_look[] = { "Modern" };
/* -- library (one block: docs/MERGE_NOTES_library.md) -- */
static const char *const n_libdata[] = { ui_words.sd_card, ui_words.internal };
static void apply_libdata(void) { g_lib.data = g_cfg.libdata; ap_lib_data_changed(); }
/* -- end library -- */

static const char *const n_eq[] = { ui_words.off, ui_words.retro, ui_words.bass, ui_words.heavy, ui_words.pop, ui_words.jazz, ui_words.unique, ui_words.custom, ui_words.headphone };
static const char *const rotations[] = { "320x170", "170x320" };
static int rotate_screen(void)
{
    int old = BSI_PORTRAIT;
    if (old == g_cfg.portrait)
        return 1;
    /* The layout parser shares the USB host window. Keep both the
     * running firmware and the saved preference intact if it is busy. */
    if (usb_out_active()) {
        g_cfg.portrait = old;
        nav_toast(ICON_USBC, TOAST_WARN, ui_words.unplug_audio);
        return 0;
    }
    display_rotate(g_cfg.portrait);
    if (!ap_lay_load()) {
        g_cfg.portrait = old;
        display_rotate(old);
        nav_toast(ICON_SUN, TOAST_WARN, ui_words.busy_module);
        return 0;
    }
    g_lscr_id = 0;
    frame_invalidate();
    list_reload();
    ui_invalidate_all();
    return 1;
}
static const char *const languages[] = { "English", "Русский" };
static void apply_language(void)
{
    ui_language_load();
    list_reload();
    ui_invalidate_all();
}

static const set_t g_root[] = {
    { ICON_PLAY, S_OPEN, .arg = G_PLAYBACK, .label = ui_words.playback, .open = &pg_set },
    { ICON_SUN, S_OPEN, .arg = G_DISPLAY, .label = ui_words.display, .open = &pg_set },
    { ICON_POWER, S_OPEN, .arg = G_POWER, .label = ui_words.power, .open = &pg_set },
    { ICON_USB, S_OPEN, .arg = G_USB, .label = "USB", .open = &pg_set },
    { ICON_BT, S_OPEN, .arg = 0, .label = "Bluetooth", .open = &pg_bt },
    { ICON_INFO, S_OPEN, .arg = G_SYSTEM, .label = ui_words.system, .open = &pg_set },
};
static const set_t g_playback[] = {
    { ICON_REPEAT, S_CYCLE, { 4 }, Q_NORMAL, ui_words.play_mode, &g_cfg.play, { k_modes }, apply_play },
    { ICON_PLAY, S_CYCLE, { 3 }, CFG_RESUME_FOLDER, ui_words.resume_at_power_on, &g_cfg.resume, { n_resume } },
    { ICON_NOTE, S_CYCLE, { 2 }, 1, ui_words.show, &g_cfg.tags, { n_show } },
    /* the EQ (coreb/eq.h): stock's list, applied as it is picked (crossfaded on core B); Custom opens
     * its bands */
    { ICON_EQ, S_CHOICE, { 9 }, 0, "EQ", &g_cfg.eq, { n_eq }, apply_eq },
    /* the tags' ReplayGain, on core B: applied at once (audio_shared.h rg_src) */
    { ICON_SPEAKER, S_CYCLE, { 3 }, 0, "ReplayGain", &g_cfg.rg, { n_rg } },
    { ICON_LIBRARY, S_CYCLE, { 2 }, LIB_DATA_SD, ui_words.library_data, &g_cfg.libdata, { n_libdata }, apply_libdata },   /* library */
};
static const set_t g_display[] = {
    { ICON_SUN, S_LOOK, { 1 }, 0, ui_words.look, &g_cfg.theme, { n_look }, look_set },
    { ICON_SUN, S_THEME, { 0 }, 0, ui_words.theme, &g_cfg.theme, { 0 }, theme_apply },
    { ICON_SUN, S_LAYOUT, { 0 }, 0, ui_words.layout, &g_lay_pick, { 0 }, lay_apply },   /* (docs/LAYOUTS.md) */
    { ICON_UPDATE, S_DO, { 0 }, 0, ui_words.refresh_themes, 0, { 0 }, theme_refresh },   /* (RECHORD/THEMES/: theme/theme_store.c) */
    { ICON_SUN, S_SLIDER, { 8 }, 8, ui_words.brightness, &g_cfg.brightness, { 0 }, apply_bright },
    { ICON_MOON, S_CHOICE, { 5 }, 1, ui_words.screen_off_after, &g_cfg.screen_off, { n_screen } },
    /* the time in the header; set from Echo Library (services/clock_set.c) */
    { ICON_INFO, S_CYCLE, { 3 }, CFG_CLOCK_12, ui_words.clock, &g_cfg.clock, { n_clock } },
    { ICON_CLOCK, S_CYCLE, { 2 }, 1, ui_words.idle_screen, &g_cfg.idle, { n_offon } },   /* (ui/idle.c: the clock while nothing plays) */
    { ICON_SUN, S_CYCLE, { 2 }, 1, ui_words.tab_animation, &g_cfg.tab_motion, { n_offon } },
    { ICON_NOTE, S_CYCLE, { 2 }, 1, ui_words.text_scrolling, &g_cfg.scroll_motion, { n_offon } },
    { ICON_SUN, S_CYCLE, { 2 }, 1, ui_words.home_animation, &g_cfg.home_motion, { n_offon } },
    { ICON_PLAY, S_CYCLE, { 2 }, 1, ui_words.character_motion, &g_cfg.char_motion, { n_offon } },
    { ICON_NOTE, S_CYCLE, { 3 }, 1, ui_words.text_speed, &g_cfg.text_speed, { n_speed } },
    { ICON_SUN, S_CYCLE, { 3 }, 1, ui_words.animation_speed, &g_cfg.anim_speed, { n_speed } },
    { ICON_ALBUM, S_CYCLE, { 2 }, 0, ui_words.album_grid, &g_cfg.grid, { n_grid } },   /* (Library > Albums: ui/nav.c) */
    { ICON_ALBUM, S_CYCLE, { 2 }, 1, ui_words.embedded_art, &g_cfg.embedded_art, { n_offon } },
    { ICON_SUN, S_CYCLE, { 2 }, BSI_DEFAULT_PORTRAIT, ui_words.rotation, &g_cfg.portrait, { rotations } },
    { ICON_ALBUM, S_CYCLE, { 2 }, 1, ui_words.art_colors, &g_cfg.palette, { n_offon }, ui_invalidate_all },
    { ICON_LETTER, S_CYCLE, { 2 }, 0, ui_words.language, &g_cfg.russian, { languages }, apply_language },
};
extern const page_t pg_batt, pg_about, pg_diag, pg_dev;
static const set_t g_power[] = {
    { ICON_MOON, S_CHOICE, { 4 }, 1, ui_words.auto_power_off, &g_cfg.auto_off, { n_auto } },
    { ICON_CHARGE, S_OPEN, .arg = 0, .label = ui_words.battery, .open = &pg_batt },
    { ICON_CHIP, S_CYCLE, { 2 }, 0, ui_words.cpu_clock, &g_cfg.cpu, { n_cpu } },
};
static const set_t g_usb[] = {
    { ICON_USB, S_CABLE, .label = ui_words.usb_disk, .fn = ap_usb_disk },
    { ICON_DAC, S_CABLE, .label = ui_words.usb_dac, .fn = ap_usb_dac },
    { ICON_DAC, S_DO, .label = ui_words.mobile_dac, .fn = ap_mobile_dac },
    { ICON_USB, S_CHOICE, { CFG_USB_COUNT }, CFG_USB_ASK, ui_words.on_cable_connect, &g_cfg.usb, { n_usb } },
    { ICON_USBC, S_CYCLE, { 2 }, 0, ui_words.usb_c_earphones, &g_cfg.usb_out, { n_offon } },
    { ICON_USBC, S_CYCLE, { 2 }, 0, ui_words.usb_c_power, &g_cfg.usb_vbus, { n_vbus } },
    { ICON_CHARGE, S_CYCLE, { 3 }, CFG_DAC_BATTERY, ui_words.dac_power, &g_cfg.dac_charge, { n_dacp }, apply_dacp },
};
static const set_t g_system[] = {
    { ICON_UPDATE, S_DO, { 0 }, 0, ui_words.firmware_update, 0, { 0 }, ap_update },
    { ICON_GEAR, S_DO, { 0 }, 0, ui_words.restore_defaults, 0, { 0 }, restore_q },
    { ICON_CHECK, S_DO, { 0 }, 0, ui_words.self_test, 0, { 0 }, ap_self_test },
#if GILB_PROGRAMS                    /* (a beta build only: make PROGRAMS=1, docs/PROGRAMS.md) */
    { ICON_CHIP, S_DO, { 0 }, 0, ui_words.programs, 0, { 0 }, ap_programs },
#endif
    { ICON_INFO, S_OPEN, .arg = 0, .label = ui_words.about, .open = &pg_about },
    { ICON_BUG, S_OPEN, .arg = G_DEV, .label = ui_words.developer, .open = &pg_set },
};
static const set_t g_dev[] = {
    { ICON_BUG, S_OPEN, .arg = 0, .label = ui_words.diagnostics, .open = &pg_diag },
    { ICON_DAC, S_DO, { 0 }, 0, ui_words.dac_test, 0, { 0 }, ap_dac_test },
    { ICON_USB, S_DO, { 0 }, 0, ui_words.usb_console, 0, { 0 }, ap_usb_console },
    { ICON_USBC, S_DO, { 0 }, 0, ui_words.usb_c_probe, 0, { 0 }, ap_usb_probe },
    { ICON_USB, S_DO, { 0 }, 0, ui_words.usb_detect, 0, { 0 }, ap_usb_detect },
    { ICON_BT, S_DO, { 0 }, 0, ui_words.bt_listen_test, 0, { 0 }, ap_bt_listen },
    { ICON_CHIP, S_INFO, .label = ui_words.keys },
    { ICON_INFO, S_CYCLE, { 2 }, 0, ui_words.debug_strip, &g_cfg.strip, { n_offon } },
    { ICON_SD, S_DO, { 0 }, 0, ui_words.sd_card_test, 0, { 0 }, ap_sd_test },   /* (above HIFI probe: m40, m32 count up) */
    { ICON_CHIP, S_DO, { 0 }, 0, ui_words.hifi_probe_test, 0, { 0 }, ap_hifi_probe },   /* (Panel TE stays last: m32) */
    { ICON_SUN, S_DO, { 0 }, 0, ui_words.panel_te_test, 0, { 0 }, ap_te_probe },
};
#define ROWS(t) (uint8_t)(sizeof t / sizeof t[0])   /* (from the table: two branches adding a row each
                                                    * to one literal count left one unreachable) */
static const struct { const char *title; uint8_t icon, n; const set_t *rows; } k_groups[] = {
    { ui_words.settings, ICON_GEAR, ROWS(g_root), g_root }, { ui_words.playback, ICON_PLAY, ROWS(g_playback), g_playback },
    { ui_words.display, ICON_SUN, ROWS(g_display), g_display }, { ui_words.power, ICON_POWER, ROWS(g_power), g_power },
    { "USB", ICON_USB, ROWS(g_usb), g_usb }, { ui_words.system, ICON_INFO, ROWS(g_system), g_system },
    { ui_words.developer, ICON_BUG, ROWS(g_dev), g_dev },
};
#define GRP (k_groups[nav_arg() < 7 ? nav_arg() : 0])

static const set_t *s_edit;              /* the setting a choice list / the slider edits */
static uint8_t s_orig;

static const char *set_value(const set_t *s, char *b, int cap)
{
    b[0] = 0;
    switch (s->kind) {
    case S_CYCLE:
    case S_CHOICE:
        if (s->fn == apply_dacp && !board_usb_switchable())
            return ui_words.always_charges;   /* (what this board does, whatever is saved; the toast too) */
        return s->names[*s->field < s->n ? *s->field : 0];
    case S_SLIDER:
        snprintf(b, (unsigned)cap, "%u / %u", *s->field, s->n);
        return b;
    case S_THEME:
        return theme_name(g_cfg.theme) ? theme_name(g_cfg.theme) : "";
    case S_LOOK:                          /* (a bundle on: its name; g_lay_own, ui/layout.c) */
        return g_lay_own && theme_name(g_cfg.theme) ? theme_name(g_cfg.theme) : n_look[0];
    case S_LAYOUT: {
        const char *l = g_cfg.layout;

        if (g_lay_own && theme_name(g_cfg.theme))
            return theme_name(g_cfg.theme);   /* (the layout in use: the bundle's own, ui/layout.c rule A) */
        return l[0] ? l : ui_words.built_in;
    }
    case S_INFO:
        return ap_keys_text();
    }
    if (s->kind != S_OPEN)
        return b;
    if (s->open == &pg_set && s->arg == G_DISPLAY)
        return theme_name(g_cfg.theme);
    if (s->open == &pg_set && s->arg == G_USB)
        return n_usb[g_cfg.usb % CFG_USB_COUNT];
    if (s->open == &pg_set && s->arg == G_POWER) {
        snprintf(b, (unsigned)cap, "%u %%", power_battery()->pct10 / 10u);
        return b;
    }
    if (s->open == &pg_bt)
        return bt_state_text(bt_state());
    return b;
}

static int set_count(void) { return GRP.n; }

static void set_row(int i, row_t *r)
{
    const set_t *s = &GRP.rows[i];
    char b[48];

    r->id = (uint16_t)i;
    r->icon = s->icon;
    snprintf(r->text, sizeof r->text, "%s", s->label);
    snprintf(r->value, sizeof r->value, "%s", set_value(s, b, sizeof b));
    if (s->kind != S_CYCLE && s->kind != S_INFO)
        r->flags = R_CHEV;
    if (s->kind == S_CABLE && !ap_cable()) {
        r->flags = R_OFF;
        snprintf(r->value, sizeof r->value, "%s", ui_words.no_cable);
    }
}

static void set_title(char *o, int cap) { snprintf(o, (unsigned)cap, "%s", GRP.title); }

extern const page_t pg_choice, pg_slider;

static void set_act(int a, int i)
{
    const set_t *s = &GRP.rows[i];
    char b[48];

    if (a == A_OPEN_HOLD) {               /* DEFAULT */
        if (!s->field)
            return;
        *(s->kind == S_THEME ? &g_cfg.theme : s->field) = s->def;
        if (s->field == &g_cfg.portrait && !rotate_screen())
            return;
        if (s->kind == S_THEME)
            theme_load_index(s->def), frame_invalidate(), ui_invalidate_all();
        if (s->fn)
            s->fn();
        config_save_later();
        nav_toast(ICON_CHECK, TOAST_TEXT, ui_words.s_s_default, s->label, set_value(s, b, sizeof b));
        list_row_changed(i);
        return;
    }
    if (a != A_OPEN)
        return;
    log_printf("ui: row %s", s->label);
    if (s->kind == S_CABLE && !ap_cable()) {
        nav_toast(ICON_USB, TOAST_WARN, ui_words.connect_the_cable_first);
        return;
    }
    switch (s->kind) {
    case S_CYCLE:
        if (s->field == &g_cfg.play)
            player_cycle_mode();
        else
            *s->field = (uint8_t)((*s->field + 1u) % s->n);
        if (s->field == &g_cfg.portrait && !rotate_screen())
            return;
        if (s->fn && s->field != &g_cfg.play)
            s->fn();
        config_save_later();
        nav_toast(s->icon, TOAST_TEXT, "%s: %s", s->label, set_value(s, b, sizeof b));
        list_row_changed(i);
        break;
    case S_LOOK:
        look_list();
        s_edit = s;
        nav_push(&pg_choice, 0);
        break;
    case S_LAYOUT:
        lay_list();
        /* fall through */
    case S_CHOICE:
    case S_THEME:
        s_edit = s;
        nav_push(&pg_choice, 0);
        break;
    case S_SLIDER:
        s_edit = s;
        nav_push(&pg_slider, 0);
        break;
    case S_OPEN:
        nav_push(s->open, s->arg);
        break;
    case S_CABLE:
    case S_DO:
        ap_later(s->fn);
        break;
    }
}

static const char *set_verb(int i, int hold)
{
    const set_t *s = &GRP.rows[i < GRP.n ? i : 0];

    if (hold)
        return np_loaded() ? "PLAYING" : s->field ? "DEFAULT" : "";
    return s->kind == S_OPEN || s->kind == S_DO ? "OPEN" : s->kind == S_INFO ? "" : "CHANGE";
}


const page_t pg_set = {
    .name = "settings", .kind = PK_LIST, .icon = ICON_GEAR, .live = 1, .tab = GOTHIC_SETTINGS, .keys = k_menu, .title_fn = set_title,
    .count = set_count, .row = set_row, .act = set_act, .verb = set_verb,
};

/* The choice list: radio marks, the cursor on the current value; the theme previews as it moves. */
static int s_preview = -1;

static int ch_count(void)
{
    return s_edit->kind == S_THEME ? theme_count() : s_edit->kind == S_LAYOUT ? g_lay_cnt :
           s_edit->kind == S_LOOK ? 1 + s_bun_n : s_edit->n;
}

static void ch_row(int i, row_t *r)
{
    r->id = (uint16_t)i;
    r->flags = R_RADIO | (i == s_orig ? R_ON : 0);
    snprintf(r->text, sizeof r->text, "%s", s_edit->kind == S_THEME ? theme_name(i) :
             s_edit->kind == S_LAYOUT ? g_lay_names[i] :
             s_edit->kind == S_LOOK && i >= 1 ? theme_name(s_bun[i - 1]) : s_edit->names[i]);
}

static void ch_title(char *o, int cap) { snprintf(o, (unsigned)cap, "%s", s_edit->label); }

static void ch_enter(int first)
{
    if (first) {
        s_orig = *(s_edit->kind == S_THEME ? &g_cfg.theme : s_edit->field);
        if (s_edit->kind == S_LOOK) {    /* (the entry on, and all a preview can change) */
            s_original_theme = g_cfg.theme;
            s_orig = (uint8_t)bundle_of(g_cfg.theme);
        }
        s_preview = s_orig;
        nav_set_cursor(s_orig);
    }
}

static void ch_tick(void)
{
    if (s_edit->kind == S_LOOK && nav_cursor() != s_preview) {
        s_preview = nav_cursor();
        look_pick(s_preview);             /* the whole bundle: its Look, theme and layout */
    }
    if (s_edit->kind == S_THEME && nav_cursor() != s_preview) {
        s_preview = nav_cursor();
        theme_load_index(s_preview);      /* the whole screen in that theme (one full frame) */
        ui_invalidate_all();
    }
}

static void ch_act(int a, int i)
{
    if (a == A_OPEN && s_edit->kind == S_LOOK) {
        look_pick(i);
        config_save_later();
    } else if (a == A_OPEN) {
        *(s_edit->kind == S_THEME ? &g_cfg.theme : s_edit->field) = (uint8_t)i;
        if (s_edit->fn)
            s_edit->fn();
        config_save_later();
    } else if (a == A_CANCEL && s_edit->kind == S_LOOK) {
        g_cfg.theme = s_original_theme;
        look_set();
    } else if (a == A_CANCEL && s_edit->kind == S_THEME) {
        theme_apply();                    /* (s_orig: the setting is still it) */
    } else if (a != A_CANCEL) {
        return;
    }
    nav_pop();
}

const page_t pg_choice = {
    .name = "choice", .kind = PK_LIST, .icon = ICON_GEAR, .keys = k_choice, .title_fn = ch_title,
    .count = ch_count, .row = ch_row, .act = ch_act, .enter = ch_enter, .tick = ch_tick,
};

/* The slider (2.2 E), from the layout's [slider]: its label, value, level, min / max, a note. */
static const char *sl_words(const lay_el_t *e, char *b, int cap)
{
    unsigned hi = s_edit->n;

    switch (e->field) {
    case LF_LABEL: return s_edit->label;
    case LF_VALUE: snprintf(b, (unsigned)cap, "%u / %u", *s_edit->field, hi); break;
    case LF_MIN: return "1";
    case LF_MAX: snprintf(b, (unsigned)cap, "%u", hi); break;
    case LF_NOTE: snprintf(b, (unsigned)cap, ui_words.changes_apply_as_you_press_cancel_restores_u_u, s_orig, hi); break;
    case LF_RESTORE: snprintf(b, (unsigned)cap, ui_words.cancel_restores_u_u, s_orig, hi); break;
    default: return "";
    }
    return b;
}

static void sl_draw(void)
{
    lay_ctx_t x = { sl_words, *s_edit->field, 1, s_edit->n, NO_ICON, 0, T->text };

    ui_fill(0, BODY_Y, DISPLAY_W, DISPLAY_H - BODY_Y, T->background);
    lay_screen_draw(LS_SLIDER, &x, 0);
}


static void sl_enter(int first)
{
    if (first)
        s_orig = *s_edit->field;
}

static void sl_act(int a, int i)
{
    int v = *s_edit->field;

    switch (a) {
    case A_VOL_UP:
    case A_VOL_DN:
        v += a == A_VOL_UP ? 1 : -1;
        v = v < 1 ? 1 : v > s_edit->n ? s_edit->n : v;
        break;
    case A_DEFAULT:
        v = s_edit->def;
        break;
    case A_CANCEL:
        v = s_orig;
        /* fall through */
    case A_DONE:
        *s_edit->field = (uint8_t)v;
        if (s_edit->fn)
            s_edit->fn();
        config_save_later();
        nav_pop();
        return;
    default:
        return;
    }
    if (v != *s_edit->field) {
        *s_edit->field = (uint8_t)v;
        if (s_edit->fn)
            s_edit->fn();
        ui_invalidate(0, BODY_Y, DISPLAY_W - 1, DISPLAY_H - 1);   /* (the layout's: anywhere) */
    }
}

static void sl_title(char *o, int cap) { snprintf(o, (unsigned)cap, "%s", s_edit->label); }

const page_t pg_slider = {
    .name = "slider", .kind = PK_CUSTOM, .icon = ICON_SUN, .keys = k_slider, .title_fn = sl_title,
    .act = sl_act, .enter = sl_enter, .draw = sl_draw,
};

/* Settings > Playback > EQ > Custom: ten bands, a bar each; VOL+/VOL- the band's gain (-12..+12 dB),
 * PLAY the next band, PLAY held the band to 0 dB. Each change is heard at once. Its code is
 * ui/eq_page.c, in an overlay (startup/ap_ovl.c ap_eq). */
static const keydef_t k_eqed[] = {
    { KEY_VOL_UP, IG_DOWN, A_VOL_UP, KL_PLUS }, { KEY_VOL_UP, IG_REPEAT, A_VOL_UP, KL_NONE },
    { KEY_VOL_DN, IG_DOWN, A_VOL_DN, KL_MINUS }, { KEY_VOL_DN, IG_REPEAT, A_VOL_DN, KL_NONE },
    { KEY_SELECT, IG_TAP, A_DONE, KL_NEXT }, { KEY_SELECT, IG_HOLD, A_DEFAULT, KL_ZERO_DB },
    { KEY_MENU, IG_TAP, A_NP, KL_PLAYING },
    { KEY_BACK, IG_TAP, A_CANCEL, KL_BACK }, { KEY_BACK, IG_HOLD, A_HOME, KL_HOME },
    { 0 }
};
void ap_eq(int a, int i);
static void eq_draw(void) { ap_eq(-1, 0); }

const page_t pg_eq = {
    .name = "eq", .kind = PK_CUSTOM, .icon = ICON_EQ, .keys = k_eqed, .title = ui_words.custom_eq,
    .act = ap_eq, .draw = eq_draw,
};

/* ---- questions (2.2 Q): a prompt, up to four choices; audio keeps playing ---------------------- */

/* The question's prompt, from the layout's [question]: its icon, two lines (the first in its colour,
 * the text's when it is ordinary), a rule. */
static const char *s_ql[2];

static const char *q_words(const lay_el_t *e, char *b, int cap)
{
    return e->field == LF_LINE1 ? s_ql[0] : e->field == LF_LINE2 ? s_ql[1] : "";
}

void q_prompt(int icon, uint16_t c, const char *l1, const char *l2)
{
    const theme_t *t = T;
    lay_ctx_t x = { q_words, 0, 0, 0, icon, c, c == t->accent ? t->text : c };

    s_ql[0] = l1;
    s_ql[1] = l2;
    ui_fill(0, BODY_Y, DISPLAY_W, 43, t->background);
    lay_screen_draw(LS_QUESTION, &x, 0);
}


/* The cable question (ap_ui.c pushes it on a cable plugged in with usb=ask). */
static uint32_t s_q_t0;
static int s_q_left;

/* Ask omits the Ask entry itself. Preserve the existing default and button order. */
enum { CQ_SAFE = CFG_USB_CHARGE - 1 };
static int cq_count(void) { return CFG_USB_COUNT - 1; }
static void cq_row(int i, row_t *r)
{
    static const char *const hints[] = { ui_words.browse_files, ui_words.computer_audio_format, "", ui_words.phone_audio };
    static const uint8_t ic[] = { ICON_USB, ICON_DAC, ICON_CHARGE, ICON_DAC };

    r->id = (uint16_t)i;
    r->icon = ic[i];
    snprintf(r->text, sizeof r->text, "%s", n_usb[i + 1]);
    if (i == CQ_SAFE)
        snprintf(r->value, sizeof r->value, ui_words.keep_playing_d_s, s_q_left);
    else
        snprintf(r->value, sizeof r->value, "%s", hints[i]);
}
static void cq_draw(void) { q_prompt(ICON_USB, T->accent, ui_words.cable_connected, ui_words.what_should_the_player_do); }
static void cq_enter(int first)
{
    if (first) {
        s_q_t0 = time_ms();
        s_q_left = 10;
        nav_set_cursor(CQ_SAFE);
    }
}
static void cq_choose(int c)
{
    log_printf("usb: cable question: %s", n_usb[c + 1]);
    nav_pop();
    ap_cable_choice(c + 1);
}
static void cq_tick(void)
{
    int left = 10 - (int)((time_ms() - s_q_t0) / 1000u);

    if (!ap_cable()) {
        cq_choose(CQ_SAFE);
        return;
    }
    if (left != s_q_left) {
        s_q_left = left;
        if (left <= 0)
            cq_choose(CQ_SAFE);            /* 10 s: charge only */
        else
            list_row_changed(CQ_SAFE);
    }
}
static void cq_act(int a, int i)
{
    if (a == A_OPEN)
        cq_choose(i);
    else if (a == A_SAFE)
        cq_choose(CQ_SAFE);
}
static const char *cq_verb(int i, int hold) { return hold ? "" : "CHARGE"; }
const page_t pg_cable = {
    .name = "cable", .kind = PK_QUESTION, .icon = ICON_USB, .keys = k_question, .title = ui_words.usb_cable,
    .count = cq_count, .row = cq_row, .act = cq_act, .enter = cq_enter, .draw = cq_draw, .tick = cq_tick,
    .verb = cq_verb,
};

/* The power menu (POWER held 1 s; held on to 2 s: off). */
static int pm_count(void) { return 3; }
static void pm_row(int i, row_t *r)
{
    static const char *const l[3] = { ui_words.power_off, ui_words.lock_keys, ui_words.screen_off };
    static const uint8_t ic[3] = { ICON_POWER, ICON_LOCK, ICON_MOON };

    r->id = (uint16_t)i;
    r->icon = ic[i];
    snprintf(r->text, sizeof r->text, "%s", l[i]);
}
static void pm_draw(void) { q_prompt(ICON_POWER, T->accent, ui_words.power, ui_words.hold_power_on_to_switch_off); }
static void pm_act(int a, int i)
{
    if (a != A_OPEN) {
        if (a == A_SAFE)
            nav_pop();
        return;
    }
    nav_pop();
    if (i == 0)
        ap_later(ap_power_off);
    else if (i == 1) {
        g_locked = 1;
        nav_toast(ICON_LOCK, TOAST_TEXT, ui_words.keys_locked);
    } else {
        ap_screen(0);
    }
}
static const char *pm_verb(int i, int hold) { return hold ? "" : "CANCEL"; }
const page_t pg_power = {
    .name = "power", .kind = PK_QUESTION, .icon = ICON_POWER, .keys = k_question, .title = ui_words.power,
    .count = pm_count, .row = pm_row, .act = pm_act, .draw = pm_draw, .verb = pm_verb,
};

void np_power_menu(void)
{
    if (nav_top() != &pg_power && nav_top() != g_dac_page)
        nav_push(&pg_power, 0);
}

/* Restore defaults? */
static int rq_count(void) { return 2; }
static void rq_row(int i, row_t *r)
{
    r->id = (uint16_t)i;
    r->icon = i ? ICON_CHECK : ICON_WARN;
    snprintf(r->text, sizeof r->text, "%s", i ? ui_words.keep_my_settings : ui_words.restore_defaults);
}
static void rq_draw(void)
{
    q_prompt(ICON_WARN, T->warn, ui_words.restore_the_default_settings, ui_words.volume_folders_and_the_paired_device_stay);
}
static void rq_enter(int first)
{
    if (first)
        nav_set_cursor(1);
}
static void rq_act(int a, int i)
{
    if (a != A_OPEN && a != A_SAFE)
        return;
    nav_pop();
    if (a == A_OPEN && i == 0) {
        config_defaults();                /* not volume, browse, track or BT (as RECHO) */
        apply_play();
        theme_apply();
        power_brightness_changed();
        audio_eq();                       /* (EQ off now, not at the next play) */
        config_save_later();
        ui_invalidate_all();
        nav_toast(ICON_CHECK, TOAST_TEXT, ui_words.settings_restored);
    }
}
static const char *rq_verb(int i, int hold) { return hold ? "" : "CANCEL"; }
const page_t pg_restore = {
    .name = "restore", .kind = PK_QUESTION, .icon = ICON_GEAR, .keys = k_question, .title = ui_words.restore_defaults,
    .count = rq_count, .row = rq_row, .act = rq_act, .enter = rq_enter, .draw = rq_draw, .verb = rq_verb,
};
static void restore_q(void) { nav_push(&pg_restore, 0); }
