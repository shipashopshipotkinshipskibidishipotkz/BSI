"""Offline Studio integration tests with isolated settings, themes and lyrics."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from studio import Studio
from studio_gallery import Gallery
from studio_lyrics import Lyrics, encode, shifted, timeline
from studio_template import Store, Template
from studio_updates import Updates, latest, version, detected
from studio_diagnostics import parse_log


class Features(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')

    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.win = Studio(False, Store(self.base/'library'))
        self.win.confirm = lambda *_: True
        self.win.error = self.fail
        self.addCleanup(self.win.close)

    def test_gallery(self):
        theme = Template('Сумерки')
        theme.profile.settings['language'] = 'ru'
        file = self.base/'theme.bsitpl'
        theme.save(file)
        dlg = Gallery(self.win)
        self.assertFalse(dlg.open_button.isEnabled())
        self.assertEqual(dlg.import_file(file), 'Сумерки')
        self.assertEqual(dlg.import_file(file), 'Сумерки (2)')
        dlg.thumbnail()
        self.assertFalse(dlg.tiles.item(0).icon().isNull())
        dlg.search.setText('день')
        self.assertFalse(dlg.export.isEnabled())
        dlg.search.setText('СУМЕРКИ')
        dest = self.base/'export.bsitpl'
        with patch('studio_gallery.QFileDialog.getSaveFileName', return_value=(str(dest), '')):
            dlg.export_theme()
        self.assertEqual(Template.load(dest).profile.settings['language'], 'ru')
        dlg.open_theme()
        self.assertEqual(self.win.template.name, 'Сумерки (2)')
        self.assertEqual(self.win.profile.settings['language'], 'ru')
        file.write_bytes(b'bad')
        with self.assertRaises((ValueError, OSError)):
            dlg.import_file(file)
        self.assertEqual(len(self.win.store.names()), 2)

    def test_lyrics(self):
        path = self.base/'Тест.wav'
        with wave.open(str(path), 'wb') as sound:
            sound.setparams((1, 2, 44100, 0, 'NONE', ''))
            sound.writeframes(bytes(44100*4))
        dlg = Lyrics(self.win, path)
        for _ in range(150):
            if dlg.player.duration():
                break
            QTest.qWait(20)
        self.assertEqual(dlg.player.duration(), 2000)
        dlg.editor.setPlainText('[ar:Тест]\nОдин\nДва')
        dlg.mark()
        dlg.player.setPosition(1200)
        dlg.mark()
        dlg.shift(100)
        dlg.save()
        self.assertEqual(path.with_suffix('.lrc').read_text('utf-8'), '[ar:Тест]\n[00:00.10]Один\n[00:01.30]Два\n')
        dlg.update_position(1400)
        self.assertEqual(dlg.preview.text(), 'Два')
        dlg.editor.setPlainText('Замена')
        dlg.mark()
        self.win.confirm = lambda *_: False
        dlg.save()
        self.assertIn('Один', path.with_suffix('.lrc').read_text('utf-8'))
        self.win.confirm = lambda *_: True
        dlg.player.setSource(type(dlg.player.source())())
        dlg.close()

    def test_limits(self):
        line = '[offset:+250]\n[00:01.567][00:03.7]Тест'
        self.assertEqual(timeline(line), [(1300, 2, 'Тест'), (3500, 2, 'Тест')])
        self.assertIn('[00:01.467][00:03.60]', shifted(line, -100))
        self.assertEqual(encode('[00:01]Ж'), b'[00:01]\xd0\x96\n')
        for bad in ('[00:73]a', 'текст', '[00:01]'*9+'x', '[00:01]Я\n'*193,
                    '[offset:x]\n[00:01]x', '[00:01]'+'Я'*2048, '[110:00]x'):
            with self.assertRaises(ValueError):
                encode(bad)
        with self.assertRaises(ValueError):
            shifted('[00:00.00]x', -100)

    def test_releases(self):
        entries = [dict(tag_name=t, assets=[{'name':'MINIV912.IMG'}])
                   for t in ('studio-v3.3.0', 'v1.3.0', 'v1.5.0-rc2', 'v1.5.0-rc10')]
        entries.extend([dict(tag_name='v3.0.0', assets=[{'name':'BSI-Studio.exe'}]),
                        dict(tag_name='v4.0.0', draft=True, assets=[{'name':'MINIV911.IMG'}])])
        self.assertEqual(latest(entries), 'v1.3.0')
        self.assertEqual(latest(entries, True), 'v1.5.0-rc10')
        self.assertLess(version('1.5.0-rc10'), version('v1.5.0'))
        with self.assertRaises(ValueError):
            latest([])
        with patch('studio_updates.verify_device', return_value=SimpleNamespace(mount=self.base)):
            (self.base/'ECHOLOG.TXT').write_bytes(b'0.1 BSI firmware 1.4.0-rc2\n0.1 BSI firmware 1.5.0-dev\n')
            self.assertEqual(detected(None), '1.5.0-dev')
        dlg = Updates(self.win)
        dlg.current.setText('1.1.0')
        with patch('studio_updates.fetch', return_value='v1.3.0'):
            dlg.start()
            dlg.job.result(timeout=3)
            dlg.poll()
        self.assertIn('Доступно', dlg.state.text())
        dlg.current.setText('1.3.0')
        self.assertIn('актуальная', dlg.state.text())
        dlg.preview.setChecked(True)
        self.assertFalse(dlg.link.isEnabled())
        dlg.close()
        self.assertEqual(parse_log('1.000 ui: toast Списки в памяти · SD только чтение\n'.encode())[-1].state, 'ro')


    def test_builtins_and_independent_gallery_preview(self):
        gallery = Gallery(self.win)
        self.addCleanup(gallery.close)
        self.assertTrue(gallery.collection.currentData())
        self.assertEqual(gallery.tiles.count(), 5)
        gallery.show()
        gallery.orientation.setCurrentIndex(1)
        gallery.section.setCurrentIndex(1)
        gallery.refresh_previews()
        self.app.processEvents()
        self.assertGreater(gallery.section.width(), 115)
        self.assertFalse(gallery.section.geometry().intersects(gallery.orientation.geometry()))
        for i in range(gallery.tiles.count()):
            gallery.thumbnail()
            self.assertFalse(gallery.tiles.item(i).icon().isNull())
        self.assertEqual(self.win.store.names(), [])
        self.assertFalse(self.win.profile.portrait)
        gallery.tiles.setCurrentRow(1)
        gallery.open_theme()
        self.assertEqual(self.win.template.name, 'Графит')
        self.assertIsNone(self.win.saved)

    def test_palette_matches_firmware_tones_and_preserves_base(self):
        from studio_preview import live_colors, cover_tone
        from studio_theme import rgb565
        from PIL import Image
        profile = self.win.profile
        profile.settings['palette'] = 'on'
        base = dict(profile.colors)
        for color, expected in (('#ff0000', 0xfc30), ('#00ff00', 0x7f31), ('#0000ff', 0x8cdf)):
            art = Image.new('RGB', (56, 56), color)
            actual = live_colors(profile, art)
            self.assertEqual(rgb565(actual['accent']), expected)
            self.assertEqual(actual['bar_fill'], actual['accent'])
            self.assertEqual(profile.colors, base)
        self.assertEqual(live_colors(profile, Image.new('L', (56, 56), 155)), base)
        self.assertEqual(cover_tone(bytes((255, 0, 0))), 0)
        profile.settings['palette'] = 'off'
        self.assertEqual(live_colors(profile, art), base)


if __name__ == '__main__':
    unittest.main()
