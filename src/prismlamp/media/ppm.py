"""One-row binary PPM is the swatch exchange format at the fabrication desk."""
from hashlib import sha256
import re

from ..filters import from_rgb, rgb
from ..formats import sequence
from ..store import RequestError

HEADER = re.compile(rb'P6\n([1-9][0-9]?) 1\n255\n')


def encode_strip(tones):
    row = sequence(tones, 1, 64)
    pixels = bytes(channel for tone in row for channel in rgb(tone))
    return f'P6\n{len(row)} 1\n255\n'.encode('ascii') + pixels


def read_strip(image):
    match = HEADER.match(image)
    if not match:
        raise RequestError('sample sheet must use the classroom P6 layout')
    width = int(match[1])
    body = image[match.end():]
    if width > 64 or len(body) != width * 3:
        raise RequestError('pixel count does not match sheet width')
    return [from_rgb(list(body[index:index + 3])) for index in range(0, len(body), 3)]


def summary(name, binary):
    return {'leaf': name, 'sha256': sha256(binary).hexdigest(), 'bytes': len(binary),
            'slots': len(read_strip(binary))}


def compare_strips(first, second):
    a, b = read_strip(first), read_strip(second)
    if len(a) != len(b):
        raise RequestError('comparison needs matched strip widths')
    mismatches = []
    for slot, (old,new) in enumerate(zip(a,b,strict=True)):
        if old != new:
            mismatches.append({'slot': slot, 'left': old, 'right': new})
    return mismatches


def read_hex_image(value):
    if not isinstance(value, str) or len(value) > 512 or not re.fullmatch(r'(?:[0-9a-fA-F]{2})+',value):
        raise RequestError('expected one digitized PPM strip in hexadecimal')
    return read_strip(bytes.fromhex(value))


def read_comparison(expected, captured):
    printed = read_strip(expected)
    scanned = read_hex_image(captured)
    if len(printed) != len(scanned):
        raise RequestError('scanned strip width differs from fabricated strip')
    return compare_strips(expected, encode_strip(scanned))
