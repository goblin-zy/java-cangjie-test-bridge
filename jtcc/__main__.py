import argparse,sys
from jtcc_detail.core import wire


def main():
    parser=argparse.ArgumentParser(description='JTCC independent static-material tools')
    sub=parser.add_subparsers(dest='command',required=True);p=sub.add_parser('query')
    p.add_argument('--root','--run',required=True);p.add_argument('--language',choices=['JAVA','CANGJIE']);p.add_argument('--task','--test');p.add_argument('--view',default='summary');p.add_argument('--max-bytes',type=int,default=2000000)
    for key in ('member','file','assertion','call','gap','resource','node','owner','module'):p.add_argument('--'+key)
    args=vars(parser.parse_args());args.pop('command')
    try:
        from .query import query
        result=query(**args);code=0
    except Exception as exc:result=dict(status='BLOCKED',reason=str(exc));code=2
    sys.stdout.buffer.write(wire(result));return code


if __name__=='__main__':raise SystemExit(main())
