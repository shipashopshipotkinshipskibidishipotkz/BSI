"""Verify linked ARM USB string tables and update header, without a device."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path.cwd() / 'tools'))
from make_fw1 import write_outer_header, HDR_MAGIC, FW_END
from pack_fw1 import Elf32

path = Path(sys.argv[1])
elf = Elf32(path.read_bytes())
brand = (Path(__file__).resolve().parents[1] / 'firmware/bsi_brand.h').read_bytes()
version = re.search(rb'^#define BSI_VERSION "([^"]+)"', brand, re.M).group(1)
# A working simulator does not prove that the linked ARM callbacks can
# coexist with an interrupt handler in the USB host window.
host, host_size = elf.section('.ovl_usbout')
stage, stage_size = elf.section('.ovl_stage')
assert host_size > 0 and stage_size > 0
assert host == elf.section('.ovl_usbdac')[0]
full, full_size = elf.section('.ovl_layb')
assert full == stage and full_size > 0
assert full + full_size <= host or host + host_size <= full
assert stage + stage_size <= host or host + host_size <= stage
print(f'USB host {host:#010x}, player {stage:#010x}, independent SRAM windows OK')

for name, pid, product, serial in [
    ('.text', 0x3203, b'BSI', b'000000000001'),
    ('.ovl_dev', 0x3209, b'BSI', b'000000000001'),
    ('.ovl_usbdac', 0x3207, b'BSI USB DAC', b'000000000002'),
]:
    start, size = elf.section(name)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'section.bin'
        subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', name, str(path), dest], check=True)
        data = dest.read_bytes()
    assert len(data) == size
    assert struct.pack('<HH', 0x071B, pid) in data, name
    # Find the descriptor table by its serial pointer, then dereference both
    # strings in this overlay's address space (several share the same base).
    def string(addr):
        off = addr - start
        return data[off:off+32].split(b'\0')[0] if 0 <= off < size else None
    for pos in range(0, size - 15, 4):
        zero, maker, model, number = struct.unpack_from('<4I', data, pos)
        if not zero and string(number) == serial:
            assert string(maker) == b'BSI' and string(model) == product, name
            break
    else:
        raise AssertionError(f'USB descriptor table missing in {name}')
    if pid == 0x3203:
        assert b'BSI     ECHO MINI       0.1 ' in data
        assert b'BSI ' + version + b'\0' in data
    print(f'071b:{pid:04x} {product.decode()} serial {serial.decode()} OK')

header = bytearray(0x1f8)
write_outer_header(header)
assert len(header) == 0x1f8 and header[16:20] == b'BSI\0'
assert struct.unpack_from('<I', header, 12)[0] == HDR_MAGIC
assert struct.unpack_from('<I', header, 0x1f4)[0] == FW_END
print('SCSI inquiry and BSI update header OK')
