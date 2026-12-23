"""Dependency-free syntax/source CLI. Full semantic analysis remains an explicit choice."""
import argparse,json,sys
from pathlib import Path
from . import tool


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--request',required=True);p.add_argument('--output',required=True)
    p=sub.add_parser('query');p.add_argument('--root',required=True)
    for name in ('member','owner','module','file','task'):p.add_argument('--'+name)
    p.add_argument('--max-bytes',type=int,default=1000000)
    a=parser.parse_args()
    try:
        if a.command=='prepare':
            from orchestrator.prepare_java import prepare
            result=prepare(a.request,a.output)
        else:
            result=tool.query(a.root,a.member,a.owner,a.module,a.file,a.task)
        raw=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
        if a.command=='query' and len(raw)>a.max_bytes:raise ValueError('QUERY_TOO_LARGE: use a member signature or increase --max-bytes explicitly')
        code=2 if result.get('status')=='BLOCKED' else 0
    except Exception as exc:
        raw=(json.dumps(dict(status='BLOCKED',reason=str(exc)),ensure_ascii=False)+'\n').encode('utf-8');code=2
    sys.stdout.buffer.write(raw)
    return code


if __name__=='__main__':raise SystemExit(main())
