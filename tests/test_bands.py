from hashlib import sha256
from random import Random

from prismlamp.bands.plain import Reader, decode
from prismlamp.store import RequestError
from support import SlideCase, on_disk


class TestBands(SlideCase):
    def test_header_slots_and_terminator_are_split_invariant(self):
        raw = b'CF0\nP12M;\tP0W;!\n'
        expect = [{'slot':12,'tone':'M','range':[4,9]},{'slot':0,'tone':'W','range':[10,14]}]
        self.assertEqual(decode([raw]), expect)
        for point in range(len(raw) + 1):
            with self.subTest(point=point):
                self.assertEqual(decode([raw[:point], b'', raw[point:]]), expect)
        self.assertEqual(decode(bytes([one]) for one in raw), expect)

    def test_end_of_transmission_cannot_repair_half_a_record(self):
        for raw in (b'CF', b'CF0\nP0W;', b'CF0\nP12', b'CF0\nP0W'):
            with self.subTest(raw=raw), self.assertRaisesRegex(RequestError, f'at byte {len(raw)}'):
                decode([raw])

    def test_illegal_transition_is_sticky_after_reject(self):
        flow = Reader()
        flow.push(b'CF0\nP0W')
        with self.assertRaisesRegex(RequestError, 'at byte 7'):
            flow.push(b'P7')
        with self.assertRaisesRegex(RequestError, 'at byte 7'):
            flow.push(b';!')
        self.assertEqual(flow.cells, {})

    def test_sealed_digest_and_syntax_ignore_arrival_order(self):
        raw = b'CF0\nP0Y;P1C;P3W;!\n'
        self.load('AllAtOnce', raw)
        points = [(i, min(i+2,len(raw))) for i in range(0,len(raw),2)]
        Random(219).shuffle(points)
        for lo, hi in points:
            self.piece('Mixed', raw, lo, hi)
        self.send('seal', {'band':'Mixed'})
        first, second = (self.get('read-band', alias) for alias in ('AllAtOnce','Mixed'))
        self.assertEqual(first['digest'], sha256(raw).hexdigest())
        self.assertEqual(first['digest'], second['digest'])
        self.assertEqual(first['cells'], second['cells'])

    @on_disk
    def test_witness_intersection_at_fragment_boundary(self):
        raw = b'CF0\nP0C;!'
        self.piece('Roll', raw, 4, 7)
        self.piece('Roll', raw, 0, 4)
        self.piece('Roll', raw, 7)
        self.send('seal', {'band':'Roll'})
        self.reopen()
        view = self.send('original', {'band':'Roll','start':3,'end':8})
        self.assertEqual(bytes.fromhex(view['hex']), raw[3:8])
        self.assertEqual(view['range'], [3,8])

    @on_disk
    def test_restart_resume_exact_retry_and_conflicting_duplicate_offsets(self):
        raw = b'CF0\nP0M;!'
        first = self.piece('Roll', raw, 0, 3)
        self.reopen()
        self.assertEqual(first, self.piece('Roll', raw, 0, 3))
        with self.assertRaisesRegex(RequestError,'overlap'):
            self.piece('Roll', raw.replace(b'C', b'G'), 0, 3)
        with self.assertRaisesRegex(RequestError,'physical ranges'):
            self.send('seal', {'band':'Roll'})
        self.piece('Roll', raw, 3)
        self.send('seal', {'band':'Roll'})
        self.assertEqual(self.get('read-band','Roll')['cells'][0]['tone'], 'M')

    def test_non_ascii_and_duplicate_cell_cannot_seal_as_valid_syntax(self):
        for raw, position in [(b'CF0\nP1Y;P1C;!',11),(b'CF0\nP0\xff;!',6),(b'CF0\nP64W;!',7)]:
            with self.subTest(raw=raw), self.assertRaisesRegex(RequestError,f'at byte {position}'):
                decode([raw])

    def test_overlap_from_either_direction_does_not_consume_any_bytes(self):
        raw = b'CF0\nP0C;!'
        self.piece('Roll',raw,4,6)
        for a,b in [(2,5),(5,8)]:
            with self.subTest(a=a,b=b), self.assertRaisesRegex(RequestError,'overlaps'):
                self.piece('Roll',raw,a,b)
        self.assertEqual(self.get('band','Roll')['spans'],[[4,6]])
