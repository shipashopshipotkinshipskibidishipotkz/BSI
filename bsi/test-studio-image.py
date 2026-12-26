"""Verify native photo quality, animation conversion and the shared crop editor offline."""
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image, ImageStat
from studio_image import PANEL, compose, pack_rgb565
from studio_media import load_media, unpack


class PhotoTest(unittest.TestCase):
    def test_exact_native_rgb565_roundtrip(self):
        # A saved background can be opened in Правка without accumulating conversion loss.
        data = bytes((i*37+i//256) & 255 for i in range(108800))
        original = unpack(data,'home',False)
        self.assertEqual(pack_rgb565(compose(original,PANEL),False),data)
        colors = Image.new('RGB',(3,1))
        colors.putdata([(255,0,0),(0,255,0),(0,0,255)])
        self.assertEqual(pack_rgb565(colors),b'\x00\xf8\xe0\x07\x1f\x00')

    def test_dither_improves_flat_gradient_intervals(self):
        im = Image.new('RGB',PANEL,(101,102,103))
        def error(dither):
            packed = pack_rgb565(im,dither)
            actual = ImageStat.Stat(unpack(packed,'home',False)).mean
            return sum(abs(a-b) for a,b in zip(actual,im.getpixel((0,0))))
        self.assertLess(error(True),error(False)/2)
        self.assertEqual(pack_rgb565(im),pack_rgb565(im))

    def test_detail_and_aspect(self):
        im = Image.new('RGB',PANEL,'black')
        for x in range(0,320,2):
            im.paste('white',(x,0,x+1,170))
        data = pack_rgb565(compose(im,PANEL))
        self.assertEqual(unpack(data,'home',False).tobytes(),im.tobytes())
        # A 2:1 frame contained in a square must occupy the middle half, never stretch.
        pic = Image.new('RGB',(600,300),'red')
        fitted = compose(pic,(100,100),contain=True)
        self.assertEqual(fitted.getpixel((50,24)),(12,12,12))
        self.assertEqual(fitted.getpixel((50,25)),(255,0,0))
        blurred = compose(pic,(100,100),contain=True,blur=True)
        self.assertGreater(blurred.getpixel((50,24))[0],80)
        self.assertEqual(blurred.getpixel((50,25)),(255,0,0))

    def test_rotation_and_exif(self):
        im = Image.new('RGB',(300,600),'white')
        im.paste('red',(0,0,300,300))
        exif = Image.Exif()
        exif[274] = 6
        buf = BytesIO()
        im.save(buf,'PNG',exif=exif)
        with Image.open(buf) as src:
            expected = compose(im,(100,100),rotation=90,center=(1,0))
            actual = compose(src,(100,100),center=(1,0))
        self.assertEqual(actual.tobytes(),expected.tobytes())
        self.assertEqual(actual.getpixel((50,50)),(255,0,0))


@unittest.skipUnless(os.name=='nt','Windows Studio UI')
class EditorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from studio import Studio
        from studio_template import Store
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.win = Studio(False, Store(self.folder/'Store'))
        self.image = self.folder/'Original.png'
        Image.linear_gradient('L').resize((900,460)).convert('RGB').save(self.image)

    def tearDown(self):
        self.win.dirty = False
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def test_replace_defaults_to_color_and_can_edit_without_original(self):
        from studio_crop import Crop
        with patch.object(Crop,'exec',return_value=1):
            self.win.choose_media('home',self.image)
            self.assertTrue(self.win.profile.style.flags & 8)
            data = self.win.template.media['photo']
            self.assertEqual(len(data),108800)
            self.image.unlink()
            self.win.choose_media('photo',unpack(data,'home',False))
            self.assertEqual(self.win.template.media['photo'],data)

    def test_preview_matches_actual_bytes(self):
        from studio_crop import Crop
        for slot in ('photo','home','splash','character'):
            dialog = Crop(self.win,self.image,slot)
            dialog.set_mode(slot)
            dialog.turn(90)
            dialog.set_framing('blur')
            dialog.controls['zoom'].setValue(120)
            dialog.controls['contrast'].setValue(135)
            dialog.controls['sharpness'].setValue(65)
            dialog.controls['x'].setValue(24)
            dialog.toggle_dither(True)
            name = 'home' if slot=='photo' else slot
            frames,native = load_media(self.image,name,color=slot=='photo' or dialog.rgb_still,**dialog.options())
            self.assertEqual(dialog.display_pixels().tobytes(),unpack(frames[0],name,native).tobytes(),slot)
            dialog.close()

    def test_cover_from_audio_and_animated_home(self):
        from studio_crop import Crop
        buf = BytesIO(self.image.read_bytes())
        dialog = Crop(self.win,buf,'cover')
        dialog.controls['saturation'].setValue(0)
        cover = dialog.preview_image(560)
        self.assertEqual(cover.size,(560,560))
        self.assertEqual(cover.mode,'RGB')
        dialog.close()
        gif = self.folder/'motion.gif'
        Image.new('RGB',(240,240),'red').save(gif,save_all=True,
                append_images=[Image.new('RGB',(240,240),'blue')],duration=[20,400])
        dialog = Crop(self.win,gif,'photo')
        self.assertEqual(dialog.slot,'home')
        frames,native = load_media(gif,'home',**dialog.options())
        self.assertEqual(dialog.display_pixels().tobytes(),unpack(frames[0],'home',native).tobytes())
        self.assertEqual(len(frames),2)
        dialog.set_mode('photo')
        self.assertEqual(len(dialog.encoded_photo()),108800)
        dialog.close()


if __name__ == '__main__':
    unittest.main()
