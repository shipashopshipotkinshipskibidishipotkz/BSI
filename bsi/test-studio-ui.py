"""Qt integration on temporary volumes only. Run on Windows without a player."""
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication, QMessageBox
from studio import Studio, PAGES, SCREENS
from studio_device import Device
from studio_scene import slot_for, scene, interval
from studio_template import Store, Template, MEDIA
from studio_theme import STYLE, CONFIG, Style
from studio_panels import Crop
from studio_frames import Film, edit
from studio_scene import frames
from PIL import Image


class StudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        # The offscreen Qt platform has no Windows font discovery.
        for font in (Path(os.environ['WINDIR'])/'Fonts').glob('segoeui*.ttf'):
            QFontDatabase.addApplicationFont(str(font))

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.player = base / 'player'
        self.player.mkdir()
        (self.player / CONFIG).write_bytes(b'volume=-30\nclock=24\nusb=ask\n')
        self.device = Device(self.player, 'TEST', 'port-1', 1<<25, 1<<28, 'BSI ECHO MINI')
        self.verify = self.enterContext(patch('studio.verify_device', side_effect=lambda d:d))
        self.info = self.enterContext(patch.object(QMessageBox,'information'))
        self.window = w = Studio(False, Store(base/'library'))
        self.errors = []
        w.error = self.errors.append
        w.confirm = lambda *a:True
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.assertEqual(self.errors, [])

    def settle(self):
        for i in range(250):
            self.window.poll()
            if not (self.window.scan or self.window.job):
                self.app.processEvents()
                return
            QTest.qWait(20)
        self.fail('Background operation did not complete')

    def test_pages(self):
        w = self.window
        w.resize(1040,655)
        for key in PAGES:
            w.navigate(key)
            self.app.processEvents()
            self.assertLessEqual(w.inspector.widget().width(),w.inspector.viewport().width(),key)
            if w.art_choice.isVisible():
                self.assertLess(w.art_choice.geometry().right(),w.run.x())
            self.assertTrue(w.connect_button.parent().rect().contains(w.connect_button.geometry()))
        for screen in SCREENS:
            w.pick_screen(screen)
            self.assertEqual(w.canvas.screen.width(),640)
        self.assertFalse(w.apply_button.isEnabled())

    def test_connect_edit_disconnect(self):
        w = self.window
        with patch('studio.detect_devices',return_value=[self.device]):
            w.find_devices()
            self.settle()
        self.assertEqual(w.template.name,'С плеера')
        self.assertEqual(w.profile.settings['clock'],'24')
        self.assertEqual(len(list(self.player.iterdir())),1)
        w.set_mode(32)
        w.set_devices([])
        self.assertFalse(w.apply_button.isEnabled())
        w.set_devices([replace(self.device,identity='new-port')])
        self.assertTrue(w.apply_button.isEnabled())
        self.assertFalse(w.job)
        self.assertEqual(w.profile.style.flags,32)
        w.undo()
        self.assertEqual(w.profile.style.flags,0)
        w.redo()
        self.assertEqual(w.profile.style.flags,32)

    def test_library_install_rollback(self):
        w = self.window
        w.set_mode(16)
        w.set_devices([self.device])
        w.save('Шаблон')
        self.settle()
        self.assertEqual(w.store.names(),['Шаблон'])
        w.set_mode(32)
        w.open_template('Шаблон')
        self.settle()
        self.assertEqual(w.profile.style.flags & 48,16)
        w.confirm = lambda *a:False
        w.install()
        self.assertFalse(w.job)
        self.assertFalse(w.store.has_backup(self.device))
        w.confirm = lambda *a:True
        w.install()
        self.settle()
        self.assertTrue(w.store.has_backup(self.device))
        self.assertEqual(Style.load(self.player).flags,20)
        self.assertEqual((self.player/MEDIA['character']).read_bytes(),w.template.media['character'])
        self.assertIn(b'volume=-30', (self.player/CONFIG).read_bytes())
        self.assertEqual(Template.from_player(self.player).media,w.template.media)
        w.restore()
        self.settle()
        self.assertEqual((self.player/CONFIG).read_bytes(),b'volume=-30\nclock=24\nusb=ask\n')
        self.assertFalse((self.player/STYLE).exists())
        self.assertFalse(w.store.has_backup(self.device))

    def test_gif_policy(self):
        w = self.window
        w.navigate('player')
        idle = scene(w.template,'idle',w.album,0)[0].tobytes()
        for mode,with_cover,without in [(0,None,'character'),(16,'character','character'),(32,None,None)]:
            w.set_mode(mode)
            self.assertEqual(slot_for(w.profile,'np', True),with_cover)
            self.assertEqual(slot_for(w.profile,'np', False),without)
            self.assertEqual(scene(w.template,'idle',w.album,0)[0].tobytes(),idle)
            a,b = (scene(w.template,'np',w.album,i)[0].tobytes() for i in (0,1))
            self.assertEqual(a!=b,mode==16)
        w.profile.settings['character'] = 'off'
        self.assertEqual(interval(w.profile,'character'),0)

    def test_drop_photo(self):
        w = self.window
        path = self.player.parent/'red.png'
        Image.new('RGB',(480,280),'red').save(path)
        with patch.object(Crop,'exec',return_value=1):
            w.drop_media(str(path))
        self.settle()
        self.assertEqual(len(w.template.media['photo']),108800)
        self.assertEqual(slot_for(w.profile,'idle',True),'photo')
        w.undo()
        self.assertNotIn('photo',w.template.media)
        self.assertEqual(slot_for(w.profile,'idle',True),'home')

    def test_frame_editor(self):
        w = self.window
        film = Film(w,'home')
        film.start.setValue(2)
        film.end.setValue(4)
        film.reverse.click()
        film.bounce.click()
        film.mirror.click()
        self.assertEqual(film.order,[3,2,1,2])
        packed = film.encoded()
        first = frames('home', packed)[0]
        self.assertEqual(first.tobytes(), film.images[3].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())
        self.assertEqual(edit(packed,'home',range(4),True),edit(film.data,'home',film.order,False))
        film.close()
        film = Film(w,'splash')
        film.bounce.click()
        self.assertFalse(film.apply.isEnabled())
        film.start.setValue(16)
        self.assertTrue(film.apply.isEnabled())
        film.close()

    def test_presets_fit(self):
        w = self.window
        for style,expected in [('Север',32),('Хвоя',16),('Лунная ночь',0)]:
            w.new_template(style)
            self.assertEqual(w.profile.style.flags & 48, expected)
            w.store.save(w.template)
            self.assertEqual(w.store.load(style).media,w.template.media)
        w.navigate('player')
        self.app.processEvents()
        self.assertLessEqual(w.inspector.widget().width(),w.inspector.viewport().width())

if __name__ == '__main__':
    unittest.main()
