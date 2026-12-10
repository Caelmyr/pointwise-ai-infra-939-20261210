from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from prismlamp.diagnostics import LAB, STOCK, WALL
from prismlamp.store import ledger
from prismlamp.workbench import submit, view

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def on_disk(test):
    test.durable = True
    return test


class SlideCase(unittest.TestCase):
    def setUp(self):
        test = getattr(self, self._testMethodName)
        if getattr(test, 'durable', False):
            self.folder = Path(self.enterContext(TemporaryDirectory()))
            self.path = self.folder / 'test.sqlite'
        else:
            self.path = ':memory:'
        self.db = self.enterContext(ledger(self.path))
        self.send('book', STOCK)
        self.send('box', WALL)
        self.send('box', LAB)

    def reopen(self):
        if self.path == ':memory:':
            raise AssertionError('mark persistent tests with @on_disk')
        self.db = self.enterContext(ledger(self.path))

    def send(self, name, form):
        return submit(self.db, name, form)

    def get(self, subject, *params):
        return view(self.db, subject, params)

    def piece(self, band, raw, start=0, tail=None):
        end = len(raw) if tail is None else tail
        data = {'band': band, 'length': len(raw), 'offset': start, 'hex': raw[start:end].hex()}
        return self.send('ingest', data)

    def load(self, band='Roll', raw=None):
        if raw is None:
            raw = (EXAMPLES / 'ordinary.cf').read_bytes()
        self.piece(band, raw)
        return self.send('seal', {'band': band})

    def build(self, card='Mockup', band='Roll', stock='fused'):
        return {'id': card, 'band': band, 'pane': STOCK['id'], 'extent': 4, 'stock': stock,
                'cells': [{'slot': cell['slot'], 'front': cell['tone'], 'rear': 'W', 'witness': [cell['range']]}
                          for cell in self.get('read-band', band)['cells']]}

    def produce(self, stock='fused'):
        self.load()
        self.send('file-frame', self.build(stock=stock))
        return self.send('make', {'id': 'Print', 'card': 'Mockup'})

    def hang(self, stock='fused'):
        self.produce(stock)
        return self.send('mount', {'id': 'Lesson', 'box': 'Wall' if stock == 'fused' else 'Lab',
                                   'operator': 'Lin', 'product': 'Print'})

    def scan(self, id='Meter', mount='Lesson', colors=None):
        mounted = self.get('mounting', mount)
        content = self.get('product', mounted['product'])
        return {'id': id, 'mount': mount, 'lamp': mounted['lamp'],
                'light': colors if colors is not None else content['rgb_prediction'],
                'sheets': {row['leaf']: self.get('leaf', content['id'], row['leaf'])['colors']
                           for row in content['leaves']}}
