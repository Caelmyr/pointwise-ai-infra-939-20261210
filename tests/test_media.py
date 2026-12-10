from hashlib import sha256

from prismlamp.media.ppm import encode_strip, read_strip
from prismlamp.store import RequestError
from support import SlideCase, on_disk


class TestMedia(SlideCase):
    def test_fused_file_has_one_digest_and_four_pixels(self):
        made = self.produce()
        self.assertEqual([x['leaf'] for x in made['leaves']], ['light'])
        view = self.get('leaf','Print','light')
        self.assertEqual(view['colors'],list('WCMY'))
        self.assertEqual(view['sha256'],sha256(bytes.fromhex(view['hex'])).hexdigest())
        self.assertTrue(self.get('bundle-proof','Print')['usable'])

    def test_loose_makes_two_readable_leaves_and_matches_combined_light(self):
        self.produce('loose')
        self.assertEqual(self.get('leaf','Print','front')['colors'],list('WCMY'))
        self.assertEqual(self.get('leaf','Print','rear')['colors'],list('WWWW'))
        bundle = self.get('bundle-proof','Print')
        self.assertEqual(bundle['formed_light'],list('WCMY'))
        self.assertEqual(bundle['leaf_integrity'],{'rear':True,'front':True})
        self.assertEqual(self.get('shipped-leaves','Roll')['total_sheets'],2)

    def test_image_binary_view_rejects_truncated_pixels_and_trailing_bytes(self):
        image = encode_strip(list('WB'))
        for bad in (image[:-1], image + b'!', image.replace(b'2 1',b'3 1')):
            with self.subTest(bad=bad), self.assertRaisesRegex(RequestError,'pixel count'):
                read_strip(bad)
        self.assertEqual(read_strip(image),list('WB'))

    @on_disk
    def test_reopen_keeps_original_ppm_and_exact_make_repeat(self):
        done = self.produce()
        original = self.get('leaf','Print','light')['hex']
        self.reopen()
        self.assertEqual(done,self.send('make',{'id':'Print','card':'Mockup'}))
        self.assertEqual(self.get('leaf','Print','light')['hex'],original)
        with self.assertRaisesRegex(RequestError,'already used'):
            self.send('make',{'id':'Other','card':'Mockup'})

    def test_window_export_uses_a_half_open_pixel_slice(self):
        self.produce()
        snippet = self.send('window-export',{'product':'Print','leaf':'light','start':1,'end':3})
        self.assertEqual(read_strip(bytes.fromhex(snippet['hex'])),list('CM'))
        self.assertEqual(self.get('leaf','Print','light')['colors'],list('WCMY'))

    def test_compare_imported_leaf_does_not_certify_under_wrong_colors(self):
        self.produce()
        hex_capture = encode_strip(list('WCYY')).hex()
        difference = self.send('scanned-leaf',{'product':'Print','leaf':'light','capture':hex_capture})
        self.assertFalse(difference['same'])
        self.assertEqual(difference['mismatches'],[{'slot':2,'left':'M','right':'Y'}])

    def test_manifest_exposes_source_witness_and_no_phantom_leaf(self):
        self.produce()
        index = self.get('manifest-digests','Print')
        self.assertEqual(index['source_digest'],self.get('band','Roll')['digest'])
        self.assertEqual([leaf['leaf'] for leaf in index['members']],['light'])
        with self.assertRaises(RequestError) as error:
            self.get('leaf','Print','front')
        self.assertEqual(error.exception.http,404)
