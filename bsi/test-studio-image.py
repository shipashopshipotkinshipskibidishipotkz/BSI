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
    def test_motion_dimensions_limits_and_incomplete_data(self):
        from media import SLOTS, MOTION_SIZES, RGB_MOTION, frame_size
        from studio_template import decode_bsm, encode_bsm
        from studio_media import compatible_animation
        for key,(w,h) in MOTION_SIZES.items():
            limit = SLOTS[key][4]
            stride = frame_size(key,RGB_MOTION,limit)
            self.assertEqual(stride,w*h*2)
            data = encode_bsm(key,[b'\xe0\x07'*(w*h)]*limit,RGB_MOTION)
            self.assertEqual(len(data),8+stride*limit)
            with self.assertRaises(ValueError):
                frame_size(key,RGB_MOTION,limit+1)
            for bad in (data[:-1],data+b'x',data[:6]+b'\x04'+data[7:]):
                with self.assertRaises(ValueError):
                    decode_bsm(key,bad)
            legacy = encode_bsm(key,[b'\x12'*(SLOTS[key][2][0]*SLOTS[key][2][1]//2)])
            self.assertEqual(compatible_animation(key,legacy),legacy)

    def test_native_full_resolution_limits_and_details(self):
        from media import RGB_FULL, RGB_MOTION, frame_size
        from studio_template import BOUNDS, MEDIA, encode_bsm, decode_bsm
        from studio_media import compatible_animation
        fine = Image.new('RGB',PANEL,'black')
        for x in range(0,320,2):
            fine.paste('white',(x,0,x+1,170))
        for slot,limit in [('home',120),('splash',28)]:
            items,mode = load_media((fine,fine),slot,100,50,50,False,motion=True)
            self.assertEqual(mode,RGB_FULL)
            self.assertEqual(unpack(items[0],slot,mode).tobytes(),fine.tobytes())
            self.assertEqual(frame_size(slot,mode,limit),108800)
            self.assertEqual(BOUNDS[MEDIA[slot]],8+108800*limit)
            data = encode_bsm(slot,items,mode)
            small = encode_bsm(slot,*load_media((fine,fine),slot,100,50,50,False,motion=True,economy=True))
            self.assertEqual(small[6],RGB_MOTION)
            self.assertEqual(len(small),8+27200*2)
            self.assertEqual(compatible_animation(slot,data,color=True),small)
            gray = compatible_animation(slot,data)
            self.assertEqual(gray[6],0)
            self.assertEqual(len(gray),8+6800*2)
            for bad in (data[:-1], data+b'x', data[:5]+bytes([limit+1])+data[6:]):
                with self.assertRaises(ValueError):
                    decode_bsm(slot,bad)
        with self.assertRaises(ValueError):
            frame_size('character',RGB_FULL,2)

    def test_16_bit_and_profiled_photos(self):
        from PIL import ImageCms
        from studio_image import source_pixels
        gray = Image.new('I;16',(3,1))
        gray.putdata([0,32896,65535])
        self.assertEqual(list(source_pixels(gray).getdata()),[0,128,255])
        original = Image.new('RGBA',(72,65),(100,220,56,85))
        original.info['icc_profile'] = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        converted = source_pixels(original)
        self.assertEqual(converted.tobytes(),original.tobytes())
        self.assertNotIn('icc_profile',converted.info)
        original.info['icc_profile'] = b'bad profile'
        self.assertEqual(source_pixels(original).tobytes(),original.tobytes())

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
            self.assertEqual(dialog.slot,'photo' if slot=='home' else slot)
            dialog.turn(90)
            dialog.set_framing('blur')
            dialog.controls['zoom'].setValue(120)
            dialog.controls['contrast'].setValue(135)
            dialog.controls['sharpness'].setValue(65)
            dialog.controls['x'].setValue(24)
            dialog.toggle_dither(True)
            name = 'home' if dialog.slot=='photo' else slot
            frames,native = load_media(self.image,name,color=dialog.slot=='photo' or dialog.rgb_still,**dialog.options())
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
        dialog.future.result(timeout=5)
        dialog.ready()
        dialog.stop()
        dialog.seek.setValue(2)
        self.assertEqual(dialog.display_pixels().tobytes(),unpack(frames[1],'home',native).tobytes())
        dialog.as_photo.click()
        self.assertEqual(dialog.slot,'photo')
        self.assertEqual(dialog.display_pixels().getpixel((42,16)),(0,0,255))
        self.assertEqual(len(dialog.encoded_photo()),108800)
        dialog.close()

    def test_motion_preview_and_export_in_both_orientations(self):
        from studio_crop import Crop
        from media import RGB_MOTION, RGB_FULL
        from studio_template import encode_bsm
        from studio_frames import edit
        img = Image.new('RGB',(84,128),'red')
        img.paste('blue',(30,0,84,100))
        gif = self.folder/'two.gif'
        img.save(gif,save_all=True,append_images=[Image.new('RGB',img.size,'lime')],duration=220)
        for slot in ('home','character','splash'):
            self.win.orient(slot!='character')
            dialog = Crop(self.win,gif,slot)
            dialog.future.result(timeout=5)
            dialog.ready()
            dialog.stop()
            dialog.turn(90)
            dialog.set_framing('blur')
            dialog.controls['zoom'].setValue(122)
            dialog.controls['contrast'].setValue(90)
            items,mode = load_media(gif,slot,**dialog.options())
            self.assertEqual(mode,RGB_MOTION if slot=='character' else RGB_FULL)
            self.assertEqual(len(items),len(dialog.indices))
            for n,raw in enumerate(items,1):
                dialog.seek.setValue(n)
                self.assertEqual(dialog.display_pixels().tobytes(),unpack(raw,slot,mode).tobytes())
            encoded = encode_bsm(slot,items,mode)
            order = range(len(items))
            from studio_scene import frames
            flipped = edit(encoded,slot,order,True)
            self.assertEqual(frames(slot,flipped)[0].tobytes(),
                             frames(slot,encoded)[0].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())
            self.assertEqual(edit(flipped,slot,order,True),encoded)
            dialog.close()

    def test_short_webp_and_animation_without_source(self):
        from studio_crop import Crop
        from studio_template import encode_bsm
        from studio_scene import frames
        for extension in ['gif','webp']:
            path = self.folder/('short.'+extension)
            Image.new('RGB',(90,140),'red').save(path,save_all=True,duration=30,lossless=True,
                          append_images=[Image.new('RGB',(90,140),'blue')])
            dlg = Crop(self.win,path,'home')
            dlg.future.result(timeout=5)
            dlg.ready()
            dlg.stop()
            self.assertEqual(dlg.indices,[0,1])
            data = encode_bsm('home',*load_media(path,'home',**dlg.options()))
            dlg.reject()
            path.unlink()
            saved = tuple(frames('home',data))
            crop = Crop(self.win,saved,'home')
            crop.stop()
            self.assertTrue(crop.unmodified())
            self.assertEqual(encode_bsm('home',*load_media(saved,'home',**crop.options())),data)
            crop.dim.click()
            self.assertEqual(crop.values['light'],60)
            darker = encode_bsm('home',*load_media(saved,'home',**crop.options()))
            self.assertNotEqual(data,darker)
            crop.dim.click()
            self.assertTrue(crop.unmodified())
            crop.seek.setValue(2)
            crop.as_photo.click()
            self.assertEqual(crop.display_pixels().getpixel((34,15)),(0,0,255))
            crop.reject()


if __name__ == '__main__':
    unittest.main()
