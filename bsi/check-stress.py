"""Validate a real-time test, including every return to the Player tab."""
from pathlib import Path
import re
from PIL import Image

out = Path(__file__).resolve().parents[1] / 'build/gothic/stress'
log = (out / 'audio.log').read_text(encoding='utf-8')
assert 'no audio output' not in log and 'script:' not in log
samples = re.findall(r'\[sim\] audio (\w+) ([0-9 ]+)', log)
labels = ['start']
for i in range(1, 91):
    labels.extend(f'p{i}_{n}' for n in range(1, 17))
    labels.append(f'home{i}')
    labels.extend(f'h{i}_{n}' for n in range(1, 4))
    labels.extend([f'return{i}', f'cycle{i}'])
assert [k for k, _ in samples] == labels, len(samples)
points = [tuple(map(int, row.split())) for _, row in samples]
start, track, first, rate, errors, pause = points[0]
assert track and first and rate == 44100
for i, (t, seq, frame, hz, underruns, paused) in enumerate(points):
    assert (seq, hz, underruns, paused) == (track, rate, 0, 0), (labels[i], points[i])
    if i:
        dt = (t - points[i-1][0]) / 1000
        delta = (frame - points[i-1][2]) / rate
        assert 0 < dt < 1.5 and delta > 0 and abs(delta - dt) < .15, (labels[i], dt, delta)
wall = (points[-1][0] - start) / 1000
played = (points[-1][2] - first) / rate
drift = abs(played - wall) / wall
clock_ok = min(wall, played) >= 1800 and drift < .035
for screen, tab, box in [('home', 0, (2, 20, 52, 150)), ('player', 1, (22, 42, 114, 134))]:
    views = set()
    for i in range(1, 91):
        with Image.open(out / f'{screen}-{i}.bmp') as bitmap:
            im = bitmap.convert('RGB')
        if tab:
            assert min(im.getpixel((69, 157))) > 180, i
        else:
            assert min(im.getpixel((69, 157))) < 180, i
        views.add(im.crop(box).tobytes())
    assert len(views) > 2, (screen, len(views))
    im.save(out / f'{screen}.png')
report = (f'FLAC {rate} Hz, SDL dummy, 90 Player/Home round trips, fast settings\n'
          f'{len(points)} observations, {wall:.3f} s elapsed, {played:.3f} s PCM\n'
          f'{points[-1][2] - first} source frames, 0 underruns, 0 observed pauses\n'
          f'Clock drift {drift:.3%} (limit 3.5%), test {"PASS" if clock_ok else "FAIL"}\n')
(out / 'result.txt').write_text(report, encoding='utf-8')
print(report)
if not clock_ok:
    raise SystemExit('Playback duration or clock drift outside limits')
