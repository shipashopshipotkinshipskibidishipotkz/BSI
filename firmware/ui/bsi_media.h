#ifndef BSI_MEDIA_H
#define BSI_MEDIA_H
#include <stdint.h>

enum { BSI_SPLASH, BSI_HOME, BSI_CHARACTER };
enum { BSI_CHARACTER_SIZE = 92, BSI_RECENT_SIZE = 32 };
enum { BSI_NO_LOGO = 1, BSI_NO_RECENT = 2, BSI_COLOR_RECENT = 4, BSI_PHOTO = 8 };
enum { BSI_FORCE_CHARACTER = 16, BSI_NO_CHARACTER = 32, BSI_CHARACTER_MASK = 48 };
typedef struct {
    uint16_t x;
    uint8_t y, flags;
} bsi_style_t;
extern bsi_style_t g_bsi_style;

/* Player only. Never change g_np.cover: Home and the grid still use real artwork. */
static inline int bsi_show_character(int has_cover)
{
    unsigned mode = g_bsi_style.flags & BSI_CHARACTER_MASK;
    return mode == BSI_FORCE_CHARACTER || (!mode && !has_cover);
}

void bsi_media_scan(void);
unsigned bsi_media_count(int slot);
int bsi_media_draw(int slot, unsigned frame, int x, int y);
void bsi_media_tick(int slot, int playing);
unsigned bsi_media_frame(int slot);

#endif
