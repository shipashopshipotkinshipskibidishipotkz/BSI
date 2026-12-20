/* The display effects run in the built-in layout phase window. The audio
 * pump runs before each UI tick. No frame buffers, sleeps or playback calls. */
#include "gothic_tabs.h"
#include "nav.h"
#include "ui.h"
#include "audio/audio.h"
#include "drivers/clock.h"
#include "services/config.h"
#include "services/lib.h"

enum { FRAMES = 8, MID = FRAMES / 2, SLOPE = 44, RIM = 12 };

unsigned char g_gothic_motion;
static unsigned char s_from, s_to, s_frame;
static uint32_t s_started;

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

static void finish(void)
{
    if (s_frame < MID)
        open_tab(s_to);
    g_gothic_motion = 0;
    ui_invalidate_all();
}

static int ribbon_position(unsigned frame)
{
    return (int)(frame % MID) * (DISPLAY_W + SLOPE) / MID;
}

static void invalidate_wipe(unsigned frame)
{
    if (s_frame < MID && frame >= MID) {
        open_tab(s_to);
    } else if (s_frame == MID) {
        ui_invalidate_all();          /* clear the title card after the fully covered frame */
    } else {
        int lo = ribbon_position(s_frame) - SLOPE, hi = ribbon_position(frame) + RIM;

        if (s_to < s_from)
            ui_invalidate(DISPLAY_W - 1 - hi, 0, DISPLAY_W - 1 - lo, DISPLAY_H - 1);
        else
            ui_invalidate(lo, 0, hi, DISPLAY_H - 1);
    }
}

static void ribbon_band(const display_band_t *b)
{
    int reversed = (b->arg >> 9) & 1, reveal = (b->arg >> 10) & 1;
    int travel = (int)(b->arg & 511u);

    for (int y = b->ya; y <= b->yb; y++) {
        int edge = travel - (y * SLOPE / (DISPLAY_H - 1));
        uint16_t *row = b->band + (y - b->band_y) * DISPLAY_W;
        int lo = reveal ? edge : 0, hi = reveal ? DISPLAY_W - 1 : edge + RIM;

        if (reversed) {
            int mirrored = DISPLAY_W - 1 - hi;

            hi = DISPLAY_W - 1 - lo;
            lo = mirrored;
        }
        if (lo < b->cx0)
            lo = b->cx0;
        if (hi > b->cx1)
            hi = b->cx1;
        for (int x = lo; x <= hi; x++) {
            int d = (reversed ? DISPLAY_W - 1 - x : x) - edge;

            row[x] = d == 0 || d == RIM ? 0xFFFF : d > 0 && d < RIM ? 0x632C : 0x0841;
        }
    }
}

static void draw_tabs(int tab)
{
    static const char *const labels[] = { "Home", "Player", "Library", "Playlists", "Settings" };
    const theme_t *t = T;

    if (tab) {
        ui_fill(0, GOTHIC_FOOTER_Y, DISPLAY_W, DISPLAY_H - GOTHIC_FOOTER_Y, t->header_bg);
        ui_fill(0, GOTHIC_FOOTER_Y, DISPLAY_W, 1, t->divider);
        for (int i = GOTHIC_HOME; i <= GOTHIC_SETTINGS; i++) {
            int x = (i - 1) * 64;

            if (i == tab) {
                ui_fill(x + 2, GOTHIC_FOOTER_Y + 2, 60, 13, t->accent);
                ui_fill(x + 26, GOTHIC_FOOTER_Y - 1, 12, 3, t->accent);
            }
            ui_text(&font_s8, x, 165, 64, 1, labels[i - 1], i == tab ? t->on_accent : t->text_dim,
                    GOTHIC_FOOTER_Y + 2, DISPLAY_H - 1);
        }
    }
    if (g_gothic_motion) {
        unsigned reveal = s_frame >= MID, travel = (unsigned)ribbon_position(s_frame);
        unsigned reversed = s_to < s_from;

        display_custom(0, 0, DISPLAY_W - 1, DISPLAY_H - 1, ribbon_band,
                       travel | reversed << 9 | reveal << 10, 0);
        if (s_frame == MID) {
            ui_frame_rect(81, 63, 158, 44, t->accent);
            ui_text(&font_gothic, 85, 90, 150, 1, labels[s_to - 1], t->text, 70, 100);
        }
    }
}

void gothic_tabs(int operation, int tab)
{
    if (operation == GOTHIC_DRAW) {
        draw_tabs(tab);
    } else if (operation == GOTHIC_TURN) {
        int from = tab < 0 ? -tab : tab, to = from + (tab < 0 ? -1 : 1);

        if (to < GOTHIC_HOME || to > GOTHIC_SETTINGS)
            return;
        if (!g_cfg.tab_motion || !audio_write_ok()) {
            open_tab(to);
            return;
        }
        s_from = (unsigned char)from;
        s_to = (unsigned char)to;
        s_frame = 0;
        s_started = time_ms();
        g_gothic_motion = 1;
        ui_invalidate_all();
    } else if (g_gothic_motion) {
        static const uint8_t intervals[] = { 45, 30, 20 };
        unsigned frame = (time_ms() - s_started) / intervals[g_cfg.anim_speed];

        if (operation == GOTHIC_FINISH || frame >= FRAMES || !audio_write_ok())
            finish();
        else if (frame != s_frame) {
            invalidate_wipe(frame);
            s_frame = (unsigned char)frame;
            ui_invalidate_all();
        }
    }
}
