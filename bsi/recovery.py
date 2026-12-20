"""Offline Echo Mini 512M recovery kit. No device writes, formatting or flashing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
STOCK = 'MINIV400.IMG'
SHA = 'd9eb87ada56a9f0f1e3ce02f4656c8832b7618a28e15ecc2a7d2394ba568199d'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def verify(path):
    if path.name.upper() != STOCK or path.stat().st_size != 33554436 or digest(path) != SHA:
        raise ValueError(f'Unexpected file, size or SHA-256: {path}')
    print(f'OK Echo Mini 512M 4.0.0 {SHA}  {path}')


def prepare():
    root = HERE.parent
    source = root / 'stock/4.0.0/ECHO MINI V4.0.0' / STOCK
    verify(source)
    kit = root / 'build/recovery-512m'
    kit.mkdir(parents=True, exist_ok=True)
    for p in (source, HERE / 'RECOVERY-RU.md', HERE / 'recovery.py'):
        shutil.copyfile(p, kit / p.name)
    verify(kit / STOCK)
    (kit / 'SHA256SUMS').write_text(f'{SHA}  {STOCK}\n', encoding='ascii')
    offline = kit / 'linux-x86_64'
    offline.mkdir(exist_ok=True)
    padded = source.read_bytes() + bytes(508)
    (offline / 'stock-512m.padded.bin').write_bytes(padded)
    if (offline / 'stock-512m.padded.bin').read_bytes() != padded:
        raise ValueError('Bad sector copy')
    tool = offline / 'rkdeveloptool'
    if not tool.exists():
        print('USB recovery tool missing. Run bsi/build-rescue-tool.sh to complete the kit.')
        return
    if (offline / 'SHA256SUMS').read_text().split()[0] != digest(tool):
        raise ValueError('USB tool checksum mismatch')
    archive = kit.with_suffix('.zip')
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as z:
        for folder, names in [(kit, [STOCK, 'SHA256SUMS', 'RECOVERY-RU.md', 'recovery.py']),
                              (offline, ['stock-512m.padded.bin', 'rkdeveloptool', 'license.txt', 'SHA256SUMS'])]:
            for name in names:
                path = folder / name
                z.write(path, path.relative_to(kit))
    with ZipFile(archive) as z:
        if z.testzip() or hashlib.sha256(z.read(STOCK)).hexdigest() != SHA:
            raise ValueError('Recovery archive verification failed')
    print(archive)


def check_slot(path):
    verify(HERE / STOCK)
    expected = (HERE / STOCK).read_bytes() + bytes(508)
    if path.stat().st_size != len(expected) or path.read_bytes() != expected:
        raise ValueError(f'Sector copy mismatch: {path}')
    print(f'OK 65537 sectors: {path}')


def device(root):
    if any(p.name.upper() != STOCK for p in root.iterdir() if p.suffix.lower() == '.img'):
        raise ValueError('Other IMG in root. Do not confirm an update.')
    verify(root / STOCK)


def backup(root, dest):
    root, dest = root.resolve(strict=True), dest.resolve()
    if root == dest or root in dest.parents:
        raise ValueError('Choose a separate backup location outside the player')
    dest.mkdir(parents=True, exist_ok=False)
    files = dest / 'files'
    files.mkdir()
    manifest = {}
    skipped = []
    def fail(err):
        raise err
    for folder, dirs, names in os.walk(root, onerror=fail):
        base = Path(folder)
        if base == root:
            for d in dirs[:]:
                if d.lower() in ('system volume information', '$recycle.bin'):
                    skipped.append(d)
                    dirs.remove(d)
        for name in dirs + names:
            src = base / name
            info = src.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
                raise ValueError(f'Link or reparse point: {src}')
            relative = src.relative_to(root)
            target = files / relative
            if stat.S_ISDIR(info.st_mode):
                target.mkdir()
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f'Not a regular file: {src}')
            shutil.copyfile(src, target)
            value = digest(src)
            if value != digest(target):
                raise ValueError(f'Copy mismatch: {src}')
            manifest[relative.as_posix()] = value
    if not manifest:
        raise ValueError('No user files found')
    (dest / 'verified.json').write_text(json.dumps({'files': manifest, 'excluded': skipped},
                                                   ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Verified {len(manifest)} files. Excluded: {skipped}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest='mode', required=True)
    cmd.add_parser('prepare')
    cmd.add_parser('verify')
    cmd.add_parser('check-slot').add_argument('dump', type=Path)
    cmd.add_parser('check-copy').add_argument('root', type=Path)
    save = cmd.add_parser('backup')
    save.add_argument('root', type=Path)
    save.add_argument('dest', type=Path)
    args = parser.parse_args()
    try:
        if args.mode == 'prepare':
            prepare()
        elif args.mode == 'verify':
            verify(HERE / STOCK)
        elif args.mode == 'check-slot':
            check_slot(args.dump)
        elif args.mode == 'check-copy':
            device(args.root)
        else:
            backup(args.root, args.dest)
    except (ValueError, OSError) as exc:
        parser.exit(1, f'STOP: {exc}\n')
