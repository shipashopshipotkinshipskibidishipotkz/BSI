/*
 * layout.c -- screens drawn from layouts (docs/LAYOUTS.md): the parser and selection of built-in
 * layouts in the lay overlay (startup/ap_ovl.c ap_lay_np / ap_lay_scan, firmware_ap.ld). Phase 1:
 * Now Playing's cover view; phase 2: the list rows and the header (drawn by main memory's code); phase 3:
 * the other screens' sections, parsed one at a time as each is shown (lay_screen; ui/nav.c draws them).
 *
 * A layout is text, one element a line ("text 126 48 186 field=title font=t17"); the built-ins are the
 * Looks' own screens written that way (ui/layout_text.c). The Look's Layout setting names a file of
 * GILB/LAYOUTS/ ("" = Built-in): its [np] section, read a chunk at a time (no buffer for the whole
 * file), replaces the built-in's. The parsed elements are main memory's (g_lay, ui/layout.h); the stage
 * overlay draws Now Playing (layout_player.c) with the UI's own calls, in the theme's colours.
 */
#include "ui/words.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ui.h"
#include "cover_render.h"
#include "bsi_media.h"
#include "frame.h"
#include "layout.h"
#include "np_extra.h"
#include "seg.h"
#include "drivers/display.h"
#include "drivers/text.h"
#include "services/config.h"
#include "services/fs.h"
#include "services/queue.h"
#include "theme/theme.h"

/* ---- the built-in layouts: ui/layout_text.c, the layb overlay (ap_lay_builtin) -------------------- */

/* ---- names ------------------------------------------------------------------------------------- */

static const char *const k_kinds[] = { "", "text", "cover", "box", "frame", "bar", "badge",
                                       "mark", "label", "value", "chev", "select", "scroll", "part", "title",
                                       "icon", "recent" };
static const uint8_t k_need[] = { 0, 3, 3, 4, 4, 4, 2, 2, 3, 3, 2, 4, 1, 0, 0, 2, 2 };   /* its numbers */
static const char *const k_screens[] = { "", "[question]", "[slider]", "[info]", "[lyrics]", "[next]", "[spectrum]",
                                         "[eq]", "[rename]", "[idle]" };   /* (LS_*) */
/* icon name=: the icons a layout may name (an [np] view's tabs, the idle screen's strip) */
static const char *const k_icon_names[] = { "note", "letter", "queue", "spectrum", "clock", "bt", "speaker",
                                            "headphones", "pause", "play", "usb", "moon", "library", "home" };
static const uint8_t k_icon_ids[] = { ICON_NOTE, ICON_LETTER, ICON_QUEUE, ICON_SPECTRUM, ICON_CLOCK, ICON_BT,
                                      ICON_SPEAKER, ICON_HEADPHONES, ICON_PAUSE, ICON_PLAY, ICON_USBC, ICON_MOON,
                                      ICON_LIBRARY, ICON_HOME };
static const char *const k_parts[] = { "battery", "percent", "clock", "volume", "output", "lock", "play" };
static const char *const k_fields[] = { "", "title", "artist", "album", "year", "queue", "elapsed", "remaining",
                                        "total", "kbps", "facts", "next", "codec", "format", "progress", "volume",
                                        "line1", "line2", "label", "value", "min", "max", "note", "restore", "level",
                                        "song", "lyric", "nolyrics", "audio", "mode", "upnext", "upnum", "endqueue",
                                        "spectrum", "eq", "band", "entry", "letter", "hint", "clock", "date", "battery" };
#define NFIELDS ((int)(sizeof k_fields / sizeof k_fields[0]))
static const char *const k_fonts[LFN_COUNT] = { "s8", "b13", "m13", "t17", "d28", "px", "gothic" };

/* colour roles: the theme's fields (by their place in theme_t), and the panel */
#define TOFF(f) (uint8_t)(offsetof(theme_t, f) / 2u)
static const struct { const char *name; uint8_t off; } k_roles[] = {
    { "text", TOFF(text) }, { "text_dim", TOFF(text_dim) }, { "text_off", TOFF(text_off) },
    { "accent", TOFF(accent) }, { "on_accent", TOFF(on_accent) }, { "background", TOFF(background) },
    { "surface", TOFF(surface) }, { "divider", TOFF(divider) }, { "sel_bg", TOFF(sel_bg) },
    { "sel_text", TOFF(sel_text) }, { "bar_fill", TOFF(bar_fill) }, { "bar_track", TOFF(bar_track) },
    { "badge_bg", TOFF(badge_bg) }, { "badge_text", TOFF(badge_text) }, { "hires", TOFF(hires) },
    { "danger", TOFF(danger) }, { "success", TOFF(success) }, { "warn", TOFF(warn) }, { "value", TOFF(value) },
    { "scroll", TOFF(scroll) }, { "panel", LCOL_PANEL }, { "tone", LCOL_TONE },
};
#define NROLES ((int)(sizeof k_roles / sizeof k_roles[0]))
#define DEF LCOL_DEF
#define role lay_color                   /* (main memory's: the lists use it too) */

/* ---- the parser -------------------------------------------------------------------------------- */

static int pick(const char *s, int n, const char *const *names, int count)
{
    for (int i = 0; i < count; i++)
        if ((int)strlen(names[i]) == n && !memcmp(s, names[i], (size_t)n))
            return i;
    return -1;
}

static int pick_role(const char *s, int n)   /* its place in theme_t (layout.h LCOL_*), -1 */
{
    for (int i = 0; i < NROLES; i++)
        if ((int)strlen(k_roles[i].name) == n && !memcmp(s, k_roles[i].name, (size_t)n))
            return k_roles[i].off;
    return -1;
}

static int s_want;                       /* the screen (LS_*) whose section parse() takes, 0: none */
static unsigned s_strn;                  /* bytes of g_lay_str used */
static unsigned s_sstrn;                 /* bytes of g_lscr_str used */

/* One line into g_lay ([np]) or g_lrow ([list]) (ignored when it is not an element this build knows). */
static void parse_line(const char *p, int list)   /* list: 0 [np], 1 [list], 2 [header], 3 a screen's */
{
    lay_el_t e;
    int num[4] = { 0 }, nn = 0, need, k, i0, hdr;
    const char *q;

    while (*p == ' ' || *p == '\t')
        p++;
    for (q = p; *q && *q != ' ' && *q != '\t'; q++)
        ;
    if (list == 2 && q - p == 6 && !memcmp(p, "height", 6)) {   /* the header's height */
        int h = atoi(q);

        g_hdr_h = (uint8_t)(h < 20 ? 20 : h > 32 ? 32 : h);
        return;
    }
    if ((list & 1) && q - p == 3 && !memcmp(p, "row", 3)) {   /* a list row's height; [info]'s line pitch */
        int h = atoi(q);

        if (list == 3)
            g_lscr_row = (uint8_t)(h < 10 ? 10 : h > 60 ? 60 : h);
        else
            g_lrow_h = (uint8_t)(h < LROW_MIN ? LROW_MIN : h > LROW_MAXH ? LROW_MAXH : h);
        return;
    }
    if ((k = pick(p, (int)(q - p), k_kinds, 17)) <= 0 ||
        (list == 3 ? (k > LK_BAR && k != LK_ICON && k != LK_RECENT) || k == LK_COVER || g_lscr_n >= LSCR_MAX :
         list == 2 ? (k != LK_BOX && k != LK_FRAME && (k < LK_PART || k > LK_TITLE)) || g_lhdr_n >= LHDR_MAX :
         k == LK_ICON ? list : k >= LK_PART || (k >= LK_MARK ? !list : list && k != LK_BOX && k != LK_FRAME)) ||
        (list == 1 ? g_lrow_n >= LROW_MAX : !list && g_lay_n >= LAY_MAX))
        return;                          /* (boxes and frames: [np]'s and [list]'s) */
    hdr = k == LK_PART || k == LK_TITLE;
    memset(&e, 0, sizeof e);
    e.kind = (uint8_t)k;
    e.font = LFN_B13;
    e.color = e.color2 = DEF;
    if (list == 3 && k == LK_BAR)
        e.a = e.b = DEF;
    need = k_need[k];
    p = q;
    if (k == LK_PART) {                  /* part <name> */
        while (*p == ' ')
            p++;
        for (q = p; *q && *q != ' '; q++)
            ;
        if ((i0 = pick(p, (int)(q - p), k_parts, 7)) < 0)
            return;
        e.field = (uint8_t)i0;
        p = q;
    }
    while (*p) {
        while (*p == ' ' || *p == '\t')
            p++;
        if (!*p)
            break;
        if (nn < need && (*p == '-' || (*p >= '0' && *p <= '9'))) {   /* (the firmware's libc has no strtol) */
            int neg = *p == '-', v = 0;

            for (p += neg; *p >= '0' && *p <= '9'; p++) {
                v = v * 10 + (*p - '0');
                if (v > 32767) return;
            }
            num[nn++] = neg ? -v : v;
            continue;
        }
        {
            const char *key = p, *eq, *v, *ve;

            for (eq = p; *eq && *eq != '=' && *eq != ' '; eq++)
                ;
            if (*eq != '=') {            /* (a word that is not key=value: skipped) */
                for (p = eq; *p && *p != ' '; p++)
                    ;
                continue;
            }
            v = eq + 1;
            if (*v == '"') {
                for (ve = ++v; *ve && *ve != '"'; ve++)
                    ;
                p = *ve ? ve + 1 : ve;
            } else {
                for (ve = v; *ve && *ve != ' ' && *ve != '\t'; ve++)
                    ;
                p = ve;
            }
            int kn = (int)(eq - key), vn = (int)(ve - v), i;

#define KEY(s) (kn == (int)sizeof(s) - 1 && !memcmp(key, s, (size_t)kn))
#define VAL(s) (vn == (int)sizeof(s) - 1 && !memcmp(v, s, (size_t)vn))
            if (KEY("field") && (i = pick(v, vn, k_fields, NFIELDS)) > 0)
                e.field = (uint8_t)i;
            else if (KEY("kind") && (i = pick(v, vn, k_fields, NFIELDS)) > 0)
                e.field = (uint8_t)i;
            else if (KEY("text") && list == 3 && s_sstrn + (unsigned)vn + 1u <= LSCR_STR) {
                e.field = LF_WORDS;      /* (a screen's words: e.a their offset in g_lscr_str) */
                e.a = (uint8_t)s_sstrn;
                memcpy(g_lscr_str + s_sstrn, v, (size_t)vn);
                g_lscr_str[s_sstrn + (unsigned)vn] = 0;
                s_sstrn += (unsigned)vn + 1u;
            } else if (KEY("text") && !list && s_strn + (unsigned)vn + 1u <= LAY_STR) {
                e.field = LF_WORDS;
                e.b = (uint8_t)s_strn;
                memcpy(g_lay_str + s_strn, v, (size_t)vn);
                g_lay_str[s_strn + (unsigned)vn] = 0;
                s_strn += (unsigned)vn + 1u;
            } else if (KEY("font") && (i = pick(v, vn, k_fonts, LFN_COUNT)) >= 0)
                e.font = (uint8_t)i;
            else if (KEY("align"))
                e.flags = (uint8_t)((e.flags & ~LG_ALIGN) | (VAL("c") ? 1u : VAL("r") ? 2u : 0u));
            else if (KEY("color") && (i = pick_role(v, vn)) >= 0)
                e.color = (uint8_t)i;
            else if (KEY("track") && (i = pick_role(v, vn)) >= 0)
                e.color2 = (uint8_t)i;
            else if (KEY("wrap") && VAL("2"))
                e.flags |= LG_WRAP;
            else if (list == 3 && KEY("up"))
                e.color2 = (uint8_t)atoi(v);   /* (a screen's text: its wrapped first line's rise) */
            else if (list == 3 && (KEY("grow") || KEY("pitch")))
                e.h = (int16_t)(KEY("grow") ? (e.h & 0xFF) | atoi(v) << 8 : (e.h & ~0xFF) | (atoi(v) & 0xFF));
            else if (list == 3 && k == LK_BAR && KEY("labels"))
                e.a = (uint8_t)atoi(v);  /* (the EQ's band labels' baseline) */
            else if (list == 3 && k == LK_BAR && (KEY("off") || KEY("back")) && (i = pick_role(v, vn)) >= 0)
                *(KEY("off") ? &e.a : &e.b) = (uint8_t)i;   /* (the Spectrum's unlit segments, its background) */
            else if (list == 3 && KEY("at"))
                e.a = (uint8_t)(atoi(v) + 8);  /* (a lyric's line from the one now, a song to come: 0 the next) */
            else if (list == 3 && KEY("wide") && VAL("alt"))
                e.flags |= LG_WIDE;      /* (else a line too wide is cut, in its font) */
            else if (list == 3 && ((KEY("stretch") || KEY("caps")) && VAL("1")))
                e.flags |= KEY("caps") ? LG_CAPS : LG_GROW;
            else if (KEY("up"))
                e.a = (uint8_t)atoi(v);
            else if (KEY("grow"))
                e.b = (uint8_t)atoi(v);
            else if (KEY("flow") && VAL("1"))
                e.flags |= LG_FLOW;
            else if (KEY("tint") && (VAL("1") || VAL("gray")))
                e.flags |= VAL("gray") ? LG_TINT | LG_ALT : LG_TINT;
            else if (KEY("pause") && VAL("1"))
                e.flags |= LG_PAUSE;
            else if (KEY("noart") && VAL("solid"))
                e.flags |= LG_SOLID;
            else if (KEY("alt") && (hdr || list == 3) && (i = pick(v, vn, k_fonts, LFN_COUNT)) >= 0)
                e.b = (uint8_t)(i + 1);  /* (a header part's, a screen's text's font when px lacks a letter) */
            else if ((KEY("style") && (VAL("outline") || VAL("text"))) || (KEY("alt") && VAL("t17")) ||
                     (KEY("np") && VAL("volume")))
                e.flags |= LG_ALT;
            else if (KEY("y") && hdr)
                num[1] = atoi(v), nn = nn > 1 ? nn : 2;
            else if (KEY("x") && hdr)    /* (title: its words' left; ix=, iy= its icon's place; count= the
                                            list's place after it, that baseline) */
                num[0] = atoi(v), nn = nn > 0 ? nn : 1;
            else if ((KEY("ix") || KEY("iy")) && hdr)
                *(KEY("ix") ? &e.w : &e.h) = (int16_t)atoi(v);
            else if (KEY("count") && hdr)
                e.field = (uint8_t)atoi(v);
            else if (KEY("toast") && hdr)    /* (title: toasts take the header, in a cell this wide; dialog:
                                                a box over the body) */
                e.a = (uint8_t)(VAL("dialog") ? 255 : atoi(v));
            else if (KEY("style") && VAL("dots"))
                e.flags |= LG_DOTS;
            else if (KEY("seg") && k == LK_TEXT) {   /* (seven segments WxHxT) */
                int d[3] = { 0, 0, 1 }, j = 0;

                for (const char *xq = v; xq < ve && j < 3; xq++)
                    if (xq == v || xq[-1] == 'x')
                        d[j++] = atoi(xq);
                int sw = d[0], sh = d[1], st = d[2];
                e.font = LFN_SEG;
                e.h = (int16_t)(uint16_t)((sw & 63) | (sh & 63) << 6 | (st & 15) << 12);
            }
            else if (KEY("name") && k == LK_ICON && (i = pick(v, vn, k_icon_names, 14)) >= 0)
                e.a = (uint8_t)(k_icon_ids[i] + 1);   /* (icon: this one, not the screen's) */
            else if ((KEY("ticks") && VAL("1")) || (KEY("style") && VAL("steps")))
                e.flags |= KEY("ticks") ? LG_TICKS : LG_STEPS;
            else if (KEY("gap") && hdr)
                e.a = (uint8_t)atoi(v);
            else if (KEY("on") && (i = pick_role(v, vn)) >= 0)
                e.color2 = (uint8_t)i;
            else if (KEY("numx"))
                e.w = (int16_t)atoi(v);  /* (mark: its number's box) */
            else if (KEY("numw"))
                e.h = (int16_t)atoi(v);
            else if (KEY("numy"))
                e.a = (uint8_t)atoi(v);  /* (mark: its number's baseline) */
            else if (KEY("bold") && (i = pick(v, vn, k_fonts, LFN_COUNT)) >= 0)
                e.a = (uint8_t)(i + 1);  /* (label: a bold row's font) */
            else if (KEY("numfont") && (i = pick(v, vn, k_fonts, LFN_COUNT)) >= 0)
                e.font = (uint8_t)i;
            else if (KEY("icons") && VAL("0"))
                e.flags |= LG_SOLID;
            else if (KEY("gap") || KEY("take"))
                e.a = (uint8_t)atoi(v);
            else if (KEY("after") || KEY("max"))
                e.b = (uint8_t)atoi(v);
            else if (KEY("hires") && VAL("1"))
                e.color2 = 0xFE;         /* (badges: the hi-res colours when the track is) */
#undef KEY
#undef VAL
        }
    }
    if (nn < need)
        return;
    /* Media and custom-band callbacks need real, on-screen rectangles. */
    if (k == LK_COVER || k == LK_BAR) {
        int h = k == LK_COVER ? num[2] : num[3];
        if (num[0] < 0 || num[1] < 0 || num[2] < 1 || h < 1 ||
            num[0] + num[2] > DISPLAY_W || num[1] + h > DISPLAY_H ||
            (e.field == LF_SPECTRUM && (num[2] < 72 || h < 16)))
            return;
    }
    e.x = (int16_t)num[0];
    e.y = (int16_t)(nn > 1 ? num[1] : 0);
    if (nn > 2)
        e.w = (int16_t)num[2];
    if (nn > 3 || k == LK_COVER)
        e.h = (int16_t)(nn > 3 ? num[3] : num[2]);
    if (k == LK_RECENT && (!BSI_PORTRAIT || list != 3 || s_want != LS_IDLE ||
        e.x < 0 || e.x > DISPLAY_W - BSI_RECENT_SIZE || e.y < 0 || e.y > DISPLAY_H - BSI_RECENT_SIZE))
        return;
    if (k == LK_BAR && !e.field)
        e.field = LF_PROGRESS;
    if (hdr && !num[1])
        e.y = 14;                        /* (the header's baseline) */
    if (list == 3 && k == LK_TEXT && e.color2 == DEF)
        e.color2 = 0;                    /* (no rise) */
    if (list == 3)
        g_lscr[g_lscr_n++] = e;
    else if (list == 2)
        g_lhdr[g_lhdr_n++] = e;
    else if (list)
        g_lrow[g_lrow_n++] = e;
    else
        g_lay[g_lay_n++] = e;
}

/* A layout's [np] section, its text from get(): one line at a time. */
typedef struct { const char *mem; fs_file_t *f; char buf[256]; int n, at, eof; } src_t;

static int src_line(src_t *s, char *line, int cap)
{
    int k = 0, any = 0;

    for (;;) {
        char c;

        if (s->mem) {
            if (!*s->mem)
                break;
            c = *s->mem++;
        } else {
            if (s->at >= s->n) {
                long r = s->eof ? 0 : fs_read(s->f, s->buf, sizeof s->buf);

                if (r <= 0) {
                    s->eof = 1;
                    break;
                }
                s->n = (int)r;
                s->at = 0;
            }
            c = s->buf[s->at++];
        }
        any = 1;
        if (c == '\n')
            break;
        if (c != '\r' && k < cap - 1)
            line[k++] = c;
    }
    line[k] = 0;
    return any;
}

/* The sections of s (but those in skip: 1 [np], 2 [list], 4 [header], 16 [header20]) into g_lay / g_lrow /
 * g_lhdr; returns the ones it had. [header20] is the built-ins' 20 px header, taken in place of their
 * own [header] by a layout file with sections but no header (one written before the redesign). */
static int parse(src_t *s, int skip)
{
    char line[160];
    int sec = 0, had = 0;

    while (src_line(s, line, sizeof line)) {
        char *h = strchr(line, '#');

        if (h && (h == line || h[-1] == ' ' || h[-1] == '\t') && !(h > line && strchr(line, '"') && strchr(line, '"') < h))
            *h = 0;                      /* (a comment: # at the start or after a space, not in quotes) */
        if (line[0] == '[') {
            sec = !strncmp(line, "[np]", 4) ? 1 : !strncmp(line, "[list]", 6) ? 2 : !strncmp(line, "[header]", 8) ? 4 :
                  !strncmp(line, "[header20]", 10) ? 16 :
                  s_want && !strncmp(line, k_screens[s_want], strlen(k_screens[s_want])) ? 8 : 0;
            if (sec & skip)
                sec = 0;
            else if (sec == 16)
                sec = 4;
            else if (sec == 8)
                g_lscr_n = 0, g_lscr_row = 18, s_sstrn = 0;
            else if (sec == 1)
                g_lay_n = 0, s_strn = 0;
            else if (sec == 2)
                g_lrow_n = 0, g_lrow_h = 21;
            else if (sec == 4)
                g_lhdr_n = 0, g_hdr_h = 20;
            had |= sec;
            continue;
        }
        if (sec)
            parse_line(line, sec == 8 ? 3 : sec == 4 ? 2 : sec == 2);
    }
    return had;
}

static uint32_t hash(const char *s)
{
    uint32_t h = 2166136261u;

    while (*s)
        h = (h ^ (uint8_t)*s++) * 16777619u;
    return h & 0xFFFFu;
}

/* Bundles (the user's rule A, 2026-11-30): a theme with a layout file of its own name (GILB's Land saves a
 * bundle so: GILB/THEMES/<name>.txt and GILB/LAYOUTS/<name>.txt) brings that layout, whatever the Layout
 * setting; the setting is the layout of the themes without one. Scrolling the Theme picker previews each
 * bundle whole (theme_apply parses the layout again), and BACK restores both. */

static const char *theme_now(void)
{
    const char *t = theme_name(g_cfg.theme);

    return t ? t : "";
}

static fs_file_t *lay_open1(const char *name)
{
    char path[64];

    if (!name[0])
        return NULL;
    snprintf(path, sizeof path, LAY_DIR "/%s.txt", name);
    return fs_open_read(path);
}

/* The Look's layout file: the theme's own, else the Layout setting's (NULL: the built-in). g_lay_own: 1
 * when it is the theme's own (a bundle is on: Display > Look shows its name, ui/screens.c). */
static fs_file_t *lay_open(void)
{
    if (BSI_PORTRAIT) {
        /* Keep vertical coordinates out of the horizontal layout picker. */
        g_lay_own = 1;
        return !strcmp(theme_now(), THEME_GOTHIC) ? fs_open_read("/Internal/GILB/PORTRAIT.TXT") : NULL;
    }
    fs_file_t *f = lay_open1(theme_now());

    g_lay_own = f != NULL;
    return f ? f : lay_open1(g_cfg.layout);
}

static const char portrait_layout[] =
#include "gothic_portrait.inc"
    ;

/* The Look's layout parsed into g_lay and g_lrow if it is not already: the file's sections, the
 * built-in's for those it does not have. */
int lay_load(void)
{
    int had = 0;
    const char *name = g_cfg.layout, *th = theme_now();
    int32_t key = (int32_t)((hash(name) ^ hash(th) * 31u) & 0xFFFFu) | (BSI_PORTRAIT << 16);
    src_t s;
    const char *builtin;

    if (g_lay_key == key && g_lay_n)
        return 1;
    /* Fail before replacing any cached coordinates if the built-in
     * layout could not load. The caller can keep the old orientation. */
    builtin = BSI_PORTRAIT ? portrait_layout : ap_lay_builtin();
    if (!builtin)
        return 0;
    memset(g_scroll, 0, sizeof g_scroll);
    g_lay_key = key;
    memset(&s, 0, sizeof s);
    if ((s.f = lay_open()) != NULL) {
        had = parse(&s, 0);
        fs_close(s.f);
    }
    memset(&s, 0, sizeof s);
    s.mem = builtin;
    parse(&s, had | (!BSI_PORTRAIT && had && !(had & 4) ? 4 : 16));
    return 1;
}

/* A screen's section (LS_*) parsed into g_lscr: the file's, else the built-in's. */
int lay_screen(int id)
{
    int had = 0;
    src_t s;

    lay_load();
    if (g_lscr_id == id && g_lscr_key == g_lay_key)
        return 1;
    s_want = id;
    g_lscr_n = 0;
    g_lscr_row = 18;
    s_sstrn = 0;
    memset(&s, 0, sizeof s);
    if ((s.f = lay_open()) != NULL) {        /* (as lay_load: the theme's own, else the setting's) */
        had = parse(&s, 23) & 8;
        fs_close(s.f);
    }
    if (!had) {
        memset(&s, 0, sizeof s);
        if ((s.mem = BSI_PORTRAIT ? portrait_layout : ap_lay_builtin()) != NULL)
            parse(&s, 23);
        for (int i = 0; !BSI_PORTRAIT && id != LS_IDLE && i < g_lscr_n; i++)
            g_lscr[i].y += g_hdr_h - 20;  /* (the built-ins are for the 20 px header: under a taller one) */
    }
    s_want = 0;
    g_lscr_id = (uint8_t)id;
    g_lscr_key = g_lay_key;
    return 1;
}

/* ---- the folder -------------------------------------------------------------------------------- */

static struct { char (*names)[LAY_NAME]; int n, max; } S;

static int found(void *u, const char *name, const fs_ref_t *ref)
{
    size_t len = strlen(name);
    int at;

    (void)u, (void)ref;
    if (fs_scan_stat()->is_dir || len < 5 || name[0] == '.' || strcmp(name + len - 4, ".txt") && strcmp(name + len - 4, ".TXT"))
        return 0;
    if (S.n >= S.max || len - 4 >= LAY_NAME)
        return 0;
    for (at = S.n; at > 0 && strcmp(S.names[at - 1], name) > 0; at--)
        memcpy(S.names[at], S.names[at - 1], LAY_NAME);
    memcpy(S.names[at], name, len - 4);
    S.names[at][len - 4] = 0;
    S.n++;
    return 0;
}

/* The Layout picker's list (ui/screens.c): names[0] "Built-in", then GILB/LAYOUTS/'s files, by name, up
 * to max in all. Returns how many | the Look's current one's place << 8. */
int lay_scan(char (*names)[LAY_NAME], int max)
{
    const char *cur = g_cfg.layout;
    int pick = 0;

    snprintf(names[0], LAY_NAME, "%s", ui_words.built_in);
    S.names = names + 1;
    S.n = 0;
    S.max = max - 1;
    (void)fs_scan(LAY_DIR, found, 0);
    for (int i = 0; i < S.n; i++)
        if (!strcmp(S.names[i], cur))
            pick = i + 1;
    g_lay_key = -1;                      /* (a file may have changed: parsed again at the next draw) */
    return (S.n + 1) | pick << 8;
}
