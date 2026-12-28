/* Cold queue regression tests. Real queue code and firmware CRC, mock file
 * and player endpoints so faults can occur at each individual write step. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define QUEUE_PAGING_TEST 1
#include "services/queue.c"

struct fs_file {
    int used, wr, exists;
    unsigned pos, end;
    uint8_t data[sizeof(qf_record_t) + sizeof s_q + sizeof s_order];
};
static struct fs_file disk[2], saved;
static unsigned opened, piece, fault, fail_read, sd_in = 1;
static uint32_t read_fault;
static uint32_t serial = 0x13572468, card = 0x23456789, missing, now = 12345, started;
np_now_t g_np;

static struct fs_file *file(const char *p)
{
    if (!strcmp(p, "/Internal/GILB/QUEUE.BIN"))
        return &disk[0];
    assert(!strcmp(p, "/Internal/GILB/QUEUE2.BIN"));
    return &disk[1];
}

static int lookup_fault;
int fs_snapshot_exists(const char *p) { return lookup_fault ? FS_ERR_IO : file(p)->exists; }
fs_file_t *fs_open_read(const char *p)
{
    fs_file_t *f = file(p);
    assert(!f->used);
    if (!f->exists || lookup_fault)
        return NULL;
    f->used = 1;
    f->wr = f->pos = 0;
    return f;
}
fs_file_t *fs_open_write(const char *p)
{
    fs_file_t *f = file(p);
    assert(!f->used);
    opened++;
    piece = f->pos = f->end = 0;
    f->exists = f->used = f->wr = 1;
    return f;
}
long fs_file_size(fs_file_t *f) { assert(f->used); return f->end; }
long fs_seek(fs_file_t *f, long off)
{
    assert(f->used && !f->wr && off >= 0 && (unsigned long)off <= f->end);
    f->pos = (unsigned)off;
    return off;
}
long fs_read(fs_file_t *f, void *b, unsigned long n)
{
    assert(f->used && !f->wr);
    if (fail_read)
        return FS_ERR_IO;
    if (n > f->end - f->pos)
        n = f->end - f->pos;
    if (n > 113) n = 113;  /* exercise partial successful reads */
    memcpy(b, f->data + f->pos, n);
    f->pos += n;
    return (long)n;
}
long fs_write(fs_file_t *f, const void *b, unsigned long n)
{
    assert(f->used && f->wr && n <= sizeof f->data - f->end);
    if (++piece == fault)
        n /= 2;
    memcpy(f->data + f->end, b, n);
    f->end += n;
    return (long)n;
}
int fs_close(fs_file_t *f)
{
    assert(f->used);
    f->used = 0;
    return f->wr && fault == 4 ? FS_ERR_IO : 0;
}
int fs_remove(const char *p)
{
    assert(!file(p)->used);
    file(p)->exists = 0;
    return 0;
}
int fs_ref_check(const fs_ref_t *r)
{
    if (r->clus == read_fault) return FS_ERR_IO;
    return r->clus == missing || (r->vol && !sd_in) ? FS_ERR_OPEN : 0;
}
int emmc_sync(void) { return fault == 5 ? -32 : 0; }
int sdcard_mounted(void) { return sd_in; }
uint32_t sdcard_serial(void) { return serial; }
int sd_get_cid(uint32_t out[4])
{
    if (!sd_in) return -1;
    for (unsigned i = 0; i < 4; i++) out[i] = card + i;
    return 0;
}
static int playback = PLAYER_PAUSED;
int player_get_state(void) { return playback; }
long player_get_position_ms(void) { return now; }
static char src_path[160] = "/SD/Music";
int player_src_get(char *out, unsigned long n)
{
    snprintf(out, n, "%s", src_path);
    return 1;
}
void player_src_set(const char *s, int tree) { assert(!strcmp(s, src_path) && tree == 1); }
void np_preview(const fs_ref_t *r, uint32_t ms) { g_np.clus = r->clus; g_np.pos = ms / 1000u; }
void audio_start_at(uint32_t ms) { started = ms; }
void log_printf(const char *fmt, ...) { (void)fmt; }
uint32_t time_ms(void) { return 100; }
uint64_t time_us(void) { return 100000; }

/* The directory reader can stop early when long names fill its pool. */
static int base, changes;
const char *player_source(void) { return "/SD/Music"; }
int sd_read_ready(void) { return sd_in; }
void audio_queue_changed(void) { changes++; }
int dirlist_load(const char *path, const fs_ref_t *dir, int skip, int *more)
{
    assert(path && !dir && skip < 571);
    base = skip;
    *more = skip + 93 < 571;
    return *more ? 93 : 571 - skip;
}
int dirlist_is_dir(int i) { (void)i; return 0; }
int dirlist_kind_at(int i) { (void)i; return DL_FLAC; }
const fs_ref_t *dirlist_ref(int i)
{
    static fs_ref_t r;
    r = (fs_ref_t){.vol = 1, .clus = (unsigned)(1000 + base + i)};
    return &r;
}
int ap_lib_entry(const queue_source_t *src, int i, fs_ref_t *r, int *kind)
{
    assert(i >= 0 && (unsigned)i < src->n);
    if (!sd_in || (src->from_list && i == 401))
        return -1;
    *r = (fs_ref_t){.vol = 1, .clus = (unsigned)(1000 + i)};
    *kind = DL_FLAC;
    return 0;
}

static void make_queue(void)
{
    queue_clear();
    memset(&s_ext, 0, sizeof s_ext);
    s_n = Q_MAX;
    s_pos = s_stream = 333;
    s_mode = Q_SHUFFLE;
    for (int i = 0; i < Q_MAX; ++i) {
        s_q[i].ref = (fs_ref_t){.vol = i != 0, .clus = (uint32_t)i + 100, .size = 6000};
        s_q[i].kind = DL_FLAC;
        s_order[i] = (uint16_t)((3 * i + 1) % Q_MAX);
    }
}

static void reboot(void)
{
    assert(!disk[0].used && !disk[1].used);
    queue_clear();
    memset(&s_ext, 0, sizeof s_ext);
    memset(s_q, 0, sizeof s_q);
    memset(s_order, 0, sizeof s_order);
    memset(&g_np, 0, sizeof g_np);
    s_mode = Q_NORMAL;
    started = 0;
}

static void expect_saved(uint32_t ms)
{
    reboot();
    assert(npx_queue(1) == (long)ms && s_n == Q_MAX && s_pos == 333 && s_stream == 333);
    assert(s_mode == Q_SHUFFLE);
    for (int i = 0; i < Q_MAX; i++)
        assert(queue_ref(i)->clus == 100u + (unsigned)(3 * i + 1) % Q_MAX);
}

static int short_entry(int i, fs_ref_t *r, int *kind)
{
    *r = (fs_ref_t){.vol = 1, .clus = (unsigned)i + 1000};
    *kind = DL_FLAC;
    return 0;
}

static void boundaries(void)
{
    int lengths[] = {399, 400, 401, 2048};
    for (unsigned j = 0; j < sizeof lengths / sizeof lengths[0]; j++) {
        int n = lengths[j], kind, pos;
        fs_ref_t r;
        queue_set_mode(Q_NORMAL);
        if (n <= Q_MAX)
            assert(!queue_from_list(n, 398, short_entry));
        else {
            queue_source_t src = {.n = (unsigned)n, .vol = 1, .start = 398};
            queue_clear();
            short_entry(398, &s_q[0].ref, &kind);
            s_q[0].kind = (uint8_t)kind;
            queue_extend(&src);
        }
        assert(queue_pos() == 398 && queue_count() == n);
        for (int i = 398; i < n; i++) {
            assert(!queue_take(&r, &kind, &pos) && pos == i && r.clus == 1000u + i);
            queue_heard(pos);
            if (i == 400) {
                queue_seek(queue_prev_pos());
                assert(queue_pos() == 399 && queue_ref(399)->clus == 1399);
                queue_seek(400);
                assert(!queue_take(&r, &kind, &pos) && pos == 400);
            }
        }
        assert(queue_take(&r, &kind, &pos) == -1);
        int slots = n <= Q_MAX ? Q_SLOTS - n : Q_CACHE - 1;
        r = (fs_ref_t){.vol = 1, .clus = 9999};
        for (int i = 0; i < slots; i++)
            assert(!queue_insert(i % 2, &r, DL_FLAC));
        assert(queue_insert(1, &r, DL_FLAC) == -2);
        assert(queue_pos() == n - 1 && queue_count() == n + slots);
        assert(queue_ref(n - 1)->clus == (unsigned)n + 999);
        for (int i = n; i < queue_count(); i++)
            assert(queue_ref(i)->clus == 9999);
    }
    queue_set_mode(Q_NORMAL);
    assert(!queue_from_list(3, 0, short_entry));
    fs_ref_t x = {.vol = 1, .clus = 9999};
    assert(!queue_insert(1, &x, DL_FLAC));
    queue_set_mode(Q_REPEAT_ALL);
    assert(queue_ref(1)->clus == 9999 && queue_ref(2)->clus == 1001);
    queue_set_mode(Q_REPEAT_ONE);
    queue_set_mode(Q_NORMAL);
    assert(queue_ref(1)->clus == 9999 && queue_ref(3)->clus == 1002);
    puts("PASS 399, 400, 401, 2048, back, full queue, repeat modes preserve Play next");
}

static void paging(void)
{
    fs_ref_t r, chosen = {.vol = 1, .clus = 1500}, insert = {.vol = 1, .clus = 9999};
    int pos, kind, incomplete;
    sd_in = 1;
    reboot();
    assert(!queue_from_folder("/SD/Music", NULL, &chosen, &incomplete));
    assert(!incomplete && queue_pos() == 500 && queue_count() == 571);
    assert(queue_ref(0)->clus == 1000 && queue_ref(570)->clus == 1570);
    for (int i = 570; i >= 0; i--)
        assert(queue_ref(i)->clus == 1000u + i);
    assert(!queue_from_tree("/SD/Music", NULL, &incomplete));
    assert(!incomplete && queue_count() == 571 && !queue_pos());
    for (int i = 0; i < 571; i++) {
        assert(!queue_take(&r, &kind, &pos) && pos == i && r.clus == 1000u + i);
        queue_heard(i);
    }
    assert(queue_take(&r, &kind, &pos) == -1);
    queue_set_mode(Q_REPEAT_ALL);
    assert(queue_next_pos() == 0 && !queue_take(&r, &kind, &pos) && !pos);
    queue_heard(pos);
    assert(queue_prev_pos() == 570);
    puts("PASS 571 folder and tree entries, 93-row pages, back, auto-next, repeat wrap");

    queue_set_mode(Q_NORMAL);
    queue_seek(399);
    assert(!queue_take(&r, &kind, &pos) && pos == 399);
    assert(!queue_take(&r, &kind, &pos) && pos == 400);
    assert(!queue_insert(1, &insert, DL_MP3) && changes == 1);
    assert(!queue_take(&r, &kind, &pos) && pos == 400 && r.clus == 9999);
    queue_heard(pos);
    insert.clus++;
    assert(!queue_insert(0, &insert, DL_WAV) && changes == 1);
    assert(queue_count() == 573 && queue_ref(572)->clus == 10000);
    assert(!npx_queue(0));
    reboot();
    assert(npx_queue(1) == now && queue_pos() == 400 && queue_count() == 573);
    assert(queue_ref(400)->clus == 9999 && queue_ref(401)->clus == 1400);
    assert(queue_ref(572)->clus == 10000 && queue_ref(399)->clus == 1399);
    missing = 10000;
    assert(npx_queue(2) == 1 && queue_count() == 572 && queue_ref(401)->clus == 1400);
    missing = 0;
    puts("PASS folder inserts at the 400 boundary with prefetch, save, reboot and previous");

    for (int count = 401; count <= Q_LIMIT; count = count == 401 ? 5000 : Q_LIMIT) {
        queue_clear();
        queue_source_t src = {.n = (unsigned)count, .vol = 1, .start = 399};
        s_q[0].ref = (fs_ref_t){.vol = 1, .clus = 1399};
        s_q[0].kind = DL_FLAC;
        queue_extend(&src);
        queue_set_mode(Q_SHUFFLE);
        assert(queue_pos() == 0 && queue_ref(0)->clus == 1399);
        static uint8_t seen[Q_LIMIT];
        memset(seen, 0, sizeof seen);
        for (int i = 0; i < count; i++) {
            unsigned k = queue_ref(i)->clus - 1000;
            assert(k < (unsigned)count && !seen[k]++);
        }
        queue_seek(count - 1);
        assert(!npx_queue(0));
        reboot();
        assert(npx_queue(1) == now && queue_count() == count && queue_pos() == count - 1);
        queue_set_mode(Q_NORMAL);
        queue_seek(399);
        assert(queue_ref(399)->clus == 1399 && queue_next_pos() == 400);
        if (count == Q_LIMIT) break;
    }
    assert(queue_insert(0, &insert, DL_FLAC) < 0);
    s_ext.src.from_list = 1;
    queue_retry(401);
    sd_in = 0;
    assert(queue_take(&r, &kind, &pos) == -2 && queue_pos() == 399 && s_stream == 401);
    assert(queue_insert(1, &insert, DL_FLAC) < 0);
    sd_in = 1;
    assert(!queue_take(&r, &kind, &pos) && pos == 402 && r.clus == 1402);
    puts("PASS indexed 401, 5000 and 65535, shuffle permutation, resume, SD retry and missing row");

    make_queue();
    assert(!queue_insert(1, &insert, DL_MP3) && queue_ref(334)->clus == 10000);
    assert(!queue_insert(0, &chosen, DL_WAV) && queue_ref(401)->clus == 1500);
    assert(!npx_queue(0));
    reboot();
    assert(npx_queue(1) == now && queue_count() == 402 && queue_pos() == 333);
    assert(queue_ref(334)->clus == 10000 && queue_ref(401)->clus == 1500);
    puts("PASS full legacy-sized queue edited and restored without dropping tracks");
}

static void dac_resume(void)
{
    memset(disk, 0, sizeof disk);
    for (int pass = 0; pass < 2; pass++) {
        reboot();
        queue_source_t src = {.n = 571, .vol = 1, .start = 8};
        s_q[0].ref = (fs_ref_t){.vol = 1, .clus = 1008};
        s_q[0].kind = DL_FLAC;
        queue_extend(&src);
        playback = pass ? PLAYER_PAUSED : PLAYER_PLAYING;
        now = pass ? 57219 : 3100;
        assert(!npx_queue(NP_QUEUE_DAC) && queue_dac_ms() == now);
        playback = PLAYER_STOPPED;
        unsigned writes = opened;
        assert(!npx_queue(NP_QUEUE_DAC) && !npx_queue(0) && opened == writes);
        reboot();
        assert(!queue_dac_ms() && npx_queue(1) == now && queue_pos() == 8 && queue_count() == 571);
        assert(queue_ref(8)->clus == 1008);
    }
    puts("PASS DAC from playing and paused, repeated DAC, USB disk, cold resume at 9/571");
    playback = PLAYER_PLAYING;
    now = 37000;
    assert(!npx_queue(NP_QUEUE_DAC) && queue_dac_ms() == now);
    playback = PLAYER_STOPPED;
    queue_seek(9);
    assert(!queue_dac_ms() && !npx_queue(0));
    reboot();
    assert(npx_queue(1) == 0 && queue_pos() == 9);
    playback = PLAYER_PAUSED;
    assert(!npx_queue(NP_QUEUE_DAC) && queue_dac_ms() == now);
    missing = queue_ref(9)->clus;
    assert(npx_queue(2) == 1 && !queue_dac_ms());
    missing = 0;
    puts("PASS no DAC timestamp inherited by a new selection or replacement after USB");
}

int main(void)
{
    assert(npx_queue(1) == -1);
    make_queue();
    assert(!npx_queue(0) && disk[0].exists && opened == 1);
    assert(!npx_queue(0) && opened == 1);
    reboot();
    assert(!npx_queue(NP_QUEUE_PREVIEW) && !s_n && g_np.pos == 12 && g_np.clus == 300);
    assert(npx_queue(0) == -1 && opened == 1);
    assert(npx_queue(NP_QUEUE_CONTINUE) == 12345 && started == 12345);
    expect_saved(12345);
    puts("PASS cold preview, idle shutdown, PLAY, position and 400-entry shuffle");

    saved = disk[0];
    now = 67890;
    for (fault = 1; fault <= 5; fault++) {
        assert(npx_queue(0) == -3);
        assert(disk[0].exists && disk[0].end == saved.end);
        assert(!memcmp(disk[0].data, saved.data, saved.end));
        expect_saved(12345);
    }
    fault = 0;
    fail_read = 1;
    unsigned before = opened;
    assert(npx_queue(0) < 0 && before == opened);
    assert(npx_queue(1) == QF_IO);
    fail_read = 0;
    lookup_fault = 1;
    assert(npx_queue(0) == QF_IO && before == opened && npx_queue(1) == QF_IO);
    lookup_fault = 0;
    assert(!npx_queue(0) && disk[1].exists);
    expect_saved(now);
    puts("PASS short writes to header, entries and order, failed close, flush and read fault");

    saved = disk[1];
    unsigned at[] = {0, 12, sizeof(qf_hdr_t), offsetof(qf_record_t, crc),
                     sizeof(qf_record_t) + 1, saved.end - 1};
    for (unsigned i = 0; i < sizeof at / sizeof at[0]; i++) {
        disk[1] = saved;
        disk[1].data[at[i]] ^= 1;
        expect_saved(12345);
        disk[1] = saved;
        disk[1].end = at[i];
        expect_saved(12345);
    }
    disk[1] = saved;
    expect_saved(now);
    puts("PASS fallback to previous generation after corruption and interrupted writes");

    /* Both generations are intact. The newest references a different
     * card from the older one. Never silently play the older selection. */
    card++;
    now++;
    assert(!npx_queue(0));
    card--;
    reboot();
    assert(npx_queue(NP_QUEUE_PREVIEW) < 0 && !g_np.clus && npx_queue(1) == -3 && !s_n);
    card++;
    serial++;
    assert(npx_queue(1) == -3 && !s_n);
    serial--;
    sd_in = 0;
    assert(npx_queue(1) == -3 && !s_n);
    assert(!npx_queue(NP_QUEUE_PREVIEW) && !s_n && g_np.clus == 300);
    assert(npx_queue(NP_QUEUE_CONTINUE) == -3 && !s_n);
    sd_in = 1;
    card++;
    assert(npx_queue(NP_QUEUE_CONTINUE) == -3 && !s_n);
    card--;
    assert(npx_queue(NP_QUEUE_CONTINUE) == now && started == now);
    expect_saved(now);
    missing = 300;
    reboot();
    assert(npx_queue(1) == -3 && !s_n);
    missing = 104;
    assert(npx_queue(1) == now && s_n == Q_MAX - 1 && queue_ref(s_pos)->clus == 300);
    missing = 0;
    puts("PASS changed CID, replaced volume, absent SD, delayed insert, deleted current or unrelated song");

    memset(disk, 0, sizeof disk);
    make_queue();
    qf_hdr_t legacy = {0x31455551u, Q_MAX, 333, 1212, Q_SHUFFLE, 1, sizeof s_q[0], 0, "/SD/Music"};
    assert(sizeof legacy == 172);
    fs_file_t *f = fs_open_write(qf_path(0));
    assert(fs_write(f, &legacy, sizeof legacy) == sizeof legacy);
    assert(fs_write(f, s_q, Q_MAX * sizeof s_q[0]) == Q_MAX * sizeof s_q[0]);
    assert(fs_write(f, s_order, Q_MAX * sizeof s_order[0]) == Q_MAX * sizeof s_order[0]);
    assert(!fs_close(f));
    saved = disk[0];
    memcpy(disk[0].data + saved.end - 2, disk[0].data + saved.end - 4, 2);
    reboot();
    assert(npx_queue(1) == -2 && !s_n);
    disk[0] = saved;
    expect_saved(1212);
    assert(!npx_queue(0) && disk[1].exists);
    assert(!memcmp(disk[0].data, saved.data, saved.end));
    expect_saved(now);
    puts("PASS QUE1 migration, duplicate index rejection, original slot preserved");

    for (int i = 0; i < s_n; i++) s_q[i].ref.vol = 0;
    sd_in = 0;
    assert(!npx_queue(0));
    expect_saved(now);
    puts("PASS internal-only queue independent of SD");
    paging();
    sd_in = 0;
    assert(npx_queue(2) == QF_IO && queue_count() == 402);
    sd_in = 1;
    missing = 104;
    read_fault = 300;
    assert(npx_queue(2) == QF_IO && queue_count() == 402 && s_q[4].kind == DL_FLAC);
    assert(queue_check_pending() && !queue_ref(333));
    missing = read_fault = 0;
    assert(!npx_queue(2) && !queue_check_pending() && queue_ref(333));
    puts("PASS transient USB validation error is not a deleted file");
    now = 196330;
    playback = PLAYER_PLAYING;
    assert(!npx_queue(0));
    unsigned snapshots = opened;
    playback = PLAYER_STOPPED;
    assert(!npx_queue(0) && snapshots == opened);
    reboot();
    assert(npx_queue(1) == 196330);
    queue_seek(200);
    assert(!npx_queue(0));
    reboot();
    assert(npx_queue(1) == 0 && queue_pos() == 200);
    puts("PASS repeated USB sessions retain 196330 ms only for the same selection");
    boundaries();
    memset(src_path + 9, 'a', sizeof src_path - 10);
    assert(strlen(src_path) == 159 && !npx_queue(0));
    reboot();
    assert(npx_queue(1) == 0 && queue_count() == 4 && queue_ref(1)->clus == 9999);
    fs_ref_t gone = {.vol = 1, .clus = 99999};
    int incomplete;
    assert(queue_from_folder("/SD/Music", NULL, &gone, &incomplete) == FS_ERR_OPEN);
    assert(!queue_count());
    puts("PASS 159-byte source after reboot and vanished file does not select the first song");
    dac_resume();
    return 0;
}
