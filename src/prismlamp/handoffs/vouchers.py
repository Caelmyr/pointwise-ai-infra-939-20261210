"""Permanent display acceptance depends on independent measured light."""
from hashlib import sha256
import json

from ..formats import fields, label
from ..lightboxes import inspect
from ..media import product
from ..metering import sample
from ..store import RequestError, encode, require


def receipt(db, key):
    row = require(db, 'SELECT slip FROM handoffs WHERE id=?', (key,), 'signed lightbox receipt')
    return json.loads(row['slip'])


def proof(rig, measurement, item):
    if measurement['hanger'] != rig['id'] or not measurement['agrees']:
        raise RequestError('a matching installed frame measurement is required')
    payload = {'mount': rig['id'], 'box': rig['box'], 'lamp': rig['lamp'], 'product': item['id'],
               'band_digest': item['digest'], 'reading': measurement['id'],
               'face': measurement.get('face', 'front'),
               'use': 'gallery' if item['stock'] == 'fused' else 'workshop',
               'actual_light': measurement['light'], 'actual_sheets': measurement['sheets']}
    return dict(payload, evidence=sha256(encode(payload).encode()).hexdigest())


def release(db, data):
    fields(data, 'id', 'mount', 'reading')
    key, hanger, reading = (label(data[name]) for name in ('id','mount','reading'))
    rig = inspect(db,hanger)
    measurement = sample(db,reading)
    expected = proof(rig,measurement,product(db,rig['product']))
    desired = {'id': key, **expected}
    borrowed = db.execute('SELECT id,slip FROM handoffs WHERE id=? OR (hanger=? AND reading=?)',
                          (key,hanger,reading)).fetchall()
    if borrowed:
        if len(borrowed) == 1 and json.loads(borrowed[0]['slip']) == desired:
            return desired
        raise RequestError('lightbox receipt or observation was already signed')
    if rig['phase'] != 'lit':
        raise RequestError('frame must be mounted to sign new acceptance')
    if measurement.get('face','front') != rig['face']:
        raise RequestError('reading faces the other side of the frame')
    db.execute('INSERT INTO handoffs VALUES(?,?,?,?)', (key,hanger,reading,encode(desired)))
    return desired


def verify(db,key):
    document = receipt(db,key)
    rig = inspect(db,document['mount'])
    comparison = proof(rig,sample(db,document['reading']),product(db,document['product']))
    return {'id': key, 'valid': document == {'id': key, **comparison},
            'still_mounted': rig['phase'] == 'lit', 'use': document['use'],
            'face': document.get('face', 'front')}


def display_record(db, hanger):
    rig = inspect(db,hanger)
    rows = db.execute('SELECT id FROM handoffs WHERE hanger=? ORDER BY id', (hanger,))
    out = [receipt(db,row['id']) for row in rows]
    return {'mount': hanger, 'phase': rig['phase'], 'signed': out}


def receipt_index(db, data):
    """Search signed examples across tracked fixtures by their stable identifiers."""
    fields(data, 'box', 'product')
    box = label(data['box']) if data['box'] is not None else None
    fabrication = label(data['product']) if data['product'] is not None else None
    sql = 'SELECT h.slip FROM handoffs h JOIN hanging s ON s.id=h.hanger WHERE (? IS NULL OR s.box=?) AND (? IS NULL OR s.product=?) ORDER BY h.id'
    results = [json.loads(row['slip']) for row in db.execute(sql, (box,box,fabrication,fabrication))]
    return {'box': box, 'product': fabrication, 'receipts': results, 'total': len(results)}
