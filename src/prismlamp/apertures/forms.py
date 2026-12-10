"""Propose and freeze a maker's hand-entered frame card."""
import json

from ..bands import fragments, inventory, original, scan
from ..filters import book, certify_stock
from ..formats import fields, label, lookup, number
from ..store import RequestError, encode, require
from .plan import align, arrange, borders, profile, source_spans

STYLES = ('fused', 'loose')


def frame(db, key):
    row = require(db, 'SELECT * FROM forms WHERE id=?', (key,), 'frame card')
    return dict(row, cells=json.loads(row['cells']))


def draft(db, data):
    fields(data, 'id', 'band', 'pane', 'extent', 'stock', 'cells')
    key, band, pane = (label(data[one]) for one in ('id','band','pane'))
    width = number(data['extent'], 1, 64)
    style = lookup(data['stock'], STYLES)
    tape = inventory(db, band)
    if not tape['digest']:
        raise RequestError('frame requires a sealed scan band')
    filters = book(db, pane)
    cells = arrange(data['cells'], width, tape['length'])
    used = {row[side] for row in cells for side in ('front','rear')}
    certify_stock(filters, used)
    return {'id': key, 'band': band, 'pane': pane, 'extent': width, 'stock': style, 'cells': cells}


def file_frame(db, data):
    return commit_frame(db, draft(db, data))


def commit_frame(db, proposal):
    key = proposal['id']
    values = [proposal[name] for name in ('id','band','pane','extent','stock')]
    db.execute('INSERT OR IGNORE INTO forms VALUES(?,?,?,?,?,?)', (*values, encode(proposal['cells'])))
    if frame(db, key) != proposal:
        raise RequestError('frame card already contains another arrangement')
    return proposal


def file_band_frame(db, data):
    """Derive a maker's frame card directly from the sealed original tape."""
    fields(data, 'id', 'band', 'pane', 'stock')
    band = label(data['band'])
    tape = inventory(db, band)
    if not tape['digest']:
        raise RequestError('frame requires a sealed scan band')
    cells = []
    for cell in scan.decode(fragments(db, band))[1]:
        if 'witness' in cell:
            cells.append({'slot': cell['slot'], 'front': cell['front'],
                          'rear': cell['rear'], 'witness': cell['witness']})
        else:
            cells.append({'slot': cell['slot'], 'front': cell['tone'],
                          'rear': 'W', 'witness': [cell['range']]})
    extent = max(cell['slot'] for cell in cells) + 1
    proposal = draft(db, {'id': data['id'], 'band': band, 'pane': data['pane'],
                          'extent': extent, 'stock': data['stock'], 'cells': cells})
    return commit_frame(db, proposal)


def check_frame(db, key):
    record = frame(db, key)
    return {**record, 'colors': profile(record['cells']), 'segments': borders(record['cells']),
            'evidence': source_spans(record['cells'])}


def trace_cell(db, key, index):
    record = frame(db, key)
    step = number(int(index), 0, record['extent'] - 1)
    coordinates = record['cells'][step]['witness']
    detail = [original(db, {'band': record['band'], 'start': a, 'end': b}) for a,b in coordinates]
    return {'card': key, 'slot': step, 'sources': detail}


def compare_frames(db, data):
    fields(data, 'first', 'second')
    a,b = [frame(db, label(data[name])) for name in ('first','second')]
    return {'first': a['id'], 'second': b['id'], 'same_band': a['band'] == b['band'],
            'different_slots': align(a['cells'], b['cells'])}


def tally_cards(db, band):
    """Show what material is needed for all drafts tied to a physical tape."""
    source = inventory(db, band)
    batches = db.execute('SELECT id FROM forms WHERE band=? ORDER BY id', (band,))
    stock = {}
    details = []
    for row in batches:
        card = frame(db, row['id'])
        wanted = {}
        for cell in card['cells']:
            for side in ('front', 'rear'):
                tone = cell[side]
                wanted[tone] = wanted.get(tone, 0) + 1
                stock[tone] = stock.get(tone, 0) + 1
        details.append({'card': card['id'], 'stock': card['stock'], 'width': card['extent'], 'need': wanted})
    return {'band': band, 'digest': source['digest'], 'assignments': details, 'total_need': stock}


def compare_evidence(db, data):
    fields(data, 'first', 'second')
    left, right = (frame(db, label(data[key])) for key in ('first', 'second'))
    if (left['band'], left['extent']) != (right['band'], right['extent']):
        raise RequestError('evidence comparison needs the same sealed band and frame width')
    changed = []
    for first, second in zip(left['cells'], right['cells'], strict=True):
        a = set(map(tuple, first['witness']))
        b = set(map(tuple, second['witness']))
        if a != b:
            changed.append({'slot': first['slot'], 'removed': sorted(a-b), 'added': sorted(b-a)})
    return {'first': left['id'], 'second': right['id'], 'changes': changed}


def audit_holes(db, key):
    record = frame(db, key)
    tape = inventory(db, record['band'])
    referenced = [False] * tape['length']
    for cell in record['cells']:
        for start, end in cell['witness']:
            for index in range(start, end):
                referenced[index] = True
    ranges = []
    at = 4
    while at < len(referenced):
        if referenced[at]:
            at += 1
            continue
        start = at
        while at < len(referenced) and not referenced[at]:
            at += 1
        ranges.append([start,at])
    return {'card': key, 'unreferenced': ranges, 'covered_bytes': sum(referenced)}


def cards_for_pane(db, pane):
    source = book(db, pane)
    listing = db.execute('SELECT id,band,extent,stock FROM forms WHERE pane=? ORDER BY band,id', (pane,))
    return {'pane': pane, 'edition': source['edition'], 'cards': [dict(row) for row in listing]}
