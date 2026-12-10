from prismlamp.store import RequestError
from support import SlideCase, on_disk


class TestMetering(SlideCase):
    def setUp(self):
        super().setUp()
        self.hang('loose')

    def test_lamp_matches_both_the_product_and_station(self):
        form = self.scan()
        with self.assertRaisesRegex(RequestError,'reported lamp'):
            self.send('observe',{**form,'lamp':'L1'})
        self.assertTrue(self.send('observe',form)['agrees'])
        self.assertEqual(self.get('from-lamp','L2')['capture_count'],1)

    def test_combined_light_cannot_replace_independent_pane_verification(self):
        form = self.scan()
        form['sheets']['rear'][0]='C'
        recorded = self.send('observe',form)
        self.assertFalse(recorded['matches'])
        self.assertEqual(recorded['light_mismatches'],[])
        self.assertEqual(recorded['sheet_mismatches']['rear'],[{'slot':0,'expected':'W','observed':'C'}])
        self.assertEqual(self.get('aperture-review','Lesson')['apertures'][0]['off_material']['rear'],['Meter'])

    def test_back_face_first_capture_is_an_independent_failed_observation(self):
        form = self.scan(colors=list('YMCW'))
        first = self.send('observe',form)
        self.assertEqual(len(first['light_mismatches']),4)
        self.assertEqual(self.get('last-accepted-values','Lesson')['reading'],None)
        self.send('observe',self.scan(id='Second'))
        delta = self.send('compare-readings',{'first':'Meter','second':'Second'})
        self.assertEqual([row['slot'] for row in delta['different_light']],[0,1,2,3])
        self.assertEqual(self.get('last-accepted-values','Lesson')['reading'],'Second')

    @on_disk
    def test_duplicate_observation_id_preserves_proof_and_positions(self):
        form = self.scan()
        before = self.send('observe',form)
        self.reopen()
        self.assertEqual(self.send('observe',form),before)
        with self.assertRaisesRegex(RequestError,'used for other'):
            self.send('observe',{**form,'light':list('WWWW')})
        self.assertEqual(len(self.get('light-log','Lesson')['observations']),1)

    def test_wrong_sheet_names_fail_even_with_the_same_count(self):
        handle = self.scan()
        handle['sheets']['left']=handle['sheets'].pop('rear')
        with self.assertRaisesRegex(RequestError,'manufactured leaves'):
            self.send('observe',handle)
        self.assertEqual(self.get('station-check','Lab')['log'][0]['readings'],0)

    def test_removed_mount_allows_idempotent_read_but_not_new_scan(self):
        form = self.scan()
        before = self.send('observe',form)
        self.send('remove',{'mount':'Lesson','operator':'Lin'})
        self.assertEqual(self.send('observe',form),before)
        with self.assertRaisesRegex(RequestError,'removed'):
            self.send('observe',{**form,'id':'NewSample'})

    def test_shift_diagnostic_keeps_candidate_alignment_separate_from_acceptance(self):
        compared = self.send('diagnose-shift', {'expected':list('WCMY'),'observed':list('CMYK')})
        self.assertFalse(compared['exact'])
        self.assertEqual(compared['hypotheses'][0],{'offset':-1,'overlap':3,'matches':3})
        observation = self.send('observe',self.scan(colors=list('CMYK')))
        self.assertFalse(observation['agrees'])
        self.assertEqual(self.get('spectrum','Lesson')['lamp_readings'][0]['counts'],{'red':2,'green':2,'blue':2})
