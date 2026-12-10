"""Accumulate scan ranges and preserve original byte coordinates."""
from hashlib import sha256
import re

from ..formats import fields, label, number
from ..store import RequestError, require
from . import scan

MAX_BYTES = 32768


def inventory(db, band):
    record = require(db, 'SELECT * FROM bands WHERE id=?', (band,), 'band')
    spans = []
    for part in db.execute('SELECT start,length(payload) AS width FROM runs WHERE band=? ORDER BY start', (band,)):
        spans.append([part['start'], part['start'] + part['width']])
    gaps, edge = [], 0
    for start, end in spans:
        if start > edge:
            gaps.append([edge, start])
        edge = end
    if edge < record['length']:
        gaps.append([edge, record['length']])
    return dict(record, spans=spans, gaps=gaps)


def ingest(db, data):
    fields(data, 'band', 'length', 'offset', 'hex')
    band = label(data['band'])
    count = number(data['length'], 1, MAX_BYTES)
    start = number(data['offset'], 0, count - 1)
    wire = data['hex']
    if not isinstance(wire, str) or len(wire) > 2 * count or not re.fullmatch(r'(?:[0-9A-Fa-f]{2})+', wire):
        raise RequestError('fragment needs pairs of hex characters')
    payload = bytes.fromhex(wire)
    end = start + len(payload)
    if end > count:
        raise RequestError('fragment exceeds declared length')
    db.execute('INSERT OR IGNORE INTO bands(id,length) VALUES(?,?)', (band, count))
    previous = require(db, 'SELECT * FROM bands WHERE id=?', (band,), 'band')
    if previous['length'] != count:
        raise RequestError('band length conflicts with the first fragment')
    left = db.execute('SELECT start,payload FROM runs WHERE band=? AND start<=? ORDER BY start DESC LIMIT 1',
                      (band, start)).fetchone()
    if left is not None and left['start'] + len(left['payload']) > start:
        if (left['start'], left['payload']) == (start, payload):
            return dict(previous, range=[start,end])
        raise RequestError('fragment overlaps another original range')
    right = db.execute('SELECT start FROM runs WHERE band=? AND start>? AND start<? LIMIT 1',
                       (band, start, end)).fetchone()
    if right is not None:
        raise RequestError('fragment overlaps another original range')
    if previous['digest']:
        raise RequestError('band is already sealed')
    db.execute('INSERT INTO runs VALUES(?,?,?)', (band, start, payload))
    return dict(previous, range=[start,end])


def fragments(db, band):
    for row in db.execute('SELECT payload FROM runs WHERE band=? ORDER BY start', (band,)):
        yield row['payload']


def seal(db, data):
    fields(data, 'band')
    band = label(data['band'])
    state = inventory(db, band)
    if state['gaps']:
        raise RequestError('seal requires all physical ranges')
    digest = sha256()
    for part in fragments(db, band):
        digest.update(part)
    db.execute('UPDATE bands SET digest=? WHERE id=?', (digest.hexdigest(), band))
    return inventory(db, band)


def explain(db, band):
    state = inventory(db, band)
    if state['digest'] is None:
        raise RequestError('inspection requires a sealed band')
    fmt, cells = scan.decode(fragments(db, band))
    return {'band': band, 'digest': state['digest'], 'format': fmt, 'cells': cells}


def original(db, data):
    fields(data, 'band', 'start', 'end')
    band = label(data['band'])
    state = inventory(db, band)
    start = number(data['start'], 0, state['length'] - 1)
    end = number(data['end'], start + 1, state['length'])
    if not state['digest']:
        raise RequestError('original excerpt requires a sealed band')
    pieces = db.execute('SELECT start,payload FROM runs WHERE band=? AND start<? AND start+length(payload)>? ORDER BY start',
                        (band, end, start))
    excerpt = b''.join(row['payload'][max(0,start-row['start']):end-row['start']] for row in pieces)
    return {'band': band, 'range': [start, end], 'hex': excerpt.hex(), 'digest': state['digest']}
