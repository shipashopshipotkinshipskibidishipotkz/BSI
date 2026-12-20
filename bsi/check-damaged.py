"""Reject broken image sources without overwriting a working BSM on the PC."""
from pathlib import Path
from tempfile import TemporaryDirectory
from media import SLOTS, convert

with TemporaryDirectory() as work:
    root = Path(work)
    for name, (_, filename, *_) in SLOTS.items():
        target = root / filename
        target.write_bytes(b'previous image')
        for ext, header in [('gif', b'GIF89a'), ('jpg', b'\xff\xd8\xff'), ('png', b'\x89PNG\r\n\x1a\n')]:
            source = root / ('bad.' + ext)
            source.write_bytes(header)
            try:
                convert(source, name, root)
            except OSError:
                pass
            else:
                raise AssertionError(source)
            assert target.read_bytes() == b'previous image'
print('9 malformed input cases rejected, original files preserved')
