#ifndef BSI_GOTHIC_TABS_H
#define BSI_GOTHIC_TABS_H
#include "drivers/display.h"

enum { GOTHIC_NONE, GOTHIC_HOME, GOTHIC_PLAYER, GOTHIC_LIBRARY, GOTHIC_PLAYLISTS, GOTHIC_SETTINGS };
enum { GOTHIC_TURN, GOTHIC_TICK, GOTHIC_FINISH, GOTHIC_DRAW };
enum { GOTHIC_FOOTER_Y = BSI_PORTRAIT ? 302 : 154 };

extern unsigned char g_gothic_motion;
void ap_gothic_tabs(int operation, int tab);
int gothic_tabs(int operation, int tab);

#endif
