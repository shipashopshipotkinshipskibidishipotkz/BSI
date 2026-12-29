/* Embedded art for Player, Home and the album grid. Bounded reads, no heap.
 * One cooperative step after display work. The phase window can be overwritten
 * between calls, so keep cursors and entropy state in resident memory. */
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
#include <string.h>
#include <strings.h>
#include "ui/np_extra.h"
#include "drivers/clock.h"
#include "services/lib.h"
#include "services/config.h"
#include "services/scratch.h"

#define COVER_W 56
#define COVER_NAME "cover56.rgb"
#define COVER_HI_NAME "cover112.rgb"
#define s_cover g_np_cover
#define MAX_IMAGE (2u * 1024u * 1024u)
#define FOUR(a,b,c,d) ((uint32_t)(a)<<24 | (b)<<16 | (c)<<8 | (d))

typedef struct { uint32_t pos, len; int front; } picture_t;
static struct {
    fs_ref_t track;
    uint32_t generation, start, steps, reads, opened;
    int png, phase;
    uint32_t pos, end, base, n;
    uint8_t buf[1024];
    int bad;
} in;
enum { DECODING, METADATA, START_IMAGE, VERIFY_HD };

/* time_us is independent of the 10 ms scheduler tick. Check between coded
 * units too, since a flat picture can expand from very little input. */
#define SLICE_US 2000u
#define MAX_STEPS 400u
#define SEEK_STEP 262144u
fs_file_t *g_art_file;
static int due(void)
{
    return in.reads >= 4 || (uint32_t)time_us() - in.start >= SLICE_US;
}

static unsigned byte_in(void)
{
    if (in.bad || in.pos >= in.end) {
        in.bad = 1;
        return 0;
    }
    if (in.pos - in.base >= in.n) {
        uint32_t n = in.end - in.pos;
        if (n > sizeof in.buf)
            n = sizeof in.buf;
        /* Do not walk a long FAT chain to reach a distant metadata atom.
         * Allow a coded unit already in progress to cross a sector boundary. */
        if (in.pos > in.base + in.n + SEEK_STEP || ++in.reads > 6 ||
            (uint32_t)time_us() - in.start >= SLICE_US * 2 ||
            fs_seek(g_art_file, (long)in.pos) != (long)in.pos ||
            fs_read(g_art_file, in.buf, n) != (long)n) {
            in.bad = 1;
            return 0;
        }
        in.base = in.pos;
        in.n = n;
    }
    return in.buf[in.pos++ - in.base];
}

static uint32_t number(int bytes, int sync)
{
    uint32_t n = 0;
    while (bytes--) {
        unsigned b = byte_in();
        if (sync && b >= 128)
            in.bad = 1;
        n = (n << (sync ? 7 : 8)) | b;
    }
    return n;
}

static uint32_t word(void) { return number(2, 0); }
static uint32_t size32(void) { return number(4, 0); }

static int skip(uint32_t n)
{
    if (in.bad || n > in.end - in.pos)
        return 0;
    in.pos += n;
    return 1;
}

static void candidate(picture_t *pic, uint32_t len, unsigned type)
{
    if (in.bad || len < 4 || len > MAX_IMAGE || len > in.end - in.pos ||
        (pic->len && type != 3))
        return;
    uint32_t pos = in.pos;
    uint32_t sig = word();
    if (sig == 0xffd8 || sig == 0x8950)
        *pic = (picture_t){ pos, len, type == 3 };
}

static int terminated(unsigned width, uint32_t stop)
{
    for (unsigned i = 0; i < 2048 && !in.bad && in.pos + width <= stop; i++)
        if (!number(width, 0))
            return !in.bad;
    return 0;
}

static void id3(picture_t *pic)
{
    if (in.end - in.pos < 10 || number(3, 0) != FOUR(0,'I','D','3'))
        return;
    unsigned v = byte_in();
    byte_in();
    unsigned flags = byte_in();
    uint32_t n = number(4, 1);
    if (v < 2 || v > 4 || (flags & 128) || in.bad || n > in.end - in.pos)
        return;
    in.end = in.pos + n;
    if (flags & 64) {
        n = number(4, v == 4);
        if (v == 2 || n < 4 || !skip(v == 4 ? n - 4 : n))
            return;
    }
    for (int i = 0; i < 256 && !pic->front && in.end - in.pos >= (v == 2 ? 6u : 10u); i++) {
        uint32_t id = number(v == 2 ? 3 : 4, 0);
        n = number(v == 2 ? 3 : 4, v == 4);
        unsigned opts = v == 2 ? 0 : word();
        if (!id || !n || in.bad || n > in.end - in.pos)
            break;
        uint32_t stop = in.pos + n;
        if (n >= 6 && !(opts & (v == 4 ? 254u : 255u)) &&
            id == (v == 2 ? FOUR(0,'P','I','C') : FOUR('A','P','I','C'))) {
            /* An uncompressed ID3v2.4 frame may carry a data length indicator. */
            if ((opts & 1) && (n < 10 || number(4, 1) != n - 4)) {
                in.pos = stop;
                continue;
            }
            unsigned enc = byte_in();
            if ((v == 2 ? skip(3) : terminated(1, stop)) && in.pos < stop && enc <= 3) {
                unsigned type = byte_in();
                if (terminated(enc == 1 || enc == 2 ? 2 : 1, stop))
                    candidate(pic, stop - in.pos, type);
            }
        }
        in.pos = stop;
    }
}

static void flac(picture_t *pic)
{
    for (int i = 0; i < 256 && !pic->front; i++) {
        unsigned tag = byte_in();
        uint32_t n = number(3, 0);
        if (in.bad || n > in.end - in.pos)
            break;
        uint32_t stop = in.pos + n;
        if ((tag & 127) == 6 && n >= 32) {
            uint32_t end = in.end;
            in.end = stop;
            uint32_t type = size32();
            if (skip(size32()) && skip(size32()) && skip(16)) {
                uint32_t len = size32();
                candidate(pic, len, type);
            }
            in.end = end;
        }
        in.pos = stop;
        if (tag & 128)
            break;
    }
}

/* Only the metadata cursor is live before the first image is found. */
typedef struct { unsigned depth, atoms; uint32_t form; } chunks_t;

/* A seek on FAT is lazy: the next read walks the cluster chain. Advance
 * toward trailing metadata in bounded increments across UI passes. Never
 * probe the audio payload if its chunk extends to the end of the file. */
static int chunks(chunks_t *c, picture_t *pic)
{
    static const uint32_t path[] = {
        FOUR('m','o','o','v'), FOUR('u','d','t','a'), FOUR('m','e','t','a'),
        FOUR('i','l','s','t'), FOUR('c','o','v','r'), FOUR('d','a','t','a')
    };
    while (c->atoms < 512 && in.end - in.pos >= 8) {
        if (due())
            return -1;
        if (in.pos > in.base + in.n + SEEK_STEP) {
            uint32_t at = in.base + in.n + SEEK_STEP;
            if (fs_seek(g_art_file, at) != (long)at || fs_read(g_art_file, in.buf, 1) != 1)
                return 0;
            in.base = at;
            in.n = 1;
            return -1;
        }
        c->atoms++;
        if (c->form) {
            uint32_t id = size32();
            uint32_t length = size32();
            if (c->form == FOUR('R','I','F','F'))
                length = __builtin_bswap32(length);
            if (in.bad || length > in.end - in.pos)
                return 0;
            if (id == FOUR('I','D','3',' ') || id == FOUR('i','d','3',' ')) {
                in.end = in.pos + length;
                id3(pic);
                break;
            }
            if (!skip(length + (length & 1)))
                break;
            continue;
        }
        uint32_t start = in.pos;
        uint32_t n = size32();
        uint32_t id = size32();
        if (n == 1) {
            if (size32())
                break;
            n = size32();
        }
        if (in.bad || n < in.pos - start || n > in.end - start)
            break;
        if (c->depth == 1 && id == path[2])
            c->depth++;
        if (id != path[c->depth]) {
            in.pos = start + n;
            continue;
        }
        in.end = start + n;
        if (++c->depth == 3 && !skip(4))
            break;
        if (c->depth == 6) {
            if (skip(8))
                candidate(pic, in.end - in.pos, 3);
            break;
        }
    }
    return 0;
}

/* Baseline Huffman JPEG, one interleaved scan. The first four frequencies
 * on each axis suffice for thumbnail-scale samples. The other coefficients
 * are still consumed, so restart intervals and entropy alignment are exact. */
typedef struct {
    uint8_t count[16], *symbols;
    unsigned n;
} huff_t;
/* The preceding accepted predictor is bounded by +/-2048 and the largest
 * DC difference is +/-2047. Keep this field narrow to pay for filter state. */
typedef struct { uint8_t id, q, dc, ac, sx, sy; int16_t pred; } component_t;
typedef struct {
    huff_t h[4];
    uint8_t dc_symbols[2][16], ac_symbols[2][256];
    uint8_t short_ac[2][32];
    component_t c[3];
    uint8_t q[4][64], have, dc_shift, filter;
    uint32_t canary;
    unsigned w, hgt, sx, sy, nc, interval, bits, left;
    int16_t block[12][16];
    unsigned count, rst, x, y, dx, dy, k, decoded;
} jpeg_t;

typedef struct {
    uint16_t count[16], *sym;
} tree_t;

typedef struct {
    uint32_t canary;
    tree_t lit, dist;
    uint16_t symbols[288], distances[32], sum[COVER_W][3];
    unsigned avail, bits, left, written, a, b;
    unsigned width, height, channels, line, x, y, dy;
    unsigned blocks, final, kind, remaining, back;
    uint8_t prev[4];
    unsigned palette, channel;
} png_t;

static union {
    chunks_t chunks;
    jpeg_t image;
    png_t png;
} work;
#define jpg (work.image)

static grid_art_t *tile;
static void store_pixel(unsigned x, unsigned y, uint16_t p)
{
    if (!tile)
        s_cover[y * COVER_W + x] = p;
    else if (!((x | y) & 1))
        tile->pixels[(y / 2) * GRID_SIDE + x / 2] =
            (uint8_t)((p >> 8 & 0xe0) | (p >> 6 & 0x1c) | (p >> 3 & 3));
}

static unsigned bits(unsigned n)
{
    while (jpg.left < n && !in.bad) {
        unsigned b = byte_in();
        if (b == 255 && byte_in() != 0)
            in.bad = 1;
        jpg.bits = (jpg.bits << 8) | b;
        jpg.left += 8;
    }
    if (in.bad)
        return 0;
    jpg.left -= n;
    return (jpg.bits >> jpg.left) & ((1u << n) - 1);
}

static unsigned symbol(const huff_t *t)
{
    unsigned code = 0, index = 0;
    for (int i = 0; i < 16; i++) {
        code = code * 2 + (jpg.left ? (jpg.bits >> --jpg.left) & 1u : bits(1));
        if (code < t->count[i])
            return t->symbols[index + code];
        code -= t->count[i];
        index += t->count[i];
    }
    in.bad = 1;
    return 0;
}

static int extend(unsigned n)
{
    if (!n)
        return 0;
    unsigned v = bits(n);
    return v >= (1u << (n - 1)) ? (int)v : (int)v + 1 - (1 << n);
}

static int block(component_t *c, int16_t *d)
{
    static const uint8_t zig[] = { 0,1,4,8,5,2,3,6,9,12,99,13,10,7,99,99,99,11,14,99,99,99,99,99,15 };
    unsigned n = symbol(&jpg.h[c->dc]);
    if (n > 11 || in.bad)
        return 0;
    c->pred += extend(n);
    int dc = c->pred * jpg.q[c->q][0];
    if (dc < -2048 || dc > 2048)
        return 0;
    if (jpg.dc_shift) {
        /* Progressive JPEG: the interleaved first scan already holds a
         * thumbnail (one DC average per 8x8 block). No coefficient heap. */
        dc *= 1 << (jpg.dc_shift - 1);
        if (dc < -2048 || dc > 2048 || in.bad)
            return 0;
        d[0] = (int16_t)dc;
        return 1;
    }
    if (jpg.filter == 1) {
        d[1] = d[4] = d[5] = 0;
    } else if (!jpg.filter) {
        memset(d, 0, 16 * sizeof *d);
    }
    d[0] = (int16_t)dc;
    /* A mask of 5 addresses just the low 2x2 corner in a 4-column block. */
    unsigned mask = jpg.filter == 2 ? 0 : jpg.filter ? 5 : 15;
    for (unsigned k = 1; k < 64; k++) {
        const huff_t *ac = &jpg.h[c->ac];
        /* Look up short codes only in buffered bits. Never prefetch a restart marker. */
        unsigned fast = jpg.left >= 5 ? jpg.short_ac[c->ac - 2][(jpg.bits >> (jpg.left - 5)) & 31] : 0;
        unsigned rs;
        if (fast) {
            jpg.left -= fast >> 5;
            rs = ac->symbols[fast & 31];
        } else {
            rs = symbol(ac);
        }
        if (!rs)
            break;
        k += rs >> 4;
        n = rs & 15;
        if (k >= 64 || n > 10 || (!n && rs != 240))
            return 0;
        if (k < sizeof zig && !(zig[k] & ~mask)) {
            int v = extend(n) * jpg.q[c->q][k];
            if (v < -4096 || v > 4096)
                return 0;
            d[zig[k]] = (int16_t)v;
        } else if (jpg.left >= n) {
            jpg.left -= n;
        } else {
            (void)bits(n);
        }
    }
    return !in.bad;
}

/* 64 * sqrt(2) * cos((2x+1)k*pi/16), with the DC column scaled by 64. */
static int sample(int b, unsigned x, unsigned y)
{
    static const int8_t basis[8][4] = {
        {64,89,84,75},{64,75,35,-18},{64,50,-35,-89},{64,18,-84,-50},
        {64,-18,-84,50},{64,-50,-35,89},{64,-75,35,18},{64,-89,84,-75}
    };
    const int16_t *d = jpg.block[b];
    if (jpg.dc_shift || jpg.filter == 2)
        return (d[0] + 4) >> 3;
    if (jpg.filter) {
        /* A reduced IDCT retains the four low frequencies when several
         * source pixels contribute to each sub-sample. */
        int u = basis[x & 7][1], v = basis[y & 7][1];
        return (d[0]*4096 + (d[1]*u + d[4]*v)*64 + d[5]*u*v + 16384) >> 15;
    }
    const int8_t *u = basis[x & 7], *v = basis[y & 7];
    int sum = 0;
    for (int j = 0; j < 4; j++) {
        int row = 64*d[0] + u[1]*d[1] + u[2]*d[2] + u[3]*d[3];
        sum += row * v[j];
        d += 4;
    }
    return (sum + 16384) >> 15;
}

static unsigned clip(int x) { return x < 0 ? 0 : x > 255 ? 255 : (unsigned)x; }
static int chroma(unsigned i, unsigned x, unsigned y)
{
    const component_t *c = &jpg.c[i];
    /* frame() accepts only 1:1 or 1:2 sampling on each axis. */
    x >>= c->sx != jpg.sx;
    y >>= c->sy != jpg.sy;
    return sample(i * 4 + y / 8 * c->sx + x / 8, x, y);
}

static uint32_t pixel(unsigned x, unsigned y)
{
    int l = 128 + sample((y / 8) * jpg.sx + x / 8, x, y);
    int cb = 0, cr = 0;
    if (jpg.nc == 3) {
        cb = chroma(1, x, y);
        cr = chroma(2, x, y);
    }
    unsigned r = clip(l + ((359 * cr) >> 8));
    unsigned g = clip(l - ((88 * cb + 183 * cr) >> 8));
    unsigned b = clip(l + ((454 * cb) >> 8));
    return r << 20 | g << 10 | b;
}

/* Interleaved MCU order visits the top-left sub-sample first, bottom-right
 * last, even when the four samples straddle an MCU boundary. Keep independent
 * 10-bit sums in the same transient scratch that the PNG path borrows.
 * Quantize to RGB565 once, after averaging the full-precision samples. */
static void jpeg_output(unsigned x, unsigned y, uint32_t v)
{
    if (jpg.filter) {
        unsigned index = y / 2 * COVER_W + x / 2;
        if ((x | y) & 1)
            v += g_scratch[index];
        if (!(x & y & 1)) {
            g_scratch[index] = v;
            return;
        }
        v = (v + 0x200802u) >> 2;
        x /= 2;
        y /= 2;
    }
    store_pixel(x, y, (uint16_t)(((v >> 12) & 0xf800) | ((v >> 7) & 0x7e0) | ((v >> 3) & 31)));
}

static unsigned marker(void)
{
    if (byte_in() != 255)
        return 0;
    unsigned b;
    do { b = byte_in(); } while (b == 255);
    return b;
}

/* Return -1 to yield, 0 to discard, 1 only when all output is valid.
 * Keep the current decoded MCU across yields. A single tiny block can
 * cover the entire screen thumbnail, so yield during sampling as well. */
static int scan(void)
{
    unsigned mw = 8 * jpg.sx, mh = 8 * jpg.sy;
    unsigned side = jpg.w < jpg.hgt ? jpg.w : jpg.hgt;
    unsigned left = (jpg.w - side) / 2, top = (jpg.hgt - side) / 2;
    unsigned scale = jpg.filter ? 2 : 1, width = scale * COVER_W;
    if (jpg.filter && jpg.canary != g_scratch[SCRATCH_WORDS - 1])
        return 0;
    unsigned samples = 0;
    while (jpg.y < jpg.hgt) {
        if (in.bad)
            return 0;
        if (due())
            return -1;
        if (!jpg.decoded) {
            if (jpg.interval && jpg.count == jpg.interval) {
                jpg.left = jpg.count = 0;
                if (marker() != 0xd0 + (jpg.rst++ & 7))
                    return 0;
                for (unsigned i = 0; i < jpg.nc; i++)
                    jpg.c[i].pred = 0;
            }
            jpg.count++;
            for (unsigned i = 0; i < jpg.nc; i++)
                for (unsigned j = 0; j < jpg.c[i].sx * jpg.c[i].sy; j++)
                    if (!block(&jpg.c[i], jpg.block[4 * i + j]))
                        return 0;
            jpg.decoded = 1;
            jpg.k = jpg.dy;
        }
        while (jpg.dx < width) {
            unsigned x = left + (2 * jpg.dx + 1) * side / (2 * width);
            if (x >= jpg.x + mw)
                break;
            while (jpg.k < width) {
                unsigned y = top + (2 * jpg.k + 1) * side / (2 * width);
                if (y >= jpg.y + mh)
                    break;
                jpeg_output(jpg.dx, jpg.k, pixel(x - jpg.x, y - jpg.y));
                jpg.k++;
                if (tile && (jpg.k & scale))
                    jpg.k += scale;
                if (!(++samples & 15u) && due())
                    return -1;
            }
            jpg.dx++;
            if (tile && (jpg.dx & scale))
                jpg.dx += scale;
            jpg.k = jpg.dy;
        }
        jpg.decoded = 0;
        jpg.x += mw;
        if (jpg.x >= jpg.w) {
            jpg.x = jpg.dx = 0;
            jpg.y += mh;
            while (jpg.dy < width && top + (2 * jpg.dy + 1) * side / (2 * width) < jpg.y) {
                jpg.dy++;
                if (tile && (jpg.dy & scale))
                    jpg.dy += scale;
            }
        }
    }
    unsigned next = marker();
    return !in.bad && (next == 0xd9 || (jpg.dc_shift &&
        (next == 0xc4 || next == 0xda || next == 0xdd)));
}

static int frame(void)
{
    if (byte_in() != 8 || jpg.nc)
        return 0;
    jpg.hgt = word();
    jpg.w = word();
    jpg.nc = byte_in();
    if (!jpg.w || !jpg.hgt || jpg.hgt > 2048 || jpg.w > 2048 || (jpg.nc != 1 && jpg.nc != 3))
        return 0;
    unsigned side = jpg.w < jpg.hgt ? jpg.w : jpg.hgt;
    jpg.filter = side >= 16*COVER_W ? 2 : side >= 4*COVER_W ? 1 : 0;
    jpg.canary = g_scratch[SCRATCH_WORDS - 1];
    for (unsigned i = 0; i < jpg.nc; i++) {
        jpg.c[i].id = byte_in();
        unsigned sub = byte_in();
        if (i == 0) {
            jpg.sx = sub >> 4;
            jpg.sy = sub & 15;
            if (!jpg.sx || !jpg.sy || jpg.sx > 2 || jpg.sy > 2)
                return 0;
        }
        jpg.c[i].sx = sub >> 4;
        jpg.c[i].sy = sub & 15;
        if (!jpg.c[i].sx || !jpg.c[i].sy || jpg.c[i].sx > jpg.sx ||
            jpg.c[i].sy > jpg.sy || (jpg.nc == 1 && sub != 0x11))
            return 0;
        if ((jpg.c[i].q = byte_in()) > 3)
            return 0;
    }
    return 1;
}

static int tables(void)
{
    while (in.pos < in.end && !in.bad) {
        unsigned id = byte_in();
        if (id & ~0x11u)
            return 0;
        huff_t *t = &jpg.h[(id >> 4) * 2 + (id & 1)];
        unsigned room = 1;
        t->n = 0;
        for (unsigned i = 0; i < 16; i++) {
            unsigned n = byte_in();
            if (n >= room * 2)
                return 0;
            room = room * 2 - n;
            t->count[i] = (uint8_t)n;
            t->n += n;
        }
        /* Baseline DC has only categories 0..11. Reserve the full
         * byte alphabet only for the two AC tables. */
        t->symbols = id & 16 ? jpg.ac_symbols[id & 1] : jpg.dc_symbols[id & 1];
        if (!t->n || t->n > (id & 16 ? 256u : 16u))
            return 0;
        for (unsigned i = 0; i < t->n; i++)
            t->symbols[i] = (uint8_t)byte_in();
        if (id & 16) {
            /* Canonical Huffman order. The room check above leaves at least
             * one unused prefix, so every short index fits in five bits. */
            uint8_t *quick = jpg.short_ac[id & 1];
            unsigned end = 0, index = 0;
            memset(quick, 0, 32);
            for (unsigned len = 1; len <= 5; len++)
                for (unsigned i = 0; i < t->count[len - 1]; i++) {
                    unsigned copies = 32u >> len;
                    memset(quick + end, (int)((len << 5) | index++), copies);
                    end += copies;
                }
        }
    }
    return !in.bad;
}

static int jpeg(void)
{
    memset(&jpg, 0, sizeof jpg);
    if (word() != 0xffd8)
        return 0;
    for (unsigned i = 0; i < 128; i++) {
        unsigned tag = marker();
        unsigned len = word();
        if (in.bad || len < 2 || len - 2 > in.end - in.pos)
            return 0;
        uint32_t end = in.end;
        in.end = in.pos + len - 2;
        if (tag == 0xc0 || tag == 0xc2) {
            jpg.dc_shift = tag == 0xc2;
            if (!frame())
                return 0;
        } else if (tag == 0xc4) {
            if (!tables())
                return 0;
        } else if (tag == 0xdb) {
            while (in.pos < in.end && !in.bad) {
                unsigned q = byte_in();
                if (q > 3)
                    return 0;
                for (int j = 0; j < 64; j++)
                    if (!(jpg.q[q][j] = (uint8_t)byte_in()))
                        return 0;
                jpg.have |= 1u << q;
            }
        } else if (tag == 0xdd) {
            jpg.interval = word();
        } else if (tag == 0xda) {
            if (!jpg.nc || byte_in() != jpg.nc)
                return 0;
            for (unsigned j = 0; j < jpg.nc; j++) {
                component_t *c = &jpg.c[j];
                if (byte_in() != c->id || !(jpg.have & (1u << c->q)))
                    return 0;
                unsigned id = byte_in();
                if (id & ~0x11u)
                    return 0;
                c->dc = id >> 4;
                c->ac = 2 + (id & 1);
                if (!jpg.h[c->dc].n || (!jpg.dc_shift && !jpg.h[c->ac].n))
                    return 0;
            }
            unsigned scan_info = number(3, 0);
            if (jpg.dc_shift && scan_info <= 13)
                jpg.dc_shift = (uint8_t)(scan_info + 1);
            else if (jpg.dc_shift || scan_info != 0x003f00)
                return 0;
        } else if (tag == 0xfe || (tag >= 0xe0 && tag <= 0xef)) {
            in.pos = in.end;
        } else {
            return 0;
        }
        if (in.bad || in.pos != in.end)
            return 0;
        in.end = end;
        if (tag == 0xda)
            return scan();
    }
    return 0;
}

/* The job can use the first 28 KiB only while indexing is idle.
 * A sentinel detects other modes borrowing it (USB disk, updater). No
 * lengths or control data are ever trusted to this shared storage. */
#define PNG_ROW ((uint8_t *)g_scratch + 24u * 1024u)
/* Indexed rows are at most 1024 bytes. Their palette fits in the unused
 * part of the 4096-byte row, not in additional resident memory. */
#define PNG_PALETTE (PNG_ROW + 1024)
#define PNG_RECENT ((uint8_t *)g_scratch)
#define PNG_OLDER (PNG_RECENT + 16384)
static unsigned zbyte(png_t *p)
{
    while (!p->avail && !in.bad) {
        if (!skip(4)) { in.bad = 1; break; }  /* previous IDAT CRC */
        p->avail = size32();
        if (size32() != FOUR('I','D','A','T') || p->avail > in.end - in.pos)
            in.bad = 1;
    }
    if (in.bad)
        return 0;
    p->avail--;
    return byte_in();
}

static unsigned getbits(png_t *p, unsigned n)
{
    while (p->left < n) {
        p->bits |= zbyte(p) << p->left;
        p->left += 8;
    }
    unsigned v = p->bits & ((1u << n) - 1);
    p->bits >>= n;
    p->left -= n;
    return v;
}

static int tree(tree_t *t, const uint8_t *lens, unsigned n)
{
    unsigned offsets[16], next = 0, space = 1;
    memset(t->count, 0, sizeof t->count);
    for (unsigned i = 0; i < n; i++)
        t->count[lens[i]]++;
    for (unsigned i = 1; i < 16; i++) {
        offsets[i] = next;
        next += t->count[i];
        if (t->count[i] > 2 * space)
            return 0;
        space = 2 * space - t->count[i];
    }
    for (unsigned i = 0; i < n; i++)
        if (lens[i])
            t->sym[offsets[lens[i]]++] = (uint16_t)i;
    return 1;
}

static unsigned code(png_t *p, const tree_t *t)
{
    unsigned index = 0, v = 0;
    for (unsigned i = 1; i <= 15; i++) {
        v = 2 * v + getbits(p, 1);
        if (v < t->count[i])
            return t->sym[index + v];
        v -= t->count[i];
        index += t->count[i];
    }
    in.bad = 1;
    return 0;
}

static int trees(png_t *p, tree_t *lit, tree_t *dist, int dynamic)
{
    static const uint8_t order[] = {16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15};
    uint8_t lens[320], c[19] = {0};
    unsigned nl = 288, nd = 32;
    if (!dynamic) {
        for (unsigned i = 0; i < 320; i++)
            lens[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : i < 288 ? 8 : 5;
    } else {
        nl = getbits(p, 5) + 257;
        nd = getbits(p, 5) + 1;
        unsigned nc = getbits(p, 4) + 4;
        for (unsigned i = 0; i < nc; i++)
            c[order[i]] = (uint8_t)getbits(p, 3);
        if (!tree(lit, c, 19))
            return 0;
        for (unsigned i = 0; i < nl + nd;) {
            unsigned v = code(p, lit), n = 1;
            if (in.bad || (v == 16 && !i))
                return 0;
            if (v >= 16) {
                n = v == 18 ? 11 + getbits(p, 7) : 3 + getbits(p, v == 16 ? 2 : 3);
                v = v == 16 ? lens[i - 1] : 0;
            }
            if (n > nl + nd - i)
                return 0;
            memset(lens + i, (int)v, n);
            i += n;
        }
    }
    return lens[256] && tree(lit, lens, nl) && tree(dist, lens + nl, nd);
}

/* Keep the last 16 KiB verbatim. PNG filters often encode long runs of
 * small deltas, so keep another 16 KiB as signed nibbles. Code 8 means
 * the byte did not fit. Reject a reference to it instead of guessing. */
static void remember(unsigned n, uint8_t value)
{
    unsigned i = n & 16383u;
    if (n >= 16384u) {
        unsigned v = PNG_RECENT[i];
        unsigned code = v < 8 || v > 248 ? v & 15u : 8u;
        uint8_t *pair = PNG_OLDER + (i >> 1);
        *pair = (uint8_t)((i & 1) ? (*pair & 15u) | code << 4 : (*pair & 240u) | code);
    }
    PNG_RECENT[i] = value;
}

static unsigned recall(const png_t *p)
{
    unsigned i = (p->written - p->back) & 16383u;
    if (p->back <= 16384u)
        return PNG_RECENT[i];
    unsigned v = (PNG_OLDER[i >> 1] >> (4 * (i & 1))) & 15u;
    if (v == 8)
        in.bad = 1;
    return v < 8 ? v : v + 240;
}

static unsigned paeth(int a, int b, int c)
{
    int x = b - c, y = a - c, z = x + y;
    if (x < 0) x = -x;
    if (y < 0) y = -y;
    if (z < 0) z = -z;
    return x <= y && x <= z ? a : y <= z ? b : c;
}

static unsigned coord(unsigned i, unsigned size, unsigned side, unsigned span)
{
    /* Round the first contributing pixel to the nearest centre, also
     * when the footprint spans an even number of source samples. */
    return (size - side) / 2 + ((2 * i + 1) * side + !(span & 1) * COVER_W) /
           (2 * COVER_W) - span / 2;
}

static int emit(png_t *p, unsigned value)
{
    if (p->y == p->height)
        return 0;
    remember(p->written++, (uint8_t)value);
    p->a += value;
    if (p->a >= 65521) p->a -= 65521;
    p->b += p->a;
    if (p->b >= 65521) p->b -= 65521;
    if (!p->x) {
        p->line = value;
        p->x++;
        return value <= 4;
    }
    unsigned j = p->x - 1, n = p->channels;
    unsigned a = j >= n ? PNG_ROW[j - n] : 0, b = PNG_ROW[j], c = j >= n ? p->prev[p->channel] : 0;
    p->prev[p->channel] = (uint8_t)b;
    if (++p->channel == n)
        p->channel = 0;
    if (p->line == 1) value += a;
    if (p->line == 2) value += b;
    if (p->line == 3) value += (a + b) / 2;
    if (p->line == 4) value += paeth(a, b, c);
    PNG_ROW[j] = (uint8_t)value;
    if (p->x++ == p->width * n) {
        unsigned side = p->width < p->height ? p->width : p->height;
        /* Average a centred square instead of picking one source pixel.
         * Keep only one row of sums. A bounded aperture also keeps work
         * between scheduler checks small on large, highly compressed PNGs. */
        unsigned span = side < COVER_W ? 1 : side > 8 * COVER_W ? 8 : side / COVER_W;
        unsigned area = span * span;
        while (p->dy < COVER_W) {
            unsigned row = p->y - coord(p->dy, p->height, side, span);
            if (row >= span)
                break;
            for (unsigned x = 0; x < COVER_W; x += tile ? 2 : 1) {
                uint8_t *q = PNG_ROW + coord(x, p->width, side, span) * n;
                if (span == 1 && !p->palette) {
                    unsigned r = q[0], g = n <= 2 ? r : q[1], blue = n <= 2 ? r : q[2];
                    store_pixel(x, p->dy, (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | (blue >> 3)));
                    continue;
                }
                unsigned r = p->sum[x][0], g = p->sum[x][1], blue = p->sum[x][2];
                for (unsigned i = 0; i < span; i++, q += n) {
                    if (p->palette) {
                        if (*q >= p->palette)
                            return 0;
                        uint8_t *color = PNG_PALETTE + 3 * *q;
                        r += color[0];
                        g += color[1];
                        blue += color[2];
                    } else {
                        r += q[0];
                        g += n <= 2 ? q[0] : q[1];
                        blue += n <= 2 ? q[0] : q[2];
                    }
                }
                if (row + 1 == span) {
                    r = (r + area/2) / area;
                    g = (g + area/2) / area;
                    blue = (blue + area/2) / area;
                    store_pixel(x, p->dy, (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | (blue >> 3)));
                    r = g = blue = 0;
                }
                p->sum[x][0] = (uint16_t)r;
                p->sum[x][1] = (uint16_t)g;
                p->sum[x][2] = (uint16_t)blue;
            }
            if (row + 1 < span)
                break;
            p->dy += tile ? 2 : 1;
        }
        p->y++;
        p->x = 0;
    }
    return 1;
}

static int inflate_png(png_t *p)
{
    /* A stored run or a back-reference may span several passes. */
    unsigned chunk = 0;
    while (!in.bad) {
        if (!(chunk++ & 63u) && due())
            return -1;
        if (p->remaining) {
            unsigned v = p->back ? recall(p) : zbyte(p);
            if (!emit(p, v))
                return 0;
            p->remaining--;
            continue;
        }
        if (!p->kind) {
            if (p->final) {
                uint32_t sum = 0;
                for (int j = 0; j < 4; j++)
                    sum = (sum << 8) | zbyte(p);
                return !in.bad && p->y == p->height && sum == (p->b << 16 | p->a);
            }
            if (++p->blocks > 4096)
                return 0;
            p->final = getbits(p, 1);
            p->kind = getbits(p, 2);
            if (!p->kind) {
                p->left = p->bits = p->back = 0;
                p->remaining = getbits(p, 16);
                if ((p->remaining ^ getbits(p, 16)) != 65535)
                    return 0;
            } else if (p->kind == 3 || !trees(p, &p->lit, &p->dist, p->kind == 2))
                return 0;
            if (due() && !in.bad)
                return -1;
            continue;
        }
        unsigned v = code(p, &p->lit);
        if (v == 256) {
            p->kind = 0;
        } else if (v < 256) {
            if (!emit(p, v))
                return 0;
        } else {
            if (v > 285)
                return 0;
            unsigned k = v - 257, extra = k < 8 ? 0 : k / 4 - 1;
            p->remaining = v == 285 ? 258 : k < 8 ? k + 3 :
                3 + ((4 + (k & 3)) << extra) + getbits(p, extra);
            unsigned d = code(p, &p->dist);
            if (d >= 30)
                return 0;
            extra = d < 4 ? 0 : d / 2 - 1;
            p->back = d < 4 ? d + 1 : 1 + ((2 + (d & 1)) << extra) + getbits(p, extra);
            if (p->back > p->written || p->back > 32768u)
                return 0;
        }
    }
    return 0;
}

static int png(void)
{
    png_t *p = &work.png;
    memset(p, 0, sizeof *p);
    p->lit.sym = p->symbols;
    p->dist.sym = p->distances;
    p->a = 1;
    if (size32() != 0x89504e47 || size32() != 0x0d0a1a0a || size32() != 13 ||
        size32() != FOUR('I','H','D','R'))
        return 0;
    p->width = size32();
    p->height = size32();
    if (!p->width || !p->height || p->width > 1024 || p->height > 1024 || byte_in() != 8)
        return 0;
    unsigned type = byte_in();
    p->channels = type == 0 || type == 3 ? 1 : type == 2 ? 3 : type == 4 ? 2 : type == 6 ? 4 : 0;
    if (!p->channels || number(3, 0) || !skip(4))
        return 0;
    for (int i = 0; i < 128; i++) {
        unsigned n = size32();
        unsigned id = size32();
        if (in.bad || in.end - in.pos < 4 || n > in.end - in.pos - 4)
            return 0;
        if (type == 3 && id == FOUR('P','L','T','E')) {
            if (!n || n > 768 || n % 3 || p->palette)
                return 0;
            p->palette = n / 3;
            for (unsigned j = 0; j < n; j++)
                PNG_PALETTE[j] = (uint8_t)byte_in();
            n = 0;
        } else if (id == FOUR('I','D','A','T')) {
            if (type == 3 && !p->palette)
                return 0;
            p->avail = n;
            unsigned header = getbits(p, 8) << 8;
            header |= getbits(p, 8);
            if (in.bad || header % 31 || (header & 0x0f20) != 0x0800 || (header >> 12) > 7)
                return 0;
            memset(PNG_ROW, 0, p->width * p->channels);
            return inflate_png(p);
        }
        if (!skip(n + 4))
            return 0;
    }
    return 0;
}


/* Content-based SD cache. Sampling avoids reading the entire picture on a hit.
 * 32 buckets of 32 files keep FAT directory walks and growth bounded. The
 * file is private to this format, never the audio folder's RGB sidecar.
 * The first 28 KiB of scratch is available before decode and after it ends. */
#define ART_DIR "/SD/GILB/ART1"
#define ART_MAGIC 0x31415342u   /* BSA1 */
typedef struct {
    uint32_t magic, length, sample[3], bytes, sum;
} art_header_t;
static art_header_t key;
static char destination[36];
static unsigned bucket;
uint8_t g_art_save;
extern uint8_t lib_sd_wrote;   /* lib_job.c syncs SD when storage is ready */

static uint32_t checksum(uint32_t h, const void *data, unsigned n)
{
    const uint8_t *p = data;
    while (n--)
        h = (h ^ *p++) * 16777619u;
    return h;
}

/* Studio builds ART2 offline. It has a 56px fallback plus an aligned 112px
 * image read by display band, never a second full-size resident buffer. */
#define HD_MAGIC 0x32415342u
#define HD_BYTES (112u * 112u * 2u)
#define HD_START 6656u
static const char *const hd_root[] = { "/Internal/GILB/ART2", "/SD/GILB/ART2" };

static unsigned hd_volumes(void)
{
    static unsigned checked, ready;
    static uint32_t generation;
    unsigned mounted = g_lib.mounted[0] | (g_lib.mounted[1] << 1);
    if (checked != mounted || generation != g_lib.changed) {
        checked = mounted;
        generation = g_lib.changed;
        ready = 0;
        for (int i = 0; i < 2; i++)
            if ((mounted & (1u << i)) && fs_exists(hd_root[i]))
                ready |= 1u << i;
    }
    return ready;
}

typedef struct { char name[8]; fs_ref_t ref; } hd_entry_t;
static int find_hd(void *context, const char *name, const fs_ref_t *r)
{
    hd_entry_t *e = context;
    if (r->size != HD_START + HD_BYTES || (r->flags & FS_REF_DIR) || strcasecmp(e->name, name))
        return 0;
    e->ref = *r;
    return 1;
}

static void cached_small(void)
{
    if (!tile)
        memcpy(s_cover, g_scratch, sizeof s_cover);
    else {
        const uint8_t *raw = (const uint8_t *)g_scratch;
        for (unsigned y = 0; y < COVER_W; y += 2)
            for (unsigned x = 0; x < COVER_W; x += 2) {
                unsigned j = 2 * (y * COVER_W + x);
                store_pixel(x, y, (uint16_t)(raw[j] | raw[j + 1] << 8));
            }
    }
}

static int lookup_hd(unsigned slot, uint32_t hash)
{
    unsigned volumes = hd_volumes();
    for (unsigned i = 0; i < 2; i++) {
        unsigned v = (in.track.vol & 1u) ^ i;
        if (!(volumes & (1u << v)))
            continue;
        hd_entry_t e = { 0 };
        char path[32];
        snprintf(path, sizeof path, "%s/%02X", hd_root[v], slot >> 5);
        snprintf(e.name, sizeof e.name, "%02X.BIN", slot & 31);
        if (fs_scan(path, find_hd, &e) < 0 || !e.ref.size)
            continue;
        fs_file_t *f = fs_open_ref(&e.ref);
        if (!f)
            continue;
        art_header_t h;
        uint32_t sum;
        if (fs_read(f, &h, sizeof h) != sizeof h || h.magic != HD_MAGIC ||
            h.length != key.length || memcmp(h.sample, key.sample, sizeof h.sample) ||
            h.bytes != sizeof s_cover || fs_read(f, g_scratch, sizeof s_cover) != sizeof s_cover ||
            checksum(hash, g_scratch, sizeof s_cover) != h.sum) {
            fs_close(f);
            continue;
        }
        cached_small();
        if (tile || fs_read(f, &sum, sizeof sum) != sizeof sum || fs_seek(f, HD_START) != HD_START) {
            fs_close(f);
            return 1;
        }
        /* Reuse the cooperative reader. A switch of track/card or a busy
         * decoder cancels it just like a regular embedded picture. */
        fs_close(g_art_file);
        g_art_file = f;
        g_np_cover_hi = e.ref;
        in.phase = VERIFY_HD;
        in.pos = 0;
        in.base = hash;
        in.end = sum;
        return -1;
    }
    return 0;
}

static int verify_hd(void)
{
    unsigned n = HD_BYTES - in.pos;
    if (n > 4096) n = 4096;
    if (fs_read(g_art_file, g_scratch, n) == (long)n) {
        in.base = checksum(in.base, g_scratch, n);
        in.pos += n;
        if (in.pos < HD_BYTES)
            return -1;
        if (in.base == in.end)
            return 3;
    }
    g_np_cover_hi.size = 0;
    return 1;
}

static int cache_lookup(const picture_t *pic)
{
    if (!pic->len)
        return 0;
    unsigned n = pic->len < 256 ? pic->len : 256;
    key.magic = ART_MAGIC;
    key.length = pic->len;
    for (unsigned i = 0; i < 3; i++) {
        unsigned at = pic->pos + (pic->len - n) * i / 2;
        if (!i || n < pic->len) {
            if (at - in.base <= in.n && n <= in.n - (at - in.base))
                memcpy(g_scratch, in.buf + (at - in.base), n);
            else if (fs_seek(g_art_file, at) != (long)at || fs_read(g_art_file, g_scratch, n) != (long)n)
                return 0;
        }
        key.sample[i] = checksum(2166136261u, g_scratch, n);
    }
    const unsigned id_len = offsetof(art_header_t, bytes);
    uint32_t hash = checksum(2166136261u, &key, id_len);
    unsigned slot = (hash ^ (hash >> 16)) & 1023;
    int hd = lookup_hd(slot, hash);
    if (hd || !g_lib.mounted[1])
        return hd;
    bucket = slot >> 5;
    snprintf(destination, sizeof destination, ART_DIR "/%02X/%02X.BIN", bucket, slot & 31);
    fs_file_t *f = fs_open_read(destination);
    if (!f) {
        if (fs_exists(destination))
            destination[0] = 0;   /* inaccessible file */
        return 0;
    }
    art_header_t h;
    long size = fs_file_size(f);
    int ok = 0;
    if (fs_read(f, &h, sizeof h) != sizeof h || h.magic != ART_MAGIC) {
        destination[0] = 0;      /* never overwrite unrelated files */
    } else if (!memcmp(&h, &key, id_len) &&
               (h.bytes == sizeof s_cover || (tile && h.bytes == sizeof tile->pixels)) &&
               size == (long)(sizeof h + h.bytes) && fs_read(f, g_scratch, h.bytes) == (long)h.bytes &&
               checksum(hash, g_scratch, h.bytes) == h.sum) {
        if (tile && h.bytes == sizeof tile->pixels)
            memcpy(tile->pixels, g_scratch, h.bytes);
        else
            cached_small();
        ok = 1;
    }
    fs_close(f);
    if (ok)
        destination[0] = 0;
    return ok;
}

/* Called after the completed thumbnail has been presented. Only ever one
 * pending write. No file handles survive this call, even on a short write. */
void cover_save(void)
{
    if (!g_art_save)
        return;
    /* Avoid starting FAT updates on the card we are skipping through.
     * The caller cancels this pending save if a newer track arrives. */
    if (!tile && in.track.vol == 1 && (uint32_t)time_us() - in.opened < 3000000u)
        return;
    g_art_save = 0;
    if (!g_lib.mounted[1] || !g_lib.writable[1] || g_lib.busy ||
        in.generation != g_lib.changed || !g_cfg.embedded_art ||
        (tile && (tile->state != GRID_READY || memcmp(&tile->track, &in.track, sizeof in.track))))
        return;
    char dir[28];
    snprintf(dir, sizeof dir, ART_DIR "/%02X", bucket);
    lib_sd_wrote = 1;
    if ((!fs_exists("/SD/GILB") && fs_mkdir("/SD/GILB")) ||
        (!fs_exists(ART_DIR) && fs_mkdir(ART_DIR)) || (!fs_exists(dir) && fs_mkdir(dir)))
        return;
    const void *pixels = tile ? (void *)tile->pixels : (void *)s_cover;
    key.bytes = tile ? sizeof tile->pixels : sizeof s_cover;
    key.sum = checksum(checksum(2166136261u, &key, offsetof(art_header_t, bytes)), pixels, key.bytes);
    uint8_t *buf = (uint8_t *)g_scratch;
    memcpy(buf, &key, sizeof key);
    memcpy(buf + sizeof key, pixels, key.bytes);
    fs_file_t *f = fs_open_write(destination);
    if (f) {
        /* fs_target switches the directory entry at close. An interrupted
         * record fails the length/checksum checks on the next lookup. */
        (void)fs_write(f, buf, sizeof key + key.bytes);
        fs_close(f);
    }
}

static int locate(picture_t *pic)
{
    uint32_t sig = size32();
    if (sig == FOUR('f','L','a','C')) {
        flac(pic);
    } else if ((sig >> 8) == FOUR(0,'I','D','3')) {
        in.pos = 0;
        id3(pic);
    } else {
        uint32_t second = size32();
        work.chunks = (chunks_t){ 0 };
        if (sig == FOUR('R','I','F','F') || sig == FOUR('F','O','R','M')) {
            uint32_t type = size32();
            if (sig == FOUR('R','I','F','F')) {
                if (type != FOUR('W','A','V','E'))
                    return 0;
                second = __builtin_bswap32(second);
            } else if (type != FOUR('A','I','F','F') && type != FOUR('A','I','F','C'))
                return 0;
            if (in.bad || second < 4 || second > in.end - 8)
                return 0;
            in.end = second + 8;
            work.chunks.form = sig;
        } else if (second == FOUR('f','t','y','p'))
            in.pos = 0;
        else
            return 0;
        in.phase = METADATA;
        return chunks(&work.chunks, pic);
    }
    return 0;
}

static int start_decode(const picture_t *pic)
{
    if (in.bad || !pic->len)
        return 0;
    in.phase = DECODING;
    in.pos = pic->pos;
    in.end = pic->pos + pic->len;
    unsigned kind = byte_in();
    in.pos = pic->pos;
    if (in.bad)
        return 0;
    /* Cache samples move the file cursor to the end of the image. Keep a
     * bookmark for the return trip, especially after a multi-MB data chunk. */
    int cache = g_lib.mounted[1] || hd_volumes();
    if (cache) {
        if (pic->pos > SEEK_STEP &&
            (fs_seek(g_art_file, pic->pos) != (long)pic->pos || fs_mark(g_art_file)))
            return 0;
        int hit = cache_lookup(pic);
        if (hit)
            return hit;
    }
    in.png = kind == 0x89;
    if (cache || due()) {
        in.phase = START_IMAGE;
        return -1;
    }
    return in.png ? png() : jpeg();
}

static int begin(const fs_ref_t *t)
{
    destination[0] = 0;
    if (t->size < 10 || t->size > 0x7fffffffu)
        return 0;
    g_art_file = fs_open_ref(t);
    if (!g_art_file)
        return 0;
    in.track = *t;
    in.opened = in.start;
    in.generation = g_lib.changed;
    in.pos = in.base = in.n = in.bad = 0;
    in.steps = 1;
    in.end = t->size;
    in.png = 0;
    picture_t pic = { 0 };
    return locate(&pic) < 0 ? -1 : start_decode(&pic);
}

/* One outstanding reader. An SD removal invalidates an open handle in
 * fs_target. Switching song, grid slot or volume abandons the old job. */
static int embedded(const fs_ref_t *t, grid_art_t *target)
{
    int result;
    g_art_save = 0;
    in.start = (uint32_t)time_us();
    in.reads = 0;
    if (g_art_file && (g_lib.busy || tile != target || in.generation != g_lib.changed ||
                       memcmp(&in.track, t, sizeof *t))) {
        fs_close(g_art_file);
        g_art_file = NULL;
    }
    if (g_lib.busy)
        return -1;
    tile = target;
    if (!g_art_file)
        result = begin(t);
    else if (++in.steps >= MAX_STEPS)
        result = 0;
    else if (in.phase == VERIFY_HD)
        result = verify_hd();
    else if (in.phase == METADATA) {
        picture_t pic = { 0 };
        result = chunks(&work.chunks, &pic) < 0 ? -1 : start_decode(&pic);
    } else if (in.phase == START_IMAGE) {
        in.phase = DECODING;
        result = in.png ? png() : jpeg();
    } else if (in.png)
        result = work.png.canary == g_scratch[SCRATCH_WORDS - 1]
            ? inflate_png(&work.png) : 0;
    else
        result = scan();
    if (result == -1 && in.png)
        work.png.canary = g_scratch[SCRATCH_WORDS - 1];  /* lib_job.c's shared buffer canary */
    if (result == 1 && destination[0] && g_lib.writable[1])
        g_art_save = 1;
    if (result != -1 && g_art_file) {
        fs_close(g_art_file);
        g_art_file = NULL;
    }
    return result;
}

int cover_grid(grid_art_t *target)
{
    return embedded(&target->track, target);
}

static int cover_find(void *u, const char *name, const fs_ref_t *r)
{
    fs_ref_t *c = u;                     /* c[0] cover56.rgb, c[1] cover112.rgb */

    if (r->flags & FS_REF_DIR)
        return 0;
    if (r->size == sizeof s_cover && !strcasecmp(name, COVER_NAME))
        c[0] = *r;
    else if (r->size == 4u * sizeof s_cover && !strcasecmp(name, COVER_HI_NAME))
        c[1] = *r;
    return c[0].size && c[1].size;
}

/* A folder may have only the large cover. Sample it once for the idle card and
 * the other views that use the small buffer. Never read it on each idle tick. */
static int small_from_large(fs_file_t *f)
{
    uint16_t row[2 * COVER_W];

    for (int y = 0; y < COVER_W; y++) {
        long at = (long)y * 2 * sizeof row;
        if (fs_seek(f, at) != at || fs_read(f, row, sizeof row) != (long)sizeof row)
            return 0;
        for (int x = 0; x < COVER_W; x++)
            s_cover[y * COVER_W + x] = row[2 * x];
    }
    return 1;
}

/* bit 0: the thumbnail for track t is in s_cover; bit 1: g_np_cover_hi names its sharp one */
static int cover_read(const fs_ref_t *t)
{
    fs_ref_t d = { .clus = t->pclus, .size = t->psize, .vol = t->vol,
                   .flags = (uint8_t)(FS_REF_DIR | ((t->flags & FS_REF_PCONTIG) ? FS_REF_CONTIG : 0)) }, c[2];
    fs_file_t *f;
    int got = 0;

    if (!g_art_file || in.phase != VERIFY_HD)
        g_np_cover_hi.size = 0;
    int art = g_cfg.embedded_art ? embedded(t, NULL) : 0;
    if (art)
        return art;
    c[0].size = c[1].size = 0;
    if (fs_scan_ref(&d, cover_find, c) < 0)
        c[0].size = c[1].size = 0;
    g_np_cover_hi = c[1];
    if (c[0].size && (f = fs_open_ref(&c[0]))) {
        got = fs_read(f, s_cover, sizeof s_cover) == (long)sizeof s_cover;
        fs_close(f);
    }
    if (!got && c[1].size && (f = fs_open_ref(&c[1]))) {
        got = small_from_large(f);
        fs_close(f);
    }
    return got | (c[1].size ? 2 : 0);
}

/* Sample one in four pixels. Weighted hue bins keep a bright detail from
 * being averaged to grey by its complementary background. Pastel endpoints
 * keep labels readable against both the dark surface and the active tab. */
uint16_t g_cover_tone;
static uint16_t dominant(void)
{
    static const uint16_t tones[12] = { 0xfc30, 0xfd6d, 0xfed0, 0xc76d, 0x7f31, 0x76f9,
                                        0x6f3f, 0x657f, 0x8cdf, 0xbc9f, 0xf49e, 0xfc57 };
    unsigned counts[12] = {0}, best = 0;
    for (int y = 0; y < 56; y += 2)
        for (int x = 0; x < 56; x += 2) {
            unsigned p = s_cover[y * 56 + x];
            int r = p >> 11, g = (p >> 6) & 31, b = p & 31;
            int hi = r > g ? r : g, lo = r < g ? r : g;
            if (b > hi) hi = b;
            if (b < lo) lo = b;
            int d = hi - lo;
            if (hi < 6 || d < 4) continue;
            int h = hi == r ? 12*d + 2*(g-b) : hi == g ? 4*d + 2*(b-r) : 8*d + 2*(r-g);
            unsigned bin = ((h + d/2) / d) % 12;
            counts[bin] += (unsigned)(d * (hi + 8));
            if (counts[bin] > counts[best]) best = bin;
        }
    return counts[best] >= 1800 ? tones[best] : 0;
}

int cover_load(const fs_ref_t *t)
{
    int result = cover_read(t);
    if (result > 0)
        g_cover_tone = (result & 1) ? dominant() : 0;
    return result;
}
