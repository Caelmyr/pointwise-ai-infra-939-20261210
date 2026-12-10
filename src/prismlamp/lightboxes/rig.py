"""Physical slide fit and lamp configuration."""
from ..formats import fields, label, lookup, number
from ..store import RequestError, require

KITS = ('permanent', 'teaching')


def register(db, data):
    fields(data, 'id', 'kit', 'width', 'lamp', 'pedestal')
    name = label(data['id'])
    kit = lookup(data['kit'], KITS)
    width = number(data['width'], 1, 64)
    lamp = label(data['lamp'])
    pedestal = label(data['pedestal'])
    db.execute('INSERT OR IGNORE INTO boxes VALUES(?,?,?,?,?)', (name,kit,width,lamp,pedestal))
    saved = lightbox(db, name)
    if saved != data:
        raise RequestError('physical lightbox label is already registered')
    return saved


def lightbox(db, key):
    return require(db, 'SELECT * FROM boxes WHERE id=?', (key,), 'lightbox')


def fit(bench, fabrication):
    matches = []
    style = {'fused': 'permanent', 'loose': 'teaching'}[fabrication['stock']]
    if bench['kit'] != style:
        matches.append('fixture')
    if bench['width'] != fabrication['width']:
        matches.append('aperture_count')
    return {'box': bench['id'], 'product': fabrication['id'], 'fits': not matches, 'differing': matches}


def nearest(db, specification):
    matches = []
    for raw in db.execute('SELECT * FROM boxes ORDER BY id'):
        report = fit(dict(raw), specification)
        matches.append({**report, 'pedestal': raw['pedestal']})
    return {'product': specification['id'], 'stations': matches}


def local_slots(db, pedestal):
    matches = [dict(record) for record in db.execute('SELECT * FROM boxes WHERE pedestal=? ORDER BY id', (pedestal,))]
    return {'pedestal': pedestal, 'boxes': matches}


def lamp_inventory(db, lamp):
    boxes = []
    for row in db.execute('SELECT * FROM boxes WHERE lamp=? ORDER BY pedestal,id', (lamp,)):
        boxes.append({'box': row['id'], 'width': row['width'], 'station_type': row['kit'], 'pedestal': row['pedestal']})
    return {'lamp': lamp, 'fixtures': boxes}


def fit_neighbors(db, data, product_lookup):
    fields(data, 'product', 'pedestal')
    item = product_lookup(db, label(data['product']))
    pedestal = label(data['pedestal'])
    checks = local_slots(db, pedestal)['boxes']
    reports = []
    for box in checks:
        info = fit(box, item)
        info['width_gap'] = box['width'] - item['width']
        reports.append(info)
    reports.sort(key=lambda row: (not row['fits'], abs(row['width_gap']), row['box']))
    return {'product': item['id'], 'pedestal': pedestal, 'fixtures': reports}


def production_fit(db, data, product_lookup):
    fields(data,'box','products')
    from ..formats import sequence

    bench = lightbox(db,label(data['box']))
    listing = sequence(data['products'],1,64)
    reports = [fit(bench, product_lookup(db,label(key))) for key in listing]
    return {'box': bench['id'], 'checks': reports, 'common_kit': all(row['fits'] for row in reports)}
