"""Classroom walkthrough and deterministic stream probes."""
from pathlib import Path
from random import Random
from time import perf_counter

from .bands.plain import decode
from .formats import number
from .store import RequestError
from .workbench import submit, view

STOCK = {'id':'ClassStock','title':'滤片册','samples':list('WCMY'),'edition':'Autumn'}
WALL = {'id':'Wall','kit':'permanent','width':4,'lamp':'L1','pedestal':'Hall'}
LAB = {'id':'Lab','kit':'teaching','width':4,'lamp':'L2','pedestal':'Workshop'}


def demo(db, examples):
    raw = (Path(examples) / 'ordinary.cf').read_bytes()
    for operation, form in [('book',STOCK),('box',WALL),('box',LAB)]:
        submit(db,operation,form)
    starts = [(idx, raw[idx:idx+3]) for idx in range(0,len(raw),3)]
    for offset, piece in reversed(starts):
        submit(db,'ingest',{'band':'ClassBand','length':len(raw),'offset':offset,'hex':piece.hex()})
    submit(db,'seal',{'band':'ClassBand'})
    cells = [{'slot': row['slot'],'front': row['tone'], 'rear':'W','witness':[row['range']]}
             for row in view(db,'read-band',['ClassBand'])['cells']]
    submit(db,'file-frame',{'id':'SampleCard','band':'ClassBand','pane':'ClassStock','extent':4,'stock':'fused','cells':cells})
    submit(db,'make',{'id':'ExampleSlide','card':'SampleCard'})
    submit(db,'mount',{'id':'Lesson','box':'Wall','product':'ExampleSlide','operator':'Lin'})
    actual = list('WCMY')
    submit(db,'observe',{'id':'MeterOne','mount':'Lesson','lamp':'L1','light':actual,'sheets':{'light':actual}})
    return submit(db,'release',{'id':'ClassReceipt','mount':'Lesson','reading':'MeterOne'})


def bench(rounds, width):
    number(rounds,1,1000)
    number(width,1,512)
    raw = b'CF0\n' + b''.join(f'P{index}W;'.encode() for index in range(64)) + b'!\n'
    parts = [raw[i:i+width] for i in range(0,len(raw),width)]
    started = perf_counter()
    for _ in range(rounds):
        cells = decode(parts)
    elapsed = perf_counter() - started
    return {'bytes': len(raw), 'slots': len(cells), 'runs': rounds, 'cut_bytes': width,
            'slots_per_second': rounds * len(cells) / elapsed}


def classification(parts):
    try:
        return decode(parts)
    except RequestError as issue:
        return {'error': str(issue)}


def fuzz(cases, seed):
    number(cases,1,10000)
    rng = Random(seed)
    sources = (b'CF0\nP0W;P12C;!', b'CF0\nP0W;P0C;!', b'CF0\nP0M;P', b'CF0\nP00Y;!', b'CF0\nP2Y;!x')
    whole = [classification([source]) for source in sources]
    for _ in range(cases):
        for source, result in zip(sources,whole,strict=True):
            cuts = sorted({0,len(source),*(rng.randrange(len(source)) for _ in range(5))})
            fragments = [source[a:b] for a,b in zip(cuts,cuts[1:])]
            if classification(fragments) != result:
                raise RequestError('fragmentation changed the scan classification')
    return {'seed': seed, 'equivalent_cases': cases * len(sources), 'variants': len(sources)}
