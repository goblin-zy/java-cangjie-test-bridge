"""Generate and query native test contexts using only Cangjie source and SDK."""
from pathlib import Path
import json,shutil,tempfile
from cj_context import tool as t
from . import backend
from .origins import Origins,closure


def analysis_doc(root):
    doc=t.load(Path(root)/'lookup/index/index.json')
    idx=Path(root)/'context-index.json'
    doc=dict(doc,_presentationVersion=t.load(idx)['fingerprint'].get('presentationVersion',1) if idx.exists() else 3)
    if (Path(root)/'lookup/support-index/index.json').exists():
        support=t.load(Path(root)/'lookup/support-index/index.json')
        t.check_sources(Path(root)/'lookup/support-index',support)
        doc=dict(doc,members={**doc['members'],**{k:dict(v,support=True) for k,v in support['members'].items()}})
    return doc


def member_source(root,doc,mid):
    return t.source(Path(root)/('lookup/support-index' if doc['members'][mid].get('support') else 'lookup/index'),doc,mid)


def seal(root):
    files={p.relative_to(root).as_posix():t.sha(p.read_bytes()) for p in root.rglob('*') if p.is_file() and p.name!='material-manifest.json'}
    t.save(root/'material-manifest.json',dict(schema='cj-native-material-v1',files=files))


def checked(root):
    root=Path(root);m=t.load(root/'material-manifest.json')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'material-manifest.json'}
    if m.get('schema')!='cj-native-material-v1' or set(m['files'])!=actual or 'context-index.json' not in actual:
        raise ValueError('NATIVE_MANIFEST_SCOPE')
    for rel,digest in m['files'].items():
        if t.sha(t.safe(root,rel).read_bytes())!=digest:raise ValueError('NATIVE_MATERIAL_HASH:'+rel)
    return t.load(root/'context-index.json')


def task(root,identity):
    index=checked(root);matches=[x for x in index['tests'] if x['id']==identity or x['name']==identity or x['qualifiedName']==identity]
    if len(matches)!=1:raise ValueError('UNIQUE_NATIVE_TEST_ID_REQUIRED')
    test=matches[0];return index,test,t.load(t.safe(root,test['facts']))


def related(doc, calls):
    direct={c['member'] for c in calls};selected=set(direct);todo=list(direct)
    while todo:
        mid=todo.pop()
        for ref in doc['members'][mid]['references']:
            for candidate in ref['candidates']:
                if candidate not in selected:selected.add(candidate);todo.append(candidate)
    return sorted(direct),sorted(selected)


def render(root,test,facts,doc):
    if doc.get('_presentationVersion')==2:
        from .legacy2 import render as v2_render
        return v2_render(root,test,facts,doc)
    if doc.get('_presentationVersion',1)==1:
        from .legacy import render as old_render
        return old_render(root,test,facts,doc)
    raw=t.safe(root/'lookup/test-source',test['file']).read_bytes();span=test['span'];current=raw[span['start']:span['end']].decode('utf-8')
    lines=['# '+test['qualifiedName'],'','## Source','','```cangjie',current,'```','','## Required source context','']
    lines[2:2]=['Package: '+(test.get('package') or '(default)'),'Imports: '+', '.join(test.get('imports',[])),'']
    fallbacks={doc['members'][mid]['file'] for mid in facts['requiredMembers'] if not doc['members'][mid].get('span')}
    for file in sorted(fallbacks):
        lines+=['Full file retained: declaration range unavailable. '+file,'```cangjie',t.safe(root/'lookup/index/source',file).read_text(encoding='utf-8'),'```','']
    defaults=set(facts['directMembers'])
    for mid in facts['directMembers']:
        defaults.update(c for r in doc['members'][mid]['references'] for c in r['candidates'] if doc['members'][c]['kind'] in ('VarDecl','PropDecl','PrimaryCtorDecl') or doc['members'][c]['name']=='init')
        defaults.update(c for r in doc['members'][mid]['references'] if r['kind']=='call' for c in r['candidates'] if doc['members'][c]['owner']==doc['members'][mid]['owner'])
        from cj_context.decoder import decode_dump,token_value
        ast=decode_dump(doc['members'][mid]['ast'])
        callees={id(node.first('callFunc')) for node,_ in t.walk(ast) if node.kind=='CallExpr'}
        for node,_ in t.walk(ast):
            if id(node) in callees:continue
            base=node.first('baseExpr') if node.kind=='MemberAccess' else None
            if base and base.kind=='RefExpr':
                classes=[m for m in doc['members'].values() if m['kind']=='ClassDecl' and m['name']==token_value(base.first('identifier'))]
                if len(classes)==1:defaults.add(classes[0]['id'])
    defaults.update(mid for mid in facts['requiredMembers'] if doc['members'][mid].get('support'))
    for field in facts.get('fieldSources',[]):
        sp=field['span'];lines+=['Class field initialization (not an executed-state proof):','```cangjie',raw[sp['start']:sp['end']].decode(),'```','']
    for mid in sorted(defaults):
        m=doc['members'][mid]
        if m['file'] in fallbacks:continue
        why='Used by current source expression; syntax/type candidate.' if mid in facts['directMembers'] else 'Conservative support dependency; syntax candidate, not confirmed dispatch.'
        lines += [m['owner']+'.'+m['signature']+' — '+why,'```cangjie',member_source(root,doc,mid),'```','']
    lines += ['## Additional semantics','','Both assertion argument positions retain independent value chains; no fixed expected/actual side.','ArrayList count/index/get and Option unwrap are limited library models; index values are retained.','Project calls are syntax/type candidates, not compiler-confirmed overload or dynamic-dispatch bindings.','Type predicates do not prove exact runtime-class equality; runtime effects and fixture execution are not proved.','','## Gaps and lookup','']
    if any(r['identifier']=='sort' for mid in facts['directMembers'] for r in doc['members'][mid]['references']):
        lines+=['A required declaration calls sort. Comparator syntax candidates are retained where visible; standard-library sorting effects and exact dispatch are not proved.']
    lines += [str(g) for g in facts['gaps']] or ['No supported-expression gaps; full compiler/effects proof remains unavailable.']
    lines+=['Remaining conservative dependencies are queryable. Initialization, helper effects and dispatch are not execution proofs.']
    for assertion in facts['assertions']:
        lines += ['','Assertion '+assertion['id']+': `python -m cj_native read --bundle . --test '+test['id']+' --assertion '+assertion['id']+'`']
    lines+=['','Full members: `python -m cj_native read --bundle . --test '+test['id']+' --view members`','']
    return '\n'.join(lines).encode('utf-8')


def generate(project,output,tests,cjc,support=()):
    project=Path(project).resolve();output=Path(output).resolve()
    if output.exists() or output.is_relative_to(project):raise ValueError('NEW_EXTERNAL_NATIVE_OUTPUT_REQUIRED')
    if not tests or len(set(tests))!=len(tests):raise ValueError('EXPLICIT_UNIQUE_TEST_FILES_REQUIRED')
    if len(set(support))!=len(support) or set(tests)&set(support) or any(t.safe(project,p).is_relative_to(project/'src') for p in tests):raise ValueError('NATIVE_INPUT_SCOPE_CONFLICT')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='native-cj-') as scratch:
        work=Path(scratch)
        if not str(work).isascii():raise ValueError('ASCII_NATIVE_TEMP_REQUIRED')
        stage=work/'bundle';stage.mkdir()
        t.index(project,stage/'lookup/index',cjc)
        if support:t.index(project,stage/'lookup/support-index',cjc,files=list(support))
        doc=analysis_doc(stage);exe,version=backend.build(cjc,work)
        catalog=[];fingerprint=dict(businessSnapshot=doc['snapshot'],tests={},sdk=version,bridgeHash=t.sha(backend.BRIDGE.read_bytes()),
                                   implementation={p.name:t.sha(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')},javaInputs=False,coverage=False)
        fingerprint['presentationVersion']=3
        if support:fingerprint['support']={p:t.sha(t.safe(project,p).read_bytes()) for p in support}
        for rel in tests:
            raw=t.safe(project,rel).read_bytes();raw.decode('utf-8');fingerprint['tests'][rel]=t.sha(raw)
            dest=t.safe(stage/'lookup/test-source',rel);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            envelope=backend.extract(raw,exe,version,work)
            t.save(stage/('lookup/ast/'+t.sha(rel.encode())+'.json'),envelope)
            for f in envelope['functions']:
                if 'TestCase' not in f['annotations']:continue
                imports=set(envelope['imports'])
                if 'std.unittest.testmacro.*' not in imports and 'std.unittest.testmacro.TestCase' not in imports:continue
                identity=dict(file=rel,sourceHash=t.sha(raw),owner=f['owner'],name=f['name'],span=f['span'])
                tid='N'+t.sha(json.dumps(identity,sort_keys=True).encode())[:24]
                qualified='.'.join(s for s in (envelope['package'],f['owner'],f['name']) if s)
                test=dict(id=tid,**identity,qualifiedName=qualified,primary='primary/tests/'+tid+'.md',facts='lookup/tests/'+tid+'.json')
                test.update(package=envelope['package'],imports=envelope['imports'])
                facts=Origins(doc,envelope,f).run();direct,required=related(doc,facts['calls']);facts.update(test=tid,directMembers=direct,requiredMembers=required)
                if f['arity']:facts['gaps'].append('PARAMETERIZED_TEST_EXECUTION_NOT_PROVED')
                for a in facts['assertions']:
                    a['argumentRoots']=[[v['id'] for v in closure(facts['values'],vid) if v['op'] in ('call','construct')] for vid in a['arguments']]
                test['assertions']=len(facts['assertions']);test['status']='WITH_GAPS' if facts['gaps'] else 'PARTIAL_STATIC'
                t.save(stage/test['facts'],facts);p=stage/test['primary'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(render(stage,test,facts,doc));catalog.append(test)
        missing=set(tests)-{x['file'] for x in catalog}
        if missing:raise ValueError('NATIVE_FILE_ZERO_DISCOVERY:'+','.join(sorted(missing)))
        if not catalog:raise ValueError('NO_NATIVE_TEST_CASES_DISCOVERED')
        snapshot=t.sha(json.dumps(fingerprint,sort_keys=True).encode());t.save(stage/'context-index.json',dict(schema='cj-native-context-v1',snapshot=snapshot,tests=catalog,fingerprint=fingerprint,execution='NOT_RUN',coverage='DISABLED',javaInputs=False))
        seal(stage);shutil.copytree(stage,output)
    return dict(status='PASS_NATIVE_GENERATE',snapshot=snapshot,files=len(tests),tests=len(catalog),assertions=sum(t['assertions'] for t in catalog),javaInputs=False,coverage='DISABLED')


def read(root,test_id=None,assertion=None,argument=None,member=None,call=None,view='summary',max_bytes=200000):
    root=Path(root)
    if argument is not None and (assertion is None or type(argument) is not int or argument<0):
        raise ValueError('INVALID_ASSERTION_ARGUMENT')
    if test_id is None:
        index=checked(root);result=dict(snapshot=index['snapshot'],tests=index['tests'])
    else:
        index,test,facts=task(root,test_id);result=dict(test=test,snapshot=index['snapshot'],gaps=facts['gaps'])
        if assertion is not None:
            matches=[a for a in facts['assertions'] if a['id']==assertion]
            if len(matches)!=1:raise ValueError('ASSERTION_NOT_IN_TEST')
            a=matches[0]
            if argument is not None and argument>=len(a['arguments']):
                raise ValueError('INVALID_ASSERTION_ARGUMENT')
            args=list(enumerate(a['arguments'])) if argument is None else [(argument,a['arguments'][argument])]
            result.update(assertion=a,origins=[dict(argument=i,value=vid,chain=closure(facts['values'],vid)) for i,vid in args])
            if view=='brief':
                result=dict(test=test['id'],assertion=a['id'],location=a['location'],gaps=facts['gaps'],
                    arguments=[dict(argument=i,chain=[dict(op=v['op'],member=v.get('member'),index=v.get('indexValue'),local=v.get('name'),reason=v.get('reason')) for v in closure(facts['values'],vid) if v['op'] not in ('literal','array')]) for i,vid in args],
                    next='python -m cj_native read --bundle . --test '+test['id']+' --assertion '+a['id'])
        elif member:
            if member not in facts['requiredMembers'] and view!='catalog':raise ValueError('MEMBER_OUTSIDE_NATIVE_TASK')
            doc=analysis_doc(root)
            if member not in doc['members']:raise ValueError('MEMBER_OUTSIDE_PROJECT')
            m=doc['members'][member]
            if m.get('span'):result.update(member=m,source=member_source(root,doc,member))
            else:
                base=root/('lookup/support-index/source' if m.get('support') else 'lookup/index/source')
                result.update(member=m,source=t.safe(base,m['file']).read_text(encoding='utf-8'),fullFileFallback=True)
        elif call:
            matches=[c for c in facts['calls'] if c['id']==call]
            if len(matches)!=1:raise ValueError('CALL_NOT_IN_TEST')
            result.update(call=matches[0],inputs=[closure(facts['values'],v) for v in [matches[0]['receiver'],*matches[0]['arguments']] if v])
        elif view=='source':result['source']=t.safe(root,test['primary']).read_text(encoding='utf-8')
        elif view=='contract':result['contract']=facts
        elif view=='members':result.update(direct=facts['directMembers'],required=facts['requiredMembers'])
        elif view=='catalog':result['members']=[{k:m.get(k) for k in ('id','owner','signature','file','span')} for m in analysis_doc(root)['members'].values()]
        else:result.update(assertions=facts['assertions'],calls=facts['calls'])
    wire=t.encode_response(result)
    if max_bytes<=0 or len(wire)>max_bytes:raise ValueError('NATIVE_QUERY_TOO_LARGE')
    return result,wire


def validate_archive(root):
    """Cross-check archived SDK evidence. This cannot attest the AST producer."""
    root=Path(root)
    idx=checked(root)
    fp=idx['fingerprint']
    doc=t.load(root/'lookup/index/index.json')
    t.check_sources(root/'lookup/index',doc)
    doc=analysis_doc(root)
    if (idx.get('schema')!='cj-native-context-v1' or not idx['tests']
            or idx.get('snapshot')!=t.sha(json.dumps(fp,sort_keys=True).encode())
            or fp.get('businessSnapshot')!=doc['snapshot']
            or idx.get('javaInputs') is not False or idx.get('coverage')!='DISABLED'
            or fp.get('javaInputs') is not False or fp.get('coverage') is not False
            or idx.get('execution')!='NOT_RUN'):
        raise ValueError('NATIVE_PROFILE_OR_SNAPSHOT')
    catalog={x['id']:x for x in idx['tests']}
    if len(catalog)!=len(idx['tests']):
        raise ValueError('DUPLICATE_NATIVE_TEST')
    for rel,digest in fp['tests'].items():
        raw=t.safe(root/'lookup/test-source',rel).read_bytes()
        ast=root/('lookup/ast/'+t.sha(rel.encode())+'.json')
        if not ast.is_file():
            raise ValueError('NATIVE_AST_MISSING')
        env=t.load(ast)
        if (t.sha(raw)!=digest or env['sourceHash']!=digest
                or env['bridgeHash']!=fp['bridgeHash'] or env['sdk']!=fp['sdk']):
            raise ValueError('NATIVE_ARCHIVE_SOURCE_DISAGREEMENT')
        for f in env['functions']:
            if 'TestCase' not in f['annotations'] or not (
                    {'std.unittest.testmacro.*','std.unittest.testmacro.TestCase'} & set(env['imports'])):
                continue
            span=f['span']
            if not 0<=span['start']<span['end']<=len(raw):
                raise ValueError('NATIVE_TEST_RANGE')
            identity=dict(file=rel,sourceHash=digest,owner=f['owner'],name=f['name'],span=span)
            tid='N'+t.sha(json.dumps(identity,sort_keys=True).encode())[:24]
            row=catalog.pop(tid,None)
            if not row or any(row.get(k)!=v for k,v in identity.items()):
                raise ValueError('NATIVE_ARCHIVE_TEST_IDENTITY')
            qualified='.'.join(filter(None,[env['package'],f['owner'],f['name']]))
            if (row['qualifiedName']!=qualified or row['primary']!='primary/tests/'+tid+'.md'
                    or row['facts']!='lookup/tests/'+tid+'.json'):
                raise ValueError('NATIVE_ARCHIVE_ROUTE')
            if fp.get('presentationVersion',1)>=3 and (row.get('package')!=env['package'] or row.get('imports')!=env['imports']):raise ValueError('NATIVE_IMPORT_IDENTITY')
            rebuilt=Origins(doc,env,f).run()
            rebuilt['directMembers'],rebuilt['requiredMembers']=related(doc,rebuilt['calls'])
            rebuilt['test']=tid
            if f['arity']:
                rebuilt['gaps'].append('PARAMETERIZED_TEST_EXECUTION_NOT_PROVED')
            for a in rebuilt['assertions']:
                a['argumentRoots']=[[v['id'] for v in closure(rebuilt['values'],vid)
                                      if v['op'] in ('call','construct')] for vid in a['arguments']]
            if (row['assertions']!=len(rebuilt['assertions'])
                    or row['status']!=('WITH_GAPS' if rebuilt['gaps'] else 'PARTIAL_STATIC')
                    or t.load(t.safe(root,row['facts']))!=rebuilt):
                raise ValueError('NATIVE_ARCHIVED_FACT_DISAGREEMENT:'+tid)
            if t.safe(root,row['primary']).read_bytes()!=render(root,row,rebuilt,doc):
                raise ValueError('NATIVE_ARCHIVED_PRIMARY_DISAGREEMENT')
    if catalog:
        raise ValueError('NATIVE_TEST_WITHOUT_AST')
    return idx


def verify(root,project,expected,cjc=None):
    root,project=Path(root),Path(project);index=checked(root);gold=t.load(expected);doc=t.load(root/'lookup/index/index.json');t.check_sources(root/'lookup/index',doc,project)
    doc=analysis_doc(root)
    for rel,digest in index['fingerprint']['tests'].items():
        if t.sha(t.safe(project,rel).read_bytes())!=digest or t.sha(t.safe(root/'lookup/test-source',rel).read_bytes())!=digest:raise ValueError('NATIVE_TEST_SOURCE_MISMATCH')
    if len(index['tests'])!=gold['tests'] or sum(x['assertions'] for x in index['tests'])!=gold['assertions']:raise ValueError('NATIVE_EXPECTED_DISCOVERY_COUNT')
    if set(gold['files'])!=set(index['fingerprint']['tests']):raise ValueError('NATIVE_EXPECTED_FILE_SCOPE')
    identities=[(x['file'],x['name']) for x in gold['cases']]
    if (len(identities)!=len(index['tests']) or len(set(identities))!=len(identities)
            or set(identities)!={(x['file'],x['name']) for x in index['tests']}):
        raise ValueError('NATIVE_EXPECTED_CASE_SCOPE')
    for requirement in gold['cases']:
        matches=[x for x in index['tests'] if x['file']==requirement['file'] and x['name']==requirement['name']]
        if len(matches)!=1:raise ValueError('NATIVE_EXPECTED_CASE_IDENTITY')
        test=matches[0];facts=t.load(t.safe(root,test['facts']))
        if len(facts['assertions'])!=requirement['assertions']:raise ValueError('NATIVE_EXPECTED_ASSERTION_COUNT')
        required=set(facts['requiredMembers'])
        if not {c['member'] for c in facts['calls']}<=required:raise ValueError('NATIVE_CALLED_SOURCE_REMOVED')
        for mid in required:
            if not {candidate for r in doc['members'][mid]['references'] for candidate in r['candidates']}<=required:
                raise ValueError('NATIVE_SUPPORT_SOURCE_REMOVED')
        for vid,value in facts['values'].items():
            if any(child not in facts['values'] or int(child[1:])>=int(vid[1:]) for child in value['inputs']):
                raise ValueError('NATIVE_VALUE_GRAPH_INVALID')
        if t.safe(root,test['primary']).read_bytes()!=render(root,test,facts,doc):raise ValueError('NATIVE_PRIMARY_MISSING_OR_ALTERED')
        for rule in requirement.get('origins',[]):
            result,_=read(root,test['id'],rule['assertion'],rule.get('argument',0))
            chain=result['origins'][0]['chain'];calls=[doc['members'][v['member']]['name'] for v in chain if 'member' in v]
            if calls!=rule['calls']:raise ValueError('NATIVE_EXPECTED_ORIGIN_CHAIN:'+test['name'])
            if 'indices' in rule and [v['indexValue'] for v in chain if v['op']=='index']!=rule['indices']:raise ValueError('NATIVE_EXPECTED_INDEX_VALUES')
    validate_archive(root)
    if cjc:
        with tempfile.TemporaryDirectory(prefix='native-trusted-') as work:
            rebuilt=Path(work)/'fresh'
            generate(project,rebuilt,list(index['fingerprint']['tests']),cjc,list(index['fingerprint'].get('support',{})))
            fresh=checked(rebuilt)
            if fresh['snapshot']!=index['snapshot']:raise ValueError('TRUSTED_FRESH_SNAPSHOT_MISMATCH')
            for test in fresh['tests']:
                if t.load(rebuilt/test['facts'])!=t.load(root/test['facts']):raise ValueError('TRUSTED_FRESH_FACT_MISMATCH')
    return dict(status='PASS_NATIVE_INDEPENDENT_EXPECTED',tests=len(index['tests']),assertions=gold['assertions'],execution='NOT_RUN')
