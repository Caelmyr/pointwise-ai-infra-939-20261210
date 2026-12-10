"""Desk service shared by HTTP, command line, and the class walkthrough."""
from .apertures import forms
from .bands import feed
from .filters import reference, spectrum
from .handoffs import catalog, vouchers
from .lightboxes import hanging, rig
from .media import fabricate
from .metering import probe, readings
from .store import RequestError, change

WRITE = {'ingest': feed.ingest, 'seal': feed.seal, 'book': reference.register, 'box': rig.register,
         'file-frame': forms.file_frame, 'file-band-frame': forms.file_band_frame,
         'make': fabricate.manufacture, 'mount': hanging.mount, 'flip': hanging.flip,
         'remove': hanging.remove, 'observe': readings.collect, 'release': vouchers.release}
FORM = {'original': feed.original, 'draft': forms.draft, 'compare-frames': forms.compare_frames,
        'compare-books': reference.compare_books, 'layer-filters': lambda db, rows: spectrum.extinction(rows),
        'passes-color': lambda db, rows: spectrum.swatch_series(rows), 'compare-products': fabricate.compare,
        'try-light': readings.assess, 'compare-readings': readings.compare_readings,
        'combine-scan': lambda db, rows: probe.hypothetical(rows), 'eligible-receipts': catalog.visitors}
VIEW = {'band': (feed.inventory,1), 'read-band': (feed.explain,1), 'swatch-card': (reference.swatch_card,1),
        'pair-chart': (reference.pair_chart,1), 'stock': (reference.stock_catalog,0), 'frame': (forms.check_frame,1),
        'source-cell': (forms.trace_cell,2), 'product': (fabricate.product,1), 'fabricated': (fabricate.shelf,1),
        'leaf': (fabricate.export_info,2), 'lightbox': (rig.lightbox,1), 'on-pedestal': (rig.local_slots,1),
        'mounting': (hanging.inspect,1), 'worklist': (hanging.worklist,1), 'available': (hanging.available,1),
        'flip-log': (hanging.flip_log,1),
        'reading': (readings.sample,1), 'light-log': (readings.reading_log,1), 'spectrum': (readings.spectrum_log,1),
        'receipt': (vouchers.receipt,1), 'verify': (vouchers.verify,1), 'mounted-receipts': (vouchers.display_record,1),
        'use-book': (catalog.use_book,1), 'provenance': (catalog.verify_source,1), 'inspection': (catalog.inspection_schedule,1)}


FORM.update({
    'transmission-loss': lambda db, data: spectrum.transmission_loss(data),
    'alternatives': reference.alternatives, 'fit-replacement': reference.fit_replacement,
    'compare-evidence': forms.compare_evidence, 'window-export': fabricate.window_export,
    'scanned-leaf': fabricate.scanned_leaf, 'clashes': hanging.clashes,
    'fit-neighbors': lambda db, data: rig.fit_neighbors(db, data, fabricate.product),
    'diagnose-shift': lambda db, data: probe.misalignment(data),
    'verify-packet': catalog.verify_packet, 'compare-receipts': catalog.rollup,
    'receipt-index': vouchers.receipt_index, 'booth-history': hanging.booth_history,
    'production-fit': lambda db, data: rig.production_fit(db, data, fabricate.product),
    'separate-views': catalog.separate_views,
})
VIEW.update({
    'tally-cards': (forms.tally_cards, 1), 'unreferenced': (forms.audit_holes, 1),
    'bundle-proof': (fabricate.proof_bundle, 1), 'shipped-leaves': (fabricate.shipped_leaves, 1),
    'pedestal-status': (hanging.across_pedestal, 1), 'frame-moves': (hanging.frame_moves, 1),
    'lamp-inventory': (rig.lamp_inventory, 1), 'aperture-review': (readings.aperture_review, 1),
    'station-check': (readings.station_check, 1), 'cards-for-pane': (forms.cards_for_pane, 1),
    'manifest-digests': (fabricate.manifest_digests, 1), 'last-accepted-values': (readings.last_accepted_values, 1),
    'from-lamp': (readings.from_lamp, 1), 'accepted-on-pedestal': (catalog.accepted_on_pedestal, 1),
})


def submit(db, verb, data):
    if verb in WRITE:
        with change(db):
            return WRITE[verb](db,data)
    if verb in FORM:
        return FORM[verb](db,data)
    raise RequestError('unknown desk form',404)


def view(db, verb, args):
    if verb not in VIEW:
        raise RequestError('unknown desk view',404)
    handler, arity = VIEW[verb]
    if arity != len(args):
        raise RequestError(f'{verb} needs {arity} path arguments')
    return handler(db,*args)


def index():
    return {'write': sorted(WRITE), 'checks': sorted(FORM), 'views': sorted(VIEW)}
