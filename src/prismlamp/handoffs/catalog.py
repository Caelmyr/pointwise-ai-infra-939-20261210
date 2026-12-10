"""Locate gallery or workshop copies without mixing incompatible fixtures."""
from ..bands import inventory
from ..formats import fields, label, lookup, sequence
from ..metering import reading_log
from ..store import RequestError
from .vouchers import display_record, receipt, verify

USES = ('gallery', 'workshop')


def use_book(db, mode):
    use = lookup(mode, USES)
    picked = []
    for row in db.execute('SELECT id FROM handoffs ORDER BY id'):
        one = receipt(db,row['id'])
        if one['use'] == use:
            picked.append({'id': one['id'], 'mount': one['mount'], 'box':one['box'], 'product':one['product']})
    return {'use': use, 'accepted': picked}


def visitors(db, data):
    fields(data,'receipts','use')
    wanted = lookup(data['use'], USES)
    ids = sequence(data['receipts'],1,64)
    by_receipt = [label(item) for item in ids]
    if len(set(by_receipt)) != len(by_receipt):
        raise RequestError('a receipt is listed twice')
    return {'use': wanted, 'eligible': [key for key in by_receipt if verify(db,key)['use'] == wanted]}


def verify_source(db, band):
    status = inventory(db,band)
    observed = []
    sql = 'SELECT h.id FROM handoffs h JOIN hanging s ON h.hanger=s.id JOIN media m ON m.id=s.product JOIN forms f ON f.id=m.form WHERE f.band=? ORDER BY h.id'
    for row in db.execute(sql, (band,)):
        detail = receipt(db,row['id'])
        observed.append({'receipt': detail['id'], 'same_original': detail['band_digest'] == status['digest'],
                         'product': detail['product'], 'use': detail['use']})
    return {'band': band, 'digest': status['digest'], 'linked_receipts': observed}


def inspection_schedule(db,mount):
    claims = display_record(db,mount)
    observations = reading_log(db,mount)
    used = {cert['reading'] for cert in claims['signed']}
    return {'mount': mount, 'phase': claims['phase'], 'accepted': sorted(used),
            'eligible_unclaimed': [key for key in observations['passing'] if key not in used],
            'failed': [x['id'] for x in observations['observations'] if not x['agrees']]}


def verify_packet(db, data):
    """Review the current collection receipts and report absent receipts together."""
    fields(data, 'receipts')
    checks = []
    missing = []
    for key in dict.fromkeys(label(name) for name in sequence(data['receipts'],1,64)):
        try:
            checks.append(verify(db,key))
        except RequestError as error:
            if error.http != 404:
                raise
            missing.append(key)
    return {'verified': checks, 'missing': missing, 'pass': not missing and all(item['valid'] for item in checks)}


def rollup(db, data):
    """Compare received proofs of the same source without coalescing the goods."""
    fields(data, 'first', 'second')
    a,b = [receipt(db,label(data[name])) for name in ('first','second')]
    a_channels = set(a['actual_sheets'])
    b_channels = set(b['actual_sheets'])
    if len(a['actual_light']) != len(b['actual_light']):
        raise RequestError('cannot align receipt light of different widths')
    differing_light = []
    for index,(prior,later) in enumerate(zip(a['actual_light'], b['actual_light'], strict=True)):
        if prior != later:
            differing_light.append({'slot': index, 'first': prior, 'second': later})
    return {'first': a['id'], 'second': b['id'], 'same_source': a['band_digest'] == b['band_digest'],
            'use': [a['use'], b['use']], 'sheet_names': [sorted(a_channels), sorted(b_channels)],
            'identical_light': not differing_light, 'diff': differing_light}


def separate_views(db, data):
    """Return actual evidence for a pane from a signed classroom observation."""
    from ..formats import number

    fields(data,'receipt','slot')
    document = receipt(db,label(data['receipt']))
    requested = number(data['slot'], 0, len(document['actual_light']) - 1)
    leaves = []
    for name, values in document['actual_sheets'].items():
        leaves.append({'leaf': name, 'read_color': values[requested]})
    return {'receipt': document['id'], 'box': document['box'], 'slot': requested,
            'light': document['actual_light'][requested], 'leaves': leaves, 'recognized_use': document['use']}


def accepted_on_pedestal(db, pedestal):
    from ..lightboxes import local_slots

    boxes = local_slots(db, pedestal)['boxes']
    counts = {'gallery': 0, 'workshop': 0}
    exhibits = []
    for setup in boxes:
        rows = db.execute('SELECT h.id FROM handoffs h JOIN hanging r ON h.hanger=r.id WHERE r.box=? ORDER BY h.id', (setup['id'],))
        receipts = []
        for row in rows:
            data = receipt(db,row['id'])
            counts[data['use']] += 1
            receipts.append({'id':data['id'],'use':data['use'],'product':data['product']})
        exhibits.append({'box': setup['id'], 'receipt_count': len(receipts), 'receipts': receipts})
    return {'pedestal': pedestal, 'by_use': counts, 'fixtures': exhibits}
