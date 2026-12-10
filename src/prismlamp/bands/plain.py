"""Read old single-leaf position records without assuming chunk alignment."""
from ..store import RequestError

HEADER = b'CF0\n'
PAINT = 'WCMY'
SPACE = b' \t\r\n'


class Reader:
    def __init__(self):
        self.cursor = 0
        self.stage = 'header'
        self.start = 0
        self.text = ''
        self.slot = None
        self.tone = ''
        self.cells = {}
        self.failed = None

    def fault(self, message):
        self.failed = f'{message} at byte {self.cursor}'
        raise RequestError(self.failed)

    def consume_slot(self, character):
        if '0' <= character <= '9':
            self.text += character
            if len(self.text) > 2 or (len(self.text) > 1 and self.text[0] == '0'):
                self.fault('invalid slot number')
        elif self.text and character in PAINT:
            self.slot = int(self.text)
            if self.slot > 63:
                self.fault('slot exceeds frame capacity')
            self.tone = character
            self.stage = 'record-end'
        else:
            self.fault('expected a numbered slot then a filter')

    def consume(self, byte):
        if self.stage == 'header':
            if byte != HEADER[self.cursor]:
                self.fault('expected the CF0 header')
            if self.cursor + 1 == len(HEADER):
                self.stage = 'between'
        elif self.stage == 'slot':
            self.consume_slot(chr(byte))
        elif self.stage == 'record-end':
            if byte != ord(';') or self.slot in self.cells:
                self.fault('duplicate slot or missing record terminator')
            self.cells[self.slot] = {'slot': self.slot, 'tone': self.tone, 'range': [self.start, self.cursor + 1]}
            self.stage = 'between'
        elif byte in SPACE:
            return
        elif self.stage == 'done':
            self.fault('bytes after final seal')
        elif byte == ord('P'):
            self.start = self.cursor
            self.text = ''
            self.stage = 'slot'
        elif byte == ord('!') and self.cells:
            self.stage = 'done'
        else:
            self.fault('expected a slot record or final seal')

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
            self.fault('incomplete CF0 tape')
        return list(self.cells.values())


def decode(pieces):
    parser = Reader()
    for piece in pieces:
        parser.push(piece)
    return parser.close()
