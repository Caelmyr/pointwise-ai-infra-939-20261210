"""Operator's filter book. Locked editions preserve teaching material names."""
import json

from ..formats import fields, label, sequence, title
from ..store import RequestError, encode, require
from .spectrum import counts, filter_mask, rgb, transmit


def book(db, name):
    entry = require(db, 'SELECT * FROM panes WHERE id=?', (name,), 'filter book')
    return dict(entry, samples=json.loads(entry['samples']))


def register(db, data):
    fields(data, 'id', 'title', 'edition', 'samples')
    key, edition = label(data['id']), label(data['edition'])
    swatches = sequence(data['samples'], 1, 4)
    for value in swatches:
        filter_mask(value)
    if len(swatches) != len(set(swatches)):
        raise RequestError('book repeats a filter swatch')
    desc = title(data['title'])
    db.execute('INSERT OR IGNORE INTO panes VALUES(?,?,?,?)', (key, desc, edition, encode(swatches)))
    record = book(db, key)
    if (record['title'], record['edition'], record['samples']) != (desc, edition, swatches):
        raise RequestError('existing filter book has different samples or edition')
    return record


def certify_stock(record, colors):
    absent = set(colors) - set(record['samples'])
    if absent:
        raise RequestError('unavailable filter tones: ' + ', '.join(sorted(absent)))


def swatch_card(db, key):
    record = book(db, key)
    return {'id': key, 'edition': record['edition'], 'title': record['title'],
            'swatches': [{'tone': tone, 'rgb': rgb(tone)} for tone in record['samples']],
            'channels': counts(record['samples'])}


def pair_chart(db, key):
    record = book(db, key)
    samples = record['samples']
    grid = [[transmit([a, b]) for b in samples] for a in samples]
    blocks = [{'first': tone, 'row': row, 'channels': counts(row)} for tone, row in zip(samples, grid, strict=True)]
    return {'id': key, 'edition': record['edition'], 'axis': samples, 'projections': blocks}


def stock_catalog(db):
    rows = []
    for row in db.execute('SELECT id FROM panes ORDER BY id'):
        archive = book(db, row['id'])
        rows.append({'id': archive['id'], 'sample_count': len(archive['samples']), 'edition': archive['edition']})
    return {'books': rows}


def compare_books(db, data):
    fields(data, 'left', 'right')
    a, b = (book(db, label(data[name])) for name in ('left', 'right'))
    common = set(a['samples']) & set(b['samples'])
    new = set(b['samples']) - common
    lost = set(a['samples']) - common
    return {'left': a['id'], 'right': b['id'], 'shared': sorted(common),
            'added': sorted(new), 'no_longer_stocked': sorted(lost)}


def alternatives(db, data):
    """Find current filter materials that can reproduce a desired light."""
    from .spectrum import color_mask

    fields(data, 'book', 'targets', 'front')
    card = book(db, label(data['book']))
    targets = sequence(data['targets'], 1, 64)
    prescribed = sequence(data['front'], len(targets), len(targets))
    stock = card['samples']
    alternatives = []
    for slot, (target, front) in enumerate(zip(targets, prescribed, strict=True)):
        color_mask(target)
        if front is not None:
            filter_mask(front)
        choices = []
        for a in stock:
            if front is not None and a != front:
                continue
            for b in stock:
                if transmit([a, b]) == target:
                    choices.append({'front': a, 'rear': b})
        alternatives.append({'slot': slot, 'desired': target, 'solutions': choices})
    return {'book': card['id'], 'edition': card['edition'], 'alternatives': alternatives,
            'all_available': all(cell['solutions'] for cell in alternatives)}


def fit_replacement(db, data):
    """Check a replacement book against the same classroom materials."""
    fields(data, 'incumbent', 'candidate', 'pairs')
    original = book(db, label(data['incumbent']))
    candidate = book(db, label(data['candidate']))
    differences = []
    for index, pair in enumerate(sequence(data['pairs'], 1, 64)):
        a, b = sequence(pair, 2, 2)
        tone = transmit(pair)
        certify_stock(original, (a,b))
        missing = sorted(set(pair) - set(candidate['samples']))
        if missing:
            differences.append({'slot': index, 'unavailable': missing, 'projection': tone})
    return {'candidate': candidate['id'], 'same_materials': not differences, 'different': differences}
