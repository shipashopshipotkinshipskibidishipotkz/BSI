#ifndef BSI_PLAYER_WORK_H
#define BSI_PLAYER_WORK_H
#include "services/lyrics.h"

/* Only the foreground player draws/polls these views. No interrupt,
 * decoder or queued display operation keeps a pointer into lyrics.
 * A zero sequence invalidates the lyrics before any FFT array write. */
enum { NFFT = 256 };
typedef struct {
    uint32_t lyrics_seq;
    union {
        lyrics_t lyrics;
        struct { int16_t re[NFFT], im[NFFT]; } fft;
    };
} player_work_t;
extern player_work_t g_player_work;
#endif
