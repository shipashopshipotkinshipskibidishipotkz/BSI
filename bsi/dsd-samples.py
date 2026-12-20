"""Small synthetic stereo DSD64 fixtures for the simulator, in its temporary music tree."""
from pathlib import Path
from struct import pack

folder = Path('music/Requiem')
rate = 2822400
data = b'\x69' * (2 * 4096 * 432)
dsf = (b'DSD ' + pack('<QQQ', 28, len(data) + 92, 0)
       + b'fmt ' + pack('<Q6IQII', 52, 1, 0, 2, 2, rate, 1, len(data)*4, 4096, 0)
       + b'data' + pack('<Q', len(data) + 12) + data)
(folder / '018.dsf').write_bytes(dsf)


def chunk(name, body):
    return name + pack('>Q', len(body)) + body + bytes(len(body) % 2)


props = (b'SND ' + chunk(b'FS  ', pack('>I', rate)) + chunk(b'CHNL', b'\0\2SLFTSRGT')
         + chunk(b'CMPR', b'DSD \x0enot compressed'))
dff = chunk(b'FRM8', b'DSD ' + chunk(b'FVER', pack('>I', 0x01050000))
            + chunk(b'PROP', props) + chunk(b'DSD ', data))
(folder / '019.dff').write_bytes(dff)
