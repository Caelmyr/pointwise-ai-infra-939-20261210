"""Reader and fabrication workbench for colored projection strips."""
import argparse
import json
from pathlib import Path
import sys

from .diagnostics import bench, demo, fuzz, gallery
from .media.fabricate import plate
from .service import serve
from .store import ledger
from .workbench import FORM, VIEW, WRITE, submit, view


def command_line():
    parser = argparse.ArgumentParser(description='彩窗制片与验灯')
    parser.add_argument('--db',default='slidebook.sqlite')
    commands = parser.add_subparsers(dest='verb',required=True)
    push = commands.add_parser('submit')
    push.add_argument('form', choices=sorted(WRITE | FORM))
    push.add_argument('file', type=Path)
    fetch = commands.add_parser('view')
    fetch.add_argument('subject',choices=sorted(VIEW))
    fetch.add_argument('params',nargs='*')
    export = commands.add_parser('export')
    export.add_argument('product')
    export.add_argument('leaf')
    export.add_argument('target',type=Path)
    example = commands.add_parser('demo')
    example.add_argument('--examples',default='examples')
    walk = commands.add_parser('gallery')
    walk.add_argument('--examples',default='examples')
    performance = commands.add_parser('bench')
    performance.add_argument('--runs',type=int,default=12)
    performance.add_argument('--chunk',type=int,default=7)
    stress = commands.add_parser('fuzz')
    stress.add_argument('--cases',type=int,default=40)
    stress.add_argument('--seed',type=int,default=1359)
    web = commands.add_parser('serve')
    web.add_argument('--bind',default='127.0.0.1')
    web.add_argument('--port',type=int,default=19830)
    return parser


def invoke(args):
    if args.verb == 'bench':
        return bench(args.runs,args.chunk)
    if args.verb == 'fuzz':
        return fuzz(args.cases,args.seed)
    if args.verb == 'serve':
        return serve(args.db,args.bind,args.port)
    with ledger(args.db) as db:
        if args.verb == 'submit':
            return submit(db,args.form,json.loads(args.file.read_text(encoding='utf-8')))
        if args.verb == 'view':
            return view(db,args.subject,args.params)
        if args.verb == 'export':
            image = plate(db,args.product,args.leaf)
            with args.target.open('xb') as output:
                output.write(image)
            return {'product':args.product,'leaf':args.leaf,'target':str(args.target),'bytes':len(image)}
        if args.verb == 'gallery':
            return gallery(db,args.examples)
        return demo(db,args.examples)


def main(argv=None):
    args = command_line().parse_args(argv)
    try:
        result = invoke(args)
    except (ValueError,OSError) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False),file=sys.stderr)
        return 2
    if result is not None:
        print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
