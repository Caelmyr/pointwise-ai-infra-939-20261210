from prismlamp.diagnostics import STOCK
from prismlamp.filters.spectrum import counts, from_rgb, rgb, transmit
from prismlamp.store import RequestError
from support import SlideCase


class TestFilters(SlideCase):
    def test_clear_and_subtractive_channels(self):
        for front,rear,want in [('W','Y','Y'),('C','M','B'),('M','Y','R'),('Y','C','G')]:
            self.assertEqual(transmit([front,rear]), want)
            self.assertEqual(transmit([rear,front]), want)
            self.assertEqual(from_rgb(rgb(want)), want)
        self.assertEqual(counts(['R','B','W']), {'red':2,'green':1,'blue':2})

    def test_report_where_both_filters_block(self):
        loss = self.send('transmission-loss', {'front':list('CCM'),'rear':list('MWM')})
        self.assertEqual(loss['blocked']['red'], {'front':[0,1],'rear':[],'both':[]})
        self.assertEqual(loss['blocked']['green']['both'], [2])
        self.assertEqual(loss['blocked']['green']['rear'], [0])

    def test_classroom_books_keep_their_edition(self):
        self.assertEqual(self.send('book', STOCK)['edition'], 'Autumn')
        with self.assertRaisesRegex(RequestError,'edition'):
            self.send('book', {**STOCK,'edition':'Spring'})
        reference = self.get('swatch-card','ClassStock')
        self.assertEqual(reference['swatches'][1], {'tone':'C','rgb':[0,255,255]})
        self.assertEqual(reference['edition'], 'Autumn')

    def test_mixed_light_cannot_be_registered_as_a_filter(self):
        with self.assertRaisesRegex(RequestError,'unsupported'):
            self.send('book', {**STOCK,'id':'Wrong','samples':['B']})
        with self.assertRaisesRegex(RequestError,'digital'):
            from_rgb([2,0,0])
        self.assertEqual([book['id'] for book in self.get('stock')['books']], ['ClassStock'])

    def test_fit_replacement_preserves_requests_and_missing_pairs(self):
        self.send('book', {**STOCK,'id':'Small','samples':list('WC')})
        report = self.send('fit-replacement', {'incumbent':'ClassStock', 'candidate':'Small',
                                               'pairs':[list('WC'), list('YM')]})
        self.assertFalse(report['same_materials'])
        self.assertEqual(report['different'], [{'slot':1,'projection':'R','unavailable':['M','Y']}])

    def test_fixed_front_cannot_claim_the_incompatible_target(self):
        report = self.send('alternatives', {'book':'ClassStock','targets':['B','R'],'front':['C','C']})
        self.assertEqual(report['alternatives'][0]['solutions'], [{'front':'C','rear':'M'}])
        self.assertEqual(report['alternatives'][1]['solutions'], [])
        self.assertFalse(report['all_available'])
