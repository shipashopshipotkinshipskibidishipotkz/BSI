"""Template portability, device changes and undo. Only temporary directories are written."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import ast
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from studio_device import Device
from studio_template import MEDIA, Template, Store, encode_bsm, decode_bsm
from studio_theme import ASSETS, LAYOUT, PORTRAIT, CONFIG, LOOK, MOTION, PHOTO, STYLE, THEME, Style, replace_bytes


class TemplateTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.store = Store(base / 'PC')
        self.root = base / 'volume'
        self.root.mkdir()
        self.device = Device(base / 'letter', 'TEST', 'session', 1 << 25, 1 << 28, 'test', str(self.root))
        self.template = Template('Зелёный лес', media={
            'photo': b'\xe0\x07'*54400,
            'character': encode_bsm('character', [b'A'*4232, b'B'*4232], True),
            'splash': encode_bsm('splash', [b'C'*6800]),
            'home': encode_bsm('home', [b'D'*6800])})
        self.template.profile.settings.update(clock='24', character='on', embedded_art='on')
        self.template.profile.style = Style(55, 33, 16 | 8)
        self.template.profile.colors['accent'] = '#77CC66'
        self.template.profile.layout.screens['np'][9].hidden = True
        self.before = {
            CONFIG: b'volume=-19\nclock=12\ntrack=private.flac\ntheme=Classic\n',
            MOTION: b'# keep\ncharacter=off\n',
            THEME: b'accent=#225566\n',
            MEDIA['home']: encode_bsm('home', [b'F'*6800]),
            'Music/track.mp3': b'untouched'}
        for key, data in self.before.items():
            replace_bytes(self.root / key, data)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob('*') if p.is_file()}

    @staticmethod
    def verify(device):
        return device

    def install(self):
        return self.store.install(self.template, self.device, self.verify)

    def restore(self):
        return self.store.restore(self.device, self.verify)

    def test_portrait_matches_firmware_and_roundtrips(self):
        profile = self.template.profile
        source = (ASSETS.parent / 'firmware/ui/gothic_portrait.inc').read_text(encoding='utf-8')
        builtin = ''.join(ast.literal_eval(s.strip()) for s in source.splitlines() if s.strip().startswith('"'))
        self.assertEqual(profile.vertical.encode(), builtin.encode())
        self.assertEqual((ASSETS / PORTRAIT).read_text(encoding='utf-8'), builtin)
        wide = profile.layout.encode()
        profile.portrait = True
        item = next(e for e in profile.layout.screens['np'] if e.kind == 'cover')
        item.nums[:2] = [14, 58]
        expected = profile.layout.encode()
        path = self.store.save(self.template)
        with ZipFile(path) as archive:
            self.assertEqual(archive.read(PORTRAIT), expected)
            self.assertEqual(archive.read(LAYOUT), wide)
        self.template = Template.load(path)
        self.install()
        loaded = Template.from_player(self.root)
        self.assertEqual(loaded.profile.vertical.encode(), expected)
        self.assertEqual(loaded.profile.landscape.encode(), wide)
        self.restore()
        self.assertEqual(self.snapshot(), self.before)

    def test_legacy_template_preserves_portrait(self):
        path = self.store.save(self.template)
        with ZipFile(path) as archive:
            self.assertNotIn(PORTRAIT, archive.namelist())
        self.template = Template.load(path)
        current = self.template.profile.vertical.encode().replace(b'cover 39', b'cover 18')
        replace_bytes(self.root / PORTRAIT, current)
        self.install()
        self.assertEqual((self.root / PORTRAIT).read_bytes(), current)
        self.restore()
        self.assertEqual((self.root / PORTRAIT).read_bytes(), current)

    def test_dimensions_checked_even_when_inactive(self):
        profile = self.template.profile
        bar = profile.vertical.screens['spectrum'][0]
        bar.nums = [5, 65, 160, 205]
        profile.vertical.encode()
        for bad in ([5, 65, 166, 205], [5, 66, 160, 205], [0, 0, 54, 80]):
            bar.nums = bad
            with self.assertRaises(ValueError):
                self.install()
        self.assertEqual(self.snapshot(), self.before)

    def test_import_offline_replace(self):
        self.install()
        imported = Template.from_player(self.device.mount, self.template.name)
        path = self.store.save(imported)
        self.restore()
        with ZipFile(path) as z:
            self.assertNotIn(b'private.flac', z.read(CONFIG))
            self.assertNotIn(b'volume=', z.read(CONFIG))
            self.assertEqual(z.read(PHOTO), self.template.media['photo'])
        self.assertEqual(self.store.names(), [self.template.name])
        loaded = self.store.load(self.template.name)
        self.assertEqual(loaded.files(self.root), self.template.files(self.root))
        loaded.profile.style.flags = 32
        self.assertEqual(self.store.save(loaded), path)
        self.assertEqual(Template.load(path).profile.style.flags, 32)
        self.store.delete(loaded.name)
        self.assertEqual(self.store.names(), [])

    def test_invalid_archive_names_flags_and_media(self):
        for name in ('', '..', 'NUL', 'aux.txt', 'x/y', r'..\file', 'Template.', 'x' * 65):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store.save(Template(name))
        for flags in (-1, 16 | 32, 63, 64):
            with self.assertRaises(ValueError):
                Style(flags=flags).encode()
        path = self.store.save(self.template)
        with ZipFile(path, 'a') as z:
            z.writestr('../outside', b'oops')
        with self.assertRaises(ValueError):
            Template.load(path)
        self.assertEqual(decode_bsm('character', self.template.media['character']),
                         ([b'A'*4232, b'B'*4232], True))
        data = self.template.media['home']
        for bad in (data[:-1], data + b'!', self.template.media['splash'], data[:6] + b'\1' + data[7:]):
            with self.assertRaises(ValueError):
                decode_bsm('home', bad)
        self.template.media['photo'] = b'wrong size'
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(self.snapshot(), self.before)

    def test_undo_restores_original_and_removes_created(self):
        n = self.install()
        self.assertFalse(self.device.root.exists(), 'All writes must target the verified mount')
        self.assertEqual((self.root / STYLE).read_bytes(), self.template.profile.style.encode())
        self.assertIn(b'track=private.flac', (self.root / CONFIG).read_bytes())
        self.assertIn(b'# keep', (self.root / MOTION).read_bytes())
        backup = self.store.latest_backup(self.device)
        self.assertTrue(backup.is_relative_to(self.store.base))
        self.assertEqual(self.install(), 0)
        self.assertEqual(self.store.latest_backup(self.device), backup)
        self.assertEqual(self.restore(), n)
        self.assertEqual(self.snapshot(), self.before)
        self.assertFalse(self.store.has_backup(self.device))

    def test_undo_after_playback(self):
        self.install()
        (self.root / LOOK).unlink()
        (self.root / CONFIG).write_bytes(b'volume=-27\ntrack=other.ogg\nclock=24\ntheme=Gothic\n')
        (self.root / MOTION).write_bytes(b'scroll=off\ncharacter=on\nembedded_art=on\n')
        self.restore()
        cfg = (self.root / CONFIG).read_bytes()
        for text in (b'volume=-27', b'track=other.ogg', b'clock=12', b'theme=Classic'):
            self.assertIn(text, cfg)
        self.assertEqual((self.root / MOTION).read_bytes(), b'scroll=off\ncharacter=off\n')

    def test_reject_replaced_player_before_write(self):
        wrong = replace(self.device, identity='other')
        with self.assertRaises(OSError):
            self.store.install(self.template, self.device, lambda _: wrong)
        self.assertEqual(self.snapshot(), self.before)

    def test_recover_after_unplug(self):
        calls = 0
        def verify(device):
            nonlocal calls
            calls += 1
            if calls >= 4:
                raise OSError('unplugged')
            return device
        with self.assertRaises(OSError):
            self.store.install(self.template, self.device, verify)
        self.assertNotEqual(self.snapshot(), self.before)
        self.assertTrue(self.store.has_backup(self.device))
        self.assertFalse(self.store.has_backup(replace(self.device, identity='different', _volume='')))
        self.restore()
        self.assertEqual(self.snapshot(), self.before)

    def test_write_failure_rolls_back(self):
        def fail(path, data):
            if path == self.root / LOOK:
                raise OSError('disk full')
            replace_bytes(path, data)
        with patch('studio_template.replace_bytes', side_effect=fail), self.assertRaises(OSError):
            self.install()
        self.assertEqual(self.snapshot(), self.before)
        self.assertFalse(self.store.has_backup(self.device))

    def test_restore_does_not_remove_replaced_photo(self):
        self.install()
        (self.root / PHOTO).write_bytes(b'another image')
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.restore()
        self.assertEqual(self.snapshot(), before)


    def test_review_is_read_only_and_rejects_stale_file(self):
        plan = self.store.preview(self.template, self.device, self.verify)
        self.assertEqual(self.snapshot(), self.before)
        self.assertFalse(self.store.has_backup(self.device))
        self.assertIn(CONFIG, plan[1])
        self.assertNotIn('Music/track.mp3', plan[1])
        (self.root / CONFIG).write_bytes(b'volume=-42\n')
        before = self.snapshot()
        with self.assertRaisesRegex(OSError, 'изменились'):
            self.store.install(self.template, self.device, self.verify, approved=plan)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.store.has_backup(self.device))

    def test_orientation_palette_install_and_recovery(self):
        (self.root / MOTION).write_bytes(b'palette=off\nportrait=on\ncustom=keep\n')
        self.template.profile.settings.update(portrait='off', palette='on')
        self.store.save(self.template)
        loaded = self.store.load(self.template.name)
        loaded.profile.portrait = True
        plan = self.store.preview(loaded, self.device, self.verify)
        self.assertEqual(self.store.install(loaded, self.device, self.verify, approved=plan), len(plan[1]))
        self.assertIn(b'portrait=off', (self.root / MOTION).read_bytes())
        self.assertIn(b'palette=on', (self.root / MOTION).read_bytes())
        self.assertIn(b'custom=keep', (self.root / MOTION).read_bytes())
        self.assertEqual(self.store.preview(loaded, self.device, self.verify), ({}, {}))
        self.restore()
        self.assertEqual((self.root / MOTION).read_bytes(), b'palette=off\nportrait=on\ncustom=keep\n')

    def test_legacy_template_keeps_17_flags(self):
        (self.root / MOTION).write_bytes(b'palette=on\nportrait=on\n')
        self.install()
        settings = (self.root / MOTION).read_bytes()
        self.assertIn(b'portrait=on', settings)
        self.assertIn(b'palette=on', settings)


if __name__ == '__main__':
    unittest.main()
