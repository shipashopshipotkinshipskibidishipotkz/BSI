#ifndef BSI_MEDIA_H
#define BSI_MEDIA_H

enum { BSI_SPLASH, BSI_HOME, BSI_CHARACTER };
enum { BSI_CHARACTER_X = 22, BSI_CHARACTER_Y = 42, BSI_CHARACTER_SIZE = 92 };

void bsi_media_scan(void);
unsigned bsi_media_count(int slot);
int bsi_media_draw(int slot, unsigned frame, int x, int y);
void bsi_media_tick(int slot, int playing);
unsigned bsi_media_frame(int slot);

#endif
