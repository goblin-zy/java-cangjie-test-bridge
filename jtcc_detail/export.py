"""Additive static exports. Never reads reviews, coverage or comparison results."""
from pathlib import Path
import tempfile
from .core import Document,load,save,sha,safe


def java_parameters(assertion, native):
    """Position means source order across the role-bearing expressions, including chains."""
    roles = {k: v for k, v in assertion['roleValueIds'].items() if v}
    rule = native['rule']
    if rule.get('roleSources'):
        # In assertThat(actual).isEqualTo(expected) both calls have an argument 0.
        positions = {role: native['roles'][role]['anchor']['byteSpan']['start']
                     for role in roles}
    else:
        positions = rule['parameterRoles']
    order = [positions.get(role) for role in roles]
    if any(type(x) is not int or x < 0 for x in order) or len(set(order)) != len(order):
        raise ValueError('DETAIL_AMBIGUOUS_PARAMETER_POSITION')
    return [(role, roles[role]) for role in sorted(roles, key=positions.get)]


def check_java_inputs(root, index):
    # Use the native freeze, never silently bless modified source with a fresh digest.
    sealed = load(root / 'manifest.json')['artifacts']
    needed = {'context-index.json'}
    needed.update(entry['path'] for name, entry in index['resources'].items()
                  if name.startswith('contract:'))
    source_files = {p.relative_to(root).as_posix() for p in (root / 'lookup/source').rglob('*')
                    if p.is_file()}
    if source_files != {k for k in sealed if k.startswith('lookup/source/')}:
        raise ValueError('DETAIL_NATIVE_SOURCE_SET')
    needed.update(source_files)
    for name in sorted(needed):
        if sha(safe(root, name).read_bytes()) != sealed.get(name):
            raise ValueError('DETAIL_NATIVE_INPUT_HASH:' + name)


def java_document(root,tid,out):
    from cj_context.java_tasks import task_data
    d=task_data(root,tid);b=Document('JAVA',d['index']['snapshot'],tid,out);f=d['fragment']
    def location(anchor):
        if not anchor or not anchor.get('byteSpan'):return None
        path=anchor.get('path',f['sourcePath']);p=safe(Path(root)/'lookup/source',path)
        if not p.exists():return None
        raw=p.read_bytes()
        if anchor.get('sourceHash') and sha(raw)!=anchor['sourceHash']:raise ValueError('DETAIL_NATIVE_SOURCE_HASH')
        sid=b.source(path,raw);span=anchor['byteSpan'];native=anchor.get('span',{})
        return b.span(sid,span['start'],span['end'],dict(unit='UTF16',start=native['start'],end=native['end']) if native.get('unit')=='utf16' else None)
    sid=b.source(f['sourcePath'],d['source']);taskloc=b.span(sid,f['byteSpan']['start'],f['byteSpan']['end'],dict(unit='UTF16',start=f['span']['start'],end=f['span']['end']),precision='DECLARATION')
    b.doc['task']=dict(id=tid,owner=d['test']['className'],name=d['test']['name'],identity=d['test']['className']+'#'+d['test']['name'],location=taskloc,assertionCount=len(d['assertions']))
    declared={}
    def declaration(target,binding):
        if not target:return []
        identity=target.get('elementKey') or target.get('declaredSignature') or str(target)
        if identity in declared:return [declared[identity]]
        did=b.identity('declaration',sha(identity.encode())[:24]);declared[identity]=did
        origin=target.get('origin',{}).get('declaration');loc=None
        if origin:
            loc=location(dict(path=origin['file'],sourceHash=origin.get('sourceHash'),byteSpan=dict(start=origin['byteStart'],end=origin['byteEnd']),span=dict(unit='utf16',start=origin['start'],end=origin['end'])))
        ev=b.evidence(identity,loc,'Native compiler declaration identity.','SOURCE' if loc else 'EXTERNAL_BINDING')
        b.doc['declarations'].append(dict(id=did,task=tid,identity=identity,owner=target.get('binaryOwner') or target.get('owner') or 'UNKNOWN',name=target.get('name') or identity,kind=target.get('kind','UNKNOWN'),location=loc,binding=binding,evidence=[ev]))
        if not loc:b.gap(did,'DECLARATION_SOURCE_UNAVAILABLE','Declaration identity is available but its source range is not delivered.',[did],[ev],'UNAVAILABLE')
        return [did]
    for key,v in sorted(d['values'].items()):
        vid=b.identity('value',key);loc=location(v.get('anchor'));ev=b.evidence(key,loc,'Native value origin.','SOURCE' if loc else 'STATIC_FACT');inputs=v.get('inputs') or {};binding='TRUSTED' if v.get('bindingStatus')=='TRUSTED' else 'UNRESOLVED'
        target=v.get('target') or (v.get('binding') or {}).get('merged',{}).get('compilerTarget');decl=declaration(target,binding)
        receiver=inputs.get('receiver');args=inputs.get('arguments',[]);deps=list(v.get('dependencies',[]))
        if v.get('definitionValueId'):deps.append(v['definitionValueId'])
        deps+=list(inputs.get('operands',[]))+args+([receiver] if receiver else [])
        b.doc['values'].append(dict(id=vid,task=tid,operation=v['kind'],type=v.get('typeSyntax') or v.get('inferredType'),inputs=list(dict.fromkeys(b.identity('value',x) for x in deps if x)),receiver=b.identity('value',receiver) if receiver else None,arguments=[b.identity('value',x) for x in args],declarations=decl,location=loc,binding=binding,literal=v.get('literal'),properties={k:v[k] for k in ['name','typeSyntax','operation','reason','version','referenceIdentityId','collection'] if k in v},evidence=[ev]))
    for key,v in sorted(d['bindings'].items()):
        loc=location(dict(path=f['sourcePath'],byteSpan=v['byteSpan'],span=v.get('span',{})));ev=b.evidence(key,loc,'Native compiler binding.');binding='TRUSTED' if v.get('trusted') is True else 'UNRESOLVED'
        b.doc['dependencies'].append(dict(id=b.identity('dependency',key),task=tid,fromValue=None,declarations=declaration(v.get('target'),binding),receiver=None,arguments=[],binding=binding,evidence=[ev]))
    native = {}
    for fact in d['facts']['assertions']['assertions']:
        if fact['testId'] != d['test']['testId']:
            continue
        if fact['assertionId'] in native:
            raise ValueError('DETAIL_DUPLICATE_NATIVE_ASSERTION')
        native[fact['assertionId']] = fact
    for i,a in enumerate(d['assertions']):
        anchor=d['facts']['evidenceMap']['entries'][a['sourceAnchorRef']]['anchor'];loc=location(anchor);ev=b.evidence(a['sourceAnchorRef'],loc,'Native assertion expression.')
        roles = java_parameters(a, native[a['assertionId']])
        params=[dict(role=k,position=j,value=b.identity('value',v)) for j,(k,v) in enumerate(roles)]
        exact=a.get('observation')=='EXACT_RUNTIME_CLASS';expected=d['values'].get(a.get('expectedValueId'),{})
        b.doc['assertions'].append(dict(id=b.identity('assertion',a['assertionId']),task=tid,order=i,observation=a['observation'] if a.get('observation')!='NONE' else a['kind'],direction='EXPECTED_TO_ACTUAL' if a.get('expectedValueId') else 'PREDICATE',exactness='EXACT_RUNTIME_CLASS' if exact else 'NOT_APPLICABLE',targetType=expected.get('typeSyntax') if exact else None,location=loc,parameters=params,receiver=None,arguments=[],confidence='TRUSTED',evidence=[ev]))
    gaps=d['test'].get('coverageGaps',[])
    for i,g in enumerate(gaps):
        ev=b.evidence('gap:'+str(i),taskloc,'Native analysis boundary.')
        b.gap(i,g.get('code','NATIVE_GAP'),g.get('reason') or g.get('message') or str(g),[taskloc],[ev])
    for code in f.get('reading',{}).get('unavailable',[]):
        ev=b.evidence(code,taskloc,'Task material reports an unresolved boundary.');b.gap(code,code,code,[taskloc],[ev])
    b.doc['extensions']=dict(nativeSchema=d['index'].get('schemaVersion',d['index'].get('schema')),nativeTask=tid)
    b.finish_values();return b.doc


def cangjie_document(root,tid,out):
    from cj_native.tool import task,analysis_doc
    _,test,f=task(root,tid);index=load(Path(root)/'context-index.json');doc=analysis_doc(root);b=Document('CANGJIE',index['snapshot'],tid,out)
    raw=safe(Path(root)/'lookup/test-source',test['file']).read_bytes();sid=b.source(test['file'],raw)
    def location(v):
        span=(v or {}).get('span')
        return b.span(sid,span['start'],span['end'],precision='STATEMENT') if span else None
    taskloc=b.span(sid,test['span']['start'],test['span']['end'],precision='DECLARATION')
    b.doc['task']=dict(id=tid,owner=test['owner'],name=test['name'],identity=test['qualifiedName'],location=taskloc,assertionCount=len(f['assertions']))
    mids=set(f['requiredMembers'])|{x['member'] for x in f['calls'] if x.get('member')}
    for mid in sorted(mids):
        m=doc['members'].get(mid);did=b.identity('declaration',mid);loc=None
        if m and m.get('span'):
            source=safe(Path(root)/('lookup/support-index' if m.get('support') else 'lookup/index')/'source',m['file']).read_bytes();ms=b.source(m['file'],source);loc=b.span(ms,m['span']['start'],m['span']['end'],precision='DECLARATION')
        ev=b.evidence(mid,loc,'Native syntax declaration candidate.' if m else 'Native declaration reference has no available definition.','SOURCE' if loc else 'UNAVAILABLE')
        b.doc['declarations'].append(dict(id=did,task=tid,identity=mid,owner=m['owner'] if m else 'UNKNOWN',name=m['name'] if m else mid,kind=m['kind'] if m else 'UNKNOWN',location=loc,binding='SYNTAX_CANDIDATE' if m else 'UNRESOLVED',evidence=[ev]))
        if not loc:b.gap(mid,'DECLARATION_RANGE_UNAVAILABLE','No explicit declaration range was provided.',[did],[ev],'UNAVAILABLE')
    calls={x['id']:x for x in f['calls']}
    for key,v in f['values'].items():
        loc=location(v.get('location'));ev=b.evidence(key,loc,'Native value origin; location may cover its enclosing statement.','SOURCE' if loc else 'STATIC_FACT');call=calls.get(v.get('call'),{});receiver=call.get('receiver');args=call.get('arguments',[]);decl=[b.identity('declaration',call['member'])] if call.get('member') else []
        b.doc['values'].append(dict(id=b.identity('value',key),task=tid,operation=v['op'],type=v.get('type'),inputs=list(dict.fromkeys(b.identity('value',x) for x in v['inputs'])),receiver=b.identity('value',receiver) if receiver else None,arguments=[b.identity('value',x) for x in args],declarations=decl,location=loc,binding='UNRESOLVED' if v['op']=='unknown' else 'SYNTAX_CANDIDATE',literal=dict(kind=v.get('literalKind'),representation=v['literal']) if 'literal' in v else None,properties={k:v[k] for k in ['name','targetType','indexValue','reason'] if k in v},evidence=[ev]))
    for c in f['calls']:
        loc=location(c.get('location'));ev=b.evidence(c['id'],loc,'Native call syntax/type candidate.','SOURCE' if loc else 'STATIC_FACT')
        producers=[x['id'] for x in f['values'].values() if x.get('call')==c['id']]
        b.doc['dependencies'].append(dict(id=b.identity('dependency',c['id']),task=tid,fromValue=b.identity('value',producers[0]) if producers else None,declarations=[b.identity('declaration',c['member'])] if c.get('member') else [],receiver=b.identity('value',c['receiver']) if c.get('receiver') else None,arguments=[b.identity('value',x) for x in c['arguments']],binding='SYNTAX_CANDIDATE' if c.get('member') else 'UNRESOLVED',evidence=[ev]))
    for i,a in enumerate(f['assertions']):
        loc=location(a['location']);ev=b.evidence(a['id'],loc,'Imported assertion macro syntax, not compiler-resolved assertion semantics.');first=f['values'].get(a['arguments'][0],{}) if a['arguments'] else {};call=calls.get(first.get('call'),{});is_type=first.get('op')=='typeTest';equals=call.get('name')=='equals'
        b.doc['assertions'].append(dict(id=b.identity('assertion',a['id']),task=tid,order=i,observation='TYPE_TEST' if is_type else 'EXPLICIT_EQUALS_RESULT' if equals else 'POSITIONAL_ASSERT',direction='PREDICATE' if is_type else 'EXPLICIT_RECEIVER_TO_ARGUMENT' if equals else 'POSITIONAL',exactness='SUBTYPE_TEST' if is_type else 'NOT_APPLICABLE',targetType=first.get('targetType') if is_type else None,location=loc,parameters=[dict(role='argument'+str(j),position=j,value=b.identity('value',x)) for j,x in enumerate(a['arguments'])],receiver=b.identity('value',call['receiver']) if equals and call.get('receiver') else None,arguments=[b.identity('value',x) for x in call.get('arguments',[])] if equals else [],confidence='SYNTAX_CANDIDATE',evidence=[ev]))
    for i,code in enumerate(f['gaps']):
        ev=b.evidence(code,taskloc,'Native source/effect boundary.');b.gap(i,code,code,[taskloc],[ev])
    b.doc['extensions']=dict(nativeSchema=index['schema'],nativeTask=tid)
    b.finish_values();return b.doc


def export(language,root,output):
    root=Path(root);output=Path(output).resolve()
    if output.exists():raise ValueError('DETAIL_NEW_OUTPUT_REQUIRED')
    if output.is_relative_to(root.resolve()):raise ValueError('DETAIL_OUTPUT_INSIDE_INPUT')
    index=load(root/'context-index.json')
    if language=='JAVA':
        check_java_inputs(root, index)
        from cj_context.java_tasks import task_data
        tasks=[]
        for f in index['fragments']:
            try:task_data(root,f['fragmentId']);tasks.append(f['fragmentId'])
            except ValueError as e:
                if str(e)!='ONE_COMPLETE_TEST_REQUIRED':raise
        builder=java_document
    elif language=='CANGJIE':
        from cj_native.tool import validate_archive
        validate_archive(root);tasks=[x['id'] for x in index['tests']];builder=cangjie_document
    else:raise ValueError('DETAIL_LANGUAGE')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.detail-',dir=output.parent) as tmp:
        stage=Path(tmp)/'ready';stage.mkdir();entries=[]
        for task in tasks:
            doc=builder(root,task,stage);path='tasks/'+sha(task.encode())+'.json';save(stage/path,doc);entries.append(dict(task=task,name=doc['task']['name'],path=path))
        save(stage/'index.json',dict(schema='jtcc-detail-index-v1',language=language,snapshot=index['snapshot'],tasks=entries))
        save(stage/'manifest.json',dict(schema='jtcc-detail-manifest-v1',files={p.relative_to(stage).as_posix():sha(p.read_bytes()) for p in stage.rglob('*') if p.is_file()}))
        from .reader import catalog
        result=catalog(stage);stage.rename(output)
    return result
