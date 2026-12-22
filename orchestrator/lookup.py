"""Dispatch existing read-only queries using the run's shared material pointers."""
import argparse,sys
from pathlib import Path
from cj_context import tool as t


def query(run,language,resource=None,test=None,assertion=None,member=None,call=None,max_bytes=2000000):
    run=Path(run).resolve();result=t.load(run/'result.json')
    options=[x['argv'] for x in result['materials']['lookup']['pythonArgv'] if x['language']==language]
    if not options:raise ValueError('LANGUAGE_NOT_AVAILABLE')
    argv=options[0]
    if language=='JAVA':
        from r06.context import query as java_query
        root=(run/argv[argv.index('--output')+1]).resolve()
        rid=resource or argv[argv.index('--resource')+1]
        return java_query(root,rid,max_bytes=max_bytes)
    root=(run/argv[argv.index('--bundle')+1]).resolve()
    if argv[1]=='cj_context.tasks':
        if member or assertion:raise ValueError('USE_TASK_CONTRACT_OR_CALL_QUERY')
        from cj_context.tasks import read
        return read(root,test or argv[argv.index('--task')+1],call,max_bytes)
    from cj_native.tool import read
    test=test or argv[argv.index('--test')+1]
    return read(root,test,assertion,member=member,call=call,view='contract' if not (assertion or member or call) else 'summary',max_bytes=max_bytes)[0]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--language',choices=['JAVA','CANGJIE'],required=True)
    for key in ('resource','test','assertion','member','call'):p.add_argument('--'+key)
    p.add_argument('--max-bytes',type=int,default=2000000);a=p.parse_args()
    try:
        if a.max_bytes<1:raise ValueError('POSITIVE_QUERY_LIMIT_REQUIRED')
        data=query(a.run,a.language,a.resource,a.test,a.assertion,a.member,a.call,a.max_bytes);wire=t.encode_response(data)
        if len(wire)>a.max_bytes:raise ValueError('QUERY_TOO_LARGE')
        sys.stdout.buffer.write(wire);return 0
    except (ValueError,OSError,KeyError) as e:
        sys.stdout.buffer.write(t.encode_response(dict(status='BLOCKED',reason=str(e))));return 2


if __name__=='__main__':raise SystemExit(main())
