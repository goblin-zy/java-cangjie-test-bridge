"""One query interface over existing readers; never upgrades unavailable semantics."""
from pathlib import Path
from jtcc_detail.core import load,wire,safe,sha


def _source(root,task,view,member,file,owner,module,scoped=False):
    from source_context.tool import checked,query as read
    index=checked(root);case=None
    if view not in ('summary','source','contract','gaps','members','calls'):raise ValueError('SEMANTICS_UNAVAILABLE_SOURCE_LIGHT:'+view)
    if task:
        cases=[x for x in index['tasks'] if x['id']==task]
        if len(cases)!=1:raise ValueError('TASK_OUTSIDE_BUNDLE')
        case=cases[0]
    allowed=set(index['members']) if not case else {x for x in [case['member']]+[r['id'] for r in case['support']+case['deferred']] if x}
    if member:
        rows=[r for r in index['members'].values() if r['id'] in allowed and member in (r['id'],r['name'],r['signature']) and (not owner or r['owner']==owner) and (not module or r['module']==module)]
        if len(rows)!=1:raise ValueError('AMBIGUOUS_OR_OUTSIDE_TASK_MEMBER')
        result=read(root,member=rows[0]['id'])
        if case:
            result['requiredSourceContext']=[x for x in result['requiredSourceContext'] if x['id'] in allowed]
            result['deferred']=[x for x in result['deferred'] if x['id'] in allowed]
        return result
    if file:
        if case and file not in {index['members'][mid]['file'] for mid in allowed}:raise ValueError('FILE_OUTSIDE_TASK')
        return read(root,file=file)
    if owner or module:
        if case:raise ValueError('MEMBER_SELECTOR_REQUIRED_WITH_TASK_QUALIFIERS')
        return read(root,owner=owner,module=module)
    if view=='summary':return dict(schema=index['schema'],snapshot=index['snapshot'],task=case,tasks=None if case else index['tasks'],detailReady=False,semantics='UNAVAILABLE_PARSE_ONLY')
    if not case:raise ValueError('TASK_REQUIRED')
    if case['member'] is None and view in ('source','contract','calls'):raise ValueError('SOURCE_UNAVAILABLE_FOR_BLOCKED_TASK')
    if view=='source':return _source(root,task,'source',case['member'],None,None,None)
    if view=='contract':return read(root,task=task)
    if view=='gaps':return dict(task=task,gaps=case['reasonCodes'],deferred=case['deferred'])
    if view=='members':return dict(task=task,members=[index['members'][mid] for mid in sorted(allowed)])
    if view=='calls':return dict(task=task,calls=index['members'][case['member']]['calls'],binding='SYNTAX_ONLY')
    raise ValueError('SEMANTICS_UNAVAILABLE_SOURCE_LIGHT:'+view)


def _query(root,language,task,view,member,file,assertion,call,gap,resource,node,owner,module,max_bytes):
    root=Path(root).resolve()
    # Run directories scope all selectors to their recorded task set.
    if (root/'result.json').is_file():
        result=load(root/'result.json');lookup=result.get('materials',{}).get('lookup',{})
        if lookup.get('detail')=='UNAVAILABLE_SOURCE_LIGHT':
            if language not in (None,'JAVA'):raise ValueError('LANGUAGE_NOT_AVAILABLE')
            current=result['result']['task']
            if task is not None and task!=current:raise ValueError('TASK_OUTSIDE_RUN')
            proof=load(root/'assembly-manifest.json')
            for name,digest in proof['files'].items():
                if sha(safe(root,name).read_bytes())!=digest:raise ValueError('ASSEMBLY_FILE_HASH')
            material=(root/lookup['root']).resolve();index=load(material/'context-index.json')
            if proof['javaSnapshot']!=index['snapshot'] or proof['task']!=current or proof['sourceMember']!=current or index['members'][current]['sourceHash']!=proof['sourceHash']:raise ValueError('ASSEMBLY_SOURCE_IDENTITY')
            return _query(material,'JAVA',current,view,member,file,assertion,call,gap,resource,node,owner,module,max_bytes)
        from orchestrator.lookup import _legacy_query
        if file or node or owner or module:raise ValueError('SELECTOR_UNSUPPORTED_FOR_LEGACY_RUN')
        langs={x['language'] for x in lookup.get('pythonArgv',[])}
        if language is None:
            if len(langs)!=1:raise ValueError('LANGUAGE_REQUIRED_FOR_MULTILINGUAL_RUN')
            language=next(iter(langs))
        return _legacy_query(root,language,resource,task,assertion,member,call,max_bytes,view,gap)

    index=load(root/'context-index.json') if (root/'context-index.json').is_file() else load(root/'index.json') if (root/'index.json').is_file() else None
    if not index:raise ValueError('UNKNOWN_MATERIAL_FORMAT')
    schema=index.get('schema',index.get('schemaVersion'))
    detected='JAVA' if schema=='jtcc-source-context-v1' or 'fragments' in index else index.get('language','CANGJIE')
    if language is not None and language!=detected:raise ValueError('LANGUAGE_NOT_AVAILABLE')
    if schema=='jtcc-source-context-v1':
        if assertion or call or resource or node:raise ValueError('SEMANTICS_UNAVAILABLE_SOURCE_LIGHT')
        if gap:
            if view not in ('summary','gaps'):raise ValueError('CONFLICTING_QUERY_VIEW')
            data=_source(root,task,'gaps',None,None,None,None)
            if gap not in data['gaps']:raise ValueError('GAP_OUTSIDE_TASK')
            return dict(task=task,gap=gap)
        return _source(root,task,view,member,file,owner,module)
    if schema=='jtcc-detail-index-v1':
        from jtcc_detail.reader import read
        if file or owner or module or resource or call or gap:raise ValueError('SELECTOR_UNSUPPORTED_FOR_DETAIL')
        selected=node or member or assertion
        if member and view=='summary':view='declarations'
        if assertion and view=='summary':view='observation'
        return read(root,task,view,selected,max_bytes)
    if schema=='cj-native-context-v1':
        from cj_native.tool import read,task as get_task
        if file or owner or module or resource or node:raise ValueError('SELECTOR_UNSUPPORTED_FOR_NATIVE')
        if view in ('gaps','assertions') or gap:
            if member or assertion or call:raise ValueError('CONFLICTING_QUERY_VIEW')
            if not task:raise ValueError('TASK_REQUIRED')
            _,case,facts=get_task(root,task)
            if view=='assertions':return dict(task=case['id'],assertions=facts['assertions'])
            rows=facts['gaps']
            if gap:
                if not str(gap).isdigit() or not 1<=int(gap)<=len(rows):raise ValueError('GAP_OUTSIDE_TASK')
                rows=[rows[int(gap)-1]]
            return dict(task=case['id'],gaps=rows)
        if view not in ('summary','source','contract','members','brief','catalog'):raise ValueError('UNKNOWN_NATIVE_VIEW')
        if not task and (member or assertion or call or view!='summary'):raise ValueError('TASK_REQUIRED')
        return read(root,task,assertion,member=member,call=call,view=view,max_bytes=max_bytes)[0]
    if 'fragments' in index:
        from orchestrator.lookup import _legacy_query
        if file or owner or module or node:raise ValueError('SELECTOR_UNSUPPORTED_FOR_FULL')
        if not task:
            if any((member,assertion,call,gap,resource)) or view!='summary':raise ValueError('TASK_REQUIRED')
            return dict(snapshot=index['snapshot'],fragments=[{k:f.get(k) for k in ('fragmentId','sourcePath','kind','status')} for f in index['fragments']])
        if task not in {f['fragmentId'] for f in index['fragments']}:raise ValueError('TASK_OUTSIDE_BUNDLE')
        nav=dict(materials=dict(lookup=dict(pythonArgv=[dict(language='JAVA',argv=['-m','r06','query','--output','.','--resource','contract:'+task])])))
        return _legacy_query(root,'JAVA',resource,task,assertion,member,call,max_bytes,view,gap,_navigation=nav)
    if 'allowedMembers' in index:
        from cj_context import tool
        if assertion or gap or resource or node or owner or module:raise ValueError('SELECTOR_UNSUPPORTED_FOR_CJ_BUSINESS')
        task=task or index['task']
        if (root/'lookup/task-plan.json').is_file() and (call or view in ('summary','contract')) and not(member or file):
            from cj_context.tasks import read
            return read(root,task,call,max_bytes)
        if call:raise ValueError('CALL_QUERY_NOT_AVAILABLE')
        if view not in ('summary','contract','source','declaration','facts','references','evidence'):raise ValueError('UNKNOWN_CJ_BUSINESS_VIEW')
        if member and view=='summary':view='source'
        return tool.read(root,task,mid=member,file=file,view=view,max_bytes=max_bytes)
    raise ValueError('UNKNOWN_MATERIAL_FORMAT')


def query(root,language=None,task=None,view='summary',member=None,file=None,assertion=None,call=None,gap=None,resource=None,node=None,owner=None,module=None,max_bytes=2000000):
    if type(max_bytes) is not int or max_bytes<1:raise ValueError('POSITIVE_QUERY_LIMIT_REQUIRED')
    if language not in (None,'JAVA','CANGJIE'):raise ValueError('LANGUAGE_NOT_AVAILABLE')
    selectors=[member,file,assertion,call,gap,resource,node]
    if any(x is not None and (not isinstance(x,str) or not x) for x in selectors+[task,owner,module]):raise ValueError('EMPTY_OR_INVALID_QUERY_SELECTOR')
    if sum(x is not None for x in selectors)>1:raise ValueError('CONFLICTING_QUERY_SELECTORS')
    if (owner or module) and any(x is not None for x in (file,assertion,call,gap,resource,node)):raise ValueError('QUALIFIERS_REQUIRE_MEMBER_OR_CATALOG')
    if view not in ('summary','source','contract','gaps','members','calls','assertions','values','dependencies','declarations','evidence','sources','spans','observation','brief','catalog','declaration','facts','references'):raise ValueError('UNKNOWN_QUERY_VIEW')
    result=_query(root,language,task,view,member,file,assertion,call,gap,resource,node,owner,module,max_bytes)
    if len(wire(result))>max_bytes:raise ValueError('QUERY_TOO_LARGE')
    return result
