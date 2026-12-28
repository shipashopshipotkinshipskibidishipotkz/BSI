/* Real SD service, FAT reader and queue. Only the clock, card and player
 * endpoints are simulated. See test-sd-queue.sh for the disk geometry. */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "drivers/clock.h"
#include "drivers/emmc.h"
#include "fs_target.h"
#include "log.h"
#include "player.h"
#include "queue.h"
#include "sdcard.h"

static FILE *disk;
static uint32_t now, reads;
static int pin = 1, same = 1, init_error, bad_status, bad_read, changed_serial, stops, state;
static emmc_wq_stats_t stats;
static int internal_only;
static uint32_t identity = 19;
int sd_get_cid(uint32_t cid[4])
{
    for (unsigned i = 0; i < 4; i++)
        cid[i] = identity + i;
    return 0;
}
int emmc_sync(void) { return 0; }
uint32_t sd_written(void) { return 0; }

uint32_t time_ms(void) { return now; }
uint64_t time_us(void) { return now * 1000ull; }
int player_get_state(void) { return state; }
int player_stop(void) { stops++; state = PLAYER_STOPPED; return 0; }
void log_printf(const char *fmt, ...) { (void)fmt; }
unsigned emmc_wq_pending(void) { return 0; }
const emmc_wq_stats_t *emmc_wq_stats(void) { return &stats; }
int sd_present(void) { return pin; }
int sd_alive(void) { return bad_status ? -1 : 0; }
int sd_same_card(void) { return same; }
int sd_is_hc(void) { return 1; }
int sd_bus_width(void) { return 4; }
int sd_init(void) { stats.sd_fail = 0; return pin ? init_error : SD_ERR_NOCARD; }
uint32_t sd_sectors(void) { return pin && !init_error ? 96 * 2048 : 0; }
int sd_write_async(uint32_t lba, uint32_t count, const void *buf)
{
    assert(!"unexpected write to the test card");
    return -1;
}

int sd_read(uint32_t lba, uint32_t count, void *buf)
{
    reads++;
    if (!pin || bad_read || stats.sd_fail)
        return SD_ERR_NOCARD;
    assert(!fseek(disk, (long)lba * 512, SEEK_SET));
    assert(fread(buf, 512, count, disk) == count);
    if (changed_serial && !lba)
        ((unsigned char *)buf)[0x43] ^= 1;
    return 0;
}

static int entry(int i, fs_ref_t *ref, int *kind)
{
    *ref = (fs_ref_t){ .clus = (uint32_t)i + 10, .vol = !internal_only && i != 0 };
    *kind = 1;
    return 0;
}

static void advance(int ticks)
{
    while (ticks--) {
        now += 100;
        sdcard_tick();
    }
}

static void load(void)
{
    assert(sd_event(NULL) == SD_EV_INSERTED && sdcard_mounted() && fs_target_writable(1));
    assert(queue_from_list(4, 1, entry) == 0);
    state = PLAYER_PLAYING;
}

static void read_part(fs_file_t *f, int offset)
{
    unsigned char data[2048];
    assert(fs_read(f, data, sizeof data) == sizeof data);
    for (unsigned i = 0; i < sizeof data; i++)
        assert(data[i] == (offset + i) % 251);
}

static void insert_again(void)
{
    pin = 0;
    advance(3);
    pin = same = 1;
    bad_read = bad_status = changed_serial = init_error = 0;
    advance(3);
    load();
}

int main(void)
{
    int kind, pos;
    fs_ref_t ref;
    disk = fopen("card.img", "rb");
    assert(disk && sdcard_tick());
    load();
    fs_file_t *track = fs_open_read("/SD/TRACK.BIN");
    assert(track && queue_uses_sd() && !queue_ref(0)->vol);
    assert(!queue_take(&ref, &kind, &pos) && pos == 1);
    assert(!queue_take(&ref, &kind, &pos) && pos == 2);
    queue_retry(pos);
    assert(queue_pos() == 1 && !queue_take(&ref, &kind, &pos) && pos == 2);
    bad_status = 1;
    advance(20);
    read_part(track, 0);
    uint32_t before = reads;
    advance(20);
    assert(reads == before);       /* successful read broke the streak */
    advance(20);
    assert(reads == before + 1 && !sd_event(NULL) && !stops);
    puts("PASS status failures with and without intervening music reads");

    pin = 0;
    advance(2);
    pin = 1;
    advance(1);
    assert(!stops && !sd_event(NULL) && queue_count() == 4);
    state = PLAYER_PAUSED;
    stats.sd_fail = -33;
    advance(1);
    assert(sd_event(NULL) == SD_EV_INSERTED && sdcard_serial() == 0x13572468);
    assert(sdcard_protected() && !fs_target_writable(1) && !fs_open_write("/SD/ART.BIN"));
    assert(!stops && state == PLAYER_PAUSED && queue_count() == 4 && queue_pos() == 1);
    assert(!queue_take(&ref, &kind, &pos) && pos == 3);
    read_part(track, 2048);
    puts("PASS contact bounce, paused queue, prefetch and open FAT stream survived write fault");

    pin = 0;
    advance(3);
    assert(sd_event(NULL) == SD_EV_REMOVED && !queue_count() && stops == 1);
    assert(fs_read(track, &ref, sizeof ref) == FS_ERR_GONE);
    fs_close(track);
    insert_again();
    bad_status = 1;
    advance(20);
    pin = 0;
    advance(3);
    assert(sd_event(NULL) == SD_EV_REMOVED);
    insert_again();
    bad_status = bad_read = 1;
    advance(20);
    assert(!sd_event(NULL) && queue_count() == 4);
    advance(20);
    assert(sd_event(NULL) == SD_EV_REMOVED && !queue_count());
    puts("PASS miss counter reset and actual loss with stuck detect pin");

    for (int i = 0; i < 3; i++) {
        insert_again();
        track = fs_open_read("/SD/TRACK.BIN");
        assert(track);
        same = i != 0;
        changed_serial = i == 1;
        init_error = i == 2 ? -5 : 0;
        stats.sd_fail = -31;
        advance(1);
        assert(sd_event(NULL) == SD_EV_REMOVED && !sdcard_mounted() && !queue_count());
        assert(fs_read(track, &ref, sizeof ref) == FS_ERR_GONE);
        fs_close(track);
    }
    puts("PASS changed CID, replaced filesystem and failed init invalidate stale handles");
    insert_again();
    state = PLAYER_STOPPED;
    sdcard_usb_begin();
    init_error = -5;
    sdcard_usb_end();
    assert(!sdcard_mounted() && queue_count() == 4);
    init_error = 0;
    advance(20);
    assert(sdcard_mounted() && sd_event(NULL) == SD_EV_INSERTED && queue_count() == 4);
    sdcard_usb_begin();
    identity++;
    sdcard_usb_end();
    assert(sdcard_mounted() && queue_count() == 0);
    puts("PASS temporary USB remount failure and replacement with identical FAT serial");
    internal_only = 1;
    insert_again();
    pin = 0;
    advance(3);
    assert(sd_event(NULL) == SD_EV_REMOVED && state == PLAYER_PLAYING && queue_count() == 4);
    puts("PASS internal-only queue independent of SD removal");
    fclose(disk);
    return 0;
}
