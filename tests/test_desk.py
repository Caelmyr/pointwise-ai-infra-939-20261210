from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json

from prismlamp.__main__ import main
from prismlamp.service import handle
from prismlamp.store import RequestError
from support import EXAMPLES, SlideCase, on_disk


class TestDesk(SlideCase):
    def call(self,*args):
        out,err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(['--db',str(self.path),*args])
        return code,json.loads(out.getvalue() or err.getvalue())

    @on_disk
    def test_http_and_cli_share_real_entire_lesson(self):
        code, result = self.call('demo','--examples',str(EXAMPLES))
        self.assertEqual(code,0)
        self.assertEqual(result['id'],'ClassReceipt')
        self.assertEqual(self.call('demo','--examples',str(EXAMPLES)),(0,result))
        self.assertTrue(handle(self.db,'GET','/exhibit/verify/ClassReceipt')['valid'])
        self.assertEqual(handle(self.db,'GET','/healthz'),{'ready':True})

    @on_disk
    def test_cli_exports_emitted_binary_and_never_overwrites(self):
        self.produce()
        image = self.folder/'plate.ppm'
        self.assertEqual(self.call('export','Print','light',str(image))[0],0)
        payload = image.read_bytes()
        self.assertEqual(sha256(payload).hexdigest(),self.get('leaf','Print','light')['sha256'])
        self.assertEqual(self.call('export','Print','light',str(image))[0],2)
        self.assertEqual(payload,image.read_bytes())

    @on_disk
    def test_known_http_commands_and_errors(self):
        verbs = handle(self.db,'GET','/forms')
        self.assertIn('mount',verbs['write'])
        self.assertIn('read-band',verbs['views'])
        with self.assertRaises(RequestError) as info:
            handle(self.db,'GET','/exhibit/product/missing')
        self.assertEqual(info.exception.http,404)
        with self.assertRaisesRegex(RequestError,'expects|needs'):
            handle(self.db,'GET','/exhibit/verify')

    @on_disk
    def test_fixed_seed_probe_and_small_benchmark(self):
        status, fuzz = self.call('fuzz','--cases','7','--seed','11')
        self.assertEqual((status,fuzz['equivalent_cases']),(0,35))
        status, bench = self.call('bench','--chunk','1','--runs','2')
        self.assertEqual((status,bench['slots'],bench['runs']),(0,64,2))
        self.assertGreater(bench['slots_per_second'],0)
