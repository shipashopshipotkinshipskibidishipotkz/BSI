"""BSI disk identification tests. No media or Windows host required."""
from pathlib import Path
import struct
import unittest
from unittest.mock import Mock, patch

import studio_device as sd


def inquiry(vendor=b'BSI', product=b'ECHO MINI', usb=7):
    fields = [vendor.ljust(8), product.ljust(16), b'0.1 ', b'000000000001']
    raw = bytearray(72)
    offsets = []
    for data in fields:
        offsets.append(len(raw))
        raw.extend(data + b'\0')
    struct.pack_into('<II4B5I', raw, 0, 40, len(raw), 0, 0, 1, 0, *offsets, usb)
    return bytes(raw)


class DeviceTest(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.GetLogicalDrives.return_value = (1 << 3) | (1 << 4)
        self.api.GetDriveTypeW.return_value = 2
        self.api.CreateFileW.side_effect = lambda name, *_: name
        self.desc = inquiry()
        self.name = 'volume-d'
        self.target = 'HarddiskVolume7'
        self.free = 50 << 20
        self.size = 258056192
        self.disk = 1
        self.fs = 'FAT32'
        self.flags = 0
        self.label = 'ECHO NANO'
        for key, value in {
            '_win': self.api,
            '_binding': lambda root: (self.name if root == Path('D:/') else 'volume-e', self.target),
            '_ioctl': self.ioctl,
            '_filesystem': self.filesystem,
        }.items():
            watcher = patch.object(sd, key, value)
            watcher.start()
            self.addCleanup(watcher.stop)

    def ioctl(self, handle, code, request=None):
        if code == sd._QUERY_PROPERTY:
            return self.desc
        if code == sd._SCSI_ADDRESS:
            return struct.pack('<I4B', 8, 0, 0, 0, int(handle == 'volume-e'))
        if code == sd._DEVICE_NUMBER:
            return struct.pack('<III', 7, self.disk, 1)
        raise AssertionError(code)

    def filesystem(self, volume):
        self.assertNotEqual(volume, 'volume-e', 'card must be rejected before filesystem probing')
        return self.label, 0, self.fs, self.flags, self.free, self.size

    def test_internal_only_and_read_only_handles(self):
        devices = sd.detect_devices()
        self.assertEqual(len(devices), 1)
        first = devices[0]
        self.assertEqual(first.root, Path('D:/'))
        self.assertEqual(first.mount, Path(self.name))
        self.assertEqual(self.api.CloseHandle.call_count, 2)
        for call in self.api.CreateFileW.call_args_list:
            self.assertEqual(call.args[1:5], (0, 3, None, 3))
        self.free -= 10000
        self.label = 'RENAMED'
        current = sd.verify_device(first)
        self.assertEqual(current.identity, first.identity)
        self.assertEqual(current.label, 'RENAMED')
        self.assertEqual(current.free, self.free)

    def test_lookalikes_and_malformed_replies(self):
        for reply in [inquiry(vendor=b'OTHER'), inquiry(product=b'OTHER'),
                      inquiry(usb=11), inquiry()[:30], inquiry()[:-1]]:
            with self.subTest(reply=reply):
                self.desc = reply
                self.assertEqual(sd.detect_devices(), [])
        self.assertEqual(self.api.CloseHandle.call_count, 10)

    def test_stale_drive_letter(self):
        first, = sd.detect_devices()
        self.name = 'replacement'
        with self.assertRaises(OSError):
            sd.verify_device(first)
        self.name = 'volume-d'
        self.target = 'HarddiskVolume9'
        with self.assertRaises(OSError):
            sd.verify_device(first)
        self.target = 'HarddiskVolume7'
        self.disk += 1
        with self.assertRaises(OSError):
            sd.verify_device(first)

    def test_backup_key_survives_reconnect_but_not_volume_change(self):
        first, = sd.detect_devices()
        self.disk += 1
        self.target = 'HarddiskVolume12'
        self.label = 'RENAMED'
        second, = sd.detect_devices()
        self.assertNotEqual(first.identity, second.identity)
        self.assertEqual(first.backup_id, second.backup_id)
        self.name = 'replacement'
        replacement, = sd.detect_devices()
        self.assertNotEqual(first.backup_id, replacement.backup_id)

    def test_unplug_and_remount_during_check(self):
        first, = sd.detect_devices()
        with patch.object(sd, '_binding', side_effect=OSError('unplugged')):
            self.assertEqual(sd.detect_devices(), [])
            with self.assertRaises(OSError):
                sd.verify_device(first)
        with patch.object(sd, '_binding', side_effect=[('volume-d', 'old'), ('replacement', 'new')]):
            with self.assertRaises(OSError):
                sd.verify_device(first)

    def test_unsupported_volumes(self):
        for size, fs, flags in [(8 << 30, 'FAT32', 0), (256 << 20, 'NTFS', 0),
                                (256 << 20, 'FAT32', 0x80000), (0, '', 0)]:
            self.size, self.fs, self.flags = size, fs, flags
            self.assertEqual(sd.detect_devices(), [])
        self.api.GetDriveTypeW.return_value = 3
        self.api.CreateFileW.reset_mock()
        self.assertEqual(sd.detect_devices(), [])
        self.api.CreateFileW.assert_not_called()


if __name__ == '__main__':
    unittest.main()
