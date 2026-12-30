/* Run the actual descriptor builder and mobile link policy without MMIO. */
#include <assert.h>
#include <stdio.h>
#include "../firmware/drivers/usb_uac_rknanoc.c"

/* On hardware the USB host driver owns this shared storage. */
usb_audio_buffers_t g_usb_audio_buffers;
static int32_t ring[RING_FRAMES * 2];
int32_t *audio_ext_ring(void) { return ring; }
static uint32_t dma_pos;
uint32_t audio_ext_pos(void) { return dma_pos; }

static void check_packet(unsigned alt, unsigned bytes)
{
    static const uint8_t sample[] = { 1, 2, 3, 0x84, 5, 0x96, 7, 0x88 };
    memset(&s, 0, sizeof s);
    dma_pos = 0;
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

/* Run the actual unpack/feedback loops with an ideal DMA clock and fractional
 * packet sizes (e.g. 44.1 kHz). Check wraparound at every negotiated rate. */
static void check_stream(unsigned high, unsigned alt, unsigned bytes, unsigned rate)
{
    unsigned hz = high ? 8000 : 1000;
    unsigned nominal = (uint32_t)(((uint64_t)rate << (high ? 16 : 14)) / hz);
    memset(&s, 0, sizeof s);
    s.high = high;
    s.alt = alt;
    s.rate = rate;
    for (unsigned i = 0; i < hz; i++) {
        unsigned start = i * rate / hz;
        unsigned frames = (i + 1) * rate / hz - start;
        dma_pos = start % RING_FRAMES;
        zero_played();
        assert(feedback_value() == nominal);
        assert(frames * bytes * 2 <= packet_size(high, alt));
        memset(s_pkt, 0x55, frames * bytes * 2);
        pcm_in(frames * bytes * 2);
        assert(s.wt == FILL_TARGET + start + frames);
        for (unsigned j = 0; j < frames; j++) {
            unsigned pos = ((FILL_TARGET + start + j) % RING_FRAMES) * 2;
            uint32_t expected = 0x55555555u << (32 - bytes * 8);
            assert((uint32_t)ring[pos] == expected && (uint32_t)ring[pos+1] == expected);
        }
    }
    assert(!s.st.dropped && !s.st.underruns && s.st.packets == hz);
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
                unsigned rate = high ? 192000 : 96000;
                assert(nrates(high) == (high ? 6u : 4u));
                assert(k_rates[nrates(high)-1] == rate);
                unsigned alt = 0, ep = 0, fmt = 0;
                for (unsigned i = 0; i < size; i += s_cfg[i]) {
                    uint8_t *p = s_cfg + i;
                    assert(p[0] >= 2 && i + p[0] <= size);
                    if (p[1] == 4 && p[2] == IF_AS)
                        assert(p[3] == alt++);
                    if (p[1] == 0x24 && p[2] == 2 && p[0] == 6) {
                        unsigned bytes = 4 - fmt++;
                        assert(p[4] == bytes && p[5] == bytes * 8);
                        check_packet(fmt, bytes);
                        for (unsigned r = 0; r < nrates(high); r++)
                            check_stream(high, fmt, bytes, k_rates[r]);
                    }
                    if (p[1] == 5 && p[2] == EP_AUDIO) {
                        unsigned bytes = 4 - ep++;
                        unsigned mps = p[4] + p[5] * 256;
                        assert(mps == (rate / (high ? 8000 : 1000) + 1) * 2 * bytes);
                        assert(mps <= sizeof s_pkt && mps <= (high ? 200u : 776u));
                    }
                }
                assert(alt == 4u && ep == alt - 1 && fmt == ep);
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
