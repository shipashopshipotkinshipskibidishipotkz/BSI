/* A short list is entirely in RAM. A long list keeps its heard song in
 * slot zero, explicit inserts in 1..n-1 and a disposable folder page at
 * the top of the same array. Never replace the heard song on prefetch. */
#include <string.h>
#include "queue.h"
#include "dirlist.h"
#include "drivers/clock.h"
#include "drivers/emmc.h"
#include "services/ovl.h"
#include "audio/audio.h"
#include "player.h"

typedef struct {
    fs_ref_t ref;
    uint8_t kind, reserved;
    uint16_t at;
} q_ent_t;
_Static_assert(sizeof(q_ent_t) == 24, "QUEUE.BIN entry");

enum { Q_LIB, Q_FOLDER, Q_TREE };
typedef struct {
    queue_source_t src;
    uint16_t cur, offset, step;
    uint8_t type, sd;
} q_ext_t;

#define Q_SLOTS (Q_MAX + 12)  /* leave room for edits even on a full QUE1 import */
#define Q_PAGE 256
#define Q_CACHE (Q_SLOTS - Q_PAGE)
static q_ent_t s_q[Q_SLOTS];
static uint16_t s_order[Q_SLOTS];
static int s_n, s_mode, s_stream, s_pos;
static int s_page, s_cached, s_source_error;
static uint8_t s_pending;
static uint32_t s_dac_ms;
uint32_t queue_dac_ms(void) { return s_dac_ms; }
int queue_check_pending(void) { return s_pending; }
static q_ext_t s_ext;
static uint32_t s_rng = 0x9E3779B9u;

#ifdef RECHORD_AP_BUILD
#define Q_COLD OVL_TEXT(qsave)
#define Q_API() ((const queue_api_t *)ovl_get(OVL_QSAVE))
#else
#define Q_COLD
static const queue_api_t host_api = {.mode = q_mode, .walk = q_walk, .insert = q_insert};
#define Q_API() (&host_api)
#endif

void queue_clear(void)
{
    s_dac_ms = 0;
    s_n = s_stream = s_pos = s_cached = s_pending = 0;
    memset(&s_ext, 0, sizeof s_ext);
}

int queue_count(void) { return s_ext.src.n ? (int)s_ext.src.n + s_n - 1 : s_n; }
int queue_pos(void) { return s_ext.src.n ? s_ext.cur : s_pos; }

void queue_extend(const queue_source_t *src)
{
    s_ext.src = *src;
    s_ext.cur = (uint16_t)src->start;
    s_ext.step = 1;
    s_ext.sd = src->sd || src->vol || s_q[0].ref.vol;
    s_n = 1;
    s_pos = s_order[0] = 0;
    if (s_mode == Q_SHUFFLE)
        queue_set_mode(Q_SHUFFLE);
    s_stream = queue_pos();
}

/* page < 0: count and select. Otherwise refill only the disposable
 * tail of s_q. The browser notices the changed dirlist generation. */
#define PENDING 128
Q_COLD int q_walk(const char *path, const fs_ref_t *folder, const fs_ref_t *start,
                            int *incomplete, int tree, int page)
{
    static struct { fs_ref_t ref; uint8_t depth; } stack[PENDING];
    int sp = 0, first = 1, total = 0, chosen = start ? -1 : 0;
    fs_ref_t cur;
    q_ent_t current = {0};
    uint8_t depth = 0;

    if (page < 0)
        queue_clear();
    *incomplete = s_cached = 0;
    for (;;) {
        int skip = 0, more = 1;
        while (more) {
            int n = dirlist_load(first ? path : NULL, first ? folder : &cur, skip, &more);

            if (n < 0 || (!n && more))
                return FS_ERR_OPEN;
            skip += n;
            for (int i = 0; i < n; i++) {
                if (dirlist_is_dir(i))
                    continue;
                if (total == Q_LIMIT) {
                    *incomplete = 1;
                    goto done;
                }
                q_ent_t e = {.ref = *dirlist_ref(i), .kind = (uint8_t)dirlist_kind_at(i)};
                if (page < 0) {
                    if ((!total && !start) || (start && !memcmp(&e.ref, start, sizeof *start))) {
                        chosen = total;
                        current = e;
                    }
                    if (total < Q_MAX) {
                        s_q[total] = e;
                        s_order[total] = (uint16_t)total;
                    }
                } else if (total >= page) {
                    s_q[Q_CACHE + total - page] = e;
                    if (total - page + 1 == Q_PAGE) {
                        total++;
                        goto done;
                    }
                }
                total++;
            }
            if (tree)
                for (int i = n - 1; i >= 0; i--)
                    if (dirlist_is_dir(i)) {
                        if (depth >= Q_DEPTH || sp == PENDING) {
                            *incomplete = 1;
                            break;
                        }
                        stack[sp].ref = *dirlist_ref(i);
                        stack[sp++].depth = (uint8_t)(depth + 1u);
                    }
        }
        if (!sp)
            break;
        first = 0;
        sp--;
        cur = stack[sp].ref;
        depth = stack[sp].depth;
    }
done:
    if (chosen < 0)
        return FS_ERR_OPEN;
    if (page >= 0) {
        s_page = page;
        s_cached = total > page ? total - page : 0;
    } else if (total > Q_MAX) {
        queue_source_t src = {.n = (uint32_t)total, .start = (uint32_t)chosen, .vol = current.ref.vol};
        s_q[0] = current;
        s_ext.type = tree ? Q_TREE : Q_FOLDER;
        queue_extend(&src);
    } else {
        s_n = total;
        s_pos = chosen;
        if (s_mode == Q_SHUFFLE)
            queue_set_mode(Q_SHUFFLE);
        s_stream = s_pos;
    }
    return 0;
}

int queue_from_folder(const char *path, const fs_ref_t *folder, const fs_ref_t *start, int *incomplete)
{
    const queue_api_t *a = Q_API();
    return a ? a->walk(path, folder, start, incomplete, 0, -1) : FS_ERR_OPEN;
}

int queue_from_tree(const char *path, const fs_ref_t *folder, int *incomplete)
{
    const queue_api_t *a = Q_API();
    return a ? a->walk(path, folder, NULL, incomplete, 1, -1) : FS_ERR_OPEN;
}


OVL_TEXT(lib) int queue_from_list(int n, int start, int (*get)(int i, fs_ref_t *r, int *kind))
{
    int first = 0;

    queue_clear();
    for (int i = 0; i < n && s_n < Q_MAX; i++) {
        int kind;

        if (get(i, &s_q[s_n].ref, &kind))
            continue;
        if (i <= start)
            first = s_n;                     /* (the start, or the last track before it) */
        s_q[s_n].kind = (uint8_t)kind;
        s_q[s_n].at = s_q[s_n].reserved = 0;
        s_order[s_n] = (uint16_t)s_n;
        s_n++;
    }
    s_pos = first;
    if (s_mode == Q_SHUFFLE)
        queue_set_mode(Q_SHUFFLE);
    s_stream = s_pos;
    return s_n ? 0 : FS_ERR_OPEN;
}

int queue_uses_sd(void)
{
    if (s_ext.sd)
        return 1;
    for (int i = 0; i < s_n; i++)
        if (s_q[i].ref.vol == 1)
            return 1;
    return 0;
}

int queue_mode(void) { return s_mode; }

const char *queue_mode_name(int mode)
{
    static const char *const k[Q_MODES] = { "normal", "shuffle", "repeat track", "repeat all" };

    return mode >= 0 && mode < Q_MODES ? k[mode] : "?";
}

Q_COLD static uint32_t rnd(void)
{
    s_rng ^= s_rng << 13;
    s_rng ^= s_rng >> 17;
    s_rng ^= s_rng << 5;
    return s_rng;
}

static q_ent_t *manual(int pos, int *ordinal);
static int natural(int k);

void queue_set_mode(int mode)
{
    if (!s_n && mode >= 0 && mode < Q_MODES) {
        s_mode = mode;                        /* early boot needs no overlay */
        return;
    }
    const queue_api_t *a = Q_API();
    if (a)
        a->mode(mode);
}

Q_COLD void q_mode(int mode)
{
    int cur = s_n ? s_order[s_pos] : 0;

    if (mode < 0 || mode >= Q_MODES)
        return;
    if (mode != Q_SHUFFLE && s_mode != Q_SHUFFLE) {
        s_mode = mode;
        s_stream = queue_pos() + 1;
        return;
    }
    s_mode = mode;
    if (s_ext.src.n) {
        uint32_t n = s_ext.src.n, step = 1;
        int k;
        int inserted = manual(s_ext.cur, &k) != NULL;
        uint32_t song = (uint32_t)natural(k);
        if (mode == Q_SHUFFLE) {
            uint32_t a, b;
            s_rng ^= time_us();
            do {
                step = 1 + rnd() % (n - 1);
                a = n;
                b = step;
                while (b) {
                    uint32_t r = a % b;
                    a = b;
                    b = r;
                }
            } while (a != 1);
        }
        if (s_n == 1) {
            s_ext.cur = mode == Q_SHUFFLE ? 0 : (uint16_t)song;
            k = s_ext.cur;
        }
        s_ext.step = (uint16_t)step;
        s_ext.offset = inserted ? 0 : (uint16_t)((song + n - step * (uint32_t)k % n) % n);
        s_stream = s_ext.cur + 1;
        return;
    }
    for (int i = 0; i < s_n; i++)
        s_order[i] = (uint16_t)i;
    if (mode == Q_SHUFFLE && s_n > 1) {
        s_rng ^= time_us();
        s_order[0] = (uint16_t)cur;             /* the current track stays first */
        s_order[cur] = 0;
        for (int i = s_n - 1; i > 1; i--) {     /* Fisher-Yates over the rest */
            int j = 1 + (int)(rnd() % (uint32_t)i);
            uint16_t t = s_order[i];

            s_order[i] = s_order[j];
            s_order[j] = t;
        }
        s_pos = 0;
    } else {
        s_pos = cur;
    }
    s_stream = s_pos + 1;                       /* the engine has the current one already */
}

/* Find a manual insertion, or translate to the corresponding source
 * ordinal. Insertions stay at fixed play positions in shuffle mode. */
static q_ent_t *manual(int pos, int *ordinal)
{
    *ordinal = pos;
    for (int i = 1; i < s_n; i++) {
        if (s_q[i].at == pos)
            return &s_q[i];
        if (s_q[i].at < pos)
            (*ordinal)--;
    }
    return NULL;
}

static int natural(int k)
{
    return (int)((s_ext.offset + (uint32_t)k * s_ext.step) % s_ext.src.n);
}

static const q_ent_t *entry_at(int pos)
{
    s_source_error = 0;
    if (s_pending || pos < 0 || pos >= queue_count())
        return NULL;
    if (!s_ext.src.n)
        return &s_q[s_order[pos]];
    if (pos == s_ext.cur)
        return &s_q[0];
#if defined(RECHORD_AP_BUILD) || defined(QUEUE_PAGING_TEST)
    int k;
    q_ent_t *m = manual(pos, &k);
    if (m)
        return m;
    k = natural(k);
    if (s_ext.type == Q_LIB) {
        static q_ent_t tmp;
        int kind;
        s_source_error = ap_lib_entry(&s_ext.src, k, &tmp.ref, &kind);
        if (s_source_error)
            return NULL;
        tmp.kind = (uint8_t)kind;
        return &tmp;
    }
    if (k < s_page || k >= s_page + s_cached) {
        const queue_api_t *a = Q_API();
        int incomplete;
        if (!a || a->walk(player_source(), NULL, NULL, &incomplete, s_ext.type == Q_TREE,
                          k / Q_PAGE * Q_PAGE) < 0 || k >= s_page + s_cached)
            return NULL;
    }
    return &s_q[Q_CACHE + k - s_page];
#else
    return NULL;
#endif
}

const fs_ref_t *queue_ref(int pos)
{
    const q_ent_t *e = entry_at(pos);
    return e ? &e->ref : NULL;
}

/* audio_status is also called by phase overlays. Never swap in a folder
 * page, touch the card or reread a playlist from a status query. */
void queue_heard_ref(int pos, const fs_ref_t *r, int kind)
{
    if (s_pending || pos == queue_pos() || pos < 0 || pos >= queue_count())
        return;
    if (s_ext.src.n) {
        s_q[0] = (q_ent_t){.ref = *r, .kind = (uint8_t)kind};
        s_ext.cur = (uint16_t)pos;
    } else
        s_pos = pos;
}

void queue_heard(int pos)
{
    if (s_ext.src.n) {
        const q_ent_t *e = entry_at(pos);
        if (e) {
            s_q[0] = *e;
            s_ext.cur = (uint16_t)pos;
        }
    } else if (pos >= 0 && pos < s_n)
        s_pos = pos;
}

void queue_seek(int pos)
{
    s_dac_ms = 0;
    queue_heard(pos);
    s_stream = queue_pos();
}

void queue_retry(int pos) { s_stream = pos; }

int queue_next_pos(void)
{
    if (queue_pos() + 1 < queue_count())
        return queue_pos() + 1;
    return s_mode == Q_REPEAT_ALL && s_n ? 0 : -1;
}

int queue_prev_pos(void)
{
    if (queue_pos() > 0)
        return queue_pos() - 1;
    return s_mode == Q_REPEAT_ALL && s_n ? queue_count() - 1 : -1;
}

int queue_take(fs_ref_t *ref, int *kind, int *pos)
{
    int p = s_mode == Q_REPEAT_ONE ? queue_pos() : s_stream;
    int count = queue_count();
    for (int left = count; left > 0; left--) {
        if (p >= count) {
            if (s_mode != Q_REPEAT_ALL)
                return -1;
            p = 0;
        }
        const q_ent_t *e = entry_at(p);
        if (e) {
            *ref = e->ref;
            *kind = e->kind;
            *pos = p;
            s_stream = p + 1;
            return 0;
        }
#if defined(RECHORD_AP_BUILD) || defined(QUEUE_PAGING_TEST)
        if (s_ext.sd && !sd_read_ready())
            return -2;
#endif
        /* A missing playlist row is skippable. A missing index or
         * folder page invalidates the source, not 65535 separate files. */
        if (!s_ext.src.from_list || s_source_error == -2 || s_mode == Q_REPEAT_ONE)
            return -1;
        p++;
    }
    return -1;
}

Q_COLD int q_insert(int next, const fs_ref_t *r, int kind)
{
    int pos = queue_pos(), count = queue_count(), at = next ? pos + 1 : count;
    if (!s_n)
        return -1;
    if (s_n >= (s_ext.src.n ? Q_CACHE : Q_SLOTS) || count >= Q_LIMIT)
        return -2;
    if (s_pending || !r || (r->vol && !sd_read_ready()) || kind <= DL_NONE || kind >= DL_KINDS)
        return -3;
    if (s_ext.src.n) {
        for (int i = 1; i < s_n; i++)
            if (s_q[i].at >= at)
                s_q[i].at++;
        s_order[s_n] = (uint16_t)s_n;
    } else {
        memmove(&s_order[at + 1], &s_order[at], (size_t)(count - at) * sizeof s_order[0]);
        s_order[at] = (uint16_t)s_n;
    }
    s_q[s_n++] = (q_ent_t){.ref = *r, .kind = (uint8_t)kind, .at = (uint16_t)at};
    return 0;
}

int queue_insert(int next, const fs_ref_t *r, int kind)
{
    const queue_api_t *a = Q_API();
    int count = queue_count();
    int rc = a ? a->insert(next, r, kind) : -3;

    /* Only invalidate audio that crossed the insertion point. Do this
     * outside qsave: restarting the decoder may load other overlays. */
    if (!rc && (next || s_stream >= count || s_stream <= queue_pos())) {
        s_stream = queue_pos() + 1;
        audio_queue_changed();
    }
    return rc;
}


/* ---- the queue on the disk: QUEUE.BIN and QUEUE2.BIN -------------------------------------------
 * Each save replaces the older verified generation (or the invalid slot).
 * Never reuse the latest good copy for a write. QUE1 is the pre-upgrade file:
 * keep it until a QUE2 snapshot has actually survived a close. */
#include <stddef.h>

#include "fs.h"
#include "log.h"
#include "player.h"
#include "sdcard.h"
#include "drivers/emmc.h"
#include "services/fw_update.h"
#include "ui/np_extra.h"
#include "audio/audio.h"

#define QF_MAGIC_OLD 0x31455551u             /* "QUE1" */
#define QF_MAGIC     0x32455551u             /* "QUE2" */
#define QK_BAD       0x80u                   /* reference no longer valid */

static uint8_t s_lost;                       /* qf_check: the heard track was among those dropped */

typedef struct {
    uint32_t magic, n, pos, ms;
    uint8_t mode, tree, ent, sd;             /* sd was reserved (0) in QUE1 */
    char src[152];
} qf_hdr_t;

typedef struct {
    qf_hdr_t h;
    uint32_t seq, serial, cid[4];
    q_ext_t ext;
    char tail[8];                            /* remaining source bytes beyond the QUE1 prefix */
    uint32_t crc;                            /* preceding bytes + entries + play order */
} qf_record_t;

_Static_assert(sizeof(qf_hdr_t) == 172, "QUEUE.BIN legacy header");

int player_src_get(char *out, unsigned long n);
void player_src_set(const char *src, int tree);

OVL_TEXT(qsave) static const char *qf_path(int slot)
{
    return slot ? "/Internal/GILB/QUEUE2.BIN" : "/Internal/GILB/QUEUE.BIN";
}

OVL_TEXT(qsave) static int read_all(fs_file_t *f, void *buf, unsigned long n)
{
    unsigned long got = 0;
    long r;

    while (got < n && (r = fs_read(f, (uint8_t *)buf + got, n - got)) > 0)
        got += (unsigned long)r;
    return got == n;
}

OVL_TEXT(qsave) static uint32_t qf_crc(const qf_record_t *rec)
{
    uint32_t c = fwu_crc(0, (const uint8_t *)rec, offsetof(qf_record_t, crc));

    c = fwu_crc(c, (const uint8_t *)s_q, rec->h.n * sizeof s_q[0]);
    return fwu_crc(c, (const uint8_t *)s_order, rec->h.n * sizeof s_order[0]);
}

/* Inspect before touching s_q, even for the idle-screen preview. One small
 * buffer suffices, so no second 400-entry queue in RAM. Distinguish broken
 * data from failed I/O: a transient read error must not select a slot to
 * overwrite. Validate the order as a permutation, including on legacy files. */
enum { QF_EMPTY = -1, QF_BAD = -2, QF_IO = -3 };

OVL_TEXT(qsave) static int qf_inspect(fs_file_t *f, qf_record_t *r)
{
    qf_hdr_t *h = &r->h;
    uint32_t seen[(Q_SLOTS + 31) / 32] = {0}, c;
    long size = fs_file_size(f);
    unsigned bytes;
    int legacy;

    if (size < 0)
        return QF_IO;
    if ((unsigned long)size < sizeof *h)
        return QF_BAD;
    memset(r, 0, sizeof *r);
    if (!read_all(f, h, sizeof *h))
        return QF_IO;
    legacy = h->magic == QF_MAGIC_OLD;
    if ((!legacy && h->magic != QF_MAGIC) || !h->n || h->n > Q_SLOTS || h->pos >= h->n ||
        h->mode >= Q_MODES || h->ms > 0x7fffffffu || h->ent != sizeof s_q[0] || h->sd > 1)
        return QF_BAD;
    bytes = legacy ? sizeof *h : sizeof *r;
    if ((unsigned long)size != bytes + h->n * (sizeof s_q[0] + sizeof s_order[0]))
        return QF_BAD;
    if (!legacy && !read_all(f, (uint8_t *)r + sizeof *h, sizeof *r - sizeof *h))
        return QF_IO;
    const q_ext_t *x = &r->ext;
    const queue_source_t *src = &x->src;
    if (src->n && (src->n <= Q_MAX || src->n > Q_LIMIT || h->pos || h->n > Q_CACHE ||
        src->n + h->n - 1 > Q_LIMIT || x->cur >= src->n + h->n - 1 ||
        x->type > Q_TREE || !x->step || x->step >= src->n || x->offset >= src->n ||
        src->vol > 1 || src->from_list > 1 || src->mode > 2 || src->start >= src->n ||
        (src->mode == 1 && !src->total) || src->file[sizeof src->file - 1] ||
        ((x->sd || src->sd || src->vol) && !h->sd)))
        return QF_BAD;
    c = fwu_crc(0, (const uint8_t *)r, offsetof(qf_record_t, crc));
    for (unsigned left = h->n; left;) {
        q_ent_t items[16];
        unsigned count = left < 16 ? left : 16;

        bytes = count * sizeof items[0];
        if (!read_all(f, items, bytes))
            return QF_IO;
        c = fwu_crc(c, (const uint8_t *)items, bytes);
        for (unsigned i = 0; i < count; i++) {
            const q_ent_t *q = &items[i];

            if (q->kind == DL_NONE || q->kind >= DL_KINDS || q->ref.vol > 1 ||
                (src->n && (left != h->n || i) && q->at >= src->n + h->n - 1) ||
                (!legacy && q->ref.vol && !h->sd))
                return QF_BAD;
        }
        left -= count;
    }
    for (unsigned left = h->n; left;) {
        uint16_t order[128];
        unsigned count = left < 128 ? left : 128;

        bytes = count * sizeof order[0];
        if (!read_all(f, order, bytes))
            return QF_IO;
        c = fwu_crc(c, (const uint8_t *)order, bytes);
        for (unsigned i = 0; i < count; i++) {
            unsigned n = order[i];
            uint32_t bit = 1u << (n & 31);

            if (n >= h->n || (src->n && n != h->n - left + i) || (seen[n / 32] & bit))
                return QF_BAD;
            seen[n / 32] |= bit;
        }
        left -= count;
    }
    return legacy || c == r->crc ? 0 : QF_BAD;
}

OVL_TEXT(qsave) static int qf_latest(qf_record_t *best)
{
    int slot = QF_EMPTY;

    for (int i = 0; i < 2; i++) {
        qf_record_t r;
        const char *path = qf_path(i);
        fs_file_t *f = fs_open_read(path);
        int rc;

        if (!f && fs_snapshot_exists(path) == 0)
            continue;
        rc = f ? qf_inspect(f, &r) : QF_IO;
        if (f && fs_close(f))
            rc = QF_IO;
        if (rc < 0) {
            if (rc == QF_IO)
                return QF_IO;
            if (slot < 0)
                slot = QF_BAD;
            continue;
        }
        /* A QUE2 always wins over a QUE1. Generation rollover is harmless. */
        if (slot < 0 || (r.h.magic == QF_MAGIC && (best->h.magic == QF_MAGIC_OLD ||
                                                  (int32_t)(r.seq - best->seq) > 0))) {
            *best = r;
            slot = i;
        }
    }
    return slot;
}

OVL_TEXT(qsave) static int qf_save(int dac)
{
    qf_record_t r, last;
    qf_hdr_t *h = &r.h;
    fs_file_t *f;
    const char *path;
    int ps, slot, ok;

    if (!s_n || s_pending)
        return -1;
    memset(&r, 0, sizeof r);
    ps = player_get_state();
    if (ps == PLAYER_PLAYING || ps == PLAYER_PAUSED) {
        h->ms = (uint32_t)player_get_position_ms();
        if (dac)
            s_dac_ms = h->ms;
    } else if (ps == PLAYER_STOPPED)
        h->ms = s_dac_ms;
    slot = qf_latest(&last);
    if (slot == QF_IO)
        return -3;
    h->magic = QF_MAGIC;
    h->n = (uint32_t)s_n;
    h->pos = (uint32_t)s_pos;
    h->mode = (uint8_t)s_mode;
    char src[sizeof h->src + sizeof r.tail] = {0};
    h->tree = (uint8_t)player_src_get(src, sizeof src);
    memcpy(h->src, src, sizeof h->src);
    memcpy(r.tail, src + sizeof h->src, sizeof r.tail);
    h->ent = (uint8_t)sizeof s_q[0];
    h->sd = queue_uses_sd() != 0;
    if (h->sd) {
        if (!sdcard_mounted() || sd_get_cid(r.cid))
            return -3;
        r.serial = sdcard_serial();
    }
    r.ext = s_ext;
    if (slot >= 0 && last.h.magic == QF_MAGIC) {
        r.seq = last.seq;
        /* USB disk stops playback. A second USB session or shutdown must
         * not replace the identical paused snapshot with time zero. */
        if (ps == PLAYER_STOPPED && !s_dac_ms)
            h->ms = last.h.ms;
        if (qf_crc(&r) == last.crc)
            return 0;
        if (ps == PLAYER_STOPPED && !s_dac_ms)
            h->ms = 0;
    }
    r.seq++;
    r.crc = qf_crc(&r);
    path = qf_path(slot == 0);
    if (!(f = fs_open_write(path)))
        return -2;
    ok = fs_write(f, &r, sizeof r) == (long)sizeof r &&
         fs_write(f, s_q, (unsigned long)s_n * sizeof s_q[0]) == (long)((unsigned long)s_n * sizeof s_q[0]) &&
         fs_write(f, s_order, (unsigned long)s_n * sizeof s_order[0]) == (long)((unsigned long)s_n * sizeof s_order[0]);
    if (fs_close(f) || !ok || emmc_sync()) {
        /* Even a complete-looking file must not win on the next boot if its
         * close reported an error. Never touch the last good slot here. */
        (void)fs_remove(path);
        return -3;
    }
    return 0;
}

/* Drops the tracks whose file is no longer what the reference says; the heard position moves to the
 * next track kept. Returns the number dropped. */
OVL_TEXT(qsave) static int qf_check(void)
{
    int bad = 0, np = 0, newpos = -1, w = 0;
    s_cached = 0;

    if (queue_uses_sd() && !sdcard_mounted())
        return QF_IO;
    for (int i = 0; i < s_n; i++) {
        int rc = fs_ref_check(&s_q[i].ref);
        if (!rc)
            continue;
        if (rc != FS_ERR_OPEN) {
            /* Unavailable storage is not evidence that any file was deleted. */
            for (int j = 0; j < i; j++)
                s_q[j].kind &= (uint8_t)~QK_BAD;
            return QF_IO;
        }
        s_q[i].kind |= QK_BAD;
        bad++;
    }
    s_lost = s_n && (s_q[s_order[s_pos]].kind & QK_BAD);
    if (s_lost)
        s_dac_ms = 0;
    if (!bad)
        return 0;
    if (s_ext.src.n && !s_lost) {
        /* Remove missing insertions, leaving the backing source intact. */
        for (int i = s_n - 1; i > 0; i--) {
            if (!(s_q[i].kind & QK_BAD))
                continue;
            uint16_t at = s_q[i].at;
            if (at < s_ext.cur)
                s_ext.cur--;
            for (int j = 1; j < s_n; j++)
                if (s_q[j].at > at)
                    s_q[j].at--;
            s_n--;
            s_q[i] = s_q[s_n];
        }
        s_stream = s_ext.cur;
        return bad;
    }
    memset(&s_ext, 0, sizeof s_ext);
    for (int p = 0; p < s_n; p++) {          /* the order over the kept entries, renumbered */
        int e = s_order[p], before = 0;

        if (s_q[e].kind & QK_BAD)
            continue;
        if (p >= s_pos && newpos < 0)
            newpos = np;
        for (int i = 0; i < e; i++)
            before += !(s_q[i].kind & QK_BAD);
        s_order[np++] = (uint16_t)before;
    }
    for (int i = 0; i < s_n; i++)
        if (!(s_q[i].kind & QK_BAD))
            s_q[w++] = s_q[i];
    s_n = w;
    s_pos = s_stream = newpos >= 0 ? newpos : 0;
    return bad;
}

/* Preview leaves the live queue empty, so a second shutdown before PLAY
 * does not overwrite the saved time. Check the card again on PLAY. */
OVL_TEXT(qsave) static long qf_load(int op)
{
    qf_record_t r;
    qf_hdr_t *h = &r.h;
    uint32_t t0 = time_ms();
    int slot = qf_latest(&r);
    int ok, bad;
    unsigned off;
    fs_file_t *f;

    if (slot < 0)
        return slot;
    /* Choose by integrity and generation first. An intact queue for a
     * different card must never cause an older queue to start instead. */
    /* With no card, np_preview shows "Track unavailable" without reading
     * the file. Preserve the Home shortcut so PLAY can retry after insert. */
    if (h->magic == QF_MAGIC && h->sd && (op != NP_QUEUE_PREVIEW || sdcard_mounted())) {
        uint32_t cid[4];

        if (!sdcard_mounted() || sdcard_serial() != r.serial ||
            sd_get_cid(cid) || memcmp(cid, r.cid, sizeof cid)) {
            log_printf("queue: saved SD card unavailable");
            return -3;
        }
    }
    off = h->magic == QF_MAGIC ? sizeof r : sizeof *h;
    if (!(f = fs_open_read(qf_path(slot))))
        return -2;
    if (op == NP_QUEUE_PREVIEW) {
        uint16_t index;
        q_ent_t entry;

        ok = fs_seek(f, off + h->n * sizeof entry + h->pos * sizeof index) >= 0 &&
             read_all(f, &index, sizeof index) && index < h->n &&
             fs_seek(f, off + index * sizeof entry) >= 0 && read_all(f, &entry, sizeof entry);
        if (fs_close(f) || !ok)
            return -2;
        np_preview(&entry.ref, h->ms);
        return 0;
    }
    queue_clear();
    ok = fs_seek(f, off) >= 0 && read_all(f, s_q, h->n * sizeof s_q[0]) &&
         read_all(f, s_order, h->n * sizeof s_order[0]);
    if (fs_close(f) || !ok || (h->magic == QF_MAGIC && qf_crc(&r) != r.crc))
        return -2;
    for (unsigned i = 0; i < h->n; i++)
        if (s_order[i] >= h->n || s_q[i].ref.vol > 1 || (s_q[i].kind & QK_BAD))
            return -2;
    s_n = (int)h->n;
    s_pos = s_stream = (int)h->pos;
    s_ext = r.ext;
    s_stream = queue_pos();
    bad = qf_check();
    /* Never silently substitute the next file for a deleted current song,
     * either at auto-start or when PLAY follows the idle-screen preview. */
    if (bad < 0 || !s_n || s_lost || (op == NP_QUEUE_CONTINUE && s_q[s_order[s_pos]].ref.clus != g_np.clus)) {
        queue_clear();
        return -3;
    }
    s_mode = h->mode;
    if (op == NP_QUEUE_CONTINUE)
        audio_start_at(h->ms);
    char src[sizeof h->src + sizeof r.tail];
    memcpy(src, h->src, sizeof h->src);
    memcpy(src + sizeof h->src, r.tail, sizeof r.tail);
    src[sizeof src - 1] = 0;
    player_src_set(src, h->tree);
    log_printf("queue: %d tracks restored (%d gone), track %d at %ld ms, %s, %u ms", queue_count(), bad, queue_pos() + 1,
               (long)h->ms, queue_mode_name(s_mode), (unsigned)(time_ms() - t0));
    return (long)h->ms;
}

/* The qsave overlay's entry (np_extra.h): 0 save, 1 load (the time to resume at, or < 0), 2 check the
 * queue in memory (after the computer wrote to the disk). */
OVL_TEXT(qsave) long npx_queue(int op)
{
    if (op == 0 || op == NP_QUEUE_DAC) {
        int r = qf_save(op == NP_QUEUE_DAC);

        if (r != -1)
            log_printf("queue: saved %d tracks, track %d (%d)", queue_count(), queue_pos() + 1, r);
        return r;
    }
    if (op == 1 || op == NP_QUEUE_PREVIEW || op == NP_QUEUE_CONTINUE)
        return qf_load(op);
    {
        int bad = qf_check();

        s_pending = bad < 0;
        if (bad < 0)
            log_printf("queue: USB check deferred, storage unavailable");
        else if (bad)
            log_printf("queue: %d tracks gone after the USB session, %d left", bad, queue_count());
        return bad;
    }
}
