"""WSL/Linux benchmark of the actual decoder with a RAM-backed track file."""
from io import BytesIO
from pathlib import Path
import os
import random
import re
from statistics import median
import subprocess as sp
import sys
import tempfile
from PIL import Image

with tempfile.TemporaryDirectory() as name:
    d = Path(name)
    paired = sys.argv[1:2] == ['--compare']
    source = sys.argv[1] if len(sys.argv) > 1 and not paired else 'firmware/services/cover.c'
    if paired:
        sp.run(['cc', '-std=c11', '-O2', '-Wall', '-Werror', '-Ifirmware', '-Ifirmware/drivers',
                sys.argv[2], 'bsi/bench-art.c', '-o', d/'base'], check=True)
    sp.run(['cc', '-std=c11', '-O2', '-Wall', '-Werror', '-Ifirmware', '-Ifirmware/drivers',
            source, 'bsi/bench-art.c', '-o', d/'bench'], check=True)
    sp.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=duration=2',
            '-map_metadata', '-1', '-id3v2_version', '0', d/'sound.mp3'], check=True)
    audio = (d/'sound.mp3').read_bytes()
    rng = random.Random(4242)
    for fmt, side in [('none', 0), ('JPEG', 56), ('JPEG', 600), ('JPEG', 1500),
                      ('PNG', 56), ('PNG', 600), ('PNG', 1024)]:
        track = d / f'{fmt}-{side}.mp3'
        tag = b''
        if side:
            im = Image.frombytes('RGB', (side, side), rng.randbytes(3*side*side))
            buf = BytesIO()
            im.save(buf, fmt, quality=80)
            picture = buf.getvalue()
            if len(picture) > 2**21:
                im = im.convert('L')
                buf = BytesIO()
                im.save(buf, fmt)
                picture = buf.getvalue()
            assert len(picture) <= 2**21
            body = b'\0image/' + fmt.lower().encode() + b'\0\3\0' + picture
            apic = b'APIC' + len(body).to_bytes(4, 'big') + bytes(2) + body
            tag = b'ID3\3\0\0' + bytes((len(apic) >> k) & 127 for k in (21,14,7,0)) + apic
        track.write_bytes(tag + audio)
        env = os.environ.copy()
        if paired:
            # Alternate execution order to limit effects from CPU clock changes.
            results = {'base': [], 'bench': []}
            for i in range(18):
                for name in (['base', 'bench'] if i % 2 else ['bench', 'base']):
                    line = sp.check_output([d/name, track], env=env, text=True)
                    results[name].append([int(x) for x in re.findall(r'=(\d+)', line)])
            a, b = ([median(c) for c in zip(*v)] for v in results.values())
            print(track.name, 'CPU us', a[3], b[3], 'steps', a[1], b[1], 'reads', a[5], b[5],
                  'max reads', a[6], b[6], 'median peak us', a[2], b[2], flush=True)
            continue
        if len(sys.argv) > 1:
            env['BSI_BASELINE'] = '1'
        sp.run([d/'bench', track], check=True, env=env)
