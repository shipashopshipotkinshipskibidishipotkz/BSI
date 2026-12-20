"""The library sorts by metadata. Validate file identity independently of order."""
from pathlib import Path
import sys

log = Path(sys.argv[1]).read_text()
assert 'no audio output' not in log and 'script:' not in log
rows = [line.split()[2:] for line in log.splitlines() if line.startswith('[sim] track ')]
assert len(rows) == 402, len(rows)
codecs = [1, 3, 5, 6, 2, 9, 4, 7, 8, 11, 14, 14]
seen = set()
for i in range(201):
    a, b = rows[2*i:2*i+2]
    assert a[0] == f'a{i}' and b[0] == f'b{i}'
    assert a[1:4] == b[1:4] and a[5:] == b[5:] and int(a[1]) == i+1, (a,b)
    assert 0 < int(a[4]) < int(b[4]) and int(a[5]) > 0 and a[6:8] == ['0','0'], (a,b)
    n = int(a[-1].split('.')[0])
    assert n not in seen and int(a[3]) == (codecs[n] if n < 12 else 12 if n in (18, 19) else 1), a
    seen.add(n)
assert max(int(row[2]) for row in rows) == 206
assert seen == set(range(207)) - set(range(12,18)), seen
print('201 playable files, 200 switches, six invalid files skipped, 0 SDL underruns')
