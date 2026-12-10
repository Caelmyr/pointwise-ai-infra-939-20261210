"""Read CF1 triple-channel interleaved scan tapes without assuming chunk alignment."""
from ..store import RequestError

HEADER = b'CF1\n'
PAINT = 'WCMY'
SPACE = b' \t\r\n'
LIMIT = 32


class Reader:
    def __init__(self):
        self.cursor = 0
        self.stage = 'header'
        self.start = 0
        self.text = ''
        self.channel = ''
        self.tone = ''
        self.queues = {'P': [], 'A': [], 'B': []}
        self.cells = []
        self.seen = set()
        self.sealed = 0
        self.failed = None

    def fault(self, message):
        self.failed = f'{message} at byte {self.cursor}'
        raise RequestError(self.failed)

    def consume_slot(self, character):
        if '0' <= character <= '9':
            self.text += character
            if len(self.text) > 2 or (len(self.text) > 1 and self.text[0] == '0'):
                self.fault('invalid slot number')
        elif character == ';' and self.text:
            slot = int(self.text)
            if slot > 63:
                self.fault('slot exceeds frame capacity')
            if slot in self.seen:
                self.fault('duplicate slot number')
            self.seen.add(slot)
            self.append('P', slot)
            self.stage = 'between'
        else:
            self.fault('expected a decimal slot number then the terminator')

    def consume_tone(self, character):
        if character not in PAINT:
            self.fault('expected a filter tone')
        self.tone = character
        self.stage = 'record-end'

    def append(self, channel, value):
        queue = self.queues[channel]
        if len(queue) >= LIMIT:
            self.fault('segment channel holds over 32 records')
        queue.append((value, [self.start, self.cursor + 1]))

    def close_segment(self):
        depths = {channel: len(queue) for channel, queue in self.queues.items()}
        if not depths['P'] or len(set(depths.values())) != 1:
            self.fault('segment gate needs equal non-empty P/A/B queues')
        for index in range(depths['P']):
            slot, p_range = self.queues['P'][index]
            front, a_range = self.queues['A'][index]
            rear, b_range = self.queues['B'][index]
            self.cells.append({'slot': slot, 'front': front, 'rear': rear,
                               'witness': [p_range, a_range, b_range]})
        self.queues = {'P': [], 'A': [], 'B': []}
        self.sealed += 1

    def seal_tape(self):
        if any(self.queues.values()):
            self.fault('segment is not closed before the final seal')
        if not self.sealed:
            self.fault('final seal needs a closed non-empty tape')
        slots = sorted(cell['slot'] for cell in self.cells)
        if slots != list(range(len(slots))):
            self.fault('aperture numbers must run from zero without gaps')
        self.stage = 'done'

    def consume(self, byte):
        if self.stage == 'header':
            if byte != HEADER[self.cursor]:
                self.fault('expected the CF1 header')
            if self.cursor + 1 == len(HEADER):
                self.stage = 'between'
        elif self.stage == 'slot':
            self.consume_slot(chr(byte))
        elif self.stage == 'tone':
            self.consume_tone(chr(byte))
        elif self.stage == 'record-end':
            if byte != ord(';'):
                self.fault('expected the record terminator')
            self.append(self.channel, self.tone)
            self.stage = 'between'
        elif byte in SPACE:
            return
        elif self.stage == 'done':
            self.fault('bytes after final seal')
        elif byte == ord('|'):
            self.close_segment()
        elif byte == ord('!'):
            self.seal_tape()
        elif byte in (ord('P'), ord('A'), ord('B')):
            self.start = self.cursor
            self.text = ''
            self.channel = chr(byte)
            self.stage = 'slot' if self.channel == 'P' else 'tone'
        else:
            self.fault('expected a channel record, segment gate, or final seal')

    def push(self, packet):
        if self.failed:
            raise RequestError(self.failed)
        if not isinstance(packet, bytes):
            self.fault('input uses raw bytes')
        for byte in packet:
            self.consume(byte)
            self.cursor += 1

    def close(self):
        if self.failed:
            raise RequestError(self.failed)
        if self.stage != 'done':
            self.fault('incomplete CF1 tape')
        return self.cells


def decode(pieces):
    parser = Reader()
    for piece in pieces:
        parser.push(piece)
    return parser.close()
