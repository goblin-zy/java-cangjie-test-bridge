"""Strict, task-scoped dispatch over the existing two-layer queries."""
import argparse,sys
from pathlib import Path
from cj_context import tool as t


def _legacy_query(run,language,resource=None,test=None,assertion=None,member=None,call=None,max_bytes=2000000,view=None,gap=None,_navigation=None):
    if max_bytes<1:raise ValueError('POSITIVE_QUERY_LIMIT_REQUIRED')
    if language not in ('JAVA','CANGJIE'):raise ValueError('LANGUAGE_NOT_AVAILABLE')
    if any(x is not None and (not isinstance(x,str) or not x) for x in [resource,test,assertion,member,call]):raise ValueError('EMPTY_OR_INVALID_QUERY_SELECTOR')
    if sum(x is not None for x in [resource,assertion,member,call,gap])>1:raise ValueError('CONFLICTING_QUERY_SELECTORS')
    if view not in (None,'summary','contract','gaps','assertions'):raise ValueError('UNKNOWN_QUERY_VIEW')
    run=Path(run).resolve();result=_navigation if _navigation is not None else t.load(run/'result.json')
    options=[x['argv'] for x in result['materials']['lookup']['pythonArgv'] if x['language']==language]
    if not options:raise ValueError('LANGUAGE_NOT_AVAILABLE')
    flag='--resource' if language=='JAVA' else '--test' if '--test' in options[0] else '--task'
    def identity(argv):
        value=argv[argv.index(flag)+1]
        return value.split(':',1)[1] if language=='JAVA' else value
    permitted={identity(argv) for argv in options}
    if test is not None and test not in permitted:raise ValueError('TASK_OUTSIDE_RUN')
    chosen=test or identity(options[0]);argv=next(x for x in options if identity(x)==chosen)
    if language=='JAVA':
        from cj_context.java_tasks import task_data
        from r06.context import query as java_query
        from r06.reading62 import route
        root=(run/argv[argv.index('--output')+1]).resolve();data=task_data(root,chosen);fragment=data['fragment']
        if member is not None:
            if member not in fragment.get('lookup',{}).get('members',{}):raise ValueError('MEMBER_OUTSIDE_TASK')
            return route(root,fragment['primary'],'source:'+member,max_bytes)
        if assertion is not None:
            rows=[x for x in data['assertions'] if x['assertionId']==assertion]
            if len(rows)!=1:raise ValueError('ASSERTION_OUTSIDE_TASK')
            return dict(task=chosen,assertion=rows[0])
        if call is not None:
            if call not in data['bindings']:raise ValueError('CALL_OUTSIDE_TASK')
            return dict(task=chosen,call=data['bindings'][call])
        if gap is not None:return route(root,fragment['primary'],'gap:'+str(gap),max_bytes)
        if resource:
            if resource.startswith(('gap:','event:','value:','origin:','evidence:','business:','source:')) and resource not in data['index']['resources']:
                return route(root,fragment['primary'],resource,max_bytes)
            return java_query(root,resource,fragment=chosen,max_bytes=max_bytes)
        if view=='summary':return dict(task=chosen,name=data['test']['name'],owner=data['test']['className'],assertions=[x['assertionId'] for x in data['assertions']],source=fragment['sourcePath'],gaps=data['test'].get('coverageGaps',[]))
        if view=='assertions':return dict(task=chosen,assertions=data['assertions'])
        if view=='gaps':return dict(task=chosen,gaps=data['test'].get('coverageGaps',[]))
        return java_query(root,'contract:'+chosen,fragment=chosen,max_bytes=max_bytes)
    if resource is not None:raise ValueError('CANGJIE_RESOURCE_SELECTOR_UNSUPPORTED')
    root=(run/argv[argv.index('--bundle')+1]).resolve()
    if argv[1]=='cj_context.tasks':
        if member or assertion or gap is not None:raise ValueError('USE_TASK_CONTRACT_OR_CALL_QUERY')
        from cj_context.tasks import read
        return read(root,chosen,call,max_bytes)
    from cj_native.tool import read,task
    if view=='summary' and not (assertion or member or call or gap):
        _,case,facts=task(root,chosen)
        return dict(task=chosen,name=case['name'],owner=case['owner'],assertions=[a['id'] for a in facts['assertions']],gaps=facts['gaps'])
    if gap is not None or view=='gaps':
        _,_,facts=task(root,chosen);gaps=facts['gaps']
        if gap is not None:
            if not str(gap).isdigit() or not 1<=int(gap)<=len(gaps):raise ValueError('GAP_OUTSIDE_TASK')
            gaps=[gaps[int(gap)-1]]
        return dict(task=chosen,gaps=gaps)
    return read(root,chosen,assertion,member=member,call=call,view='summary' if view in ('summary','assertions') or assertion or member or call else 'contract',max_bytes=max_bytes)[0]


def query(run,language,resource=None,test=None,assertion=None,member=None,call=None,max_bytes=2000000,view=None,gap=None):
    # Preserve existing defaults on old runs; source-first runs join the public router.
    root=Path(run).resolve()
    if (root/'result.json').is_file() and t.load(root/'result.json').get('materials',{}).get('lookup',{}).get('detail')!='UNAVAILABLE_SOURCE_LIGHT':
        return _legacy_query(run,language,resource,test,assertion,member,call,max_bytes,view,gap)
    from jtcc.query import query as unified
    return unified(run,language,test,view or 'summary',member=member,assertion=assertion,call=call,gap=gap,resource=resource,max_bytes=max_bytes)


def main():
    class Parser(argparse.ArgumentParser):
        def error(self,message):raise ValueError('INVALID_QUERY_ARGUMENT:'+message)
    p=Parser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--language',required=True)
    for key in ('resource','test','assertion','member','call','gap','view'):p.add_argument('--'+key)
    p.add_argument('--max-bytes',type=int,default=2000000)
    try:
        a=p.parse_args()
        data=query(a.run,a.language,a.resource,a.test,a.assertion,a.member,a.call,a.max_bytes,a.view,a.gap);wire=t.encode_response(data)
        if len(wire)>a.max_bytes:raise ValueError('QUERY_TOO_LARGE')
        sys.stdout.buffer.write(wire);return 0
    except (ValueError,OSError,KeyError) as e:
        sys.stdout.buffer.write(t.encode_response(dict(status='BLOCKED',reason=str(e))));return 2


if __name__=='__main__':raise SystemExit(main())
