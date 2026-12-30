/*
 * PCM views in the stage overlay. The oscilloscope and stereo peak meters
 * consume unwindowed samples. The two spectrum modes share the FFT below.
 *
 * Each tick (Now Playing's poll, about 25 a second) takes the 256 frames in the middle of the PCM
 * block the DAC is playing (audio_pcm_window: what is heard now), mono, a Hann window, a fixed-point
 * 256-point FFT, and 24 bars over log-spaced bins; a bar rises at once and falls 4 px a tick, its peak
 * cap holds 12 ticks then falls. Drawn by one custom band op (drivers/display.h display_custom):
 * every pixel of the box from the bars, no op per bar. Nothing is computed while the view is not up.
 */
#include <stdint.h>
#include <string.h>

#include "audio/audio.h"
#include "drivers/display.h"
#include "ui/frame.h"
#include "ui/np_extra.h"
#include "ui/ui.h"
#include "theme/theme.h"
#include "services/config.h"
#include "ui/layout.h"

#include "player_work.h"
#define NBAR  24
/* The box, from the layout's [spectrum] (docs/LAYOUTS.md): its bar of kind=spectrum (s_e), parsed
 * before this overlay took the window (startup/ap_ovl.c ap_npx_draw). The bars stand on Y1; a bar and
 * its gap: BAR_P, the gap 2 px. */
static const lay_el_t *s_e;
/* The box ends above Now Playing's band (rows BAND_Y.., ui/screens.c: progress, volume, seek): a frame
 * that touched the band's rows made np_draw load the lay overlay to draw it, then viz again, every tick
 * (Nya's 512 MB log, 2026-12-02: Spine's 26 px header moved the built-in box to rows 34..139; 41-111 ms
 * frames, the loads 3-38 ms each while the music read the card). */
#define BAND_Y (BSI_PORTRAIT ? 270 : 138)
#define X0    s_e->x
#define Y0    s_e->y
#define Y1    (s_e->y + s_e->h - 1 >= BAND_Y && s_e->y < BAND_Y - 16 ? BAND_Y - 1 : s_e->y + s_e->h - 1)
#define BAR_P (s_e->w / NBAR > 2 ? s_e->w / NBAR : 2)
#define BAR_W (BAR_P - 2)
#define BAR_H (Y1 - Y0 + 1 - 4)        /* the tallest bar, its cap above it */

/* sin(2 pi i / 256), i = 0..64, Q15 */
static const int16_t k_sin[65] = {
    0, 804, 1608, 2410, 3212, 4011, 4808, 5602, 6393, 7179, 7962, 8739, 9512, 10278, 11039, 11793, 12539,
    13279, 14010, 14732, 15446, 16151, 16846, 17530, 18204, 18868, 19519, 20159, 20787, 21403, 22005,
    22594, 23170, 23731, 24279, 24811, 25329, 25832, 26319, 26790, 27245, 27683, 28105, 28510, 28898,
    29268, 29621, 29956, 30273, 30571, 30852, 31113, 31356, 31580, 31785, 31971, 32137, 32285, 32412,
    32521, 32609, 32678, 32728, 32757, 32767,
};
/* the bins of each bar (bar i: bins k_edge[i] .. k_edge[i + 1] - 1; a bin is rate / 256 wide, 172 Hz
 * at 44.1 kHz): about 170 Hz to 16 kHz, closer than octaves at the bottom (a 256-point FFT has one
 * bin there), wider at the top where music has little */
static const uint8_t k_edge[NBAR + 1] = {
    1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 13, 15, 18, 21, 24, 28, 32, 37, 43, 49, 56, 64, 73, 83, 94,
};

#define s_re g_player_work.fft.re
#define s_im g_player_work.fft.im
static uint8_t s_bar[NBAR], s_peak[NBAR], s_hold[NBAR];

static int isin(unsigned k)            /* sin(2 pi k / 256), Q15 */
{
    k &= 255u;
    return k < 64u ? k_sin[k] : k < 128u ? k_sin[128u - k] : k < 192u ? -k_sin[k - 128u] : -k_sin[256u - k];
}

static void fft(void)
{
    for (unsigned i = 1, j = 0; i < NFFT; i++) {   /* bit reversal */
        unsigned b = NFFT >> 1;

        for (; j & b; b >>= 1)
            j ^= b;
        j |= b;
        if (i < j) {
            int16_t t = s_re[i];

            s_re[i] = s_re[j];
            s_re[j] = t;
        }
    }
    memset(s_im, 0, sizeof s_im);
    for (unsigned size = 2; size <= NFFT; size <<= 1) {   /* halved each stage: no overflow */
        unsigned half = size >> 1, step = NFFT / size;

        for (unsigned i = 0; i < NFFT; i += size)
            for (unsigned j = 0; j < half; j++) {
                int wr = isin(j * step + 64u), wi = -isin(j * step);
                unsigned a = i + j, b = a + half;
                int tr = (s_re[b] * wr - s_im[b] * wi) >> 15, ti = (s_re[b] * wi + s_im[b] * wr) >> 15;

                s_re[b] = (int16_t)((s_re[a] - tr) >> 1);
                s_im[b] = (int16_t)((s_im[a] - ti) >> 1);
                s_re[a] = (int16_t)((s_re[a] + tr) >> 1);
                s_im[a] = (int16_t)((s_im[a] + ti) >> 1);
            }
    }
}

/* A bin's magnitude as a height: quarter octaves (1.5 dB) of |re| + |im|, 40 of them (60 dB) tall;
 * bar b lifted b / 3 steps (up to 10.5 dB at the top: music's spectrum falls with frequency) */
static int height(unsigned m, int b)
{
    int msb = 31 - __builtin_clz(m | 1u), lv = 4 * msb + (int)(msb >= 2 ? (m >> (msb - 2)) & 3u : 0u);

    lv += b / 3 - 10;
    return lv <= 0 ? 0 : lv >= 40 ? BAR_H : lv * BAR_H / 40;
}

static int box(void)                   /* s_e: the layout's bars, or none (nothing drawn) */
{
    /* Never page the parser in from stage: its built-in layout would
     * replace our executing code. USB host may own the parser window. */
    static const lay_el_t fallback = {
        .x = BSI_PORTRAIT ? 13 : 12, .y = BSI_PORTRAIT ? 47 : 28,
        .w = BSI_PORTRAIT ? 144 : 296, .h = BSI_PORTRAIT ? 202 : 97,
        .color = LCOL_DEF, .color2 = LCOL_DEF, .a = LCOL_DEF, .b = LCOL_DEF
    };
    s_e = &fallback;
    if (g_lscr_id != LS_SPECTRUM || g_lscr_key != g_lay_key || g_lay_key < 0)
        return 2;
    s_e = NULL;
    for (int i = 0; i < g_lscr_n; i++)
        if (g_lscr[i].kind == LK_BAR && g_lscr[i].field == LF_SPECTRUM && g_lscr[i].h > 8)
            s_e = &g_lscr[i];
    return s_e != NULL;
}

static uint8_t s_level[2], s_last_mode;

/* 0..96 covers -36..0 dBFS, eight steps per half octave. */
static int level(unsigned v)
{
    if (v <= 512) return 0;
    int bit = 31 - __builtin_clz(v);
    return (bit - 9) * 16 + (int)((v >> (bit - 4)) & 15u);
}

void viz_tick(int mode)
{
    int ok;

    if (!box())
        return;
    uint16_t peaks[2] = {0};
    g_player_work.lyrics_seq = 0;
    ok = audio_pcm_window(s_re, NFFT, peaks) > 0;
    if (mode == NPV_SCOPE || mode == NPV_METERS) {
        if (!ok) memset(s_re, 0, sizeof s_re);
        for (int c = 0; c < 2; c++) {
            int target = level(peaks[c]), v = s_level[c];
            s_level[c] = (uint8_t)(target >= v ? v + (target - v + 1) / 2 : v - (v - target + 5) / 6);
        }
        ui_invalidate(X0, Y0, X0 + s_e->w - 1, Y1);
        return;
    }

    if (ok) {
        for (unsigned i = 0; i < NFFT; i++) {      /* Hann */
            int w = (32767 - isin(i + 64u)) >> 1;

            s_re[i] = (int16_t)(s_re[i] * w >> 15);
        }
        fft();
    }
    for (int b = 0; b < NBAR; b++) {
        int h = 0;

        for (unsigned k = k_edge[b]; ok && k < k_edge[b + 1]; k++) {
            int re = s_re[k], im = s_im[k], v = height((unsigned)((re < 0 ? -re : re) + (im < 0 ? -im : im)), b);

            h = v > h ? v : h;
        }
        s_bar[b] = (uint8_t)(h >= s_bar[b] ? h : s_bar[b] > 4 ? s_bar[b] - 4 : 0);
        if (s_bar[b] >= s_peak[b]) {
            s_peak[b] = s_bar[b];
            s_hold[b] = 12;
        } else if (s_hold[b]) {
            s_hold[b]--;
        } else {
            s_peak[b] = s_peak[b] > 2 ? s_peak[b] - 2 : 0;
        }
    }
    ui_invalidate(X0, Y0, X0 + s_e->w - 1, Y1);
}

static void band(const display_band_t *d)
{
    const theme_t *t = T;
    uint16_t back = lay_color(s_e->b, t->background), lit = lay_color(s_e->color, t->accent),
             peak = lay_color(s_e->color2, t->text), off = lay_color(s_e->a, t->text_off);
    const int x0 = X0, y1 = Y1, bar_p = BAR_P, bar_w = BAR_W, bar_h = BAR_H, steps = s_e->flags & LG_STEPS;

    for (int y = d->ya; y <= d->yb; y++) {
        uint16_t *row = d->band + (y - d->band_y) * DISPLAY_W, bk[4] = { back, back, back, back };
        int up = y1 - y;                           /* rows above the base */

        if ((t->grad & 1) && back == t->background)     /* (the theme's gradient behind the bars: ui/frame.c) */
            display_grad_row(bk, back, t->background2, BODY_Y, DISPLAY_H - 1, y);

        if (steps) {                               /* steps: an LCD's segments, 3 rows lit and 1 gap; the
                                                      unlit ones faint (off=), the peak one segment */
            int seg = up >> 2, gap = (up & 3) == 3 || up >= (bar_h & ~3);   /* (gaps: Retro's panel) */

            for (int x = d->cx0; x <= d->cx1; x++) {
                int b = (x - x0) / bar_p, in = (x - x0) % bar_p < bar_w;

                row[x] = !in || b >= NBAR || gap ? bk[x & 3]
                       : seg < (s_bar[b] + 3) >> 2 ? lit : s_peak[b] && seg == s_peak[b] >> 2 ? peak
                       : off;
            }
            continue;
        }
        for (int x = d->cx0; x <= d->cx1; x++) {
            int b = (x - x0) / bar_p, in = (x - x0) % bar_p < bar_w;

            row[x] = !in || b >= NBAR ? bk[x & 3]
                   : up < s_bar[b] ? lit
                   : s_peak[b] && up >= s_peak[b] + 1 && up <= s_peak[b] + 2 ? peak
                   : bk[x & 3];
        }
    }
}

static const char *viz_words(const lay_el_t *e, char *b, int cap)
{
    return e->field == LF_TITLE ? g_np.title : e->field == LF_ARTIST ? g_np.artist : e->field == LF_ALBUM ? g_np.album : "";
}

static inline void dot(const display_band_t *d, int x, int y, uint16_t c)
{
    if (x >= d->cx0 && x <= d->cx1 && y >= d->ya && y <= d->yb)
        d->band[(y - d->band_y) * DISPLAY_W + x] = c;
}

static void line(const display_band_t *d, int x, int y, int u, int v, uint16_t c)
{
    if ((y < d->ya && v < d->ya) || (y > d->yb && v > d->yb)) return;
    int dx = u > x ? u - x : x - u, sx = u > x ? 1 : -1;
    int dy = v > y ? y - v : v - y, sy = v > y ? 1 : -1;
    int err = dx + dy;
    for (;;) {
        dot(d, x, y, c);
        if (x == u && y == v) break;
        int e = 2 * err;
        if (e >= dy) { err += dy; x += sx; }
        if (e <= dx) { err += dx; y += sy; }
    }
}

static void spoke(const display_band_t *d, int x, int y, int a, int r, int end, uint16_t c)
{
    int dx = isin((unsigned)a), dy = -isin((unsigned)(a + 64));
    line(d, x + (r * dx >> 15), y + (r * dy >> 15),
         x + (end * dx >> 15), y + (end * dy >> 15), c);
}

static void scope(const display_band_t *d, int w, int h, const theme_t *t)
{
    int mid = Y0 + h / 2, prev = mid, start = 1;
    uint16_t dim = ui_mix(t->background, t->accent, 56);
    /* Trigger on a rising crossing; reserve 192 samples after it. */
    while (start < 64 && !(s_re[start - 1] <= 0 && s_re[start] > 0)) start++;
    for (int y = d->ya; y <= d->yb; y++) {
        int step = y == mid ? 1 : ((y - mid) % 16 == 0 ? 4 : 16);
        for (int x = X0; x < X0 + w; x += step)
            dot(d, x, y, dim);
    }
    for (int x = 0; x < w; x++) {
        int v = mid - (s_re[start + x * 192 / w] * (h - 6) >> 16);
        if (x) {
            line(d, X0 + x - 1, prev + 1, X0 + x, v + 1, dim);
            line(d, X0 + x - 1, prev, X0 + x, v, t->accent);
        }
        prev = v;
    }
}

static void circle(const display_band_t *d, int w, int h, const theme_t *t)
{
    int x = X0 + w / 2, y = Y0 + h / 2, r = (w < h ? w : h) / 2 - 3;
    int core = r * 2 / 5;
    uint16_t dim = ui_mix(t->background, t->accent, 75);
    for (int i = 0; i < 2 * NBAR; i++) {
        int b = i < NBAR ? i : 2 * NBAR - 1 - i;
        int a = (2 * i + 1) * 64 / NBAR + 128;
        int tip = core + 2 + s_bar[b] * (r - core - 2) / BAR_H;
        int cap = core + 2 + s_peak[b] * (r - core - 2) / BAR_H;
        spoke(d, x, y, a, core, r, dim);
        for (int da = -1; da <= 1; da++)
            spoke(d, x, y, a + da, core, tip, t->accent);
        if (s_peak[b]) spoke(d, x, y, a, cap + 1, cap + 2, t->text);
    }
}

static void gauge(const display_band_t *d, int x, int y, int w, int h, int ch, const theme_t *t)
{
    int r = w / 2;
    if (r > h - 10) r = h - 10;
    if (r < 10 || y > d->yb || y + h < d->ya) return;
    int cx = x + w / 2, cy = y + (h + r) / 2 + 1;
    for (int i = 0; i <= 96; i++) {
        int a = i - 48;
        int len = i % 16 == 0 ? 10 : i % 4 == 0 ? 5 : 1;
        spoke(d, cx, cy, a, r - len, r, i >= 80 ? 0xfb6d : t->text_dim);
    }
    int a = s_level[ch] - 48;
    spoke(d, cx, cy, a, 0, r - 6, t->accent);
    spoke(d, cx + 1, cy, a, 0, r - 6, t->accent);
    for (int i = -2; i <= 2; i++)
        line(d, cx - 3, cy + i, cx + 3, cy + i, t->text);
}

static void instruments(const display_band_t *d)
{
    const theme_t *t = T;
    int w = s_e->w, h = Y1 - Y0 + 1;
    if (d->arg == NPV_SCOPE) scope(d, w, h, t);
    else if (d->arg == NPV_RADIAL) circle(d, w, h, t);
    else for (int ch = 0; ch < 2; ch++)
        gauge(d, X0 + ch * (BSI_PORTRAIT ? 0 : w / 2), Y0 + ch * (BSI_PORTRAIT ? h / 2 : 0),
              BSI_PORTRAIT ? w : w / 2, BSI_PORTRAIT ? h / 2 : h, ch, t);
}

void viz_draw(int mode)
{
    lay_ctx_t x = { viz_words, 0, 0, 0, NO_ICON, 0, T->text, BAND_Y - 1 };
    int source = box();
    if (source != 2)   /* never re-enter the layout parser from the USB fallback */
        lay_screen_draw(LS_SPECTRUM, &x, 0);
    if (!source) return;
    if (s_last_mode != mode || g_player_work.lyrics_seq) {
        g_player_work.lyrics_seq = 0;
        s_last_mode = (uint8_t)mode;
        memset(s_re, 0, sizeof s_re);
        memset(s_level, 0, sizeof s_level);
    }
    if (mode == NPV_SPECTRUM) {
        display_custom(X0, Y0, X0 + NBAR * BAR_P - 1, Y1, band, 0, 1);
        return;
    }
    int w = s_e->w, h = Y1 - Y0 + 1;
    if (w < 24 || h < 20) return;
    display_custom(X0, Y0, X0 + w - 1, Y1, instruments, (uint32_t)mode, 0);
    if (mode == NPV_RADIAL)
        ui_icon(g_np.paused ? ICON_PAUSE : ICON_PLAY, X0 + w / 2 - 6, Y0 + h / 2 - 6, T->text);
    if (mode == NPV_METERS)
        for (int ch = 0; ch < 2; ch++) {
            int x0 = X0 + ch * (BSI_PORTRAIT ? 0 : w / 2);
            int y = Y0 + (BSI_PORTRAIT ? (ch + 1) * (h / 2) : h) - 4;
            int width = BSI_PORTRAIT ? w : w / 2;
            ui_text(&font_s8, x0 + 6, y, width - 12, 0, ch ? "R" : "L", T->text, Y0, Y1);
            ui_text(&font_s8, x0 + 6, y, width - 12, 2, "dBFS", T->text_dim, Y0, Y1);
        }
}
