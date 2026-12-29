/* Runs in qsave, with the library overlay already loaded. Never hand a
 * persistent file reference to playback. Rank rows in the current index. */
#include <string.h>
#include "lib_int.h"
#include "smart.h"
#include "log.h"
#include "fs_target_int.h"

#define HISTORY "/Internal/GILB/PLAYS.BIN"
enum { HISTORY_SIZE = 512 };
typedef struct {
    uint32_t magic, track[HISTORY_SIZE], crc;
} history_t;

smart_row_t smart_rows[SMART_LIMIT];
static history_t history;
static int loaded, count;
static uint32_t cursor;

/* Include the volume serial to keep different cards apart. A file replaced
 * with a different size or reallocated after copying starts a new history. */
static uint32_t identity(const fs_ref_t *r)
{
    uint32_t fields[] = { fs_target_serial(r->vol), r->vol, r->pclus, r->clus, r->size };
    return lib_crc(0, fields, sizeof fields) | 1u;
}

static uint32_t checksum(void)
{
    return lib_crc(0, &history, offsetof(history_t, crc));
}

static int read_history(void)
{
    fs_file_t *f = fs_open_read(HISTORY);
    if (!f) {
        if (fs_snapshot_exists(HISTORY) != 0)
            return -1;
        memset(&history, 0, sizeof history);
        history.magic = 0x31504C42;  /* BLP1 */
    } else {
        long n = fs_read(f, &history, sizeof history);
        fs_close(f);
        if (n != sizeof history || history.magic != 0x31504C42 || history.crc != checksum())
            return -1;
    }
    return 0;
}

static int record(const fs_ref_t *r)
{
    fs_file_t *f;
    if (read_history())
        return -1;
    memmove(history.track + 1, history.track, sizeof history.track - sizeof(uint32_t));
    history.track[0] = identity(r);
    history.crc = checksum();
    if (!fs_exists("/Internal/GILB"))
        fs_mkdir("/Internal/GILB");
    if (!(f = fs_open_write(HISTORY)))
        return -1;
    long n = fs_write(f, &history, sizeof history);
    return fs_close(f) || n != sizeof history ? -1 : 0;
}

/* Seek directly to the primary directory slot. FAT creation time reflects
 * the copy to the volume even if the source's modification time was kept.
 * Some copy tools leave creation zero. Prefer last write in that case. */
static uint32_t added(const fs_ref_t *r)
{
    const vol_t *v = &fst_vol[r->vol];
    cur_t d = { .v = v, .clus = r->pclus, .off = (r->slot % 16u) * 32u, .sec = r->slot / 16u };
    if (!v->type || !v->spc)
        return 0;
    if (d.clus) {
        while (d.sec >= v->spc) {
            d.clus = r->flags & FS_REF_PCONTIG ? d.clus + 1 : fat_next(v, d.clus);
            if (d.clus < 2 || d.clus - 2 >= v->nclus)
                return 0;
            d.sec -= v->spc;
        }
    }
    const uint8_t *p = cur_next(&d);
    if (!p || !*p || *p == 0xe5 || (v->type == T_EXFAT && *p != 0x85))
        return 0;
    uint32_t when = le32(p + (v->type == T_EXFAT ? 8 : 14));
    if (!when)
        when = le32(p + (v->type == T_EXFAT ? 12 : 22));
    return when ? when : 1;
}

static void rank(uint32_t score, uint32_t row)
{
    if (!score || (count == SMART_LIMIT && score <= smart_rows[count - 1].score))
        return;
    if (count < SMART_LIMIT)
        count++;
    int i = count - 1;
    while (i && smart_rows[i - 1].score < score) {
        smart_rows[i] = smart_rows[i - 1];
        i--;
    }
    smart_rows[i] = (smart_row_t){score, row};
}

/* A negative result means another slice is needed. The caller cancels an
 * unfinished scan on media or index changes and restarts it on re-entry. */
int smart_step(int op, int vol, const fs_ref_t *heard)
{
    if (op == SMART_HEARD) {
        /* Don't combine two versions of history during a long scan. */
        if (loaded && cursor) {
            cursor = count = loaded = 0;
        }
        if (record(heard))
            log_printf("smart: history write failed");
        return 0;
    }
    if (!op) {
        loaded = count = cursor = 0;
        return -1;
    }
    if (!lib_io_ok())
        return -1;
    if (op == SMART_FREQUENT && !loaded) {
        if (read_history()) {
            log_printf("smart: history unreadable");
            return -2;
        }
        loaded = 1;
    }
    uint64_t until = lib_now_us() + LIB_STEP_US;
    uint32_t n = idx_rows(vol, LS_ALBTRK);
    while (cursor < n) {
        lib_row_t row;
        uint8_t buf[600];
        uint32_t score = 0;
        if (idx_row(vol, LS_ALBTRK, cursor, &row, buf, sizeof buf))
            return -2;
        if (op == SMART_RECENT)
            score = added(&row.ref);
        else {
            uint32_t key = identity(&row.ref);
            for (int i = 0; i < HISTORY_SIZE && history.track[i]; i++)
                score += history.track[i] == key;
        }
        rank(score, cursor++);
        if (lib_now_us() >= until)
            return -1;
    }
    log_printf("smart: list %d count %d", op, count);
    return count;
}
