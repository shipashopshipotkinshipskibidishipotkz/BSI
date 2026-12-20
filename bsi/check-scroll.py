"""Verify actual 320x170 panel captures and the SDL sample counter."""
from pathlib import Path
import re
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "build/gothic/scroll"
ROWS = {"RU": (139, 51, 309, 78), "EN": (139, 79, 309, 99), "JA": (139, 100, 309, 120)}


def frame(name):
    with Image.open(OUT / f"scroll-{name}.bmp") as im:
        assert im.size == (320, 170)
        return im.convert("RGB")


def check_row(images, box, label):
    # The RGB565 background has screen-fixed dithering. Track ink, not that pattern.
    rows = [im.crop(box).convert("L").point(lambda x: 255 if x > 75 else 0) for im in images]
    unique = len({r.tobytes() for r in rows})
    assert unique >= 12, (label, unique)
    assert len({r.tobytes() for r in rows[:8]}) == 1, "initial hold"
    # Compare overlapping pixels away from the clip edges, in either direction.
    moves = []
    for prev, cur in zip(rows, rows[1:]):
        w, h = cur.size
        ref = cur.crop((6, 0, w - 6, h)).tobytes()
        moves.append(next((dx for dx in range(-5, 6)
                           if prev.crop((6 + dx, 0, w - 6 + dx, h)).tobytes() == ref), None))
    assert moves.count(None) < 0.05 * len(moves), (label, moves.count(None))
    assert 1 in moves and -1 in moves, (label, "missing reversal")
    print(label, unique, "distinct views, both directions")


def main():
    log = (OUT / "scroll.log").read_text(encoding="utf-8")
    points = {k: list(map(int, data.split())) for k, data in
              re.findall(r"\[sim\] audio (\w+) ([0-9 ]+)", log)}
    images = [frame(f"{i:03}") for i in range(300)]
    samples = [points[f"f{i}"] for i in range(300)]
    before_skip = samples + [points["low0"], points["low1"]] + [
        points[f"tail{i}"] for i in range(16)] + [points["dark"], points["wake"]]
    t, seq, first, rate, errors, _ = samples[0]
    assert seq and first and rate
    for prev, cur in zip(before_skip, before_skip[1:]):
        assert cur[1] == seq and cur[3] == rate and not cur[5], cur
        assert cur[4] == errors and cur[2] > prev[2], (prev, cur)
    played = (before_skip[-1][2] - first) / rate
    wall = (before_skip[-1][0] - t) / 1000
    assert played > 28 and abs(played - wall) < wall * .035, (played, wall)
    print(f"FLAC {played:.2f}s, wall {wall:.2f}s, 0 new SDL underruns")
    assert points["next"][1] != seq and points["short"][2] > points["next"][2]
    for label, box in ROWS.items():
        check_row(images, box, label)
        for key in ("low", "short"):
            assert frame(key + "0").crop(box).tobytes() == frame(key + "1").crop(box).tobytes(), key
    assert not frame("dark0").getbbox() and not frame("dark1").getbbox()
    assert frame("wake").getbbox()
    assert len({im.crop((22, 42, 114, 134)).tobytes() for im in images}) > 2
    print("Audio pressure, character, dark screen, track switch and static short labels OK")
    # Match the recording cadence, including the simulator's display polling interval.
    durations = [10 * round((b[0] - a[0]) / 10) for a, b in zip(samples, samples[1:])] + [50]
    images[0].save(OUT / "scroll.gif", save_all=True, append_images=images[1:],
                   duration=durations, loop=0, disposal=1)
    for i in (0, 60, 110):
        images[i].save(OUT / f"frame-{i}.png")


if __name__ == "__main__":
    main()
