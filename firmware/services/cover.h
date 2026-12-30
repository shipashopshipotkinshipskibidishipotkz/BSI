#ifndef BSI_COVER_H
#define BSI_COVER_H

#include "drivers/clock.h"
#include "services/fs.h"

/* A pending thumbnail survives eviction of the artwork decoder. Check
 * the SD delay in resident code before paging that decoder back in. */
enum { ART_SAVE_NOW = 1, ART_SAVE_SD };
extern uint8_t g_art_save;
extern uint32_t g_art_opened_us;
extern fs_file_t *g_art_file;

static inline int cover_save_ready(void)
{
    return g_art_save && (g_art_save != ART_SAVE_SD ||
                          (uint32_t)time_us() - g_art_opened_us >= 3000000u);
}

#endif
