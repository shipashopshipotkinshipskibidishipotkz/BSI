"""Validate the paired firmware catalogues, optionally against built sector images."""
import ast
from pathlib import Path
import re
import sys

source = Path(__file__).resolve().parents[1] / 'firmware/ui/words.def'
keys = set()
tables = [bytearray(), bytearray()]
for line in source.read_text(encoding='utf8').splitlines():
    if not line.startswith('WORD('):
        continue
    key, pair = line[5:-1].split(',', 1)
    en, ru = ast.literal_eval(pair.strip())
    assert key not in keys, key
    keys.add(key)
    tokens = r'%(?:[-+ 0#]*\d*(?:\.\d+)?[lh]*[diuxXosc]|%)'
    assert re.findall(tokens, en) == re.findall(tokens, ru), key
    fields = [en.encode(), ru.encode()]
    width = max(map(len, fields)) + 1
    for table, field in zip(tables, fields):
        assert field and b'\0' not in field, key
        table.extend(field.ljust(width, b'\0'))

assert keys and len(tables[0]) == len(tables[1])
print(f'{len(keys)} EN/RU labels, {len(tables[0])} bytes per catalogue, format arguments OK')
for path in map(Path, sys.argv[1:]):
    image = path.read_bytes() if path.is_file() else None
    for name, table in zip(('ui_en.bin', 'ui_ru.bin'), tables):
        expected = table.ljust((len(table)+511)//512*512, b'\0')
        if image is None:
            assert (path / name).read_bytes() == expected, name
        else:
            assert image.count(expected) == 1 and image.index(expected) % 512 == 0, name
        print(f'{path.name} {name} {len(expected)} bytes OK')
