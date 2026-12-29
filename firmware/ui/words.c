#include <string.h>
#include "words.h"
#include "services/config.h"
#include "services/modules.h"

ui_catalog_t ui_catalog;

void ui_language_load(void)
{
#ifdef RECHORD_SIM
    static const ui_words_t english = {
#define WORD(id,en,ru) en,
#include "words.def"
#undef WORD
    }, russian = {
#define WORD(id,en,ru) ru,
#include "words.def"
#undef WORD
    };
    ui_words = g_cfg.russian ? russian : english;
#else
    const int size = sizeof ui_catalog;
    if (module_load(g_cfg.russian ? "ui_ru" : "ui_en", &ui_catalog, size) != size) {
        g_cfg.russian ^= 1;
        if (module_load(g_cfg.russian ? "ui_ru" : "ui_en", &ui_catalog, size) != size)
            memset(&ui_catalog, 0, size);
    }
#endif
}
