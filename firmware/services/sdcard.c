/*
 * sdcard.c -- the microSD card: detect, debounce, mount, unmount, events (sdcard.h).
 *
 * Detect: GPIO0.11, pulled up, low = a card in (drivers/emmc_rknanoc.c sd_present; stock
 * SDA_CheckCard 0x03057ad8 and RECHO 0x03062c34 read the same pin). Debounce: RECHO 0.9.2's main
 * loop (0x03051238..0x030512fe): the pin read when 100 ms have passed since the last sample
 * (0x03051242 cmp #99), a reading that differs from the last one restarts the count
 * (0x0305125e), the state changes when the same new reading came twice more (0x030512e0 cmp #1;
 * ble): three samples, 200..300 ms after the card moved. Stock has no time debounce (it reads the
 * pin twice back to back); the brief's "two equal reads 100 ms apart" is the same rule counted
 * from the second sample. At boot the first reading counts at once (stock mounts a card that is in
 * at power-on: Reset_Handler around 0x03062f30).
 *
 * In: sd_init (drivers/emmc_rknanoc.c), volume 1 mounted read-write (fs_target_mount_rw), one log
 * line, SD_EV_INSERTED. Out: if what plays or is queued comes from the card, playback stops and
 * the queue is cleared (its file refs name the card's clusters); volume 1 unmounted (handles still
 * open on it go dead: FS_ERR_GONE until closed); one log line; SD_EV_REMOVED. While the pin says
 * "out" and the debounce has not answered yet, the driver refuses every SD command at once
 * (SD_ERR_NOCARD, no bus traffic) and the audio refill waits instead of filling zeros, so a glitch
 * on the detect contact shorter than the debounce costs nothing. (If a glitch also dropped the
 * card's supply, its reads may fail too.) A failed write is handled separately: try the same
 * card read-only before tearing down the stream and its queue.
 */
#include <stdio.h>
#include <string.h>

#include "sdcard.h"
#include "fs.h"
#include "fs_target.h"
#include "log.h"
#include "queue.h"
#include "drivers/clock.h"
#include "drivers/emmc.h"
#include "player/player.h"

static uint8_t s_state = 0xFF;       /* debounced: 1 in, 0 out, 0xFF not sampled yet (boot) */
static uint8_t s_last, s_same, s_mounted, s_ev, s_retry, s_miss, s_protected;
static uint32_t s_t, s_serial, s_ev_serial, s_wr0;
static uint32_t s_usb_cid[4], s_usb_serial;
static uint8_t s_usb_guard;
static char s_text[28];

/* One slot: an event not read yet is replaced by a newer one (whoever reads them compares serials:
 * an INSERTED says which card is in now, whatever happened before it). */
static void post(int ev)
{
    s_ev = (uint8_t)ev;
    s_ev_serial = s_serial;
}

int sd_event(uint32_t *serial)
{
    int ev = s_ev;

    if (serial)
        *serial = ev ? s_ev_serial : 0u;
    s_ev = SD_EV_NONE;
    return ev;
}

int sdcard_mounted(void) { return s_mounted; }
int sdcard_protected(void) { return s_protected; }
uint32_t sdcard_serial(void) { return s_mounted ? s_serial : 0u; }
const char *sdcard_text(void) { return s_text[0] ? s_text : "no card"; }

/* A completed physical read between two bad status replies breaks the streak. */
static int volume_read(uint32_t lba, uint32_t count, void *buf)
{
    int r = sd_read(lba, count, buf);

    if (!r)
        s_miss = 0;
    return r;
}

/* A second missed CMD13 alone is not proof of removal. Bypass the FS cache. */
static int __attribute__((noinline)) sector_alive(void)
{
    uint32_t block[128];

    return volume_read(0, 1, block) == 0;
}

/* (The card initialised and) volume 1 mounted on it; the menu row says how. */
static void mount(int init)
{
    int r = init ? sd_init() : sd_sectors() ? 0 : -1;

    s_mounted = s_miss = s_retry = 0;
    if (r) {
        snprintf(s_text, sizeof s_text, r == -1 ? "" : "init %d", r);
        return;
    }
    r = fs_target_mount_rw(1, "SD", volume_read, s_protected ? NULL : sd_write_async, 0);
    s_mounted = r == 0;
    s_serial = fs_target_serial(1);
    if (s_mounted && s_usb_guard) {
        uint32_t cid[4];
        if (queue_uses_sd() && (s_serial != s_usb_serial || sd_get_cid(cid) ||
                                memcmp(cid, s_usb_cid, sizeof cid))) {
            queue_clear();
            log_printf("queue: SD changed during USB");
        }
        s_usb_guard = 0;
    }
    snprintf(s_text, sizeof s_text, "%uM %s %db %s", (unsigned)(sd_sectors() >> 11), sd_is_hc() ? "HC" : "SC",
             sd_bus_width(), r ? (r == FS_ERR_IO ? "rd err" : "no fs") : fs_target_type(1));
}

/* Only retain live references if both card and filesystem identity match.
 * The driver has already discarded failed writes. Remount without unmount:
 * fs_target drops dirty caches and retires writers but keeps read handles,
 * including the decoder's current file and seek table. Never replay a write. */
static int recover_write(void)
{
    uint32_t serial = s_serial;
    const emmc_wq_stats_t *st = emmc_wq_stats();

    log_printf("sd: write %d, lost %u, try RO", st->sd_fail, (unsigned)st->dropped);
    s_protected = 1;
    fs_target_sync(0);             /* shared caches, while the SD writer is still disabled */
    mount(1);
    if (s_mounted && sd_same_card() && serial == s_serial)
        return 1;
    s_serial = serial;             /* report removal of the old card, even on failed init */
    s_mounted = 1;
    return 0;
}

/* On actual loss, even a mixed playlist with an Internal first track may
 * contain cluster references that must not be used on another card. */
static void gone(void)
{
    int from_sd = queue_uses_sd();
    int stop = from_sd && player_get_state() != PLAYER_STOPPED;

    if (stop)
        player_stop();
    if (from_sd)
        queue_clear();                   /* (refs into the card that went) */
    fs_target_unmount(1);
    if (!emmc_wq_stats()->sd_fail)
        sd_init();                       /* (no card: sd_sectors() 0, the USB disk shows no medium) */
    log_printf("sd: card removed%s", stop ? ": playback stopped" : "");
    s_text[0] = 0;
    if (s_mounted)
        post(SD_EV_REMOVED);
    s_mounted = 0;
}

int sdcard_tick(void)
{
    uint32_t now = time_ms();
    int in;

    if (s_mounted && emmc_wq_stats()->sd_fail && sd_present()) {
        if (recover_write())
            goto card_in;
        goto lost;
    }
    if (s_state != 0xFF && now - s_t < 100u)
        return 0;
    s_t = now;
    in = sd_present();
    if (s_state != 0xFF) {
        if (in != s_last) {              /* a new reading: the count starts again */
            s_last = (uint8_t)in;
            s_same = 0;
            return 0;
        }
        if (in == s_state) {             /* steady (a glitch between two samples: commands refused
                                          * for its length, the audio waited) */
            /* "In" with nothing mounted: an empty slot reads "in" too (8 GB, ROADMAP 2026-11-23; the
             * 512 MB testers, 2026-11-29), so a card put in later never moves the pin. Tried again
             * every 2 s, with no internal block queued (sd_init drains the queue). And the other way:
             * a card pulled from such a slot never moves it either (a tester, 2026-11-30: the library
             * kept the card's songs and Refresh failed with I/O), so a mounted card is asked for its
             * status every 2 s. Two silences need a failed sector read too. */
            if (!in || emmc_wq_pending() || ++s_retry < 20u)
                return 0;
            s_retry = 0;
            if (s_mounted) {
                if (sd_alive() == 0) {
                    s_miss = 0;
                    return 0;
                }
                if (++s_miss < 2u || sector_alive())
                    return 0;
                log_printf("sd: CMD13 and read failed");
                goto lost;
            }
            mount(1);
            if (!s_mounted)
                return 0;
            goto card_in;
        }
        if (++s_same < 2u)
            return 0;
    }
    s_state = s_last = (uint8_t)in;
    if (!in) {
        s_protected = 0;
lost:
        s_miss = s_retry = 0;
        if (s_mounted || sd_sectors())
            gone();
        return 1;
    }
    mount(1);
card_in:
    log_printf("sd: card in: %s, serial %08x", s_text, (unsigned)s_serial);
    if (s_mounted)
        post(SD_EV_INSERTED);
    return 1;
}

void sdcard_usb_begin(void)
{
    if (s_mounted) {
        if (queue_uses_sd()) {
            s_usb_serial = s_serial;
            if (sd_get_cid(s_usb_cid))
                queue_clear();
            else
                s_usb_guard = 1;
        }
        fs_target_unmount(1);            /* (synced first: the PC sees the card whole) */
        emmc_sync();                     /* (what that flushed, on the card before the PC reads it) */
    }
    s_wr0 = sd_written();
}

void sdcard_usb_end(void)
{
    uint32_t wrote = sd_written() - s_wr0;

    if (s_state != 1u)
        return;
    /* Re-identify even a same-serial replacement. If mounting fails
     * the guard survives until the next successful retry. */
    mount(s_usb_guard);
    log_printf("sd: USB wrote %u; %s", (unsigned)wrote, s_text);
    if (wrote && s_mounted)
        post(SD_EV_CHANGED);
}
