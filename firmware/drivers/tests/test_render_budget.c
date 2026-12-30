/* Compare every partial frame with the renderer's full logical frame on
 * the simulated physical panel. Only the page artwork, font and PCM are fake. */
#include <stdint.h>
#include "test_util.h"
#include "display.h"
#include "panel_io_sim.h"
#include "ui/frame.h"
#include "ui/gothic_tabs.h"
#include "ui/np_extra.h"
#include "ui/player_work.h"
#include "ui/words.h"
#include "ui/bsi_media.c"   /* fixture for two HOME frames, no filesystem */

ui_catalog_t ui_catalog;
config_t g_cfg;
np_now_t g_np;
player_work_t g_player_work;
lay_el_t g_lscr[LSCR_MAX], g_lay[LAY_MAX];
uint8_t g_lscr_id, g_lscr_n, g_lay_n;
int32_t g_lscr_key, g_lay_key = -1;
const font_t font_b13, font_gothic;
static const theme_t theme = { .accent = 0xffe0, .text = 0xf81f };
const theme_t *theme_get(void) { return &theme; }
static uint32_t now;
uint32_t time_ms(void) { return now; }
static int ready = 1, signal_on;
int audio_write_ok(void) { return ready; }
int audio_pcm_window(int16_t *out, int n)
{
    if (g_np.paused || !signal_on) return -1;
    for (int i = 0; i < n; i++)
        out[i] = (i & 8) ? 24000 : -24000;
    return 44100;
}

void ui_fill(int x, int y, int w, int h, uint16_t c) { display_fill_rect(x,y,x+w-1,y+h-1,c); }
void ui_frame_rect(int x, int y, int w, int h, uint16_t c) { ui_fill(x,y,w,h,c); }
void ui_icon(int id, int x, int y, uint16_t c) { ui_fill(x,y,8,8,c); }
int ui_text(const font_t *f, int x, int base, int w, int a, const char *s, uint16_t c, int y0, int y1)
{
    ui_fill(x,base-6,w,7,c);
    return w;
}

static int tab;
static void page(void)
{
    display_clear(tab == GOTHIC_HOME ? 0x07e0 : 0x001f);
    gothic_tabs(GOTHIC_DRAW, tab);
}
static int matches_panel(void)
{
    for (int y = 0; y < DISPLAY_H; y++) {
        const uint16_t *row = display_render_rows(y, 1);
        for (int x = 0; x < DISPLAY_W; x++) {
            int px = BSI_PORTRAIT ? PANEL_WIDTH - 1 - y : x;
            int py = BSI_PORTRAIT ? x : y;
            if (panel_io_sim_pixel(px,py) != row[x])
                return 0;
        }
    }
    return 1;
}

static void transition(int reverse, int stride)
{
    int opened = 0;
    unsigned px = 0;
    tab = reverse ? GOTHIC_PLAYER : GOTHIC_HOME;
    ui_invalidate_all();
    ui_render();
    now = 0;
    CHECK(!gothic_tabs(GOTHIC_TURN, reverse ? -tab : tab));
    for (int i = 0; i <= 8 + stride; i += stride) {
        now = i * 30;
        int target = gothic_tabs(GOTHIC_TICK, 0);
        if (target) { opened++; tab = target; }
        CHECK(ui_is_dirty());
        ui_render();
        px += display_stats()->last_px;
        CHECK(matches_panel());
        if (!g_gothic_motion) break;
    }
    CHECK(!g_gothic_motion && opened == 1 && tab == (reverse ? GOTHIC_HOME : GOTHIC_PLAYER));
    if (stride == 1) {
        printf("tabs %dx%d reverse=%d: %u px\n", DISPLAY_W, DISPLAY_H, reverse, px);
        CHECK(px < 7 * 54400u);
    }
}

static void check_viz(int mode)
{
    g_np.paused = 0;
    signal_on = 1;
    viz_tick(mode);
    CHECK(ui_is_dirty());
    ui_render();
    g_np.paused = 1;
    int tail = 0;
    for (int i = 0; i < 160; i++) {
        viz_tick(mode);
        if (ui_is_dirty() && i >= 135) tail++;
        ui_render();
    }
    printf("viz %d %dx%d after decay: %d redraws in 25 ticks\n", mode, DISPLAY_W, DISPLAY_H, tail);
    CHECK(tail == 0);
    g_np.paused = 0;
    signal_on = 0;
    viz_tick(mode);
    if (mode == NPV_RADIAL) CHECK(ui_is_dirty()); /* play symbol, even during silence */
    ui_render();
    viz_tick(mode);
    CHECK(!ui_is_dirty());
    signal_on = 1;
    viz_tick(mode);
    CHECK(ui_is_dirty());
    ui_render();
    g_np.paused = 1;
    for (int i = 0; i < 140; i++) { viz_tick(mode); ui_render(); }
}

int main(void)
{
    static const ui_screen_t screen = { .draw = page };
    ui_init();
    display_init();
    ui_push_screen(&screen);
    g_cfg.tab_motion = 1;
    g_cfg.anim_speed = 1;
    for (int p = 0; p < 2; p++) {
        display_rotate(p);
        for (int step = 1; step <= 8; step++)
            for (int rev = 0; rev < 2; rev++)
                transition(rev, step);

        counts[BSI_HOME] = 2;
        bsi_media_tick(BSI_HOME, 0);
        now += 201;
        bsi_media_tick(BSI_HOME, 1);
        CHECK(ui_is_dirty());
        ui_render();
        printf("home %dx%d: %u px\n", DISPLAY_W, DISPLAY_H, display_stats()->last_px);
        CHECK(display_stats()->last_px == DISPLAY_W * PANEL_HEIGHT);
        ready = 0;
        now += 201;
        bsi_media_tick(BSI_HOME, 1);
        CHECK(!ui_is_dirty());
        ready = 1;
        for (int mode = NPV_SPECTRUM; mode < NPV_FULL; mode++)
            check_viz(mode);
    }
    CHECK(!panel_io_sim_overflow());
    TEST_END("test_render_budget");
}
