import argparse,json,sys
from . import tool


def main():
    p=argparse.ArgumentParser(description='Standalone native Cangjie static test contexts, no Java or coverage inputs.')
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('generate');a.add_argument('--project',required=True);a.add_argument('--output',required=True);a.add_argument('--tests',nargs='+',required=True);a.add_argument('--cjc',required=True)
    a=sub.add_parser('list');a.add_argument('--bundle',required=True);a.add_argument('--max-bytes',type=int,default=200000)
    a=sub.add_parser('read');a.add_argument('--bundle',required=True);a.add_argument('--test',required=True);a.add_argument('--assertion');a.add_argument('--argument',type=int);a.add_argument('--member');a.add_argument('--call');a.add_argument('--view',choices=['summary','source','contract','members'],default='summary');a.add_argument('--max-bytes',type=int,default=200000)
    a=sub.add_parser('verify');a.add_argument('--bundle',required=True);a.add_argument('--project',required=True);a.add_argument('--expected',required=True)
    for parser in [sub.choices['generate']]:parser.add_argument('--support',nargs='*',default=[])
    sub.choices['verify'].add_argument('--cjc')
    sub.choices['read']._option_string_actions['--view'].choices.append('brief')
    sub.choices['read']._option_string_actions['--view'].choices.append('catalog')
    a=p.parse_args()
    try:
        if a.command=='generate':result=tool.generate(a.project,a.output,a.tests,a.cjc,a.support)
        elif a.command=='verify':result=tool.verify(a.bundle,a.project,a.expected,a.cjc)
        elif a.command=='list':_,wire=tool.read(a.bundle,max_bytes=a.max_bytes);sys.stdout.buffer.write(wire);return 0
        else:_,wire=tool.read(a.bundle,a.test,a.assertion,a.argument,a.member,a.call,a.view,a.max_bytes);sys.stdout.buffer.write(wire);return 0
        sys.stdout.buffer.write(__import__('cj_context.tool',fromlist=['encode_response']).encode_response(result));return 0
    except Exception as exc:print(json.dumps(dict(status='BLOCKED',reason=str(exc))));return 2


if __name__=='__main__':raise SystemExit(main())
