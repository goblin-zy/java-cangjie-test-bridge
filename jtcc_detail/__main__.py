import argparse,sys
from .core import wire

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('export');a.add_argument('--language',required=True);a.add_argument('--input',required=True);a.add_argument('--output',required=True)
    for name in ['list','read','validate']:
        a=s.add_parser(name);a.add_argument('--bundle',required=True)
        if name=='read':
            a.add_argument('--task');a.add_argument('--view',default='summary');a.add_argument('--id');a.add_argument('--max-bytes',type=int,default=2000000)
    a=p.parse_args()
    try:
        from .reader import catalog,read
        if a.command=='export':
            from .export import export
            result=export(a.language,a.input,a.output)
        elif a.command=='read':result=read(a.bundle,a.task,a.view,a.id,a.max_bytes)
        else:result=catalog(a.bundle)
        sys.stdout.buffer.write(wire(result));return 0
    except Exception as e:
        sys.stdout.buffer.write(wire(dict(status='BLOCKED',reason=str(e))));return 2

raise SystemExit(main())
