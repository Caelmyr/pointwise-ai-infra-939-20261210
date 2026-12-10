"""Freeze actual emitted sheets next to their immutable fabrication record."""
import json

from ..apertures import frame
from ..apertures import profile
from ..bands import inventory
from ..formats import fields, label
from ..store import RequestError, encode, require
from .ppm import compare_strips, encode_strip, read_strip, summary


def product(db, key):
    row = require(db, 'SELECT manifest FROM media WHERE id=?', (key,), 'slide set')
    return json.loads(row['manifest'])


def plate(db, key, leaf):
    return require(db, 'SELECT image FROM plates WHERE batch=? AND leaf=?', (key,leaf), 'fabricated leaf')['image']


def manufacture(db, data):
    fields(data, 'id', 'card')
    key, card = label(data['id']), label(data['card'])
    box = frame(db, card)
    old = db.execute('SELECT id,form FROM media WHERE id=? OR form=?', (key,card)).fetchall()
    if old:
        if len(old) == 1 and (old[0]['id'], old[0]['form']) == (key, card):
            return product(db, key)
        raise RequestError('fabrication number or frame already used')
    bands = profile(box['cells'])
    sheets = ['light'] if box['stock'] == 'fused' else ['front','rear']
    content = {leaf: encode_strip(bands[leaf]) for leaf in sheets}
    source = inventory(db, box['band'])
    manifest = {'id': key, 'card': card, 'band': box['band'], 'digest': source['digest'],
                'stock': box['stock'], 'width': box['extent'], 'leaves': [summary(leaf, binary) for leaf,binary in content.items()],
                'rgb_prediction': bands['light']}
    db.execute('INSERT INTO media VALUES(?,?,?)', (key,card,encode(manifest)))
    db.executemany('INSERT INTO plates VALUES(?,?,?)', ((key,leaf,blob) for leaf,blob in content.items()))
    return manifest


def export_info(db, key, leaf):
    image = plate(db, key, leaf)
    return {'id': key, **summary(leaf, image), 'hex': image.hex(), 'colors': read_strip(image)}


def shelf(db, card):
    frame(db, card)
    made = db.execute('SELECT id FROM media WHERE form=?', (card,)).fetchone()
    if made is None:
        return {'card': card, 'fabricated': False}
    present = product(db, made['id'])
    proofs = []
    for row in present['leaves']:
        actual = plate(db, present['id'], row['leaf'])
        proofs.append({'leaf': row['leaf'], 'printed_and_matches': summary(row['leaf'],actual) == row})
    return {'card': card, 'fabricated': True, 'id': made['id'], 'sheets': proofs}


def compare(db, data):
    fields(data, 'first', 'first_leaf', 'second', 'second_leaf')
    a = plate(db, label(data['first']), label(data['first_leaf']))
    b = plate(db, label(data['second']), label(data['second_leaf']))
    return {'first': data['first'], 'second': data['second'], 'different': compare_strips(a,b)}


def proof_bundle(db, key):
    """Inspect every archived leaf and its optical composition after fabrication."""
    from ..filters import transmit

    saved = product(db, key)
    leaves = {}
    checks = {}
    for row in saved['leaves']:
        name = row['leaf']
        binary = plate(db, key, name)
        leaves[name] = read_strip(binary)
        checks[name] = summary(name, binary) == row
    if saved['stock'] == 'fused':
        light = leaves['light']
    else:
        layers = zip(leaves['front'], leaves['rear'], strict=True)
        light = [transmit([near, far]) for near, far in layers]
    agrees = light == saved['rgb_prediction']
    return {'id': key, 'leaf_integrity': checks, 'formed_light': light,
            'projection_matches': agrees, 'usable': agrees and all(checks.values())}


def window_export(db, data):
    """Extract a contiguous inspection strip without changing the issued PPM."""
    from ..formats import number

    fields(data, 'product', 'leaf', 'start', 'end')
    name, leaf = label(data['product']), label(data['leaf'])
    pixels = read_strip(plate(db, name, leaf))
    a = number(data['start'], 0, len(pixels) - 1)
    b = number(data['end'], a + 1, len(pixels))
    out = encode_strip(pixels[a:b])
    return {'id': name, 'leaf': leaf, 'range': [a, b], 'hex': out.hex(), 'colors': pixels[a:b]}


def shipped_leaves(db, band):
    """Find the material quantities traceable to one original scan band."""
    source = inventory(db, band)
    query = 'SELECT m.id FROM media m JOIN forms f ON m.form=f.id WHERE f.band=? ORDER BY m.id'
    orders = []
    sheets = 0
    for row in db.execute(query, (band,)):
        record = product(db, row['id'])
        amount = len(record['leaves'])
        orders.append({'product': record['id'], 'stock': record['stock'], 'sheets': amount, 'width': record['width']})
        sheets += amount
    return {'band': band, 'digest': source['digest'], 'products': orders, 'total_sheets': sheets}


def scanned_leaf(db, data):
    from .ppm import read_comparison

    fields(data, 'product', 'leaf', 'capture')
    key = label(data['product'])
    leaf = label(data['leaf'])
    mismatches = read_comparison(plate(db, key, leaf), data['capture'])
    return {'id': key, 'leaf': leaf, 'mismatches': mismatches, 'same': not mismatches}


def manifest_digests(db,key):
    record = product(db,key)
    members = [{field: leaf[field] for field in ('leaf','sha256','bytes')} for leaf in record['leaves']]
    return {'product': key, 'source_digest': record['digest'], 'members': members}
