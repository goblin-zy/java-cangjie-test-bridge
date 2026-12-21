import argparse,json,sys
from .consumer import ingest
from .query import read
from .common import encode_response


def main():
    p=argparse.ArgumentParser(description='Optional offline coverage evidence; no compiler, tests or models.')
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('ingest');a.add_argument('--run',required=True);a.add_argument('--static',required=True);a.add_argument('--out',required=True)
    a=sub.add_parser('read');a.add_argument('--bundle',required=True);a.add_argument('--run-id',required=True)
    a.add_argument('--test-id');a.add_argument('--member');a.add_argument('--test-sha256');a.add_argument('--snapshot');a.add_argument('--max-bytes',type=int,default=200000)
    a.add_argument('--view',choices=['summary','details'],default='summary')
    a=p.parse_args()
    try:
        if a.command=='ingest':
            doc=ingest(a.run,a.static,a.out);sys.stdout.buffer.write(encode_response(doc))
            return 0 if doc['status'] in ('AVAILABLE','PARTIAL') else 2
        _,wire=read(a.bundle,a.run_id,a.test_id,a.member,a.test_sha256,a.snapshot,a.max_bytes,a.view)
        sys.stdout.buffer.write(wire);return 0
    except Exception as exc:
        print(json.dumps(dict(status=getattr(exc,'status','UNAVAILABLE'),reason=str(exc),releaseGate=False)));return 2


if __name__=='__main__':raise SystemExit(main())
