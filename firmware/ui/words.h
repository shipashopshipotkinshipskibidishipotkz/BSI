/* Fixed addresses let const page and settings tables point directly at
 * the active UTF-8 catalogue. Only one language occupies SRAM at a time. */
#ifndef BSI_WORDS_H
#define BSI_WORDS_H
typedef struct {
#define WORD(id,en,ru) char id[sizeof(en) > sizeof(ru) ? sizeof(en) : sizeof(ru)];
#include "words.def"
#undef WORD
} ui_words_t;
typedef union {
    ui_words_t words;
    unsigned sectors[((sizeof(ui_words_t) + 511) / 512) * 128];
} ui_catalog_t;
extern ui_catalog_t ui_catalog;
#define ui_words ui_catalog.words
void ui_language_load(void);
#endif
