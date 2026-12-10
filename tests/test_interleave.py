import json
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from prismlamp.__main__ import main
from prismlamp.bands import scan
from prismlamp.bands.interleave import Reader, decode
from prismlamp.diagnostics import STOCK, gallery
from prismlamp.filters import transmit
from prismlamp.store import RequestError
from support import EXAMPLES, SlideCase, on_disk

INTERLEAVE_CELLS = [
    {'slot': 2, 'front': 'C', 'rear': 'M', 'witness': [[7, 10], [4, 7], [10, 13]]},
    {'slot': 0, 'front': 'W', 'rear': 'W', 'witness': [[19, 22], [13, 16], [16, 19]]},
    {'slot': 3, 'front': 'M', 'rear': 'Y', 'witness': [[27, 30], [30, 33], [24, 27]]},
    {'slot': 1, 'front': 'Y', 'rear': 'C', 'witness': [[36, 39], [39, 42], [33, 36]]},
]


def channel_records(raw, channel):
    return sorted(re.findall(rb'%c[0-9WCMY]+;' % channel, raw))


class TestInterleaveReader(unittest.TestCase):
    def test_whole_tape_and_every_slice_pair_identically(self):
        raw = (EXAMPLES / 'interleave.cf').read_bytes()
        self.assertEqual(decode([raw]), INTERLEAVE_CELLS)
        for point in range(len(raw) + 1):
            with self.subTest(point=point):
                self.assertEqual(decode([raw[:point], b'', raw[point:]]), INTERLEAVE_CELLS)
        self.assertEqual(decode(bytes([one]) for one in raw), INTERLEAVE_CELLS)

    def test_exchanged_segment_keeps_counts_but_turns_light(self):
        first = (EXAMPLES / 'interleave.cf').read_bytes()
        second = (EXAMPLES / 'exchanged.cf').read_bytes()
        self.assertEqual(len(first), len(second))
        for channel in (ord('P'), ord('A'), ord('B')):
            self.assertEqual(channel_records(first, channel), channel_records(second, channel))
        by_slot = sorted(decode([second]), key=lambda cell: cell['slot'])
        self.assertEqual([transmit([cell['front'], cell['rear']]) for cell in by_slot], list('MGCR'))

    def test_late_gate_fault_position_is_split_invariant(self):
        raw = (EXAMPLES / 'late.cf').read_bytes()
        expect = 'segment gate needs equal non-empty P/A/B queues at byte 19'
        for point in range(len(raw) + 1):
            with self.subTest(point=point):
                with self.assertRaises(RequestError) as info:
                    decode([raw[:point], raw[point:]])
                self.assertEqual(str(info.exception), expect)

    def test_reader_faults_carry_original_byte_positions(self):
        cases = [
            (b'CF1\nP0;AW;BW;|P0;AC;BC;|!', 'duplicate slot number at byte 16'),
            (b'CF1\nP01;AW;BW;|!', 'invalid slot number at byte 6'),
            (b'CF1\nP64;AW;BW;|!', 'slot exceeds frame capacity at byte 7'),
            (b'CF1\nP0;AW;BW;!', 'segment is not closed before the final seal at byte 13'),
            (b'CF1\n!', 'final seal needs a closed non-empty tape at byte 4'),
            (b'CF1\nP1;AW;BW;|!', 'aperture numbers must run from zero without gaps at byte 14'),
            (b'CF1\nP0;AW;', 'incomplete CF1 tape at byte 10'),
            (b'CF1\nAX;', 'expected a filter tone at byte 5'),
            (b'CF1\nAWx', 'expected the record terminator at byte 6'),
            (b'CF1\nP0;AW;BW;|!x', 'bytes after final seal at byte 15'),
            (b'CF1\nP 0;', 'expected a decimal slot number then the terminator at byte 5'),
            (b'CF1\n|', 'segment gate needs equal non-empty P/A/B queues at byte 4'),
            (b'CF1\nP0;AW;BW;||', 'segment gate needs equal non-empty P/A/B queues at byte 14'),
            (b'CF0\nP0W;!', 'expected the CF1 header at byte 2'),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw), self.assertRaises(RequestError) as info:
                decode([raw])
            self.assertEqual(str(info.exception), message)

    def test_segment_channel_limit_is_locatable(self):
        raw = b'CF1\n' + b''.join(f'P{index};'.encode() for index in range(33))
        with self.assertRaises(RequestError) as info:
            decode([raw])
        self.assertEqual(str(info.exception),
                         f'segment channel holds over 32 records at byte {len(raw) - 1}')

    def test_fault_is_sticky_after_reject(self):
        flow = Reader()
        flow.push(b'CF1\nP0;A')
        with self.assertRaisesRegex(RequestError, 'at byte 8'):
            flow.push(b'X')
        with self.assertRaisesRegex(RequestError, 'at byte 8'):
            flow.push(b'W;|!')
        self.assertEqual(flow.cells, [])


class TestScanDispatch(unittest.TestCase):
    def test_header_selects_reader_across_fragment_boundaries(self):
        raw = (EXAMPLES / 'interleave.cf').read_bytes()
        pieces = [raw[:1], raw[1:2], raw[2:4], raw[4:]]
        self.assertEqual(scan.decode(pieces), ('CF1', INTERLEAVE_CELLS))
        fmt, cells = scan.decode([(EXAMPLES / 'ordinary.cf').read_bytes()])
        self.assertEqual(fmt, 'CF0')
        self.assertEqual(cells[0], {'slot': 0, 'tone': 'W', 'range': [4, 8]})

    def test_unknown_header_falls_back_to_plain_reader_faults(self):
        with self.assertRaisesRegex(RequestError, 'expected the CF0 header at byte 2'):
            scan.decode([b'CF9\n'])


class TestInterleaveDesk(SlideCase):
    def setUp(self):
        super().setUp()
        self.raw = (EXAMPLES / 'interleave.cf').read_bytes()
        starts = [(idx, self.raw[idx:idx + 3]) for idx in range(0, len(self.raw), 3)]
        for offset, piece in reversed(starts):
            self.send('ingest', {'band': 'Triple', 'length': len(self.raw),
                                 'offset': offset, 'hex': piece.hex()})
        self.send('seal', {'band': 'Triple'})

    def file_card(self, card='Auto', band='Triple', stock='fused'):
        return self.send('file-band-frame', {'id': card, 'band': band,
                                             'pane': STOCK['id'], 'stock': stock})

    def test_read_band_reports_cf1_cells_with_three_witness_ranges(self):
        view = self.get('read-band', 'Triple')
        self.assertEqual(view['format'], 'CF1')
        self.assertEqual(view['cells'], INTERLEAVE_CELLS)
        self.load()
        self.assertEqual(self.get('read-band', 'Roll')['format'], 'CF0')

    def test_file_band_frame_builds_card_directly_from_sealed_original(self):
        card = self.file_card()
        self.assertEqual(card['extent'], 4)
        checked = self.get('frame', 'Auto')
        self.assertEqual(checked['colors']['light'], list('WGBR'))
        self.assertEqual(checked['colors']['front'], list('WYCM'))
        self.assertEqual(checked['colors']['rear'], list('WCMY'))
        sources = self.get('source-cell', 'Auto', '0')['sources']
        self.assertEqual([bytes.fromhex(row['hex']) for row in sources],
                         [self.raw[19:22], self.raw[13:16], self.raw[16:19]])
        self.assertEqual(self.file_card(), card)

    def test_file_band_frame_also_reads_plain_cf0(self):
        self.load()
        self.file_card(card='Plain', band='Roll')
        self.assertEqual(self.get('frame', 'Plain')['colors']['light'], list('WCMY'))

    def test_file_band_frame_needs_a_sealed_band_and_a_free_number(self):
        self.piece('Open', self.raw, 0, 10)
        with self.assertRaisesRegex(RequestError, 'sealed'):
            self.file_card(card='Early', band='Open')
        self.file_card()
        self.load()
        with self.assertRaisesRegex(RequestError, 'already contains'):
            self.file_card(band='Roll')

    def test_late_segment_gate_rejects_sealed_band_and_card(self):
        raw = (EXAMPLES / 'late.cf').read_bytes()
        self.load('Late', raw)
        with self.assertRaisesRegex(RequestError, 'at byte 19'):
            self.get('read-band', 'Late')
        with self.assertRaisesRegex(RequestError, 'at byte 19'):
            self.file_card(card='Late', band='Late')

    def test_loose_leaves_flip_reverses_each_side(self):
        self.file_card(card='Loose', stock='loose')
        self.send('make', {'id': 'Pair', 'card': 'Loose'})
        self.send('mount', {'id': 'Class', 'box': 'Lab', 'product': 'Pair', 'operator': 'Lin'})
        self.send('observe', self.scan(id='Face', mount='Class'))
        self.send('release', {'id': 'FrontPass', 'mount': 'Class', 'reading': 'Face'})
        self.send('flip', {'id': 'Turn', 'mount': 'Class', 'operator': 'Kai', 'face': 'back'})
        back = json.loads((EXAMPLES / 'back-face.json').read_text(encoding='utf-8'))
        near, far = back['loose_view_near_to_far']
        seen = self.send('observe', {'id': 'BackFace', 'mount': 'Class', 'lamp': 'L2',
                                     'light': back['fixed_light'],
                                     'sheets': {'front': far, 'rear': near}})
        self.assertTrue(seen['agrees'])
        voucher = self.send('release', {'id': 'BackPass', 'mount': 'Class', 'reading': 'BackFace'})
        self.assertEqual((voucher['face'], voucher['use']), ('back', 'workshop'))
        self.assertEqual(self.get('verify', 'FrontPass')['valid'], True)


class TestFlipDesk(SlideCase):
    def setUp(self):
        super().setUp()
        self.hang()

    def turn(self, id='T1', face='back', operator='Kai'):
        return self.send('flip', {'id': id, 'mount': 'Lesson', 'operator': operator, 'face': face})

    def test_flip_registration_is_idempotent_and_never_toggles(self):
        with self.assertRaises(RequestError) as info:
            self.send('flip', {'id': 'T0', 'mount': 'Ghost', 'operator': 'Kai', 'face': 'back'})
        self.assertEqual(info.exception.http, 404)
        turn = self.turn()
        self.assertEqual(turn['current_face'], 'back')
        self.assertEqual(self.turn(), turn)
        self.assertEqual(self.get('mounting', 'Lesson')['face'], 'back')
        with self.assertRaisesRegex(RequestError, 'another turn'):
            self.turn(face='front')
        self.assertEqual(self.get('flip-log', 'Lesson')['turns'],
                         [{'id': 'T1', 'operator': 'Kai', 'face': 'back'}])
        self.send('remove', {'mount': 'Lesson', 'operator': 'Lin'})
        with self.assertRaisesRegex(RequestError, 'mounted'):
            self.turn(id='T2', face='front')

    def test_front_reading_cannot_sign_the_back_voucher(self):
        self.send('observe', self.scan(id='Front'))
        self.turn()
        stale = self.send('observe', self.scan(id='Stale'))
        self.assertFalse(stale['agrees'])
        self.assertEqual(len(stale['light_mismatches']), 4)
        with self.assertRaisesRegex(RequestError, 'face'):
            self.send('release', {'id': 'Cheat', 'mount': 'Lesson', 'reading': 'Front'})
        back = self.send('observe', self.scan(id='Back', colors=list('YMCW')))
        self.assertFalse(back['agrees'])
        form = self.scan(id='RealBack', colors=list('YMCW'))
        form['sheets']['light'] = list('YMCW')
        self.assertTrue(self.send('observe', form)['agrees'])
        voucher = self.send('release', {'id': 'BackPass', 'mount': 'Lesson', 'reading': 'RealBack'})
        self.assertEqual(voucher['face'], 'back')
        self.assertTrue(self.get('verify', 'BackPass')['valid'])


class TestGalleryDelivery(SlideCase):
    def call(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(['--db', str(self.path), *args])
        return code, json.loads(out.getvalue() or err.getvalue())

    @on_disk
    def test_cf1_gallery_delivery_then_flip_and_resend(self):
        code, summary = self.call('gallery', '--examples', str(EXAMPLES))
        self.assertEqual(code, 0)
        self.assertEqual(summary['format'], 'CF1')
        self.assertEqual(summary['combined_light'], list('WGBR'))
        self.assertEqual(summary['face_after_flip'], 'back')
        self.assertFalse(summary['front_colors_while_flipped_agree'])
        self.assertIn('face', summary['front_reading_released_as_back'])
        self.assertTrue(summary['flip_resend_kept_back_face'])
        self.assertTrue(summary['front_voucher_valid'])
        self.assertTrue(summary['back_voucher_valid'])
        self.reopen()
        self.assertEqual(self.call('gallery', '--examples', str(EXAMPLES)), (0, summary))
        front = self.get('verify', 'GalleryFront')
        back = self.get('verify', 'GalleryBack')
        self.assertEqual((front['valid'], front['face'], front['use']), (True, 'front', 'gallery'))
        self.assertEqual((back['valid'], back['face']), (True, 'back'))
        log = self.get('flip-log', 'Show')
        self.assertEqual(log['current_face'], 'back')
        self.assertEqual(log['turns'], [{'id': 'TurnOne', 'operator': 'Kai', 'face': 'back'}])
        linked = self.get('provenance', 'GalleryBand')['linked_receipts']
        self.assertEqual([row['receipt'] for row in linked], ['GalleryBack', 'GalleryFront'])
        self.assertTrue(all(row['same_original'] for row in linked))
        self.assertEqual(self.get('leaf', 'GallerySlide', 'light')['colors'], list('WGBR'))
