/* Host regression test for the actual display-band renderer. Run from the repository root:
 * cc -std=gnu11 -O2 -ffunction-sections -fdata-sections -Ifirmware -Ifirmware/drivers \
 *    bsi/test-cover-scale.c -Wl,--gc-sections -o /tmp/bsi-scale && /tmp/bsi-scale
 * Only the cover callback and mocks are retained by the linker. */
#include <assert.h>
#include "ui/layout.c"

np_now_t g_np;
uint16_t g_np_cover[56 * 56];
fs_ref_t g_np_cover_hi;
static uint16_t high[112 * 112];
static long position;
static int opened, reads, seeks, fail;
static const long plane = sizeof high;

fs_file_t *fs_open_ref(const fs_ref_t *ref)
{
    assert(ref == &g_np_cover_hi && !opened);
    opened = 1;
    position = 0;
    return (fs_file_t *)high;
}

int fs_close(fs_file_t *f)
{
    assert(opened && f == (fs_file_t *)high);
    opened = 0;
    return 0;
}

long fs_seek(fs_file_t *f, long off)
{
    assert(opened && f == (fs_file_t *)high && off >= (long)g_np_cover_hi.size - plane);
    seeks++;
    return position = off;
}

long fs_read(fs_file_t *f, void *b, unsigned long n)
{
    long offset = position - ((long)g_np_cover_hi.size - plane);
    assert(opened && f == (fs_file_t *)high && offset >= 0 && n == 224 && offset + 224 <= plane);
    if (fail)
        return -1;
    reads++;
    memcpy(b, (char *)high + offset, n);
    position += (long)n;
    return (long)n;
}

/* Independent per-channel computation to check the RGB565 packed arithmetic. */
static unsigned mix(unsigned a, unsigned b, int t)
{
    return (a * (32 - t) + b * t + 16) / 32;
}

static uint16_t reference(const uint16_t *src, int size, int x, int y, int dst)
{
    double dx = (x + .5) * size / dst - .5;
    double dy = (y + .5) * size / dst - .5;
    int qx = dx < 0 ? 0 : dx > size - 1 ? (size - 1) * 32 : (int)(dx * 32 + .5);
    int qy = dy < 0 ? 0 : dy > size - 1 ? (size - 1) * 32 : (int)(dy * 32 + .5);
    int i = qy / 32 * size + qx / 32;
    int j = i + (qx % 32 != 0), step = qy % 32 ? size : 0;
    unsigned rgb = 0;
    for (int c = 0; c <= 11; c += c == 0 ? 5 : 6) {
        unsigned mask = c == 5 ? 63 : 31;
        unsigned top = mix(src[i] >> c & mask, src[j] >> c & mask, qx % 32);
        unsigned bot = mix(src[i + step] >> c & mask, src[j + step] >> c & mask, qx % 32);
        rgb |= mix(top, bot, qy % 32) << c;
    }
    return (uint16_t)rgb;
}

static void check(int size, unsigned bytes, int clipped, int broken)
{
    uint16_t band[16 * DISPLAY_W];
    int height = clipped ? 7 : 16;
    C.x = 9;
    C.y = 0;
    C.s = (int16_t)size;
    C.hi = bytes != 0;
    fail = broken;
    g_np.cover = C.hi ? 3 : 1;
    g_np_cover_hi.size = bytes;
    for (int y = 0; y < size; y += height) {
        display_band_t b = { .band = band, .band_y = y, .band_h = height, .ya = y,
                             .yb = y + height > size ? size - 1 : y + height - 1,
                             .cx0 = C.x + (clipped ? 3 : 0), .cx1 = C.x + size - 1 - (clipped ? 5 : 0) };
        memset(band, 0x98, sizeof band);
        reads = seeks = 0;
        cover_band(&b);
        assert(!opened);
        if (size >= 56)
            assert(seeks <= 1 && reads <= 2 * height);
        for (int j = y; j <= b.yb; j++) {
            for (int x = 0; x < DISPLAY_W; x++) {
                int hi = C.hi && !broken;
                uint16_t expected = x < b.cx0 || x > b.cx1 ? 0x9898 :
                    reference(hi ? high : g_np_cover, hi ? 112 : 56, x - C.x, j, size);
                assert(band[(j-y)*DISPLAY_W+x] == expected);
            }
        }
    }
}

int main(void)
{
    for (int i = 0; i < 112 * 112; i++)
        high[i] = (uint16_t)(i * 5693u + i / 3);
    for (int i = 0; i < 56 * 56; i++)
        g_np_cover[i] = (uint16_t)(i * 317u + i / 7);
    int sizes[] = { 24, 32, 56, 76, 92, 112, 121, 170 };
    for (unsigned i = 0; i < sizeof sizes / sizeof *sizes; i++) {
        check(sizes[i], 0, 0, 0);
        check(sizes[i], sizeof high, 1, 0);
        check(sizes[i], 31744, 0, 0);
        check(sizes[i], 31744, 1, 1);
    }
    puts("RGB565 reference, native and scaled 56/112, BSA2 offset, clipped bands, fallback and I/O counts OK");
    return 0;
}
