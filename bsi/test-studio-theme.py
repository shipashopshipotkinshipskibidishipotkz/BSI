"""Regression tests for the Studio profile editor, firmware formats and rollback."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from studio import load_media, unpack
from studio_font import heading_font, validate_font
from studio_preview import render
from studio_theme import (ASSETS, CONFIG, THEME, LAYOUT, LOOK, MOTION, STYLE, SECTIONS, Profile,
                          Style, install, replace_bytes)


class ThemeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_roundtrip(self):
        p = Profile()
        self.assertEqual(p.layout.encode(), (ASSETS / LAYOUT).read_bytes())
        self.assertEqual(set(p.layout.screens), set(SECTIONS))
        e = p.layout.screens['np'][9]
        e.hidden = True
        e.nums[1] = 62
        p.colors['accent'] = '#AABBCC'
        p.style = Style(288, 138, 13)
        p.style_mask = 15
        p.style_coords.update(('x', 'y'))
        p.settings.update(text_speed='fast', scroll='off', clock='24', embedded_art='on', usb='mobile')
        files = p.files(self.root)
        self.assertEqual(files[STYLE], b'BST1\x20\x01\x8a\x0d')
        self.assertIn(b'theme=Gothic', files[LOOK])
        self.assertIn(b'clock=24', files[CONFIG])
        self.assertIn(b'usb=mobile', files[CONFIG])
        self.assertIn(b'embedded_art=on', files[MOTION])
        self.assertEqual(install(self.root, files), (6, None))
        loaded = Profile(self.root)
        self.assertEqual(loaded.colors['accent'], '#AABBCC')
        self.assertEqual(loaded.layout.screens['np'][9], e)
        self.assertEqual(loaded.settings, p.settings)
        self.assertEqual(loaded.style, p.style)
        self.assertEqual(install(self.root, loaded.files(self.root)), (0, None))

    def test_preserve(self):
        cfg = b'volume=-45\nclock=12\n# tags\ntrack=Song.flac\nusb=disk\n'
        install(self.root, {CONFIG: cfg, MOTION: b'unknown=1\nhome=off\n', STYLE: Style(265, 50, 9).encode()})
        p = Profile()
        p.settings.update(clock='off', scroll='off')
        p.style_mask = p.style.flags = 4
        p.style_coords.add('y')
        p.style.y = 31
        n, backup = install(self.root, p.files(self.root))
        self.assertEqual(n, 6)
        self.assertEqual((backup / CONFIG).read_bytes(), cfg)
        self.assertEqual((self.root / CONFIG).read_bytes(), cfg.replace(b'clock=12\n', b'') + b'clock=off\n')
        self.assertIn(b'unknown=1\nhome=off', (self.root / MOTION).read_bytes())
        self.assertEqual(Style.load(self.root), Style(265, 31, 13))
        self.assertFalse(any(k in Profile().files(self.root) for k in (CONFIG, MOTION, STYLE)))

    def test_restore(self):
        install(self.root, {CONFIG: b'volume=-25\n'})
        def fail(path, data):
            if path == self.root / LOOK:
                raise OSError('disk full')
            replace_bytes(path, data)
        with patch('studio_theme.replace_bytes', side_effect=fail):
            with self.assertRaises(OSError):
                install(self.root, {CONFIG: b'volume=-30\n', THEME: b'abc', LOOK: b'abc'})
        self.assertEqual((self.root / CONFIG).read_bytes(), b'volume=-25\n')
        self.assertFalse((self.root / THEME).exists())

    def test_existing_theme(self):
        install(self.root, {THEME: b'accent=#0088AA\n', LAYOUT: b'[idle]\nbox 0 0 10 10\n'})
        profile = Profile()
        profile.settings['clock'] = '24'
        changes = profile.files(self.root)
        self.assertNotIn(THEME, changes)
        self.assertNotIn(LAYOUT, changes)
        self.assertIn(CONFIG, changes)
        profile.colors['text'] = '#F0F1F4'
        self.assertIn(THEME, profile.files(self.root))

    def test_limits(self):
        p = Profile()
        p.colors['text'] = '#0D0D0D'
        with self.assertRaises(ValueError):
            p.files(self.root)
        p = Profile()
        p.layout.screens['np'][0].nums[0] = 319
        with self.assertRaises(ValueError):
            p.files(self.root)
        install(self.root, {STYLE: b'BST1\0\0\xff\0'})
        with self.assertRaises(ValueError):
            Style.load(self.root)
        with self.assertRaises(ValueError):
            validate_font(b'not a font', 'GOTHIC.BIN')

    @unittest.skipUnless(Path('C:/Windows/Fonts/segoeui.ttf').exists(), 'Windows UI')
    def test_layers(self):
        import tkinter as tk
        from studio import Studio
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app = Studio(root)
        app.switch('layout')
        e = app.editor
        e.element(9)
        original = e.profile.layout.encode()
        with patch('studio_panels.simpledialog.askstring', return_value='Моя музыка'):
            e.layer('text')
            e.layer('up')
            e.layer('down')
            e.layer('copy')
            self.assertEqual(e.profile.layout.encode().count('Моя музыка'.encode()), 2)
            with patch('studio_panels.messagebox.askyesno', return_value=True):
                e.layer('delete')
                e.element(10)
                e.layer('delete')
        self.assertEqual(e.profile.layout.encode(), original)

    def test_color_photo(self):
        path = self.root / 'цвет.png'
        Image.new('RGB', (40, 30), 'red').save(path)
        frames, native = load_media(path, 'home', 100, 50, 50, False, True)
        self.assertEqual(frames[0], b'\x00\xf8'*54400)
        self.assertEqual(unpack(frames[0], 'home', native).getpixel((16,16)), (255,0,0))
        rgb = self.root / 'Gothic.RGB'
        rgb.write_bytes(frames[0])
        self.assertEqual(load_media(rgb, 'home', 100, 50, 50, False, True), (frames, native))

    @unittest.skipUnless(Path('C:/Windows/Fonts/segoeui.ttf').exists(), 'Windows fonts')
    def test_preview(self):
        data = heading_font(Path('C:/Windows/Fonts/segoeui.ttf'), 13)
        self.assertEqual(validate_font(data, 'GOTHIC.BIN'), data)
        p = Profile()
        im = Image.new('RGB', (92, 92))
        for section in SECTIONS:
            preview, boxes = render(p, section, im, im)
            self.assertEqual(preview.size, (640, 340))
            self.assertTrue(boxes)


if __name__ == '__main__':
    unittest.main()
