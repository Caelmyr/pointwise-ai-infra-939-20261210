from prismlamp.diagnostics import STOCK
from prismlamp.store import RequestError
from support import SlideCase


class TestApertures(SlideCase):
    def setUp(self):
        super().setUp()
        self.load()

    def test_frame_uses_physical_slot_order_not_scan_order(self):
        form = self.build()
        form['cells'].reverse()
        self.send('file-frame', form)
        checked = self.get('frame','Mockup')
        self.assertEqual(checked['colors']['light'], list('WCMY'))
        self.assertEqual([x['slot'] for x in checked['cells']], [0,1,2,3])
        self.assertEqual([x['range'] for x in checked['segments']], [[0,1],[1,2],[2,3],[3,4]])

    def test_card_requires_every_aperture_once(self):
        form = self.build()
        form['cells'][1]['slot'] = 0
        with self.assertRaisesRegex(RequestError,'aperture occurs twice'):
            self.send('file-frame', form)
        self.assertEqual(self.get('tally-cards','Roll')['assignments'], [])

    def test_a_witness_cannot_extend_beyond_the_original(self):
        bad = self.build()
        bad['cells'][0]['witness'] = [[4,100]]
        with self.assertRaisesRegex(RequestError,'expected an integer'):
            self.send('draft',bad)
        self.send('file-frame',self.build())
        reread = self.get('source-cell','Mockup','0')['sources']
        self.assertEqual(bytes.fromhex(reread[0]['hex']), b'P0W;')
        self.assertEqual(self.get('unreferenced','Mockup')['covered_bytes'],16)

    def test_missing_material_blocks_issue_but_retains_original(self):
        self.send('book', {**STOCK,'id':'Blanks','samples':['W']})
        with self.assertRaisesRegex(RequestError,'unavailable'):
            self.send('file-frame', {**self.build(),'pane':'Blanks'})
        self.assertTrue(self.get('band','Roll')['digest'])

    def test_equal_projection_can_still_use_different_leaf_material(self):
        a,b = self.build(),self.build(card='Revised')
        b['cells'][2]['front'],b['cells'][2]['rear'] = 'W','M'
        self.send('file-frame',a)
        self.send('file-frame',b)
        report = self.send('compare-frames',{'first':'Mockup','second':'Revised'})
        self.assertEqual(report['different_slots'], {'light':[],'front':[2],'rear':[2]})
        self.assertEqual(self.get('tally-cards','Roll')['total_need']['M'],2)

    def test_redrafted_span_does_not_mutate_saved_evidence(self):
        saved = self.send('file-frame',self.build())
        edited = self.build(card='Replacement')
        edited['cells'][0]['witness'] = [[4,7]]
        self.send('file-frame',edited)
        self.assertEqual(self.send('compare-evidence',{'first':'Mockup','second':'Replacement'})['changes'],
                         [{'slot':0,'removed':[(4,8)],'added':[(4,7)]}])
        with self.assertRaisesRegex(RequestError,'already contains'):
            self.send('file-frame',{**edited,'id':'Mockup'})
        self.assertEqual(self.get('frame','Mockup')['cells'],saved['cells'])
