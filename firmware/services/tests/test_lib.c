/*
 * test_lib.c -- the library's walk, build and index on the host: the device's own code
 * (lib_*.c, tags.c with TAGS_EXT, fs_target.c) over a disk image file. Driven by
 * bsi/test-library.sh, which builds the FAT image and checks the output.
 *
 *   test_lib IMG [--vol 0|1] [--fail-after N] [--vclock US] [--io-busy K] CMD...
 *     index [full]       run the job to the end (or to the failed write); one "stats" line
 *     rows SEC           every row of a section (ALBTRK ARTALB ARTISTS ALBUMS GENALB GENRES SONGS FOLDERS
 *                        YEARALB YEARS)
 *     letters SEC        its letter index
 *     playlist           check a full playlist and edits (TEST_PLAYLIST only)
 *     playlistfaults     fail source reads during an edit and a merge (TEST_PLAYLIST only)
 *     view               the committed slot's trailer
 *     coll A B [artist]  lib_coll(A, B)
 * --vclock US: a virtual clock, US microseconds on at every lib_now_us() (the slices end after a
 * few tests of the time, whatever the host's speed: the pieces a slice is cut into are the device's).
 * The stats line has the most sectors read in one lib_step() (maxrd).
 * --fail-after N: every block write after the N-th fails (a power cut: the image keeps what was
 * written before). --io-busy K: lib_io_ok() says no in every K-th pass (audio without headroom), and
 * lib_io_dirty() ends a loop every 7th test (a slice that queued blocks).
 */
#define _POSIX_C_SOURCE 200809L  /* clock_gettime() under -std=c99 on glibc (Linux/WSL); a no-op elsewhere */

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "services/fs.h"
#include "services/fs_target.h"
#include "services/lib_int.h"
#ifdef TEST_PLAYLIST
#include "services/lib_m3u.h"
#include "services/smart.h"
#include <assert.h>

/* The fixture marks sector two of each source. Fail every attempt there
 * until the operation returns, including retries after a partial read. */
static const char *s_bad_sector;
static int s_fault_hits;

static void check_playlist_faults(void)
{
    assert(m3u_lists() == 2);
    s_bad_sector = "#IO-EDIT";
    assert(m3u_open(1) < 0 && !m3u_count() && s_fault_hits);
    s_fault_hits = 0;
    assert(m3u_remove(1, 0) < 0 && s_fault_hits);
    s_bad_sector = "#IO-IMPORT";
    s_fault_hits = 0;
    assert(m3u_move_all("/SD") == 0 && s_fault_hits);
    s_bad_sector = NULL;
    assert(fs_exists("/SD/BSI.M3U8") && m3u_open(1) == M3U_MAX);
    puts("playlist read faults OK");
}

static void check_index_queue(void)
{
    const lib_sec_t *s = g_lib_view[1].tr.sec;
    queue_source_t p = {.vol = 1, .sec = LS_SONGS, .n = 5000};
    lib_row_t row;
    uint8_t buf[600];
    fs_ref_t r;
    int kind;

    p.seq = s[LS_ALBTRK].crc + s[p.sec].crc;
    for (int i = 0; i < 5000; i++) {
        assert(!idx_row(1, LS_SONGS, (uint32_t)i, &row, buf, sizeof buf));
        assert(!lib_ui_entry(&p, i, &r, &kind) && r.clus == row.ref.clus && kind == row.kind);
    }
    assert(lib_ui_entry(&p, -1, &r, &kind) && lib_ui_entry(&p, 5000, &r, &kind));
    p.seq++;
    assert(lib_ui_entry(&p, 400, &r, &kind) == -2); /* changed mapping, never silently substitute a file */
    p.mode = P_SHUFFLE;
    p.sec = LS_ALBTRK;
    p.seq = s[LS_ALBTRK].crc;
    p.total = p.n;
    p.off = 419;
    p.stride = 137;
    for (int i = 4999; i >= 0; i--) {
        uint32_t expected = (p.off + (uint32_t)i * p.stride) % p.total;
        assert(!idx_row(1, LS_ALBTRK, expected, &row, buf, sizeof buf));
        assert(!lib_ui_entry(&p, i, &r, &kind) && r.clus == row.ref.clus);
    }
    p.mode = P_GENRE;
    p.sec = LS_GENALB;
    p.seq = s[LS_ALBTRK].crc + s[p.sec].crc;
    p.gn = idx_rows(1, p.sec);
    /* Walk all albums then seek backwards across album boundaries. */
    for (unsigned pass = 0; pass < 2; pass++) {
        unsigned end = pass ? p.n : 0;
        for (unsigned j = 0; j < p.gn; j++) {
            unsigned a = pass ? p.gn - j - 1u : j;
            assert(!idx_row(1, p.sec, a, &row, buf, sizeof buf));
            unsigned count = row.b;
            if (pass)
                end -= count;
            assert(!idx_row(1, LS_ALBTRK, row.a, &row, buf, sizeof buf));
            assert(!lib_ui_entry(&p, (int)end, &r, &kind) && r.clus == row.ref.clus);
            if (!pass)
                end += count;
        }
        assert(end == (pass ? 0u : p.n));
    }
    puts("queue index OK (5000 songs, shuffle, genre, reverse, changed index)");
}

static void check_playlist(void)
{
    m3u_ent_t e;
    char expected[80];
    queue_source_t p = {.vol = 1, .from_list = 1, .n = M3U_MAX};
    fs_ref_t r;
    int kind;
    check_index_queue();
    assert(m3u_lists() == 2);
    assert(m3u_open(1) == M3U_MAX);
    memcpy(p.file, g_lists[1].file, sizeof p.file);
    p.seq = m3u_stamp(&p.sd);
    for (int i = 0; i < M3U_MAX; ++i) {
        snprintf(expected, sizeof expected, "/SD/D%02d/T%03d.wav", i / 100, i % 100);
        assert(!m3u_entry(i, &e) && !strcmp(e.path, expected));
    }
    assert(m3u_append(1, &e, 1) == -5);
    assert(m3u_open(0) == 0);
    assert(!lib_ui_entry(&p, 2047, &r, &kind) && m3u_count() == 0);
    assert(!m3u_queued(p.file, p.seq, 400, &e) && !strcmp(e.path, "/SD/D04/T000.wav"));
    g_nlists = 0; /* a cold start has no browser selection yet */
    assert(!lib_ui_entry(&p, 571, &r, &kind));
    assert(m3u_open(1) == M3U_MAX);
    assert(!m3u_move(1, 16, -1));
    assert(lib_ui_entry(&p, 16, &r, &kind) == -2); /* same count, different play order */
    assert(!m3u_remove(1, 16));
    assert(m3u_open(1) == M3U_MAX - 1);
    assert(!m3u_entry(15, &e) && !strcmp(e.path, "/SD/D00/T016.wav"));
    puts("playlist OK");
}
#endif

static FILE *s_img;
static long s_fail_after = -1, s_writes, s_reads, s_io_busy, s_io_calls;
static int s_io_no;                      /* storage is off for this lib_step() (lib_io_ok() says no) */
static long s_io_viol;                   /* ... and a sector was read or written in it */
static uint32_t s_scratch[LIB_SCRATCH / 4];
uint32_t *const lib_scratch = s_scratch;
static uint32_t s_serial;

static int img_read(uint32_t lba, uint32_t count, void *buf)
{
    s_reads += count;
    s_io_viol += s_io_no;
    if (fseek(s_img, (long)lba * 512L, SEEK_SET) || fread(buf, 512, count, s_img) != count)
        return -1;
#ifdef TEST_PLAYLIST
    if (s_bad_sector)
        for (uint32_t i = 0; i < count; ++i)
            if (!memcmp((const uint8_t *)buf + i * 512u, s_bad_sector, strlen(s_bad_sector))) {
                s_fault_hits++;
                return -1;
            }
#endif
    return 0;
}

static int img_write(uint32_t lba, uint32_t count, const void *buf)
{
    if (s_fail_after >= 0 && s_writes >= s_fail_after)
        return -1;
    s_writes++;
    s_io_viol += s_io_no;
    return fseek(s_img, (long)lba * 512L, SEEK_SET) || fwrite(buf, 512, count, s_img) != count;
}

static long s_vclock;
static uint64_t s_vt;

uint64_t lib_now_us(void)
{
    struct timespec t;

    if (s_vclock)
        return s_vt += (uint64_t)s_vclock;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000u + (uint64_t)t.tv_nsec / 1000u;
}

int lib_io_ok(void)
{
    return !s_io_no;
}

#ifdef TEST_PLAYLIST
void log_printf(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    putchar('\n');
}

static int scan_smart(int kind)
{
    int n, steps = 0;
    smart_step(0, 0, NULL);
    s_io_no = 1;
    assert(smart_step(kind, 0, NULL) == -1 && !s_io_viol);
    s_io_no = 0;
    do {
        n = smart_step(kind, 0, NULL);
        assert(++steps <= 5001);
    } while (n == -1);
    return n;
}

static void check_smart(void)
{
    lib_row_t row;
    uint8_t buf[600];
    assert(idx_rows(0, LS_ALBTRK) == 5000);
    assert(scan_smart(SMART_RECENT) == SMART_LIMIT);
    for (int i = 1; i < SMART_LIMIT; ++i)
        assert(smart_rows[i - 1].score >= smart_rows[i].score && smart_rows[i].score);
    assert(scan_smart(SMART_FREQUENT) == 0);
    /* A hot track at the very end must displace an earlier one-hit entry. */
    for (int i = 0; i < 53; ++i) {
        int k = i < 50 ? i : 4999;
        assert(!idx_row(0, LS_ALBTRK, k, &row, buf, sizeof buf));
        smart_step(SMART_HEARD, 0, &row.ref);
    }
    assert(scan_smart(SMART_FREQUENT) == SMART_LIMIT);
    assert(smart_rows[0].row == 4999 && smart_rows[0].score == 3);
    assert(smart_rows[1].row == 0 && smart_rows[1].score == 1);
    queue_source_t list = {.vol = 0, .sec = LS_ALBTRK, .mode = P_SMART, .n = SMART_LIMIT,
                           .seq = g_lib_view[0].tr.sec[LS_ALBTRK].crc};
    fs_ref_t ref;
    int kind;
    assert(!lib_ui_entry(&list, 0, &ref, &kind) && ref.clus == row.ref.clus);
    /* Evict all 53 earlier listens and rescan the history from disk. */
    assert(!idx_row(0, LS_ALBTRK, 400, &row, buf, sizeof buf));
    for (int i = 0; i < 512; ++i)
        smart_step(SMART_HEARD, 0, &row.ref);
    assert(scan_smart(SMART_FREQUENT) == 1);
    assert(smart_rows[0].row == 400 && smart_rows[0].score == 512);
    puts("smart lists OK (5000 tracks, 50 results, 512 listens, queue mapping)");
}
#endif

/* --io-busy: also a slice ended early (as by a block queued) every 7th test of a loop */
int lib_io_dirty(void)
{
    static unsigned long n;

    return (s_io_busy && ++n % 7u == 0) || lib_wdue;
}

void lib_log(const char *fmt, ...)
{
    va_list ap;

    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    putchar('\n');
}

uint32_t lib_vol_serial(int vol) { return s_serial; }

/* startup/ap_ovl.c on the device: the extended reader in the modes' window; --tags-busy: the
 * USB-C earphones hold it (the walk falls back to the basic reader) */
static int s_tags_busy;
int tags_read_ext(uint32_t (*rd)(void *, uint32_t, void *, uint32_t), void *u, uint32_t size, int kind, void *out);
int ap_lib_tags_ok(void) { return !s_tags_busy; }
int ap_lib_tags(uint32_t (*rd)(void *, uint32_t, void *, uint32_t), void *u, uint32_t size, int kind, void *out)
{
    return s_tags_busy ? -2 : tags_read_ext(rd, u, size, kind, out);
}
void lib_serial_forget(void) { }

uint32_t fwu_crc(uint32_t crc, const uint8_t *p, uint32_t n)
{
    static uint32_t tab[256];

    if (!tab[1])
        for (uint32_t i = 0; i < 256u; i++) {
            uint32_t r = i << 24;
            for (int k = 0; k < 8; k++)
                r = r & 0x80000000u ? r << 1 ^ 0x04C10DB7u : r << 1;
            tab[i] = r;
        }
    while (n--)
        crc = crc << 8 ^ tab[(crc >> 24 ^ *p++) & 0xFFu];
    return crc;
}

static const char *const k_secs[LS_N] = { "ALBTRK", "ARTALB", "ARTISTS", "ALBUMS", "GENALB", "GENRES", "SONGS", "FOLDERS",
                                          "YEARALB", "YEARS" };

static int sec_of(const char *s)
{
    for (int i = 0; i < LS_N; i++)
        if (!strcmp(s, k_secs[i]))
            return i;
    return -1;
}

static void print_row(int vol, int sec, uint32_t i)
{
    static uint8_t buf[1024];
    lib_row_t r;

    if (idx_row(vol, sec, i, &r, buf, sizeof buf)) {
        printf("%u ERR\n", (unsigned)i);
        return;
    }
    switch (sec) {
    case LS_ALBTRK:
    case LS_SONGS:
        printf("%u trk=%u disc=%u dur=%u year=%u kind=%u clus=%u size=%u slot=%u title=%s artist=%s\n", (unsigned)i,
               r.trk, r.disc, r.dur, r.year, r.kind, (unsigned)r.ref.clus, (unsigned)r.ref.size, r.ref.slot, r.s1, r.s2);
        break;
    case LS_ARTALB:
    case LS_ALBUMS:
    case LS_GENALB:
    case LS_YEARALB:
        printf("%u first=%u n=%u year=%u dur=%u album=%s artist=%s genre=%s\n", (unsigned)i, (unsigned)r.a,
               (unsigned)r.b, r.year, (unsigned)r.c, r.s1, r.s2, r.s3);
        break;
    case LS_ARTISTS:
        printf("%u first=%u n=%u alb=%u nalb=%u name=%s\n", (unsigned)i, (unsigned)r.a, (unsigned)r.b,
               (unsigned)r.c, (unsigned)r.d, r.s1);
        break;
    case LS_GENRES:
    case LS_YEARS:
        printf("%u alb=%u nalb=%u name=%s\n", (unsigned)i, (unsigned)r.c, (unsigned)r.d, r.s1);
        break;
    case LS_FOLDERS:
        printf("%u clus=%u raw=%u path=%s\n", (unsigned)i, (unsigned)r.a, (unsigned)r.b, r.s1);
        break;
    }
}

int main(int argc, char **argv)
{
    int vol = 1, a = 1;
    const char *names[2] = { "Internal", "SD" };

    if (argc < 3)
        return 2;
    if (strcmp(argv[1], "coll") == 0 && argc >= 4) {
        int r = lib_coll((const uint8_t *)argv[2], (unsigned)strlen(argv[2]), (const uint8_t *)argv[3],
                         (unsigned)strlen(argv[3]), argc > 4 ? LC_ARTIST : 0);

        printf("%d %d\n", r < 0 ? -1 : r > 0, lib_letter((const uint8_t *)argv[2], (unsigned)strlen(argv[2]), argc > 4 ? LC_ARTIST : 0));
        return 0;
    }
    if (!(s_img = fopen(argv[a++], "r+b")))
        return 2;
    for (; a < argc && argv[a][0] == '-' && argv[a][1] == '-'; a += 2) {
        if (!strcmp(argv[a], "--vol"))
            vol = atoi(argv[a + 1]);
        else if (!strcmp(argv[a], "--fail-after"))
            s_fail_after = atol(argv[a + 1]);
        else if (!strcmp(argv[a], "--vclock"))
            s_vclock = atol(argv[a + 1]);
        else if (!strcmp(argv[a], "--io-busy"))
            s_io_busy = atol(argv[a + 1]);
        else if (!strcmp(argv[a], "--tags-busy"))
            s_tags_busy = atoi(argv[a + 1]);
        else if (!strcmp(argv[a], "--serial"))
            s_serial = (uint32_t)strtoul(argv[a + 1], 0, 16);
    }
    if (fs_target_mount_rw(vol, names[vol], img_read, img_write, 0)) {
        printf("mount failed\n");
        return 2;
    }
    g_lib.data = LIB_DATA_SD;
    g_lib.mounted[vol] = 1;
    g_lib.writable[vol] = (uint8_t)fs_target_writable(vol);
    lib_boot();
    for (; a < argc; a++) {
        if (!strcmp(argv[a], "index")) {
            int full = a + 1 < argc && !strcmp(argv[a + 1], "full");
            long r0 = s_reads, w0 = s_writes, maxrd = 0;
            unsigned long steps = 0;

            if (full)
                a++;
            lib_request(vol, full);
            for (;;) {
                int more;

                /* --io-busy K: storage off for every K-th pass (audio without headroom): the
                 * harness says so, not the job, so a pass that never asks is caught too */
                long rs = s_reads;

                s_io_no = s_io_busy && ++s_io_calls % (unsigned long)s_io_busy == 0;
                more = lib_step();
                s_io_no = 0;
                if (s_reads - rs > maxrd)
                    maxrd = s_reads - rs;
                if (!more)
                    break;
                steps++;
            }
            printf("stats reads=%ld writes=%ld steps=%lu ok=%d tracks=%u seq=%u slot=%c io_viol=%ld maxrd=%ld\n", s_reads - r0,
                   s_writes - w0, steps, g_lib_view[vol].ok, (unsigned)g_lib_view[vol].tr.ntracks, (unsigned)g_lib_view[vol].tr.seq,
                   'A' + g_lib_view[vol].slot, s_io_viol, maxrd);
        } else if (!strcmp(argv[a], "rows") && a + 1 < argc) {
            int sec = sec_of(argv[++a]);

            if (sec < 0)
                return 2;
            for (uint32_t i = 0; i < idx_rows(vol, sec); i++)
                print_row(vol, sec, i);
        } else if (!strcmp(argv[a], "letters") && a + 1 < argc) {
            int sec = sec_of(argv[++a]);

            for (int l = 0; l < LIB_LETTERS; l++)
                printf("%u%c", (unsigned)idx_letter(vol, sec, l), l + 1 < LIB_LETTERS ? ' ' : '\n');
#ifdef TEST_PLAYLIST
        } else if (!strcmp(argv[a], "smart")) {
            check_smart();
        } else if (!strcmp(argv[a], "playlistfaults")) {
            check_playlist_faults();
        } else if (!strcmp(argv[a], "playlist")) {
            check_playlist();
#endif
        } else if (!strcmp(argv[a], "view")) {
            lib_trailer_t *t = &g_lib_view[vol].tr;

            printf("view ok=%d slot=%c dir=%s base=%s seq=%u tracks=%u folders=%u albums=%u artists=%u genres=%u raw=%u\n",
                   g_lib_view[vol].ok, 'A' + g_lib_view[vol].slot, g_lib_view[vol].dir, g_lib_view[vol].base,
                   (unsigned)t->seq, (unsigned)t->ntracks, (unsigned)t->nfolders, (unsigned)t->nalbums,
                   (unsigned)t->nartists, (unsigned)t->ngenres, (unsigned)t->raw_size);
        }
    }
    fflush(stdout);
    fclose(s_img);
    return 0;
}
