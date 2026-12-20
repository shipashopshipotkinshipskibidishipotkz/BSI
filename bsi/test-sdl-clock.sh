#!/usr/bin/env bash
# Independent clock control: no simulator, firmware, disk image or decoder.
set -euo pipefail
out=build/gothic/stress
mkdir -p "$out"
dir=$(mktemp -d /tmp/bsi-clock.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-clock.???????? ]] && rm -rf -- "$dir"' EXIT
cc -O2 -x c - $(sdl2-config --cflags --libs) -o "$dir/probe" <<'C'
#include <SDL.h>
#include <stdio.h>
#include <time.h>

/* Match sim_now_us() in sim/sim_hw.c. SDL_GetTicks can use another clock. */
static double seconds(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static SDL_atomic_t total;

static void run(void *unused, Uint8 *buf, int n)
{
    SDL_memset(buf, 0, n);
    SDL_AtomicAdd(&total, n / 4);
}

int main(void)
{
    SDL_AudioSpec want = {0};
    want.freq = 48000;
    want.channels = 2;
    want.samples = 1024;
    want.format = AUDIO_S16SYS;
    want.callback = run;
    if (SDL_Init(SDL_INIT_AUDIO))
        return 1;
    SDL_AudioDeviceID dev = SDL_OpenAudioDevice(NULL, 0, &want, NULL, 0);
    if (!dev)
        return 1;
    SDL_PauseAudioDevice(dev, 0);
    SDL_Delay(200);
    double start = seconds();
    unsigned base = SDL_AtomicGet(&total);
    for (int i = 0; i < 64; i++) {
        SDL_Delay(30000);
        double wall = seconds() - start;
        double pcm = (SDL_AtomicGet(&total) - base) / 48000.;
        printf("SDL dummy %d frames, elapsed %.3f, PCM %.3f, drift %.3f%%\n",
               want.samples, wall, pcm, (wall - pcm) * 100 / wall);
        fflush(stdout);
    }
    SDL_CloseAudioDevice(dev);
    SDL_Quit();
    return 0;
}
C
SDL_AUDIODRIVER=dummy "$dir/probe" | tee "$out/monotonic.log"
