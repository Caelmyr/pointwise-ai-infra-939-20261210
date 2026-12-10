"""Choose the reader that matches a sealed tape's header."""
from itertools import chain

from . import interleave, plain


def decode(pieces):
    """Read a complete tape; return its format name and decoded cells."""
    parts = iter(pieces)
    head, buffered = b'', []
    for part in parts:
        buffered.append(part)
        head += part
        if len(head) >= len(interleave.HEADER):
            break
    stream = chain(buffered, parts)
    if head[:len(interleave.HEADER)] == interleave.HEADER:
        return 'CF1', interleave.decode(stream)
    return 'CF0', plain.decode(stream)
