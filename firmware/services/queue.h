/*
 * queue.h -- what plays next: file refs or a paged source, from one
 * folder (sorted, starting at the chosen file) or from a folder and everything
 * under it (each folder's files, then its subfolders, depth first, sorted).
 * Play modes: in order, shuffle, repeat the track, repeat all.
 *
 * Two positions: the track being heard (the UI's), and the next one to hand to
 * the audio engine, which runs a few tracks ahead for gapless playback.
 */
#ifndef RECHORD_QUEUE_H
#define RECHORD_QUEUE_H

#include <stdint.h>

#include "fs.h"
#include "../audio/mp4.h"

#define Q_MAX 400                            /* in-memory window, not the queue length */
#define Q_LIMIT 65535
typedef struct {
    uint8_t vol, sec, from_list, mode, sd;
    uint32_t first, n, start, off, stride, total, ga, gn;
    char file[32];
    uint32_t seq;
} queue_source_t;
void queue_extend(const queue_source_t *src);
int queue_insert(int next, const fs_ref_t *r, int kind);
int ap_lib_entry(const queue_source_t *src, int i, fs_ref_t *r, int *kind);

/* Folder scans, queue persistence and the M4A header probe share a cold overlay. */
typedef struct {
    long (*snapshot)(int op);
    void (*mode)(int);
    int (*open)(int, const char *);
    int (*walk)(const char *, const fs_ref_t *, const fs_ref_t *, int *, int tree, int page);
    int (*insert)(int, const fs_ref_t *, int);
    int (*smart)(int, int, const fs_ref_t *);
    int (*mp4)(mp4_read_at_t, void *, uint32_t, mp4_info_t *);
} queue_api_t;
void q_mode(int mode);
int q_player(int op, const char *path);
int q_walk(const char *, const fs_ref_t *, const fs_ref_t *, int *, int, int);
int q_insert(int, const fs_ref_t *, int);
#define Q_DEPTH 8                            /* folder levels below the root of a tree */

enum { Q_NORMAL = 0, Q_SHUFFLE, Q_REPEAT_ONE, Q_REPEAT_ALL, Q_MODES };

/* 0, or FS_ERR_*. *incomplete: the folder held more than the queue takes. */
int queue_from_folder(const char *path, const fs_ref_t *folder, const fs_ref_t *start, int *incomplete);
int queue_from_tree(const char *path, const fs_ref_t *folder, int *incomplete);
/* n tracks from get(i) (the library's lists), from i = start on: 0, or FS_ERR_*. A track get()
 * cannot give (-1) is left out. */
int queue_from_list(int n, int start, int (*get)(int i, fs_ref_t *r, int *kind));
void queue_clear(void);

int queue_count(void);
int queue_uses_sd(void);
int queue_mode(void);
void queue_set_mode(int mode);               /* shuffle: a new order with the current track first */
const char *queue_mode_name(int mode);

/* The next track for the audio engine: 0, -1 at the end, -2 for a transient storage error. *pos is
 * its place in play order (what queue_heard/next/prev take). */
int queue_take(fs_ref_t *ref, int *kind, int *pos);
void queue_retry(int pos);           /* retry the last take after a transient storage failure */
/* Restart the hand-out at play-order position pos. */
void queue_seek(int pos);
/* The audio engine says which position is being heard now. */
void queue_heard(int pos);
void queue_heard_ref(int pos, const fs_ref_t *ref, int kind);
int queue_check_pending(void);
int queue_pos(void);
uint32_t queue_dac_ms(void);        /* PLAY after USB DAC, until a new selection */
/* Positions for the next / previous track buttons (repeat-all wraps); -1 = none. */
int queue_next_pos(void);
int queue_prev_pos(void);
/* Track at a play-order position. */
const fs_ref_t *queue_ref(int pos);

#endif
