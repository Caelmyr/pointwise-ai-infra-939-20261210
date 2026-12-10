"""Validate numbered filter apertures before a maker commits the frame."""
from ..filters import filter_mask, transmit
from ..formats import fields, number, sequence
from ..store import RequestError


def arrange(rows, width, source_size):
    mapped = {}
    for raw in sequence(rows, width, width):
        fields(raw, 'slot', 'front', 'rear', 'witness')
        idx = number(raw['slot'], 0, width - 1)
        front, rear = raw['front'], raw['rear']
        filter_mask(front)
        filter_mask(rear)
        if idx in mapped:
            raise RequestError('aperture occurs twice on one frame')
        spans = []
        for item in sequence(raw['witness'], 1, 3):
            lo, hi = sequence(item, 2, 2)
            spans.append([number(lo, 4, source_size - 1), number(hi, lo + 1, source_size)])
        mapped[idx] = {'slot': idx, 'front': front, 'rear': rear, 'witness': spans}
    return [mapped[i] for i in range(width)]


def profile(cells):
    return {'light': [transmit([row['front'], row['rear']]) for row in cells],
            'front': [row['front'] for row in cells], 'rear': [row['rear'] for row in cells]}


def borders(cells):
    projected = profile(cells)['light']
    starts = [0]
    for slot in range(1, len(projected)):
        if projected[slot] != projected[slot - 1]:
            starts.append(slot)
    return [{'range': [a, b], 'color': projected[a]}
            for a,b in zip(starts, starts[1:] + [len(cells)], strict=True)]


def source_spans(cells):
    slots = {}
    for row in cells:
        for a,b in row['witness']:
            slots.setdefault((a,b), []).append(row['slot'])
    return [{'range': list(span), 'apertures': users} for span, users in sorted(slots.items())]


def align(first, second):
    a, b = profile(first), profile(second)
    if len(a['light']) != len(b['light']):
        raise RequestError('frame widths differ')
    summary = {}
    for layer, tones in a.items():
        summary[layer] = [i for i, tone in enumerate(tones) if b[layer][i] != tone]
    return summary
