"""Read-only Windows discovery of the internal USB disk exported by BSI."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import ctypes as ct
from ctypes import wintypes as wt
import os
import struct


@dataclass(frozen=True)
class Device:
    root: Path
    label: str
    identity: str
    free: int
    size: int
    model: str
    _volume: str = ''
    _backup_id: str = ''

    @property
    def mount(self) -> Path:
        """Address the original volume even if Windows reuses its drive letter."""
        return Path(self._volume) if self._volume else self.root

    @property
    def backup_id(self) -> str:
        """Persistent Windows volume key for local backups, not a connection check."""
        return self._backup_id or self.identity


def _bind():
    k = ct.WinDLL('kernel32', use_last_error=True)
    ptr, dword, text, handle = ct.c_void_p, wt.DWORD, wt.LPCWSTR, wt.HANDLE
    def signature(name, result, *args):
        fn = getattr(k, name)
        fn.argtypes = args
        fn.restype = result
    signature('GetLogicalDrives', dword)
    signature('GetDriveTypeW', wt.UINT, text)
    signature('SetThreadErrorMode', wt.BOOL, dword, ptr)
    signature('QueryDosDeviceW', dword, text, wt.LPWSTR, dword)
    signature('GetVolumeNameForVolumeMountPointW', wt.BOOL, text, wt.LPWSTR, dword)
    signature('CreateFileW', handle, text, dword, dword, ptr, dword, dword, handle)
    signature('DeviceIoControl', wt.BOOL, handle, dword, ptr, dword, ptr, dword, ptr, ptr)
    signature('CloseHandle', wt.BOOL, handle)
    signature('GetVolumeInformationW', wt.BOOL, text, wt.LPWSTR, dword, ptr, ptr, ptr, wt.LPWSTR, dword)
    signature('GetDiskFreeSpaceExW', wt.BOOL, text, ptr, ptr, ptr)
    return k


_win = _bind() if os.name == 'nt' else None
_DRIVE_REMOVABLE = 2
_USB = 7
_QUERY_PROPERTY = 0x002D1400
_DEVICE_NUMBER = 0x002D1080
_SCSI_ADDRESS = 0x00041018


def _ioctl(handle, code, request=None):
    buffer = ct.create_string_buffer(4096)
    returned = wt.DWORD()
    if not _win.DeviceIoControl(handle, code, request, len(request or b''), buffer,
                                len(buffer), ct.byref(returned), None):
        raise ct.WinError(ct.get_last_error())
    return buffer.raw[:returned.value]


def _descriptor(raw):
    """STORAGE_DEVICE_DESCRIPTOR offsets are relative to the start of the reply."""
    if len(raw) < 36:
        raise ValueError('Short device descriptor')
    version, size, kind, _, removable, _, vendor, product, _, serial, bus = struct.unpack_from(
        '<II4B5I', raw)
    if version < 36 or not 36 <= size <= len(raw) or kind or not removable or bus != _USB:
        raise ValueError('Not a removable USB disk')

    def field(offset):
        if not 36 <= offset < size:
            raise ValueError('Invalid device descriptor offset')
        end = raw.index(b'\0', offset, size)
        return raw[offset:end].decode('ascii').strip()

    # Both LUNs expose exactly the same SCSI INQUIRY and USB serial.
    if (field(vendor), field(product)) != ('BSI', 'ECHO MINI'):
        raise ValueError('Not a BSI Echo Mini')
    return field(serial) if serial else ''


def _hardware(volume):
    # DesiredAccess=0, share read and write, OPEN_EXISTING. Never open a disk for writing.
    h = _win.CreateFileW(volume.rstrip('\\'), 0, 3, None, 3, 0, None)
    if h == ct.c_void_p(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        serial = _descriptor(_ioctl(h, _QUERY_PROPERTY, bytes(12)))
        # firmware/startup/ap_ui.c: usb_session exports eMMC as LUN 0, microSD as LUN 1.
        address = _ioctl(h, _SCSI_ADDRESS)
        if len(address) != 8 or struct.unpack_from('<I', address)[0] != 8 or address[7] != 0:
            raise ValueError('Not the internal LUN')
        kind, disk, partition = struct.unpack('<III', _ioctl(h, _DEVICE_NUMBER))
        if kind != 7:
            raise ValueError('Not a disk')
        return serial, disk, partition
    finally:
        _win.CloseHandle(h)


def _binding(root):
    name = ct.create_unicode_buffer(64)
    if not _win.GetVolumeNameForVolumeMountPointW(str(root), name, len(name)):
        raise ct.WinError(ct.get_last_error())
    # BSI exports a shared serial. Include the current kernel volume object
    # as well as the persistent GUID in case a drive is unplugged and remounted.
    target = ct.create_unicode_buffer(512)
    if not _win.QueryDosDeviceW(root.drive, target, len(target)):
        raise ct.WinError(ct.get_last_error())
    return name.value, target.value


def _filesystem(volume):
    label, fs = ct.create_unicode_buffer(256), ct.create_unicode_buffer(32)
    serial, flags = wt.DWORD(), wt.DWORD()
    if not _win.GetVolumeInformationW(volume, label, len(label), ct.byref(serial), None,
                                      ct.byref(flags), fs, len(fs)):
        raise ct.WinError(ct.get_last_error())
    free, size = ct.c_uint64(), ct.c_uint64()
    if not _win.GetDiskFreeSpaceExW(volume, ct.byref(free), ct.byref(size), None):
        raise ct.WinError(ct.get_last_error())
    return label.value, serial.value, fs.value, flags.value, free.value, size.value


def _probe(root):
    if _win.GetDriveTypeW(str(root)) != _DRIVE_REMOVABLE:
        return None
    volume, target = _binding(root)
    serial, disk, partition = _hardware(volume)
    label, fs_id, fs, flags, free, size = _filesystem(volume)
    # The 512 MB model reserves about 272 MiB for firmware and normally mounts
    # a ~246 MiB FAT volume. The 8 GB model is outside this range.
    if fs.upper() not in ('FAT', 'FAT32', 'EXFAT') or flags & 0x80000:
        return None
    if not (128 << 20) <= size <= (512 << 20) or free > size:
        return None
    if _binding(root) != (volume, target):
        return None
    stable = f'{volume.casefold()}:{serial}:{fs_id}:{fs.upper()}:{size}'
    identity = f'{stable}:{target}:{disk}:{partition}'
    backup_id = sha256(stable.encode()).hexdigest()
    return Device(root, label, identity, free, size, 'BSI ECHO MINI', volume, backup_id)


def _scan(roots):
    # Suppress Windows "insert media" prompts (especially for an empty card slot).
    saved = wt.DWORD()
    if not _win.SetThreadErrorMode(1, ct.byref(saved)):
        return []
    try:
        devices = []
        for root in roots:
            try:
                device = _probe(root)
            except (OSError, ValueError, struct.error):
                continue  # Unrelated disk, unsupported driver or unplug during discovery.
            if device is not None:
                devices.append(device)
        return devices
    finally:
        _win.SetThreadErrorMode(saved.value, None)


def detect_devices() -> list[Device]:
    if _win is None:
        return []
    drives = _win.GetLogicalDrives()
    return _scan(Path(f'{chr(65+i)}:/') for i in range(26) if drives & (1 << i))


def verify_device(device: Device) -> Device:
    """Reread hardware, GUID and capacity immediately before applying a template."""
    if _win is not None:
        for current in _scan([device.root]):
            if current.identity == device.identity:
                return current
    raise OSError('Плеер отключён или диск изменился. Подключите Echo Mini в режиме USB disk и выберите его заново.')
