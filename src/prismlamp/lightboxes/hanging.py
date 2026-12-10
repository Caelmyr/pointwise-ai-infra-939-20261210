"""Install and remove a registered fabrication at an independently checked lamp."""
from ..formats import fields, label, lookup
from ..media import product
from ..store import RequestError, require
from .rig import fit, lightbox, nearest

FACES = ('front', 'back')


def mount(db, data):
    fields(data, 'id', 'product', 'box', 'operator')
    work = {key: label(value) for key,value in data.items()}
    item, bench = product(db, work['product']), lightbox(db, work['box'])
    previous = db.execute('SELECT * FROM hanging WHERE id=?', (work['id'],)).fetchone()
    if previous is not None:
        if any(previous[key] != value for key, value in work.items()):
            raise RequestError('mounting number is already used for another slide')
        return dict(previous)
    errors = fit(bench, item)['differing']
    if errors:
        raise RequestError('incompatible mounting: ' + ', '.join(errors))
    other = db.execute("SELECT id FROM hanging WHERE phase='lit' AND (product=? OR box=?)", (item['id'],bench['id'])).fetchone()
    if other is not None:
        raise RequestError('slide or lightbox is already mounted')
    db.execute("INSERT INTO hanging VALUES(?,?,?,?,'lit')", (work['id'],item['id'],bench['id'],work['operator']))
    return mounted(db, work['id'])


def mounted(db, name):
    return require(db, 'SELECT * FROM hanging WHERE id=?', (name,), 'mounting')


def current_face(db, hanger):
    row = db.execute('SELECT face FROM flips WHERE hanger=? ORDER BY rowid DESC LIMIT 1', (hanger,)).fetchone()
    return row['face'] if row else 'front'


def flip(db, data):
    """Register the physical frame turn; resending one operation never toggles back."""
    fields(data, 'id', 'mount', 'operator', 'face')
    key, hanger, operator = (label(data[name]) for name in ('id','mount','operator'))
    face = lookup(data['face'], FACES)
    work = mounted(db, hanger)
    desired = {'id': key, 'hanger': hanger, 'operator': operator, 'face': face}
    previous = db.execute('SELECT * FROM flips WHERE id=?', (key,)).fetchone()
    if previous is not None:
        if dict(previous) != desired:
            raise RequestError('flip number is already used for another turn')
    else:
        if work['phase'] != 'lit':
            raise RequestError('frame must be mounted to turn over')
        db.execute('INSERT INTO flips VALUES(?,?,?,?)', (key, hanger, operator, face))
    return {'id': key, 'mount': hanger, 'operator': operator, 'face': face,
            'current_face': current_face(db, hanger)}


def flip_log(db, hanger):
    work = mounted(db, hanger)
    rows = db.execute('SELECT id,operator,face FROM flips WHERE hanger=? ORDER BY rowid', (hanger,))
    return {'mount': hanger, 'phase': work['phase'], 'current_face': current_face(db, hanger),
            'turns': [dict(row) for row in rows]}


def remove(db, data):
    fields(data, 'mount', 'operator')
    work = mounted(db, label(data['mount']))
    if work['operator'] != label(data['operator']):
        raise RequestError('operator must match the mounted frame')
    db.execute("UPDATE hanging SET phase='removed' WHERE id=?", (work['id'],))
    return mounted(db, work['id'])


def inspect(db, key):
    work = mounted(db, key)
    item, box = product(db, work['product']), lightbox(db, work['box'])
    return {**work, 'face': current_face(db, key), 'fixture': fit(box,item), 'lamp': box['lamp'],
            'expected_leaves': [leaf['leaf'] for leaf in item['leaves']]}


def worklist(db, box):
    station = lightbox(db, box)
    records = [dict(record) for record in db.execute('SELECT * FROM hanging WHERE box=? ORDER BY id', (box,))]
    active = next((r['id'] for r in records if r['phase'] == 'lit'), None)
    return {'box': box, 'lamp': station['lamp'], 'active': active, 'mountings': records}


def available(db, key):
    fabrication = product(db, key)
    checks = nearest(db, fabrication)
    occupied = {row['box'] for row in db.execute("SELECT box FROM hanging WHERE phase='lit'")}
    return {**checks, 'available': [row['box'] for row in checks['stations']
                                    if row['fits'] and row['box'] not in occupied]}


def across_pedestal(db, pedestal):
    from .rig import local_slots

    profile = local_slots(db, pedestal)
    available = {'permanent': [], 'teaching': []}
    active = []
    for entry in profile['boxes']:
        running = worklist(db, entry['id'])['active']
        if running is None:
            available[entry['kit']].append({'id': entry['id'], 'width': entry['width']})
        else:
            installed = mounted(db, running)
            active.append({'id': running, 'product': installed['product'], 'box': installed['box']})
    return {'pedestal': pedestal, 'available': available, 'mounted': active}


def clashes(db, data):
    """Review a proposed installation against the frame and the current shift."""
    fields(data, 'product', 'box')
    item = product(db,label(data['product']))
    box = lightbox(db,label(data['box']))
    inspection = fit(box,item)
    sql = "SELECT id,box,product FROM hanging WHERE phase='lit' AND (box=? OR product=?) ORDER BY id"
    busy = [dict(row) for row in db.execute(sql, (box['id'], item['id']))]
    return {**inspection, 'blocking_mounts': busy, 'ready': inspection['fits'] and not busy}


def frame_moves(db, key):
    item = product(db, key)
    events = []
    sql = 'SELECT h.id,h.phase,h.operator,b.pedestal,b.id AS box FROM hanging h JOIN boxes b ON b.id=h.box WHERE h.product=? ORDER BY h.rowid'
    for row in db.execute(sql, (key,)):
        events.append(dict(row))
    return {'product': key, 'stock': item['stock'], 'last_mounted': events[-1] if events else None,
            'moves': events}


def booth_history(db, data):
    """Look up shifts where a particular operator actually installed slide sets."""
    fields(data, 'operator', 'pedestal')
    name = label(data['operator'])
    stand = label(data['pedestal'])
    query = '''SELECT h.id,h.product,h.box,h.phase,b.lamp FROM hanging h
               JOIN boxes b ON h.box=b.id WHERE h.operator=? AND b.pedestal=? ORDER BY h.rowid'''
    totals = {'lit': 0, 'removed': 0}
    done = []
    for row in db.execute(query, (name,stand)):
        totals[row['phase']] += 1
        done.append(dict(row))
    return {'operator': name, 'pedestal': stand, 'assignments': done, 'totals': totals}
