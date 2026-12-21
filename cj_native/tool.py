"""Generate and query native test contexts using only Cangjie source and SDK."""
from pathlib import Path
import json,shutil,tempfile
from cj_context import tool as t
from . import backend
from .origins import Origins,closure


def seal(root):
    files={p.relative_to(root).as_posix():t.sha(p.read_bytes()) for p in root.rglob('*') if p.is_file() and p.name!='material-manifest.json'}
    t.save(root/'material-manifest.json',dict(schema='cj-native-material-v1',files=files))


def checked(root):
    root=Path(root);m=t.load(root/'material-manifest.json')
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
    raw=t.safe(root/'lookup/test-source',test['file']).read_bytes();span=test['span'];current=raw[span['start']:span['end']].decode('utf-8')
    lines=['# '+test['qualifiedName'],'','## Source','','```cangjie',current,'```','','## Required source context','']
    fallbacks={doc['members'][mid]['file'] for mid in facts['requiredMembers'] if not doc['members'][mid].get('span')}
    for file in sorted(fallbacks):
        lines+=['Full file retained: declaration range unavailable. '+file,'```cangjie',t.safe(root/'lookup/index/source',file).read_text(encoding='utf-8'),'```','']
    for mid in facts['requiredMembers']:
        m=doc['members'][mid]
        if m['file'] in fallbacks:continue
        why='Used by current source expression; syntax/type candidate.' if mid in facts['directMembers'] else 'Conservative support dependency; syntax candidate, not confirmed dispatch.'
        lines += [m['owner']+'.'+m['signature']+' — '+why,'```cangjie',t.source(root/'lookup/index',doc,mid),'```','']
    lines += ['## Additional semantics','','Both assertion argument positions retain independent value chains; no fixed expected/actual side.','ArrayList count/index/get and Option unwrap are limited library models; index values are retained.','Project calls are syntax/type candidates, not compiler-confirmed overload or dynamic-dispatch bindings.','Type predicates do not prove exact runtime-class equality; runtime effects and fixture execution are not proved.','','## Gaps and lookup','']
    lines += [str(g) for g in facts['gaps']] or ['No supported-expression gaps; full compiler/effects proof remains unavailable.']
    for assertion in facts['assertions']:
        lines += ['','Assertion '+assertion['id']+': `python -m cj_native read --bundle . --test '+test['id']+' --assertion '+assertion['id']+'`']
    lines+=['','Full members: `python -m cj_native read --bundle . --test '+test['id']+' --view members`','']
    return '\n'.join(lines).encode('utf-8')


def generate(project,output,tests,cjc):
    project=Path(project).resolve();output=Path(output).resolve()
    if output.exists() or output.is_relative_to(project):raise ValueError('NEW_EXTERNAL_NATIVE_OUTPUT_REQUIRED')
    if not tests or len(set(tests))!=len(tests):raise ValueError('EXPLICIT_UNIQUE_TEST_FILES_REQUIRED')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='native-cj-') as scratch:
        work=Path(scratch)
        if not str(work).isascii():raise ValueError('ASCII_NATIVE_TEMP_REQUIRED')
        stage=work/'bundle';stage.mkdir()
        t.index(project,stage/'lookup/index',cjc)
        doc=t.load(stage/'lookup/index/index.json');exe,version=backend.build(cjc,work)
        catalog=[];fingerprint=dict(businessSnapshot=doc['snapshot'],tests={},sdk=version,bridgeHash=t.sha(backend.BRIDGE.read_bytes()),
                                   implementation={p.name:t.sha(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')},javaInputs=False,coverage=False)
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
                facts=Origins(doc,envelope,f).run();direct,required=related(doc,facts['calls']);facts.update(test=tid,directMembers=direct,requiredMembers=required)
                if f['arity']:facts['gaps'].append('PARAMETERIZED_TEST_EXECUTION_NOT_PROVED')
                for a in facts['assertions']:
                    a['argumentRoots']=[[v['id'] for v in closure(facts['values'],vid) if v['op'] in ('call','construct')] for vid in a['arguments']]
                test['assertions']=len(facts['assertions']);test['status']='WITH_GAPS' if facts['gaps'] else 'PARTIAL_STATIC'
                t.save(stage/test['facts'],facts);p=stage/test['primary'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(render(stage,test,facts,doc));catalog.append(test)
        if not catalog:raise ValueError('NO_NATIVE_TEST_CASES_DISCOVERED')
        snapshot=t.sha(json.dumps(fingerprint,sort_keys=True).encode());t.save(stage/'context-index.json',dict(schema='cj-native-context-v1',snapshot=snapshot,tests=catalog,fingerprint=fingerprint,execution='NOT_RUN',coverage='DISABLED',javaInputs=False))
        seal(stage);shutil.copytree(stage,output)
    return dict(status='PASS_NATIVE_GENERATE',snapshot=snapshot,files=len(tests),tests=len(catalog),assertions=sum(t['assertions'] for t in catalog),javaInputs=False,coverage='DISABLED')


def read(root,test_id=None,assertion=None,argument=None,member=None,call=None,view='summary',max_bytes=200000):
    root=Path(root)
    if test_id is None:
        index=checked(root);result=dict(snapshot=index['snapshot'],tests=index['tests'])
    else:
        index,test,facts=task(root,test_id);result=dict(test=test,snapshot=index['snapshot'],gaps=facts['gaps'])
        if assertion is not None:
            matches=[a for a in facts['assertions'] if a['id']==assertion]
            if len(matches)!=1:raise ValueError('ASSERTION_NOT_IN_TEST')
            a=matches[0];args=list(enumerate(a['arguments'])) if argument is None else [(argument,a['arguments'][argument])]
            result.update(assertion=a,origins=[dict(argument=i,value=vid,chain=closure(facts['values'],vid)) for i,vid in args])
        elif member:
            if member not in facts['requiredMembers']:raise ValueError('MEMBER_OUTSIDE_NATIVE_TASK')
            doc=t.load(root/'lookup/index/index.json');result.update(member=doc['members'][member],source=t.source(root/'lookup/index',doc,member))
        elif call:
            matches=[c for c in facts['calls'] if c['id']==call]
            if len(matches)!=1:raise ValueError('CALL_NOT_IN_TEST')
            result.update(call=matches[0],inputs=[closure(facts['values'],v) for v in [matches[0]['receiver'],*matches[0]['arguments']] if v])
        elif view=='source':result['source']=t.safe(root,test['primary']).read_text(encoding='utf-8')
        elif view=='contract':result['contract']=facts
        elif view=='members':result.update(direct=facts['directMembers'],required=facts['requiredMembers'])
        else:result.update(assertions=facts['assertions'],calls=facts['calls'])
    wire=t.encode_response(result)
    if max_bytes<=0 or len(wire)>max_bytes:raise ValueError('NATIVE_QUERY_TOO_LARGE')
    return result,wire


def verify(root,project,expected):
    root,project=Path(root),Path(project);index=checked(root);gold=t.load(expected);doc=t.load(root/'lookup/index/index.json');t.check_sources(root/'lookup/index',doc,project)
    for rel,digest in index['fingerprint']['tests'].items():
        if t.sha(t.safe(project,rel).read_bytes())!=digest or t.sha(t.safe(root/'lookup/test-source',rel).read_bytes())!=digest:raise ValueError('NATIVE_TEST_SOURCE_MISMATCH')
    if len(index['tests'])!=gold['tests'] or sum(x['assertions'] for x in index['tests'])!=gold['assertions']:raise ValueError('NATIVE_EXPECTED_DISCOVERY_COUNT')
    if set(gold['files'])!=set(index['fingerprint']['tests']):raise ValueError('NATIVE_EXPECTED_FILE_SCOPE')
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
    return dict(status='PASS_NATIVE_INDEPENDENT_EXPECTED',tests=len(index['tests']),assertions=gold['assertions'],execution='NOT_RUN')
