"""Classroom walkthrough and deterministic stream probes."""
from pathlib import Path
from random import Random
from time import perf_counter
import json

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


def gallery(db, examples):
    """Deliver one fused CF1 slide to the gallery wall, then verify the flipped frame."""
    folder = Path(examples)
    raw = (folder / 'interleave.cf').read_bytes()
    back = json.loads((folder / 'back-face.json').read_text(encoding='utf-8'))
    for operation, form in [('book',STOCK),('box',WALL),('box',LAB)]:
        submit(db,operation,form)
    starts = [(idx, raw[idx:idx+3]) for idx in range(0,len(raw),3)]
    for offset, piece in reversed(starts):
        submit(db,'ingest',{'band':'GalleryBand','length':len(raw),'offset':offset,'hex':piece.hex()})
    submit(db,'seal',{'band':'GalleryBand'})
    tape = view(db,'read-band',['GalleryBand'])
    submit(db,'file-band-frame',{'id':'GalleryCard','band':'GalleryBand','pane':STOCK['id'],'stock':'fused'})
    made = submit(db,'make',{'id':'GallerySlide','card':'GalleryCard'})
    submit(db,'mount',{'id':'Show','box':'Wall','product':'GallerySlide','operator':'Lin'})
    front = made['rgb_prediction']
    submit(db,'observe',{'id':'FrontMeter','mount':'Show','lamp':'L1','light':front,'sheets':{'light':front}})
    submit(db,'observe',{'id':'FrontTwin','mount':'Show','lamp':'L1','light':front,'sheets':{'light':front}})
    submit(db,'release',{'id':'GalleryFront','mount':'Show','reading':'FrontMeter'})
    submit(db,'flip',{'id':'TurnOne','mount':'Show','operator':'Kai','face':'back'})
    stale = submit(db,'observe',{'id':'FrontAgain','mount':'Show','lamp':'L1','light':front,'sheets':{'light':front}})
    try:
        submit(db,'release',{'id':'FrontAsBack','mount':'Show','reading':'FrontTwin'})
        blocked = 'RELEASED'
    except RequestError as issue:
        blocked = str(issue)
    back_light = back['fixed_light']
    submit(db,'observe',{'id':'BackMeter','mount':'Show','lamp':'L1','light':back_light,'sheets':{'light':back_light}})
    submit(db,'release',{'id':'GalleryBack','mount':'Show','reading':'BackMeter'})
    turn = submit(db,'flip',{'id':'TurnOne','mount':'Show','operator':'Kai','face':'back'})
    face = view(db,'mounting',['Show'])['face']
    return {'band':'GalleryBand','format':tape['format'],'card':'GalleryCard','product':'GallerySlide',
            'combined_light':front,'front_voucher':'GalleryFront','back_voucher':'GalleryBack',
            'front_voucher_valid':view(db,'verify',['GalleryFront'])['valid'],
            'back_voucher_valid':view(db,'verify',['GalleryBack'])['valid'],
            'face_after_flip':face,'front_colors_while_flipped_agree':stale['agrees'],
            'front_reading_released_as_back':blocked,
            'flip_resend_kept_back_face':turn['current_face'] == 'back' and face == 'back'}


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
