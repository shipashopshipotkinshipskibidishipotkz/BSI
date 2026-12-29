#ifndef BSI_SMART_H
#define BSI_SMART_H
#include "fs.h"

/* A materialized selection (always shorter than the queue's RAM window).
 * The index generation is checked again before starting playback. */
enum { SMART_LIMIT = 50, SMART_RECENT = 1, SMART_FREQUENT, SMART_HEARD };
typedef struct { uint32_t score, row; } smart_row_t;
extern smart_row_t smart_rows[SMART_LIMIT];
int smart_step(int op, int vol, const fs_ref_t *heard);
int ap_smart(int op, int vol, const fs_ref_t *heard);
#endif
