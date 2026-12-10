"""Three channel toy-lamp filter references."""
from ..formats import fields, lookup, number, sequence
from ..store import RequestError

MASKS = {'K': 0, 'B': 1, 'G': 2, 'C': 3, 'R': 4, 'M': 5, 'Y': 6, 'W': 7}
STOCK = frozenset('WCMY')
NAMES = {mask: token for token, mask in MASKS.items()}
PRIMARY = ('red', 'green', 'blue')


def filter_mask(value):
    return MASKS[lookup(value, STOCK)]


def color_mask(value):
    return MASKS[lookup(value, tuple(MASKS))]


def transmit(pair):
    front, rear = sequence(pair, 2, 2)
    return NAMES[filter_mask(front) & filter_mask(rear)]


def rgb(tone):
    mask = color_mask(tone)
    return [255 if mask & notch else 0 for notch in (4, 2, 1)]


def from_rgb(levels):
    triple = sequence(levels, 3, 3)
    code = 0
    for switch, level in zip((4, 2, 1), triple, strict=True):
        number(level, 0, 255)
        if level not in (0, 255):
            raise RequestError('toy lamps report digital channel readings only')
        if level:
            code |= switch
    return NAMES[code]


def counts(tones):
    uses = {name: 0 for name in PRIMARY}
    for tone in tones:
        for name, intensity in zip(PRIMARY, rgb(tone), strict=True):
            if intensity:
                uses[name] += 1
    return uses


def extinction(data):
    fields(data, 'front', 'rear')
    a, b = filter_mask(data['front']), filter_mask(data['rear'])
    return {'front': data['front'], 'rear': data['rear'], 'combined': NAMES[a & b],
            'only_front': NAMES[a & ~b], 'only_rear': NAMES[b & ~a]}


def swatch_series(data):
    fields(data, 'tone', 'slots')
    tone, positions = data['tone'], sequence(data['slots'], 1, 64)
    present = color_mask(tone)
    result = [idx for idx, channel in enumerate(positions) if color_mask(channel) & present == present]
    return {'tone': tone, 'indices': result}


def transmission_loss(data):
    """Count which material was responsible for blocking each channel."""
    fields(data, 'front', 'rear')
    front = sequence(data['front'], 1, 64)
    rear = sequence(data['rear'], len(front), len(front))
    missing = {key: {'front': [], 'rear': [], 'both': []} for key in PRIMARY}
    for slot, (upper, lower) in enumerate(zip(front, rear, strict=True)):
        a, b = filter_mask(upper), filter_mask(lower)
        for channel, bit in zip(PRIMARY, (4, 2, 1), strict=True):
            if (a & bit) and (b & bit):
                continue
            reason = 'front' if b & bit else 'rear' if a & bit else 'both'
            missing[channel][reason].append(slot)
    return {'width': len(front), 'blocked': missing}
