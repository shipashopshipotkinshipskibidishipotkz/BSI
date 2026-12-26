"""Run from the root with Mutagen, Pillow, FFmpeg and GCC on Linux or WSL."""
import os
from io import BytesIO
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image
from studio_tracks import artwork, cache_item, copy_with_cover, jpeg, open_track, prepare_cache


def pcm(path):
    return sp.check_output(['ffmpeg', '-loglevel', 'error', '-i', path,
                            '-map', '0:a:0', '-f', 's16le', '-'])


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    sp.run(['cc', '-std=c11', '-O2', '-Wall', '-Werror', '-Ifirmware', '-Ifirmware/drivers',
            'firmware/services/cover.c', 'bsi/test-cover.c', '-o', root/'reader'], check=True)
    im = Image.new('RGB', (480, 360))
    im.putdata([(x % 256, y % 256, (x+y) % 256) for y in range(360) for x in range(480)])
    im.save(root/'front.png')
    data = jpeg(root/'front.png')
    entry, blob = cache_item(data)
    paths = []
    for ext in ('mp3', 'flac', 'm4a', 'wav', 'aiff'):
        src = root / ('audio.' + ext)
        dst = root / ('Копия.' + ext)
        sp.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=duration=2',
                '-metadata', 'title=Nocturne', src], check=True)
        before = src.read_bytes()
        copy_with_cover(src, dst, data)
        assert before == src.read_bytes() and pcm(src) == pcm(dst)
        assert artwork(open_track(dst)) == data
        try:
            copy_with_cover(src, dst, data)
        except FileExistsError:
            pass
        else:
            raise AssertionError('unsafe overwrite')
        paths.append(dst)
    def warm():
        return prepare_cache(paths, root, Event(), lambda *_: None)[0]
    assert warm() == dict(saved=1, duplicate=4, collision=0, missing=0, error=0)
    assert (root / entry).read_bytes() == blob and warm()['duplicate'] == 5
    with Image.open(BytesIO(data)) as front:
        assert front.size == (560,560)
    name, full = cache_item(data, hd=True)
    assert len(full)==31744 and full[:4]==b'BSA2' and full[4:20]==blob[4:20]
    def hd():
        return prepare_cache(paths, root, Event(), lambda *_: None, hd=True)[0]
    assert hd() == dict(saved=1,duplicate=4,collision=0,missing=0,error=0)
    assert (root / name).read_bytes()==full and hd()['duplicate']==5
    (root/name).write_bytes(full[:-1])
    assert hd()['saved']==1 and (root/name).read_bytes()==full
    assert (root/entry).read_bytes()==blob
    sp.run([root/'reader', *paths], cwd=root, check=True,
           env=dict(os.environ, BSI_STUDIO_ENTRY=str(entry)))
    (root / entry).write_bytes(b'other')
    assert warm()['error'] == 5 and (root / entry).read_bytes() == b'other'
    print('5 audio formats, original bytes, PCM, firmware cache hits and unrelated file protection OK')
