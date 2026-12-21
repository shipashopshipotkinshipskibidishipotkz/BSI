/* Run the actual descriptor builder and mobile link policy without MMIO. */
#include <assert.h>
#include <stdio.h>
#include "../firmware/drivers/usb_uac_rknanoc.c"

static int32_t ring[RING_FRAMES * 2];
int32_t *audio_ext_ring(void) { return ring; }
uint32_t audio_ext_pos(void) { return 0; }

static void check_packet(unsigned alt, unsigned bytes)
{
    static const uint8_t sample[] = { 1, 2, 3, 0x84, 5, 0x96, 7, 0x88 };
    memset(&s, 0, sizeof s);
    s.alt = (int)alt;
    memcpy(s_pkt, sample, 2 * bytes);
    pcm_in(2 * bytes);
    assert(s.wt == FILL_TARGET + 1);
    for (unsigned ch = 0; ch < 2; ch++) {
        uint32_t expected = 0;
        for (unsigned i = 0; i < bytes; i++)
            expected |= (uint32_t)sample[ch * bytes + i] << ((4 - bytes + i) * 8);
        assert((uint32_t)ring[FILL_TARGET * 2 + ch] == expected);
    }
}

int main(void)
{
    for (int mobile = 0; mobile <= 1; mobile++)
        for (int high = 0; high <= 1; high++)
            for (int battery = 0; battery <= 1; battery++) {
                usb_uac_profile(battery, mobile);
                unsigned size = build_cfg(high, 2);
                assert(size == (unsigned)(s_cfg[2] + s_cfg[3] * 256));
                assert(size <= sizeof s_cfg && s_cfg[4] == 3);
                assert(s_cfg[7] == (battery ? 0xc0 : 0x80));
                assert(s_cfg[8] == (battery ? 1 : 50));
                unsigned rate = mobile ? 48000 : high ? 192000 : 96000;
                assert(k_rates[nrates(high)-1] == rate);
                unsigned alt = 0, ep = 0, fmt = 0;
                for (unsigned i = 0; i < size; i += s_cfg[i]) {
                    uint8_t *p = s_cfg + i;
                    assert(p[0] >= 2 && i + p[0] <= size);
                    if (p[1] == 4 && p[2] == IF_AS)
                        assert(p[3] == alt++);
                    if (p[1] == 0x24 && p[2] == 2 && p[0] == 6) {
                        unsigned bytes = (mobile ? 3 : 4) - fmt++;
                        assert(p[4] == bytes && p[5] == bytes * 8);
                        check_packet(fmt, bytes);
                    }
                    if (p[1] == 5 && p[2] == EP_AUDIO) {
                        unsigned bytes = (mobile ? 3 : 4) - ep++;
                        assert((unsigned)(p[4] + p[5] * 256) == (rate / (high ? 8000 : 1000) + 1) * 2 * bytes);
                    }
                }
                assert(alt == (mobile ? 3u : 4u) && ep == alt - 1 && fmt == ep);
                assert(build_cfg(!high, 7) == size && s_cfg[1] == 7);
            }
    phone_link_t link = { .start = 0xfffffff0u };
    assert(!phone_exit(&link, 59983, 0, 0, 0));
    assert(phone_exit(&link, 59984, 0, 1, 0) == USB_EXIT_NO_HOST);
    assert(!phone_exit(&link, 60000, 1, 0, 0));
    assert(!phone_exit(&link, 61000, 1, 0, 25));
    assert(!phone_exit(&link, 62000, 1, 1, 25));
    assert(!phone_exit(&link, 63499, 0, 0, 25));
    assert(phone_exit(&link, 63500, 0, 0, 25) == USB_EXIT_UNPLUG);
    puts("UAC2 full/high speed, desktop/phone, power, timeout and unplug OK");
}
