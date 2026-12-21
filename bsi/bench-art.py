"""WSL/Linux benchmark of the actual decoder with a RAM-backed track file."""
from io import BytesIO
from pathlib import Path
import os
import random
import subprocess as sp
import sys
import tempfile
from PIL import Image

with tempfile.TemporaryDirectory() as name:
    d = Path(name)
    source = sys.argv[1] if len(sys.argv) > 1 else 'firmware/services/cover.c'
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
        if len(sys.argv) > 1:
            env['BSI_BASELINE'] = '1'
        sp.run([d/'bench', track], check=True, env=env)
