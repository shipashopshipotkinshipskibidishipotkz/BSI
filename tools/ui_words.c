/* Build the exact same char-only structures that the simulator uses. */
#include <stdio.h>
#include "../firmware/ui/words.h"
static const ui_words_t en_words = {
#define WORD(id,en,ru) en,
#include "../firmware/ui/words.def"
#undef WORD
}, ru_words = {
#define WORD(id,en,ru) ru,
#include "../firmware/ui/words.def"
#undef WORD
};
int main(int argc, char **argv)
{
    if (argc != 3)
        return 1;
    for (int i = 1; i <= 2; ++i) {
        FILE *out = fopen(argv[i], "wb");
        if (!out || fwrite(i == 1 ? &en_words : &ru_words, sizeof(ui_words_t), 1, out) != 1)
            return 1;
        while (ftell(out) % 512)
            if (fputc(0, out) == EOF)
                return 1;
        if (fclose(out))
            return 1;
    }
    return 0;
}
