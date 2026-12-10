"""Common SQLite transaction and query helpers for the lighting desk."""
from contextlib import contextmanager
import json
import sqlite3

SCHEMA = '''
CREATE TABLE IF NOT EXISTS bands(id TEXT PRIMARY KEY, length INTEGER NOT NULL, digest TEXT);
CREATE TABLE IF NOT EXISTS runs(
    band TEXT REFERENCES bands(id), start INTEGER, payload BLOB NOT NULL, PRIMARY KEY(band,start)
);
CREATE TABLE IF NOT EXISTS panes(
    id TEXT PRIMARY KEY, title TEXT NOT NULL, edition TEXT NOT NULL, samples TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS forms(
    id TEXT PRIMARY KEY, band TEXT NOT NULL REFERENCES bands(id), pane TEXT NOT NULL REFERENCES panes(id),
    extent INTEGER NOT NULL, stock TEXT NOT NULL, cells TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media(
    id TEXT PRIMARY KEY, form TEXT NOT NULL UNIQUE REFERENCES forms(id), manifest TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS plates(
    batch TEXT REFERENCES media(id), leaf TEXT, image BLOB NOT NULL, PRIMARY KEY(batch,leaf)
);
CREATE TABLE IF NOT EXISTS boxes(
    id TEXT PRIMARY KEY, kit TEXT NOT NULL, width INTEGER NOT NULL, lamp TEXT NOT NULL, pedestal TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hanging(
    id TEXT PRIMARY KEY, product TEXT NOT NULL REFERENCES media(id), box TEXT NOT NULL REFERENCES boxes(id),
    operator TEXT NOT NULL, phase TEXT NOT NULL CHECK(phase IN ('lit','removed'))
);
CREATE UNIQUE INDEX IF NOT EXISTS in_lamp ON hanging(box) WHERE phase='lit';
CREATE UNIQUE INDEX IF NOT EXISTS on_display ON hanging(product) WHERE phase='lit';
CREATE TABLE IF NOT EXISTS readings(
    id TEXT PRIMARY KEY, hanger TEXT REFERENCES hanging(id), actual TEXT NOT NULL, agrees INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS flips(
    id TEXT PRIMARY KEY, hanger TEXT NOT NULL REFERENCES hanging(id),
    operator TEXT NOT NULL, face TEXT NOT NULL CHECK(face IN ('front','back'))
);
CREATE TABLE IF NOT EXISTS handoffs(
    id TEXT PRIMARY KEY, hanger TEXT REFERENCES hanging(id), reading TEXT REFERENCES readings(id),
    slip TEXT NOT NULL, UNIQUE(hanger,reading)
);
'''


class RequestError(ValueError):
    def __init__(self, message, http=400):
        super().__init__(message)
        self.http = http


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def require(db, sql, args, noun):
    row = db.execute(sql, args).fetchone()
    if row is None:
        raise RequestError(f'no such {noun}', 404)
    return dict(row)


@contextmanager
def ledger(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(SCHEMA)
        yield db
    finally:
        db.close()


@contextmanager
def change(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    else:
        db.commit()
