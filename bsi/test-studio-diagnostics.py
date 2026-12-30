"""BSI log parser tests. No player, Windows APIs or Qt are required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio_device import Device
from studio_diagnostics import MAX_EVENTS, MAX_SESSIONS, PROBLEMS, from_player, load_log, parse_log


START = b"""0.160 keys: at power-on the ladder read 1023..1023
0.160 lib: library data on Internal: no SD card
0.160 log flush (boot)
"""
IN = b"""0.161 sd: card in: 193M HC 4b FAT32, serial 22906bb8
0.400 lib: library data on the SD card
"""
OUT = b"""8.709 sd: card removed: playback stopped
8.709 lib: library data on Internal: no SD card
8.709 ui: toast Lists on Internal: no SD card
"""
BACK = b"""9.300 sd: card in: 193M HC 4b FAT32, serial 22906bb8
9.300 lib: library data on the SD card
"""
WRITE = b"""9.201 sd: write -33, lost 1, try RO
9.201 sd: card in: 193M HC 4b FAT32, serial 22906bb8
9.201 lib: library data on Internal: the SD card is read-only
9.201 ui: toast Lists on Internal: SD read-only
"""


class LogTests(unittest.TestCase):
    def test_normal_boot_and_no_card(self):
        boot, = parse_log(START)
        self.assertEqual(boot.state, 'absent')
        session, = parse_log(START+IN)
        self.assertEqual(session.state, 'present')
        self.assertFalse(session.kinds & PROBLEMS)
        self.assertEqual([x.kind for x in session.events], ['in', 'lists'])
        self.assertIn('22906bb8', session.events[0].raw)
        self.assertNotIn('22906bb8', session.report())

    def test_recover_write_with_and_without_toast(self):
        session, = parse_log(START+IN+WRITE+b'10.123 queue: saved 24 tracks, track 2 (0)\n')
        self.assertEqual(session.state, 'ro')
        self.assertEqual([x.kind for x in session.events], ['in','lists','write','ro','lists_ro','saved'])
        self.assertIn('-33', session.report())
        self.assertIn('Трек 2 из 24', session.report())
        short, = parse_log(START+IN+WRITE.split(b'9.201 lib:')[0])
        self.assertEqual(short.state, 'ro')
        failed, = parse_log(START+IN+WRITE.splitlines()[0]+b'\n9.220 sd: card removed\n')
        self.assertEqual(failed.state, 'missing')

    def test_link_failure_and_hotplug_have_distinct_causes(self):
        gone, = parse_log(START+IN+OUT)
        self.assertEqual(gone.state, 'missing')
        self.assertIn('остановлено', gone.report())
        hotplug, = parse_log(START+IN+OUT+BACK)
        stuck, = parse_log(START+IN+b'8.690 sd: CMD13 and read failed\n'+OUT+BACK)
        self.assertNotIn('link', hotplug.kinds)
        self.assertIn('link', stuck.kinds)
        self.assertEqual(stuck.state, 'present')
        self.assertNotEqual(stuck.conclusion(), hotplug.conclusion())
        self.assertEqual(sum(e.kind == 'lost' for e in stuck.events), 1)

    def test_previous_firmware_and_mount_errors(self):
        for line, kind in [
                ('sd: card failed: playback stopped (1 blocks lost)', 'write'),
                ('sd: the card stopped answering (pulled)', 'link'),
                ('sd: card in: init -7, serial 0', 'mount'),
                ('sd: card in: 193M HC 4b no fs, serial 0', 'mount'),
                ('sd: card in: 193M HC 4b rd err, serial 0', 'mount'),
                ('ui: toast Lists on Internal: no SD card', 'lost')]:
            with self.subTest(line=line):
                entry, = parse_log(START+('2.321 '+line).encode())
                self.assertEqual(entry.state, 'missing')
                self.assertIn(kind, entry.kinds)

    def test_export_contains_only_known_text(self):
        private = 'Моя песня.mp3'
        extra = ('1.001 audio: cannot open /SD/Private/'+private+'\n'
                 '1.002 queue: /Internal/Private/QUEUE.BIN not usable\n'
                 '1.003 queue: saved 24 tracks, track 2 (-3)\n'
                 '1.004 clock: 2026-12-27 00:49:22\n'
                 '1.005 queue: 23 tracks restored (1 gone), track 3 at 520 ms, Private, 25 ms\n'
                 '1.006 sd: card in: 193M HC 4b exFAT, serial deadbeef\n')
        session, = parse_log(START+IN+extra.encode()+b'1.007 invalid \xff bytes')
        result = session.report()
        self.assertIn('audio', session.kinds)
        self.assertIn('Код -3', result)
        self.assertIn('Пропущено — 1', result)
        for word in ('Private',private,'22906bb8','deadbeef','/Internal','2026-12-27','/SD/'):
            self.assertNotIn(word, result)

    def test_queue_mismatch_usb_and_selection(self):
        session, = parse_log(START+IN+b'1.000 queue: saved SD card unavailable\n'
                              b'2.000 ui: queue: play 21: 0\n'
                              b'3.000 ui: queue: play 42: -3\n'
                              b'4.000 queue: 2 tracks gone after the USB session, 22 left\n')
        self.assertIn('исходная', session.conclusion()[0])
        self.assertEqual(session.state, 'present')
        self.assertIn('Код -3', session.report())
        self.assertIn('осталось 22', session.report())
        self.assertNotIn('Код 0', session.report())

    def test_usb_queue_and_changed_sources_are_not_card_loss(self):
        for line, kind, expected in [
                ('USB check deferred, storage unavailable', 'deferred', 'Проверка очереди после USB отложена'),
                ('SD changed during USB', 'mismatch', 'Активная очередь сброшена'),
                ('index changed or unavailable', 'index', 'Индекс библиотеки'),
                ('playlist changed or unavailable', 'playlist', 'Плейлист очереди')]:
            with self.subTest(line=line):
                session, = parse_log(START+IN+('2.015 queue: '+line+'\n').encode())
                self.assertEqual(session.state, 'present')
                self.assertEqual(session.kinds & PROBLEMS, {kind})
                self.assertIn(expected, session.report())
                self.assertNotIn(line, session.report())
                self.assertNotIn('Сбоев microSD', session.conclusion()[0])

    def test_sessions_and_limits(self):
        newest, older = parse_log(b'\xef\xbb\xbf'+START+IN+WRITE+START+IN)
        self.assertEqual(newest.state, 'present')
        self.assertEqual(older.state, 'ro')
        self.assertNotIn('ошибка записи', newest.report().lower())
        self.assertEqual(len(parse_log((START+IN)*(MAX_SESSIONS+2))), MAX_SESSIONS)
        many, = parse_log(IN+b'2.123 sd: card removed\n'*(MAX_EVENTS+1))
        self.assertEqual(len(many.events), MAX_EVENTS)
        self.assertTrue(many.omitted)
        self.assertIn('недоступна', many.report())
        with self.assertRaises(ValueError):
            parse_log(b'not a log')
        with TemporaryDirectory() as tmp, patch('studio_diagnostics.MAX_BYTES', len(IN)+1):
            path = Path(tmp)/'copy.log'
            path.write_bytes(START+IN)
            session, = load_log(path)
            self.assertTrue(session.omitted)
            self.assertEqual(session.state, 'present')

    def test_device_is_verified_before_and_after_read(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = Device(root, 'TEST', 'port-1', 1<<25, 1<<28, 'BSI ECHO MINI')
            with patch('studio_diagnostics.verify_device', return_value=device):
                with self.assertRaises(ValueError):
                    from_player(device)
                (root/'ECHOLOG.TXT').write_bytes(START+IN)
                self.assertEqual(from_player(device)[0].state,'present')
            with patch('studio_diagnostics.verify_device', side_effect=[device, OSError('changed')]):
                with self.assertRaises(OSError):
                    from_player(device)
            self.assertEqual((root/'ECHOLOG.TXT').read_bytes(), START+IN)
            self.assertEqual(len(list(root.iterdir())), 1)


    def test_boot_update_and_dma_boundaries(self):
        newest, previous = parse_log(
            b'12.004 update: install 0\n12.105 update: retire 0\n' + START +
            b'1.700 BSI firmware 1.7.4-dev\n1.860 display: dma trial (marker set; cleared after 5 s of frames)\n'
            b'2.115 queue: 571 tracks restored (0 gone), track 54 at 19504 ms, shuffle, 15 ms\n'
            b'2.628 audio: output on, 8 blocks ready, B at 96 MHz\n'
            b'2.638 ovl: ov_art 10184 B 5.1 ms\n2.664 ovl: ov_stage 9896 B 5.6 ms\n')
        self.assertEqual(newest.firmware, '1.7.4-dev')
        self.assertEqual(newest.queue, '54 из 571')
        self.assertIn('0:19', newest.report())
        self.assertIn('тест начат', newest.display)
        self.assertTrue(newest.output)
        self.assertEqual((newest.art_loads, newest.stage_loads), (1, 1))
        self.assertNotIn('Прошивка записана', newest.report())
        self.assertIn('Прошивка записана', previous.report())
        newest.process('6.950', 'display: the dma path ran 5 s (20 bands): trial marker cleared')
        self.assertIn('пройден', newest.display)

    def test_failures_and_report_privacy(self):
        session, = parse_log(START + b'1.700 BSI firmware private-song.flac\n'
                              b'2.400 display: dma refused: secret-path\n'
                              b'3.400 player: seek to 7000 ms failed (-3)\n'
                              b'3.500 audio: underrun (1 in all), input 0 B buffered\n'
                              b'3.900 update: install -6\n')
        self.assertEqual(session.kinds & PROBLEMS, {'display','seek','underrun','update'})
        self.assertNotIn('private', session.report())
        self.assertNotIn('secret', session.report())
        self.assertIn('Ошибка обновления', session.report())
        self.assertIn('Код -3', session.report())


if __name__ == '__main__':
    unittest.main()
