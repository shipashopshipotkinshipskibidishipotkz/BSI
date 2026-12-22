"""Run with python bsi/test-studio.py on Windows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from studio import SLOTS, load_media, save_media, unpack


class StudioTest(unittest.TestCase):
    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            gif = root / 'тест.gif'
            Image.new('L', (80, 120), 255).save(
                gif, save_all=True, append_images=[Image.new('L', (80, 120), 0)],
                duration=[500, 30000], loop=0)
            for name, (slot, filename, size, _, limit) in SLOTS.items():
                frames, native = load_media(gif, name, 100, 50, 50, False)
                self.assertEqual(len(frames), limit)
                self.assertEqual(unpack(frames[0], name, native).getextrema(), (255, 255))
                self.assertEqual(unpack(frames[-1], name, native).getextrema(), (0, 0))
                file, backup = save_media(root, name, frames, native)
                self.assertIsNone(backup)
                self.assertEqual(file, root / 'BSI' / filename)
                raw = file.read_bytes()
                self.assertEqual(raw[:8], b'BSM1' + bytes([slot, limit, int(slot == 2), 0]))
                self.assertEqual(len(raw), 8 + limit * (4232 if slot == 2 else 6800))
                self.assertEqual(load_media(file, name, 100, 50, 50, False), (frames, native))
                _, backup = save_media(file.parent, name, frames[:1], native)
                self.assertEqual(backup.read_bytes(), raw)
                backup.replace(file)
                self.assertEqual(file.read_bytes(), raw)
                file.write_bytes(raw[:-1])
                with self.assertRaises(ValueError):
                    load_media(file, name, 100, 50, 50, False)

    def test_adjustments(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.png'
            im = Image.new('RGB', (400, 100), 'white')
            im.paste('black', (0, 0, 200, 100))
            im.save(path)
            def preview(x, fit=False):
                frames, native = load_media(path, 'home', 35, x, 50, fit)
                return unpack(frames[0], 'home', native)
            self.assertEqual(preview(0).getextrema(), (0, 0))
            self.assertEqual(preview(100).getextrema(), (85, 85))
            self.assertEqual(preview(50, True).getextrema(), (0, 85))


if __name__ == '__main__':
    unittest.main()
