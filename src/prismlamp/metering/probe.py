"""Normalize measured panes and compare actual light with fabricated colors."""
from ..filters import color_mask, counts, transmit
from ..formats import fields, sequence
from ..store import RequestError


def tones(array, width):
    values = sequence(array, width, width)
    for color in values:
        color_mask(color)
    return values


def evaluate(fabrication, plate_samples, actual):
    fields(actual, 'light', 'sheets')
    width = fabrication['width']
    lit = tones(actual['light'], width)
    leaves = actual['sheets']
    if not isinstance(leaves, dict) or set(leaves) != set(plate_samples):
        raise RequestError('reading must identify the actual manufactured leaves')
    visible = {name: tones(leaves[name], width) for name in plate_samples}
    delta = changes(fabrication['rgb_prediction'], lit)
    leaf_delta = {name: changes(want, visible[name]) for name,want in plate_samples.items()}
    return {'light': lit, 'sheets': visible, 'light_mismatches': delta,
            'sheet_mismatches': leaf_delta, 'matches': not (delta or any(leaf_delta.values()))}


def changes(expected, observed):
    return [{'slot': slot, 'expected': a, 'observed': b}
            for slot,(a,b) in enumerate(zip(expected,observed,strict=True)) if a != b]


def diagnose_layers(a,b):
    paired = [transmit([first, second]) for first,second in zip(a,b,strict=True)]
    return {'light': paired, 'front': counts(a), 'rear': counts(b), 'overlap': counts(paired)}


def hypothetical(data):
    fields(data, 'front', 'rear')
    width = len(sequence(data['front'], 1, 64))
    return diagnose_layers(tones(data['front'],width),tones(data['rear'],width))


def between_readings(a,b):
    if a['hanger'] != b['hanger'] or len(a['light']) != len(b['light']):
        raise RequestError('choose readings of the same installed frame')
    return {'mount': a['hanger'], 'first': a['id'], 'second': b['id'],
            'different_light': changes(a['light'],b['light']),
            'different_sheets': {name: changes(a['sheets'][name], b['sheets'][name]) for name in a['sheets']}}


def misalignment(data):
    """Compare a scan to likely shift directions without certifying a fix."""
    fields(data,'expected','observed')
    expected = sequence(data['expected'], 1, 64)
    width = len(expected)
    observed = tones(data['observed'], width)
    tones(expected,width)
    fits = []
    for displacement in range(-1, 2):
        common = 0
        correct = 0
        for slot, expected_color in enumerate(expected):
            index = slot + displacement
            if not 0 <= index < width:
                continue
            common += 1
            correct += observed[index] == expected_color
        fits.append({'offset': displacement, 'overlap': common, 'matches': correct})
    return {'width': width, 'hypotheses': fits, 'exact': expected == observed}
