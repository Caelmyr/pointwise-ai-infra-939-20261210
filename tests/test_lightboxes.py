from prismlamp.diagnostics import WALL
from prismlamp.store import RequestError
from support import SlideCase, on_disk


class TestLightboxes(SlideCase):
    def test_loose_material_rejected_at_permanent_gallery(self):
        self.produce('loose')
        form = {'id':'Lesson','box':'Wall','product':'Print','operator':'Lin'}
        with self.assertRaisesRegex(RequestError,'fixture'):
            self.send('mount',form)
        self.assertEqual(self.get('available','Print')['available'],['Lab'])
        self.assertIsNone(self.get('worklist','Wall')['active'])

    def test_size_checked_even_with_correct_kind(self):
        self.produce()
        self.send('box',{**WALL,'id':'Narrow','width':3})
        bad = {'id':'Lesson','box':'Narrow','product':'Print','operator':'Lin'}
        result = self.send('clashes',{'product':'Print','box':'Narrow'})
        self.assertEqual(result['differing'],['aperture_count'])
        with self.assertRaisesRegex(RequestError,'aperture_count'):
            self.send('mount',bad)

    def test_running_mount_reserves_product_a_second_box_cannot_claim(self):
        self.hang()
        self.send('box',{**WALL,'id':'OtherWall'})
        another = {'id':'Later','box':'OtherWall','product':'Print','operator':'Lin'}
        with self.assertRaisesRegex(RequestError,'already mounted'):
            self.send('mount',another)
        self.send('remove',{'mount':'Lesson','operator':'Lin'})
        self.assertEqual(self.send('mount',another)['phase'],'lit')
        history = self.get('frame-moves','Print')
        self.assertEqual([e['phase'] for e in history['moves']],['removed','lit'])

    def test_known_operator_only_and_idempotent_remove(self):
        self.hang()
        form = {'mount':'Lesson','operator':'Kai'}
        with self.assertRaisesRegex(RequestError,'operator'):
            self.send('remove',form)
        form['operator']='Lin'
        self.assertEqual(self.send('remove',form),self.send('remove',form))
        self.assertIsNone(self.get('worklist','Wall')['active'])

    @on_disk
    def test_readiness_after_reopen_uses_the_active_frame(self):
        self.hang()
        self.reopen()
        check = self.get('pedestal-status','Hall')
        self.assertEqual(check['available']['permanent'],[])
        self.assertEqual(check['mounted'],[{'id':'Lesson','product':'Print','box':'Wall'}])
        self.assertEqual(self.send('clashes',{'product':'Print','box':'Wall'})['blocking_mounts'][0]['id'],'Lesson')

    def test_pedestal_fit_lists_actual_width_distances(self):
        self.produce()
        self.send('box',{**WALL,'id':'Tall','width':6})
        ready = self.send('fit-neighbors',{'product':'Print','pedestal':'Hall'})
        self.assertEqual([row['box'] for row in ready['fixtures']],['Wall','Tall'])
        self.assertEqual([row['width_gap'] for row in ready['fixtures']],[0,2])

    def test_shift_history_separates_pedestals_and_displays(self):
        self.hang()
        report = self.send('booth-history', {'operator':'Lin','pedestal':'Hall'})
        self.assertEqual(report['assignments'][0]['lamp'],'L1')
        self.assertEqual(report['totals'],{'lit':1,'removed':0})
        after = self.send('booth-history', {'operator':'Lin','pedestal':'Workshop'})
        self.assertEqual(after['assignments'],[])
        self.assertEqual(after['totals'],{'lit':0,'removed':0})
