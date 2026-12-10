"""Record independent observations of light and the fabricated leaves."""
import json

from ..filters import counts
from ..formats import fields, label
from ..lightboxes import inspect, mounted
from ..media import plate, product
from ..media import read_strip
from ..store import RequestError, encode, require
from .probe import between_readings, evaluate


def sample(db,key):
    row = require(db, 'SELECT * FROM readings WHERE id=?', (key,), 'light observation')
    return {'id': key, 'hanger': row['hanger'], 'agrees': bool(row['agrees']), **json.loads(row['actual'])}


def assess(db, data, face=None):
    fields(data, 'id', 'mount', 'lamp', 'light', 'sheets')
    key, hanger, lamp = (label(data[name]) for name in ('id','mount','lamp'))
    rig = inspect(db, hanger)
    if rig['lamp'] != lamp:
        raise RequestError('reported lamp does not match this physical station')
    face = face or rig['face']
    item = product(db, rig['product'])
    pixels = {leaf: read_strip(plate(db,item['id'],leaf)) for leaf in rig['expected_leaves']}
    if face == 'back':
        item = {**item, 'rgb_prediction': item['rgb_prediction'][::-1]}
        pixels = {leaf: tones[::-1] for leaf, tones in pixels.items()}
    trial = evaluate(item, pixels, {'light': data['light'], 'sheets': data['sheets']})
    return {'id': key, 'hanger': hanger, 'lamp': lamp, 'face': face, **trial}


def collect(db,data):
    fields(data, 'id', 'mount', 'lamp', 'light', 'sheets')
    key = label(data['id'])
    previous = db.execute('SELECT actual,hanger FROM readings WHERE id=?', (key,)).fetchone()
    face = json.loads(previous['actual']).get('face') if previous else None
    trial = assess(db, data, face=face)
    trial.pop('id')
    hanger = trial.pop('hanger')
    packed = encode(trial)
    if previous is not None:
        if (previous['actual'],previous['hanger']) != (packed,hanger):
            raise RequestError('sample number was used for other observed light')
        return sample(db,key)
    if mounted(db,hanger)['phase'] != 'lit':
        raise RequestError('light cannot be measured on a removed frame')
    db.execute('INSERT INTO readings VALUES(?,?,?,?)', (key,hanger,packed,int(trial['matches'])))
    return sample(db,key)


def reading_log(db,hanger):
    mounted(db,hanger)
    rows = db.execute('SELECT id FROM readings WHERE hanger=? ORDER BY rowid', (hanger,))
    observations = [sample(db,row['id']) for row in rows]
    return {'mount': hanger, 'observations': observations, 'passing': [v['id'] for v in observations if v['agrees']]}


def spectrum_log(db,hanger):
    log = reading_log(db, hanger)
    chart = [{'id': row['id'], 'counts': counts(row['light']), 'reconciled': row['agrees']}
             for row in log['observations']]
    return {'mount': hanger, 'lamp_readings': chart}


def compare_readings(db,data):
    fields(data,'first','second')
    return between_readings(*(sample(db,label(data[key])) for key in ('first','second')))


def aperture_review(db, hanger):
    """Identify recurring issues by actual lamp aperture and material layer."""
    mounted_detail = inspect(db,hanger)
    item = product(db,mounted_detail['product'])
    slots = [{'slot': n, 'seen': 0, 'off_light': [], 'off_material': {leaf: [] for leaf in mounted_detail['expected_leaves']}}
             for n in range(item['width'])]
    for evidence in reading_log(db,hanger)['observations']:
        key = evidence['id']
        for slot in slots:
            slot['seen'] += 1
        for issue in evidence['light_mismatches']:
            slots[issue['slot']]['off_light'].append(key)
        for leaf, mismatches in evidence['sheet_mismatches'].items():
            for issue in mismatches:
                slots[issue['slot']]['off_material'][leaf].append(key)
    return {'mount': hanger, 'box': mounted_detail['box'], 'apertures': slots}


def station_check(db, station):
    from ..lightboxes import worklist

    assigned = worklist(db,station)
    lamps = []
    for rig in assigned['mountings']:
        seen = reading_log(db,rig['id'])
        accepted = len(seen['passing'])
        total = len(seen['observations'])
        lamps.append({'mount': rig['id'], 'operator': rig['operator'], 'phase': rig['phase'],
                      'readings': total, 'matched': accepted, 'unmatched': total - accepted})
    return {'station': station, 'lamp': assigned['lamp'], 'log': lamps}


def last_accepted_values(db, hanger):
    mounted(db, hanger)
    current = db.execute('SELECT id FROM readings WHERE hanger=? AND agrees=1 ORDER BY rowid DESC LIMIT 1', (hanger,)).fetchone()
    if current is None:
        return {'mount': hanger, 'reading': None, 'channels': None}
    evidence = sample(db,current['id'])
    return {'mount': hanger, 'reading': current['id'], 'channels': counts(evidence['light'])}


def from_lamp(db, lamp):
    sql = '''SELECT r.id FROM readings r JOIN hanging h ON h.id=r.hanger
             JOIN boxes b ON h.box=b.id WHERE b.lamp=? ORDER BY r.rowid'''
    found = [sample(db,row['id']) for row in db.execute(sql,(lamp,))]
    return {'lamp': lamp, 'capture_count': len(found), 'observations': found}
