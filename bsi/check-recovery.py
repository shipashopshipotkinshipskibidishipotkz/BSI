"""Offline tests of the recovery kit. Writes only to a temporary directory."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import recovery as r


def rejects(fn, *args):
    try:
        fn(*args)
    except (ValueError, FileExistsError):
        return
    raise AssertionError(args)


r.HERE = r.HERE.parent / 'build/recovery-512m'
r.verify(r.HERE / r.STOCK)
r.check_slot(r.HERE / 'linux-x86_64/stock-512m.padded.bin')
with TemporaryDirectory() as work:
    root = Path(work) / 'disk'
    dest = Path(work) / 'saved'
    (root / 'BSI').mkdir(parents=True)
    (root / 'GILB').mkdir()
    (root / 'BSI/SETTINGS.TXT').write_bytes(b'text_speed=fast\n')
    (root / 'GILB/QUEUE.BIN').write_bytes(bytes(range(256)))
    (root / 'Night - Ночь - 夜.flac').write_bytes(bytes(1025))
    rejects(r.backup, root, root / 'backup')
    r.backup(root, dest)
    rejects(r.backup, root, dest)
    files = json.loads((dest / 'verified.json').read_text(encoding='utf-8'))['files']
    assert len(files) == 3
    for name in files:
        assert (dest / 'files' / name).read_bytes() == (root / name).read_bytes()
    target = root / r.STOCK
    shutil.copyfile(r.HERE / r.STOCK, target)
    r.device(root)
    extra = root / 'MINIV900.IMG'
    extra.write_bytes(b'old')
    rejects(r.device, root)
    extra.unlink()
    with target.open('r+b') as f:
        f.seek(70000)
        first = f.read(1)[0]
        f.seek(70000)
        f.write(bytes([first ^ 1]))
    rejects(r.device, root)
    rejects(r.check_slot, target)
print('Backup, wrong path, competing image and corrupted copy OK')
