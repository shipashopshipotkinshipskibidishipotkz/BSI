#ifndef BSI_VIEWS_H
#define BSI_VIEWS_H

#include "nav.h"

/* Call only from the main UI loop between library slices. A formatter writes
 * into caller-owned storage and must never load another phase or keep pointers. */
enum bsi_view { BSI_INFO, BSI_ABOUT, BSI_BATTERY, BSI_DIAG, BSI_VIEW_COUNT };
typedef void (*bsi_row_fn)(int, row_t *);
typedef struct { bsi_row_fn row[BSI_VIEW_COUNT]; } bsi_api_t;

void bsi_info_row(int i, row_t *r);
void bsi_about_row(int i, row_t *r);
void bsi_batt_row(int i, row_t *r);
void bsi_diag_row(int i, row_t *r);

#endif
