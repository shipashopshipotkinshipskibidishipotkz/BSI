"""Qt integration on temporary volumes only. Run on Windows without a player."""
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt, QPoint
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

    def test_orientation_coordinates_history_and_capture(self):
        w = self.window
        w.resize(1040, 655)
        original = w.profile.landscape.encode()
        w.navigate('layers')
        w.orient(True)
        self.assertFalse(w.dirty)
        for key in SCREENS:
            w.pick_screen(key)
            self.assertEqual((w.canvas.screen.width(), w.canvas.screen.height()), (340,640))
        w.navigate('layers')
        w.select_screen('idle')
        self.app.processEvents()
        rect = w.canvas.viewport()
        def point(x, y):
            return QPoint(round(rect.x()+x*rect.width()/170), round(rect.y()+y*rect.height()/320))
        QTest.mousePress(w.canvas, Qt.MouseButton.LeftButton, pos=point(21,264))
        QTest.mouseMove(w.canvas, point(48,283))
        QTest.mouseRelease(w.canvas, Qt.MouseButton.LeftButton, pos=point(48,283))
        self.assertEqual(w.active.kind, 'recent')
        self.assertAlmostEqual(w.active.nums[0],38,delta=1)
        self.assertAlmostEqual(w.active.nums[1],271,delta=1)
        changed = w.profile.vertical.encode()
        self.assertEqual(w.profile.landscape.encode(),original)
        w.orient(False)
        w.undo()
        self.assertEqual(w.profile.size,(320,170))
        self.assertNotEqual(w.profile.vertical.encode(),changed)
        w.redo()
        self.assertEqual(w.profile.vertical.encode(),changed)
        w.orient(True)
        w.compare_view(True)
        self.assertEqual(w.canvas.panel_size,(170,320))
        w.compare_view(False)
        path = self.player/'preview.png'
        with patch('studio.QFileDialog.getSaveFileName', return_value=(str(path),'PNG')):
            w.capture()
        with Image.open(path) as png:
            self.assertEqual(png.size,(170,320))
        w.native_view()
        self.app.processEvents()
        self.assertAlmostEqual(w.canvas.viewport().width(),170,delta=1)
        w.restore_screen()
        self.assertEqual(w.profile.vertical.encode().strip().splitlines()[0],b'[header]')
        self.assertIn(b'recent 11 252',w.profile.vertical.encode())
        self.assertEqual(w.profile.landscape.encode(),original)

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

    def test_diagnostics_device_and_local_report(self):
        from studio_diagnostics_ui import Diagnostics
        w = self.window
        self.assertIn('BSI Studio 3.7', w.windowTitle())
        self.assertTrue(w.diagnostic_button.isEnabled())
        log = self.player/'ECHOLOG.TXT'
        original = (b'0.100 sd: card in: 193M HC 4b FAT32, serial deadbeef\n'
                    b'4.010 sd: write -33, lost 1, try RO\n'
                    b'4.100 ui: toast Lists on Internal: SD read-only\n'
                    b'0.200 sd: card in: 193M HC 4b FAT32, serial cafebabe\n')
        log.write_bytes(original)
        out = self.player.parent/'report.txt'
        w.autoload = False
        w.set_devices([self.device])
        dlg = Diagnostics(w)
        self.addCleanup(dlg.close)
        dlg.show()
        def finish():
            for _ in range(150):
                if not dlg.timer.isActive():
                    return
                QTest.qWait(20)
            self.fail('Log reader did not finish')
        with patch('studio_diagnostics.verify_device', return_value=self.device):
            dlg.read.click()
            finish()
        self.assertEqual(dlg.session.count(), 2)
        self.assertEqual(dlg.current.state, 'present')
        dlg.session.setCurrentIndex(1)
        self.assertEqual(dlg.current.state, 'ro')
        self.assertIn('отключена', dlg.title.text())
        dlg.timeline.setCurrentItem(dlg.timeline.topLevelItem(0))
        self.assertIn('deadbeef', dlg.raw.text())
        with patch('studio_diagnostics_ui.QFileDialog.getSaveFileName', return_value=(str(out),'TXT')):
            dlg.export.click()
        report = out.read_text(encoding='utf-8-sig')
        self.assertIn('Ошибка записи -33', report)
        self.assertNotIn('deadbeef', report)
        self.assertNotIn('cafebabe', report)
        with patch('studio_diagnostics_ui.QFileDialog.getSaveFileName', return_value=(str(log),'TXT')):
            dlg.export.click()
        self.assertIsInstance(self.errors.pop(), ValueError)
        dlg.list_devices([])
        self.assertFalse(dlg.read.isEnabled())
        with patch('studio_diagnostics_ui.QFileDialog.getOpenFileName', return_value=(str(log),'TXT')):
            dlg.open_file.click()
            finish()
        self.assertEqual(dlg.current.state, 'present')
        self.assertEqual(log.read_bytes(), original)
        self.assertFalse(w.dirty)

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
        self.settle()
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

    def test_paste_photo_gif_and_cancel(self):
        from PyQt6.QtCore import QMimeData, QUrl
        from PyQt6.QtGui import QImage
        from PyQt6.QtWidgets import QComboBox
        w = self.window
        gif = self.player.parent/'цвет.gif'
        Image.new('RGB',(200,90),'red').save(gif,save_all=True,duration=210,
                      append_images=[Image.new('RGB',(200,90),'blue')])
        mime = QMimeData()
        shot = QImage(120,98,QImage.Format.Format_RGB32)
        shot.fill(Qt.GlobalColor.green)
        mime.setImageData(shot)
        with patch.object(Crop,'exec',return_value=0):
            w.paste_media(mime)
        self.assertFalse(w.dirty)
        with patch.object(Crop,'exec',return_value=1):
            with patch.object(QApplication,'clipboard') as cb:
                cb.return_value.mimeData.return_value=mime
                QTest.keyClick(w,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier)
                self.app.processEvents()
            self.assertEqual(frames('photo',w.template.media['photo'])[0].getpixel((17,9)),(0,255,0))
            mime.setData('image/gif',gif.read_bytes())
            for page,slot in [('home','home'),('player','character'),('boot','splash')]:
                w.navigate(page)
                if page=='player':
                    w.set_mode(32)
                if page=='boot':
                    mime.setUrls([QUrl.fromLocalFile(str(gif))])
                w.paste_media(mime)
                self.settle()
                data = w.template.media[slot]
                self.assertEqual(data[6],3 if slot=='character' else 4)
                self.assertEqual(frames(slot,data)[-1].getpixel((4,4)),(0,0,255))
                for combo in w.inspector.widget().findChildren(QComboBox):
                    self.assertFalse(any('монохром' in combo.itemText(i).lower() for i in range(combo.count())))
        self.assertEqual(w.profile.style.flags & 56,16)
        self.assertIn('photo',w.template.media)
        w.store.save(w.template)
        self.assertEqual(w.store.load(w.template.name).media,w.template.media)
        self.assertEqual(w.store.load(w.template.name).originals,w.template.originals)
        w.discard_media('home')
        self.assertTrue(w.profile.style.flags & 8)
        w.undo()
        self.assertFalse(w.profile.style.flags & 8)

    def test_drop_on_media_card_and_reopen_stored_frames(self):
        from PyQt6.QtCore import QMimeData, QUrl, QPointF
        from PyQt6.QtGui import QDropEvent
        from studio_panels import MediaCard
        w = self.window
        gif = self.player.parent/'splash.gif'
        Image.new('RGB',(140,70),'lime').save(gif,save_all=True,duration=205,
                       append_images=[Image.new('RGB',(140,70),'blue')])
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(gif))])
        w.navigate('player')
        card = w.inspector.widget().findChild(MediaCard)
        drop = QDropEvent(QPointF(15,9), Qt.DropAction.CopyAction, mime,
                          Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        with patch.object(Crop,'exec',return_value=1):
            card.dropEvent(drop)
            self.app.processEvents()
        self.settle()
        self.assertTrue(drop.isAccepted())
        gif.unlink()
        data = w.template.media['character']
        saved = tuple(frames('character',data))
        w.set_mode(0)
        with patch.object(Crop,'exec',return_value=1):
            w.choose_media('character',saved,editing=True)
        self.assertEqual(w.template.media['character'],data)
        def adjust(crop):
            crop.controls['light'].setValue(50)
            return 1
        with patch.object(Crop,'exec',adjust):
            w.choose_media('character',saved,editing=True)
        self.settle()
        self.assertNotEqual(data,w.template.media['character'])
        self.assertEqual(w.template.media['character'][5],len(saved))
        self.assertEqual(w.profile.style.flags & 48,0)
        w.undo()
        self.assertEqual(w.template.media['character'],data)

    def test_local_original_roundtrip_and_private_export(self):
        from zipfile import ZipFile
        from studio_media import load_media
        w = self.window
        path = self.player.parent/'detail.png'
        image = Image.new('RGB',(960,510),'navy')
        for x in range(0,960,4):
            image.paste('yellow',(x,0,x+1,510))
        image.save(path)
        original = path.read_bytes()
        def adjust(c):
            self.assertFalse(c.dithering)
            c.controls['zoom'].setValue(210)
            c.controls['x'].setValue(25)
            c.turn(90)
            c.set_framing('blur')
            return 1
        with patch.object(Crop,'exec',adjust):
            w.choose_media('home',path)
        private = w.store.save(w.template)
        source = w.template.originals['photo']
        self.assertEqual(source.data,original)
        path.unlink()
        w.load(w.store.load(w.template.name))
        self.assertEqual(w.template.originals['photo'],source)
        self.assertEqual(Template.load(private).originals,{})
        with ZipFile(private) as z:
            self.assertFalse(any(z.read(k)==original for k in z.namelist()))
        def reedit(c):
            self.assertTrue(c.unmodified())
            self.assertEqual(c.original.size,(960,510))
            self.assertEqual((c.rotation,c.values['zoom'],c.values['x']),(90,210,25))
            self.assertEqual(c.framing.currentData(),'blur')
            c.controls['zoom'].setValue(335)
            from io import BytesIO
            expected,_ = load_media(BytesIO(original),'home',color=True,**c.options())
            self.assertEqual(expected[0],c.encoded_photo())
            return 1
        with patch.object(Crop,'exec',reedit):
            w.choose_media('photo',image,editing=True)
        self.assertTrue(w.dirty)
        self.assertEqual(w.template.originals['photo'].settings['values']['zoom'],335)
        w.undo()
        self.assertFalse(w.dirty)
        self.assertEqual(w.template.originals['photo'],source)
        w.discard_media('photo')
        self.assertNotIn('photo',w.template.originals)
        w.store.save(w.template)
        self.assertFalse(list(w.store.originals.glob('*.bsisrc')))

    def test_reopen_frozen_frame_preserves_motion_and_source(self):
        w = self.window
        gif = self.player.parent/'capture.gif'
        Image.new('RGB',(480,270),'red').save(gif,save_all=True,duration=200,
                         append_images=[Image.new('RGB',(480,270),'lime')])
        def freeze(c):
            c.future.result(timeout=5)
            c.ready()
            c.seek.setValue(2)
            c.as_photo.click()
            return 1
        with patch.object(Crop,'exec',freeze):
            w.choose_media('home',gif)
        w.store.save(w.template)
        gif.unlink()
        w.load(w.store.load(w.template.name))
        self.assertEqual(frames('photo',w.template.media['photo'])[0].getpixel((0,0)),(0,255,0))
        def resume(c):
            c.future.result(timeout=5)
            c.ready()
            self.assertTrue(c.unmodified())
            self.assertFalse(c.motion)
            self.assertEqual(c.seek.value(),2)
            c.as_photo.click()
            self.assertTrue(c.motion)
            return 1
        with patch.object(Crop,'exec',resume):
            w.choose_media('photo',frames('photo',w.template.media['photo'])[0],editing=True)
        self.settle()
        self.assertEqual(w.template.media['home'][5:7],bytes([2,4]))
        self.assertEqual(frames('home',w.template.media['home'])[0].getpixel((0,0)),(255,0,0))

    def test_economy_to_native_uses_original_and_preserves_film_edits(self):
        from studio_media import load_media
        from studio_template import encode_bsm
        from io import BytesIO
        w = self.window
        gif = self.player.parent/'file.gif'
        frames_in = [Image.new('RGB',(640,340),color) for color in ('red','blue','lime')]
        for pic in frames_in:
            pic.paste('yellow',(103,30,137,311))
        frames_in[0].save(gif,save_all=True,duration=200,append_images=frames_in[1:])
        raw = gif.read_bytes()
        def ready(c):
            c.future.result(timeout=5)
            c.ready()
            c.stop()
        def small(c):
            ready(c)
            c.show()
            self.app.processEvents()
            self.assertTrue(c.quality.parent().rect().contains(c.quality.geometry()))
            self.assertFalse(c.economy)
            c.scale.click()
            c.refresh()
            self.assertEqual(c.preview.pixmap().size().width(),320)
            c.set_quality(True)
            self.assertEqual(c.display_pixels().size,(160,85))
            return 1
        with patch.object(Crop,'exec',small):
            w.choose_media('home',gif)
        self.settle()
        gif.unlink()
        self.assertEqual(w.template.media['home'][6],3)
        def reorder(f):
            f.start.setValue(2)
            f.reverse.click()
            f.mirror.click()
            return 1
        with patch.object(Film,'exec',reorder):
            w.edit_frames('home')
        w.store.save(w.template)
        w.load(w.store.load(w.template.name))
        def restore(c):
            ready(c)
            self.assertTrue(c.economy)
            self.assertTrue(c.unmodified())
            self.assertEqual(c.indices,[2,1])
            self.assertEqual(c.original.size,(640,340))
            self.assertEqual(c.display_pixels().tobytes(),frames('home',w.template.media['home'])[0].tobytes())
            c.set_quality(False)
            return 1
        with patch.object(Crop,'exec',restore):
            w.choose_media('home',tuple(frames('home',w.template.media['home'])),editing=True)
        self.settle()
        native = encode_bsm('home',*load_media(BytesIO(raw),'home',100,50,50,False,motion=True))
        self.assertEqual(w.template.media['home'],edit(native,'home',[2,1],True))
        self.assertEqual(w.template.media['home'][6],4)
        w.set_devices([self.device])
        for version,mode in [('1.8.1-dev',4),('1.8.0',3),('1.7.5',0),('',0)]:
            with patch('studio.detected',return_value=version),patch.object(w,'confirm',return_value=True) as prompt:
                w.install()
                self.settle()
                self.assertEqual('цветные копии' in prompt.call_args.args[1],mode==3)
            self.assertEqual(Template.from_player(self.player).media['home'][6],mode)
            self.assertEqual(w.template.media['home'][6],4)
            self.assertFalse(any(p.suffix=='.bsisrc' for p in self.player.rglob('*')))
            w.restore()
            self.settle()

    def test_animated_install_compatibility_and_undo(self):
        from studio_template import encode_bsm
        from media import MOTION_SIZES, RGB_MOTION
        from studio_image import pack_rgb565
        w = self.window
        for slot,size in MOTION_SIZES.items():
            items = [pack_rgb565(Image.new('RGB',size,color)) for color in ('red','blue')]
            w.apply_media(slot,encode_bsm(slot,items,RGB_MOTION))
        w.set_devices([self.device])
        original = w.template.media.copy()
        for version in ('1.7.5','','1.8.0-dev','1.8.0'):
            compatible = version in ('','1.7.5')
            with patch('studio.detected',return_value=version),patch.object(w,'confirm',return_value=True) as confirm:
                w.install()
                self.settle()
                self.assertEqual('в оттенках серого' in confirm.call_args.args[1],compatible)
            installed = Template.from_player(self.player)
            for slot in MOTION_SIZES:
                self.assertEqual(installed.media[slot][6],int(slot=='character') if compatible else RGB_MOTION)
                self.assertEqual(installed.media[slot][5],2)
            self.assertEqual(w.template.media,original)
            w.restore()
            self.settle()
            self.assertFalse((self.player/MEDIA['home']).exists())
        w.apply_media('photo',b'\0'*108800)
        (self.player/'BSI').mkdir(exist_ok=True)
        previous = encode_bsm('home',[b'B'*6800])
        (self.player/MEDIA['home']).write_bytes(previous)
        with patch('studio.detected',return_value='1.8.0'):
            w.install()
            self.settle()
        self.assertEqual((self.player/MEDIA['home']).read_bytes(),previous)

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

    def test_native_stills_and_comparison(self):
        w = self.window
        path = self.player.parent/'photo.png'
        Image.new('RGB',(480,280),'red').save(path)
        with patch.object(Crop,'exec',return_value=1):
            for page,slot,n in [('boot','splash',320*170),('player','character',92*92)]:
                w.navigate(page)
                w.drop_media([str(path)])
                self.assertEqual(len(w.template.media[slot]),8+2*n)
                self.assertEqual(w.template.media[slot][5:8],bytes([1,2,0]))
                self.assertEqual(frames(slot,w.template.media[slot])[0].getpixel((4,4)),(255,0,0))
        w.store.save(w.template)
        self.assertEqual(w.store.load(w.template.name).media,w.template.media)
        self.assertEqual(w.store.load(w.template.name).originals,w.template.originals)
        after = w.canvas.screen.toImage()
        w.compare_view(True)
        self.assertNotEqual(w.canvas.screen.toImage(),after)
        w.compare_view(False)
        self.assertEqual(w.canvas.screen.toImage(),after)
        w.native_view()
        self.assertEqual(w.canvas.viewport().width(),320)
        with patch('studio.QFileDialog.getSaveFileName',return_value=(str(path),'PNG')):
            w.capture()
        with Image.open(path) as pic:
            self.assertEqual(pic.size,(320,170))
            self.assertEqual(pic.getpixel((52,60)),(255,0,0))

    def test_device_music_and_high_resolution_cache(self):
        from studio_tracks import jpeg
        from io import BytesIO
        import wave
        from studio_tracks import open_track, set_front
        w = self.window
        song = self.player/'track.wav'
        with wave.open(str(song),'wb') as sound:
            sound.setparams((1,2,44100,0,'NONE','NONE'))
            sound.writeframes(bytes(88200))
        cover = jpeg(Image.linear_gradient('L').resize((780,600)).convert('RGB'))
        with Image.open(BytesIO(cover)) as front:
            self.assertEqual(front.size,(560,560))
        set_front(open_track(song),cover)
        original = song.read_bytes()
        w.autoload = False
        w.set_devices([self.device])
        w.navigate('music')
        m = w._music
        def finish():
            for _ in range(250):
                if not m.busy:
                    return
                QTest.qWait(20)
            self.fail('Music job timed out')
        with patch('studio_art.verify_device',return_value=self.device):
            m.scan_player()
            finish()
            self.assertEqual(m.paths,[song])
            self.assertEqual(w.track_art.size,(112,112))
            m.cache(None,self.device)
            finish()
        record, = (self.player/'GILB/ART2').rglob('*.BIN')
        self.assertEqual(record.stat().st_size,31744)
        self.assertEqual(record.read_bytes()[:4],b'BSA2')
        self.assertEqual(w.track_art.tobytes(),Image.frombytes('RGB',(112,112),
                         record.read_bytes()[6656:],'raw','BGR;16').tobytes())
        w.profile.settings['embedded_art'] = 'off'
        self.assertIsNone(w.art())
        w.profile.settings['embedded_art'] = 'on'
        self.assertIs(w.art(),w.track_art)
        self.assertEqual(song.read_bytes(),original)
        m.quality(False)
        self.assertEqual(w.track_art.size,(56,56))
        from studio_tracks import cache_item
        self.assertEqual(w.track_art.tobytes(),Image.frombytes('RGB',(56,56),
                         cache_item(cover)[1][28:],'raw','BGR;16').tobytes())

    def test_pending_cover_is_protected(self):
        from studio_art import _cover, _Inspector
        w = self.window
        w.navigate('music')
        m = w._music
        m.paths = [self.player/'first.wav', self.player/'second.wav']
        m.index = 0
        m._preview(_cover(Image.new('RGB',(50,50),'red'),True))
        panel = w.inspector.findChild(_Inspector)
        w.confirm = lambda *a:False
        panel.tracks.setCurrentRow(1)
        m.populate([])
        self.assertFalse(panel.cache.isEnabled())
        self.assertEqual(panel.tracks.currentRow(),0)
        self.assertEqual(m.track.name,'first.wav')
        self.assertTrue(m.prepared)
        self.assertFalse(w.close())
        w.confirm = lambda *a:True

    def test_arrow_keys_move_selected_layer_and_respect_bounds(self):
        w = self.window
        w.navigate('layers')
        w.orient(True)
        w.element(next(i for i,e in enumerate(w.profile.layout.screens['idle']) if e.kind == 'recent'))
        start = w.active.nums[:2]
        QTest.keyClick(w.canvas, Qt.Key.Key_Right)
        QTest.keyClick(w.canvas, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(w.active.nums[:2], [start[0]+1, start[1]+10])
        w.undo()
        w.undo()
        self.assertEqual(w.active.nums[:2], start)
        self.assertFalse(w.dirty)
        w.nudge(1000, 1000)
        self.assertEqual(w.active.nums[:2], [138, 288])
        w.undo()
        w.nudge(0, 0)
        self.assertTrue(w.redo_stack)

    def test_device_orientation_is_independent_of_preview(self):
        from studio_theme import MOTION
        w = self.window
        (self.player / MOTION).parent.mkdir()
        (self.player / MOTION).write_bytes(b'portrait=on\npalette=off\nlanguage=ru\n')
        with patch('studio.detected', return_value='1.7.4-dev'):
            w.set_devices([self.device])
            self.settle()
        self.assertIn('1.7.4-dev', w.capacity.text())
        self.assertTrue(w.profile.portrait)
        self.assertEqual(w.canvas.panel_size, (170, 320))
        w.orient(False)
        self.assertFalse(w.dirty)
        self.assertIn(b'portrait=on', w.template.files(self.player)[MOTION])
        self.assertEqual(w.profile.settings['palette'], 'off')
        w.set_devices([])
        self.assertNotIn('1.7.4-dev', w.capacity.text())

    def test_clean_after_undo_and_save(self):
        w = self.window
        w.change(lambda: w.profile.settings.update(palette='on'))
        self.assertTrue(w.dirty)
        w.undo()
        self.assertFalse(w.dirty)
        w.redo()
        w.save('Цвета')
        self.settle()
        w.change(lambda: w.profile.settings.update(palette='off'))
        w.orient(True)
        w.undo()
        self.assertTrue(w.profile.portrait)
        self.assertFalse(w.dirty)
        w.redo()
        self.assertTrue(w.dirty)

    def test_palette_sample_is_preview_only(self):
        w = self.window
        w.navigate('palette')
        w.change(lambda: w.profile.settings.update(palette='on'), True)
        before = w.template.files(self.player)
        sample = self.player.parent/'sample.png'
        Image.new('RGB', (120, 110), 'red').save(sample)
        with patch('studio.QFileDialog.getOpenFileName', return_value=(str(sample), 'PNG')):
            w.choose_sample()
        from studio_preview import live_colors
        from studio_theme import rgb565
        self.assertEqual(rgb565(live_colors(w.profile, w.art())['accent']), 0xfc30)
        self.assertEqual(w.template.files(self.player), before)
        w.preview_art(False)
        self.assertEqual(live_colors(w.profile, w.art()), w.profile.colors)
        w.clear_sample()
        self.assertIsNone(w.sample_art)

    def test_compact_device_and_orientation_control(self):
        from studio_ui import Combo
        w = self.window
        w.resize(1000, 546)
        w.navigate('controls')
        self.app.processEvents()
        selector = next(c for c in w.inspector.findChildren(Combo) if c.accessibleName() == 'Ориентация')
        selector.setCurrentIndex(2)
        selector.activated.emit(2)
        self.app.processEvents()
        self.assertTrue(w.profile.portrait)
        self.assertEqual(w.profile.settings['portrait'], 'on')
        self.assertTrue(w.dirty)
        self.assertTrue(w.rect().contains(w.connect_button.mapTo(w, w.connect_button.rect().bottomRight())))
        self.assertTrue(w.navigation.viewport().rect().contains(
            w.nav['controls'].mapTo(w.navigation.viewport(), w.nav['controls'].rect().center())))


if __name__ == '__main__':
    unittest.main()
