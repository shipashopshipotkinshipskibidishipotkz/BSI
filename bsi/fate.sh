#!/usr/bin/env bash
# FATE files stay in the local build tree. Some are excerpts, so sample only the start.
set -euo pipefail
out=$1/fate
(cd "$out" && sha256sum -c - <<'SUMS'
1d5a3b307d485ec47a6469591f3bc9900ff4576378695d3b777b0ea6f8d40665  Beethovens_9th-1_small.wma
33d7dc28f717abcc8ef7f35c1c836840503e2d888c3dec833c53314eba81aa1b  luckynight-partial.wma
ce0769473b9302477c224fb1425194788bf6bab2e2dad3964d2c68a3b9711a07  luckynight-partial.ape
7e7c0390c950eda21775d1a193e05ee703257bed85602884e7d30a8b3c65be90  al_sbr_cm_48_2.mp4
SUMS
)
cp -r "$1/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
for sample in al_sbr_cm_48_2.mp4 luckynight-partial.ape Beethovens_9th-1_small.wma luckynight-partial.wma; do
    cp "$out/$sample" music/Requiem/
    ffprobe -v error -show_entries stream=codec_name,profile,channels,sample_rate -of csv "$out/$sample"
done
sh sim/mkimage.sh music disk.img 128
{
    printf 'wait 1800\npress PLAY\npress UP\npress PLAY\npress PLAY\nwait 500\npress PLAY\n'
    for i in {0..3}; do
        if ((i)); then printf 'hold PLAY 650\n'; fi
        printf 'wait 300\ntrack a%d\nwait 180\ntrack b%d\n' "$i" "$i"
    done
    printf 'quit\n'
} >keys
SDL_AUDIODRIVER=dummy timeout 25 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee "$out/fate.log"
python3 - "$out/fate.log" <<'PY'
import sys
rows = [line.split()[2:] for line in open(sys.argv[1]) if line.startswith('[sim] track ')]
assert len(rows) == 8
assert {int(r[3]) for r in rows} == {5, 13, 15, 16}
for a, b in zip(rows[::2], rows[1::2]):
    assert a[1:4] == b[1:4] and a[5:] == b[5:] and a[6:8] == ['0','0']
    assert 0 < int(a[4]) < int(b[4])
PY
