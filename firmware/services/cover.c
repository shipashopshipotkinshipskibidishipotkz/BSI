/* Embedded art for Player, Home and the album grid. Bounded reads, no heap, no file writes.
 * Runs synchronously from the phase overlay between nav_tick and ui_render.
 * Decode only the display samples. Keep audio fed while walking larger images. */
#include <stdint.h>
#include <string.h>
#include <strings.h>
#include "ui/np_extra.h"
#include "audio/audio.h"
#include "services/watchdog.h"
#include "services/lib.h"
#include "services/scratch.h"

#define COVER_W 56
#define COVER_NAME "cover56.rgb"
#define COVER_HI_NAME "cover112.rgb"
#define s_cover g_np_cover
#define MAX_IMAGE (2u * 1024u * 1024u)
#define FOUR(a,b,c,d) ((uint32_t)(a)<<24 | (b)<<16 | (c)<<8 | (d))

typedef struct { uint32_t pos, len; int front; } picture_t;
static struct {
    fs_file_t *file;
    uint32_t pos, end, base, n;
    uint8_t buf[1024];
    int bad;
} in;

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
        if (fs_seek(in.file, (long)in.pos) != (long)in.pos ||
            fs_read(in.file, in.buf, n) != (long)n) {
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
    in.pos = 3;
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
        if (n >= 6 && !(opts & 255) &&
            id == (v == 2 ? FOUR(0,'P','I','C') : FOUR('A','P','I','C'))) {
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

/* Follow the metadata path, jumping over mdat even if moov follows the music. */
static void mp4(picture_t *pic)
{
    static const uint32_t path[] = {
        FOUR('m','o','o','v'), FOUR('u','d','t','a'), FOUR('m','e','t','a'),
        FOUR('i','l','s','t'), FOUR('c','o','v','r'), FOUR('d','a','t','a')
    };
    unsigned depth = 0;
    in.pos = 0;
    for (int i = 0; i < 512 && in.end - in.pos >= 8; i++) {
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
        if (depth == 1 && id == path[2])
            depth++;
        if (id != path[depth]) {
            in.pos = start + n;
            continue;
        }
        in.end = start + n;
        if (++depth == 3 && !skip(4))
            break;
        if (depth == 6) {
            if (skip(8))
                candidate(pic, in.end - in.pos, 3);
            break;
        }
    }
}

/* Baseline Huffman JPEG, one interleaved scan. The first four frequencies
 * on each axis suffice for thumbnail-scale samples. The other coefficients
 * are still consumed, so restart intervals and entropy alignment are exact. */
typedef struct {
    uint8_t count[16], symbols[256];
    unsigned n;
} huff_t;
typedef struct { unsigned id, q, dc, ac, sx, sy; int pred; } component_t;
typedef struct {
    huff_t h[4];
    component_t c[3];
    uint8_t q[4][64], have;
    unsigned w, hgt, sx, sy, nc, interval, bits, left;
    int16_t block[12][16];
} jpeg_t;
typedef union {
    jpeg_t image;
    uint8_t history[4096];
} art_work_t;
_Static_assert(sizeof(art_work_t) == 4096, "phase scratch");
#if defined(RECHORD_AP_BUILD) && !defined(RECHORD_SIM)
extern art_work_t __art_work;
#else
static art_work_t __art_work;
#endif
#define jpg (__art_work.image)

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
        code = code * 2 + bits(1);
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
    memset(d, 0, 16 * sizeof *d);
    d[0] = (int16_t)dc;
    for (unsigned k = 1; k < 64; k++) {
        unsigned rs = symbol(&jpg.h[c->ac]);
        if (!rs)
            break;
        k += rs >> 4;
        n = rs & 15;
        if (k >= 64 || n > 10 || (!n && rs != 240))
            return 0;
        int v = extend(n) * jpg.q[c->q][k];
        if (k < sizeof zig && zig[k] < 16) {
            if (v < -4096 || v > 4096)
                return 0;
            d[zig[k]] = (int16_t)v;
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
    int sum = 0;
    for (int j = 0; j < 4; j++) {
        int row = 0;
        for (int i = 0; i < 4; i++)
            row += basis[x & 7][i] * d[j * 4 + i];
        sum += row * basis[y & 7][j];
    }
    return (sum + 16384) >> 15;
}

static unsigned clip(int x) { return x < 0 ? 0 : x > 255 ? 255 : (unsigned)x; }
static int chroma(unsigned i, unsigned x, unsigned y)
{
    const component_t *c = &jpg.c[i];
    x = x * c->sx / jpg.sx;
    y = y * c->sy / jpg.sy;
    return sample(i * 4 + y / 8 * c->sx + x / 8, x, y);
}

static uint16_t pixel(unsigned x, unsigned y)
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
    return (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3));
}


static unsigned marker(void)
{
    if (byte_in() != 255)
        return 0;
    unsigned b;
    do { b = byte_in(); } while (b == 255);
    return b;
}

static int scan(void)
{
    unsigned count = 0, rst = 0, dy = 0;
    unsigned mw = 8 * jpg.sx, mh = 8 * jpg.sy;
    unsigned side = jpg.w < jpg.hgt ? jpg.w : jpg.hgt;
    unsigned left = (jpg.w - side) / 2, top = (jpg.hgt - side) / 2;
    unsigned xs[COVER_W], ys[COVER_W];
    for (unsigned i = 0; i < COVER_W; i++) {
        unsigned offset = (2 * i + 1) * side / (2 * COVER_W);
        xs[i] = left + offset;
        ys[i] = top + offset;
    }
    for (unsigned y = 0; y < jpg.hgt; y += mh) {
        unsigned dx = 0;
        for (unsigned x = 0; x < jpg.w; x += mw) {
            if (jpg.interval && count == jpg.interval) {
                jpg.left = count = 0;
                if (marker() != 0xd0 + (rst++ & 7))
                    return 0;
                for (unsigned i = 0; i < jpg.nc; i++)
                    jpg.c[i].pred = 0;
            }
            count++;
            for (unsigned i = 0; i < jpg.nc; i++)
                for (unsigned j = 0; j < jpg.c[i].sx * jpg.c[i].sy; j++)
                    if (!block(&jpg.c[i], jpg.block[4 * i + j]))
                        return 0;
            while (dx < COVER_W && xs[dx] < x + mw) {
                for (unsigned k = dy; k < COVER_W && ys[k] < y + mh; k++)
                    store_pixel(dx, k, pixel(xs[dx] - x, ys[k] - y));
                dx++;
            }
        }
        while (dy < COVER_W && ys[dy] < y + mh)
            dy++;
        watchdog_feed();
        audio_poll();
    }
    return marker() == 0xd9 && !in.bad;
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
        if (!t->n || t->n > sizeof t->symbols)
            return 0;
        for (unsigned i = 0; i < t->n; i++)
            t->symbols[i] = (uint8_t)byte_in();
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
        if (tag == 0xc0) {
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
                if (!jpg.h[c->dc].n || !jpg.h[c->ac].n)
                    return 0;
            }
            if (number(3, 0) != 0x003f00)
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

/* PNG with 8-bit channels and no interlace. Inflate one row at a time.
 * The job's 28 KiB (lib_int.h) plus the phase tail hold the DEFLATE window.
 * Never touch the index cache or borrow the job's space during a scan. */
typedef struct {
    uint16_t count[16], sym[288];
} tree_t;

typedef struct {
    unsigned avail, bits, left, written, a, b;
    unsigned width, height, channels, line, x, y, dy;
    uint8_t row[4096], prev[4];
} png_t;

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

static uint8_t *history(unsigned n)
{
    n &= 32767;
    return n < 28672 ? (uint8_t *)g_scratch + n : __art_work.history + (n - 28672);
}

static unsigned paeth(int a, int b, int c)
{
    int x = b - c, y = a - c, z = x + y;
    if (x < 0) x = -x;
    if (y < 0) y = -y;
    if (z < 0) z = -z;
    return x <= y && x <= z ? a : y <= z ? b : c;
}

static unsigned coord(unsigned i, unsigned size, unsigned side)
{
    return (size - side) / 2 + (2 * i + 1) * side / (2 * COVER_W);
}

static int emit(png_t *p, unsigned value)
{
    if (p->y == p->height)
        return 0;
    *history(p->written++) = (uint8_t)value;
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
    unsigned a = j >= n ? p->row[j - n] : 0, b = p->row[j], c = j >= n ? p->prev[j % n] : 0;
    p->prev[j % n] = (uint8_t)b;
    if (p->line == 1) value += a;
    if (p->line == 2) value += b;
    if (p->line == 3) value += (a + b) / 2;
    if (p->line == 4) value += paeth(a, b, c);
    p->row[j] = (uint8_t)value;
    if (p->x++ == p->width * n) {
        unsigned side = p->width < p->height ? p->width : p->height;
        while (p->dy < COVER_W && coord(p->dy, p->height, side) == p->y) {
            for (unsigned x = 0; x < COVER_W; x++) {
                uint8_t *q = p->row + coord(x, p->width, side) * n;
                unsigned r = q[0], g = n == 1 ? r : q[1], blue = n == 1 ? r : q[2];
                store_pixel(x, p->dy, (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | (blue >> 3)));
            }
            p->dy++;
        }
        p->y++;
        p->x = 0;
        watchdog_feed();
        audio_poll();
    }
    return 1;
}

static int inflate_png(png_t *p)
{
    tree_t lit, dist;
    unsigned header = getbits(p, 8) << 8;
    header |= getbits(p, 8);
    if (header % 31 || (header & 0x0f20) != 0x0800 || (header >> 12) > 7)
        return 0;
    for (int i = 0; i < 4096 && !in.bad; i++) {
        unsigned final = getbits(p, 1);
        unsigned kind = getbits(p, 2);
        if (!kind) {
            p->left = p->bits = 0;
            unsigned n = getbits(p, 16);
            if ((n ^ getbits(p, 16)) != 65535)
                return 0;
            while (n--)
                if (!emit(p, zbyte(p)) || in.bad)
                    return 0;
        } else {
            if (kind == 3 || !trees(p, &lit, &dist, kind == 2))
                return 0;
            while (!in.bad) {
                unsigned v = code(p, &lit);
                if (v == 256)
                    break;
                if (v < 256) {
                    if (!emit(p, v))
                        return 0;
                    continue;
                }
                if (v > 285)
                    return 0;
                unsigned k = v - 257, extra = k < 8 ? 0 : k / 4 - 1;
                unsigned len = v == 285 ? 258 : k < 8 ? k + 3 :
                    3 + ((4 + (k & 3)) << extra) + getbits(p, extra);
                unsigned d = code(p, &dist);
                if (d >= 30)
                    return 0;
                extra = d < 4 ? 0 : d / 2 - 1;
                unsigned back = d < 4 ? d + 1 : 1 + ((2 + (d & 1)) << extra) + getbits(p, extra);
                if (in.bad || back > p->written)
                    return 0;
                while (len--)
                    if (!emit(p, *history(p->written - back)))
                        return 0;
            }
        }
        if (final) {
            uint32_t sum = 0;
            for (int j = 0; j < 4; j++)
                sum = (sum << 8) | zbyte(p);
            return !in.bad && p->y == p->height && sum == (p->b << 16 | p->a);
        }
    }
    return 0;
}

static int png(void)
{
    png_t p = { .a = 1 };
    if (size32() != 0x89504e47 || size32() != 0x0d0a1a0a || size32() != 13 ||
        size32() != FOUR('I','H','D','R'))
        return 0;
    p.width = size32();
    p.height = size32();
    if (!p.width || !p.height || p.width > 1024 || p.height > 1024 || byte_in() != 8)
        return 0;
    unsigned type = byte_in();
    p.channels = type == 0 ? 1 : type == 2 ? 3 : type == 6 ? 4 : 0;
    if (!p.channels || number(3, 0) || !skip(4))
        return 0;
    for (int i = 0; i < 128; i++) {
        unsigned n = size32();
        unsigned id = size32();
        if (in.bad || in.end - in.pos < 4 || n > in.end - in.pos - 4)
            return 0;
        if (id == FOUR('I','D','A','T')) {
            p.avail = n;
            return g_lib.busy ? -1 : inflate_png(&p);
        }
        if (!skip(n + 4))
            return 0;
    }
    return 0;
}


static int embedded(const fs_ref_t *t)
{
    picture_t pic = { 0 };
    if (t->size < 10 || t->size > 0x7fffffffu)
        return 0;
    in.file = fs_open_ref(t);
    if (!in.file)
        return 0;
    in.pos = in.n = in.bad = 0;
    in.end = t->size;
    uint32_t sig = size32();
    if (sig == FOUR('f','L','a','C'))
        flac(&pic);
    else if ((sig >> 8) == FOUR(0,'I','D','3'))
        id3(&pic);
    else if (size32() == FOUR('f','t','y','p'))
        mp4(&pic);
    in.pos = pic.pos;
    in.end = pic.pos + pic.len;
    unsigned kind = pic.len ? byte_in() : 0;
    in.pos = pic.pos;
    int ok = kind == 0x89 ? png() : (kind == 0xff && jpeg());
    fs_close(in.file);
    return ok;
}

int cover_grid(grid_art_t *target)
{
    tile = target;
    int ok = embedded(&target->track);
    tile = NULL;
    return ok > 0;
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
int cover_load(const fs_ref_t *t)
{
    fs_ref_t d = { .clus = t->pclus, .size = t->psize, .vol = t->vol,
                   .flags = (uint8_t)(FS_REF_DIR | ((t->flags & FS_REF_PCONTIG) ? FS_REF_CONTIG : 0)) }, c[2];
    fs_file_t *f;
    int got = 0;

    g_np_cover_hi.size = 0;
    int art = embedded(t);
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
