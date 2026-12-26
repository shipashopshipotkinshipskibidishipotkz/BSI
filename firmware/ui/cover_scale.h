/* Bilinear cover sampling for RGB565 display bands. No full-size image buffer. */
#ifndef BSI_COVER_SCALE_H
#define BSI_COVER_SCALE_H

#include <stdint.h>

/* Destination and source pixels are centred at i + 1/2. Keep 5 fractional
 * bits, clamp at both ends and use absolute tile coordinates so partial
 * repaints sample the same pixels as a full repaint. */
static inline int cover_coord(int d, int src, int dst)
{
    int q = ((2 * d + 1) * src * 16 + dst / 2) / dst - 16;
    int end = (src - 1) * 32;
    return q < 0 ? 0 : q > end ? end : q;
}

/* Space the channels into separate lanes (B 0, R 11, G 21). Each lane can
 * hold 32 times its maximum plus a half-step for rounding. */
static inline uint16_t cover_mix(uint32_t a, uint32_t b, unsigned t)
{
    const uint32_t mask = 0x07E0F81Fu;
    a = (a | a << 16) & mask;
    b = (b | b << 16) & mask;
    uint32_t rgb = ((a * 32 + (b - a) * t + 0x02008010u) >> 5) & mask;
    return (uint16_t)(rgb | rgb >> 16);
}

static inline uint16_t cover_bilinear(const uint16_t *top, const uint16_t *bottom, int qx, int qy)
{
    int x0 = qx >> 5, x1 = (qx + 31) >> 5;
    return cover_mix(cover_mix(top[x0], top[x1], qx & 31),
                     cover_mix(bottom[x0], bottom[x1], qx & 31), qy & 31);
}

/* Native 56 x 56 buffer on the recent-track tile and fallback Player. */
static inline uint16_t cover_thumbnail(const uint16_t *src, int x, int y, int size)
{
    int qy = cover_coord(y, 56, size);
    return cover_bilinear(src + (qy >> 5) * 56, src + ((qy + 31) >> 5) * 56,
                          cover_coord(x, 56, size), qy);
}

#endif
