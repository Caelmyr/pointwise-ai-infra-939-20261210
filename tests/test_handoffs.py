from prismlamp.store import RequestError
from support import SlideCase, on_disk


class TestHandoffs(SlideCase):
    def setUp(self):
        super().setUp()
        self.hang()

    def sign(self, receipt='Pass', reading='Meter'):
        return self.send('release',{'id':receipt,'mount':'Lesson','reading':reading})

    def test_acceptance_binds_real_lamp_sheet_and_source(self):
        self.send('observe',self.scan())
        record = self.sign()
        self.assertEqual(record['actual_light'],list('WCMY'))
        self.assertEqual(record['actual_sheets'],{'light':list('WCMY')})
        self.assertEqual(record['band_digest'],self.get('band','Roll')['digest'])
        self.assertEqual(self.get('provenance','Roll')['linked_receipts'][0]['receipt'],'Pass')

    @on_disk
    def test_receipt_reverification_survives_physical_removal(self):
        self.send('observe',self.scan())
        record = self.sign()
        self.send('remove',{'mount':'Lesson','operator':'Lin'})
        self.reopen()
        proof = self.get('verify','Pass')
        self.assertTrue(proof['valid'])
        self.assertFalse(proof['still_mounted'])
        self.assertEqual(self.sign(),record)

    def test_failed_observation_keeps_history_but_cannot_be_signed(self):
        self.send('observe',self.scan(colors=list('YMCW')))
        with self.assertRaisesRegex(RequestError,'matching installed frame'):
            self.sign()
        self.assertEqual(self.get('inspection','Lesson')['failed'],['Meter'])
        self.assertEqual(self.get('use-book','gallery')['accepted'],[])
        self.send('observe',self.scan(id='New'))
        self.assertEqual(self.sign(reading='New')['reading'],'New')

    def test_one_measurement_cannot_back_two_coexisting_acceptance_slips(self):
        self.send('observe',self.scan())
        self.sign()
        with self.assertRaisesRegex(RequestError,'already signed'):
            self.sign(receipt='Different')
        check = self.send('verify-packet',{'receipts':['Pass','Pass','Different']})
        self.assertFalse(check['pass'])
        self.assertEqual(check['missing'],['Different'])
        self.assertEqual(len(check['verified']),1)

    def test_gallery_receipt_does_not_entitle_to_independent_leaf_inspection(self):
        self.send('observe',self.scan())
        self.sign()
        by_pane = self.send('separate-views',{'receipt':'Pass','slot':2})
        self.assertEqual(by_pane['leaves'],[{'leaf':'light','read_color':'M'}])
        self.assertEqual(self.send('eligible-receipts',{'receipts':['Pass'],'use':'workshop'})['eligible'],[])
        self.assertEqual(self.send('eligible-receipts',{'receipts':['Pass'],'use':'gallery'})['eligible'],['Pass'])

    def test_box_and_product_search_retains_distinct_uses(self):
        self.send('observe',self.scan())
        self.sign()
        self.assertEqual(self.get('accepted-on-pedestal','Hall')['by_use'],{'gallery':1,'workshop':0})
        self.assertEqual(self.send('receipt-index',{'box':'Lab','product':None})['total'],0)
        self.assertEqual(self.send('receipt-index',{'box':None,'product':'Print'})['total'],1)
