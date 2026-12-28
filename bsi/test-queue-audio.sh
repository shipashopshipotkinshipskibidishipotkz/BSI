#!/usr/bin/env bash
# Run from the repository root. Compile the target's actual playback/seek
# decisions on the host with a mock DAC, SD detect, PCM ring and decoder.
set -euo pipefail
dir=$(mktemp -d /tmp/bsi-qedit.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-qedit.???????? ]] && rm -rf -- "$dir"' EXIT
sed -n -E '/^(static )?(int|void|uint32_t) (audio_play|audio_skip|audio_seekable|audio_paused|audio_seek|audio_queue_changed|audio_status|edit_ready|heard_seq)\(/,/^}/p' \
    firmware/audio/audio.c >"$dir/decisions.h"
cc -std=gnu11 -O2 -Wall -Werror -DBOARD=2 -Ifirmware -I"$dir" \
   -x c -o "$dir/test" - <<'C'
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "audio/audio.h"
#include "audio/audio_shared.h"
#undef AS
static audio_shared_t block;
#define AS (&block)

static audio_track_t s_tracks[AS_QUEUE];
static int ready, stopped, position, s_seek_on, s_playing, s_replay;
static int s_paused, s_start_paused, s_b_up;
static uint32_t s_rate, s_sv_aborts, s_underruns, s_sv_ticks_at, s_sv_pcm_at;
static uint32_t s_seq, s_replace_after, s_seek_ms;
static const char *s_b_image;
static const fs_ref_t card = {.vol = 1};
static const fs_ref_t internal = {.vol = 0};
static const fs_ref_t *queue_ref(int pos) { return pos == 0 ? &internal : pos == 500 ? &card : NULL; }
static void queue_seek(int pos) { position = pos; }
static void queue_heard_ref(int pos, const fs_ref_t *r, int kind) { position = pos; }
static int queue_pos(void) { return position; }
static int queue_next_pos(void) { return position == 0 ? 500 : -1; }
static int queue_prev_pos(void) { return position == 500 ? 0 : -1; }
static int sd_read_ready(void) { return ready; }
static void halt(void) { stopped++; s_playing = s_paused = s_start_paused = s_replace_after = 0; }
static void as_init(void) {}
static unsigned time_ms(void) { return 100; }
static void dma_prepare(void) {}
static void refill(void) { AS->q_wr = 1; }
static const char *family_of(unsigned c) { return "core"; }
static int b_load(const char *image) { return 0; }
static void b_full_speed(void) {}
static int format_error;
static int out_rate(unsigned hz, unsigned bits) { return format_error; }
static void out_volume(void) {}
static void log_printf(const char *fmt, ...) { assert(format_error && strstr(fmt, "output at")); }
#include "decisions.h"

int main(void)
{
    s_playing = s_seek_on = 1;
    assert(audio_play(500) < 0 && !s_seek_on);
    assert(audio_play(-1) < 0 && !stopped && s_playing);
    assert(audio_play(0) == 0 && stopped == 1);
    puts("PASS unavailable SD or invalid target rejected before halt, Internal still playable");

    ready = 1;
    s_b_up = 1;
    position = 500;
    AS->cur_seq = s_seq = 7;
    s_tracks[7 % AS_QUEUE] = (audio_track_t){.seq = 7, .rate = 44100, .codec = AS_CODEC_FLAC, .index = 500};
    AS->cur_frames = 44100 * 240u;
    audio_queue_changed();
    assert(stopped == 1 && s_tracks[7 % AS_QUEUE].index == 500);
    position = 0;
    audio_queue_changed();
    assert(s_tracks[7 % AS_QUEUE].index == 0 && position == 0);
    position = 500;
    puts("PASS renumbering the heard song on shuffle without flushing an unchanged input stream");
    s_paused = 1;
    s_seq++;
    audio_queue_changed();
    assert(position == 500 && stopped == 2 && s_seek_ms == 240000 && audio_paused());
    AS->cur_seq = s_seq = 7;
    AS->in_closed = 1;
    audio_queue_changed();
    assert(stopped == 3 && !AS->in_closed && audio_paused());
    puts("PASS unchanged input, prefetched successor, closed tail and paused reseek at 240 s");

    AS->cur_seq = 7;
    s_tracks[7 % AS_QUEUE].codec = AS_CODEC_OPUS;
    s_seq++;
    audio_queue_changed();
    assert(stopped == 3 && s_replace_after == 7);
    AS->done_seq = AS->cur_seq = 7;
    AS->pcm_end = AS->pcm_wr = 31;
    AS->pcm_played = 30;
    assert(!edit_ready());
    s_start_paused = 0;
    assert(!edit_ready());
    AS->pcm_played = 31;
    assert(edit_ready());
    AS->pcm_end = 0;
    AS->cur_seq = 8;
    AS->pcm_wr = 39;
    AS->cur_frames = AS_BLOCK_FRAMES * 2;
    assert(!edit_ready());
    AS->pcm_played = 36;
    assert(edit_ready());
    s_paused = 1;
    assert(!edit_ready());
    puts("PASS non-seekable transition waits for PCM drain or mixed boundary block and respects pause");

    audio_status_t status;
    halt();
    AS->cur_seq = 7;
    position = 222;
    audio_status(&status);
    assert(!status.playing && position == 222);
    puts("PASS stopped decoder cannot move a restored queue to a stale position");

    s_b_up = s_playing = 1;
    AS->cur_seq = s_seq = 7;
    AS->pcm_wr = AS->pcm_played = AS->pcm_end = 0;
    AS->cur_frames = 44100u * 3;
    s_tracks[7 % AS_QUEUE] = (audio_track_t){.seq = 7, .rate = 44100, .codec = AS_CODEC_FLAC};
    position = 0;
    assert(audio_skip(-1) == AUDIO_SKIP_BOUNDARY && s_playing);
    format_error = -5;
    assert(audio_skip(1) == -5 && AUDIO_SKIP_BOUNDARY != -5);
    puts("PASS first track at three seconds is distinct from USB-C output error -5");
}
C
"$dir/test"
