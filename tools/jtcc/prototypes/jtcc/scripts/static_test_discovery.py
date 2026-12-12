"""Shared static JUnit3 discovery for enrichment and read-only D2 delivery."""
import json
from collections import defaultdict
from framework_identity import FrameworkLibraries
from semantic_index import uid


def discover_junit3(index,manifest=None,files=None):
    manifest=manifest or json.loads((index.root/'project.json').read_text(encoding='utf-8'))
    db=index.db;tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    envs={r['id']:json.loads(r['payload']) for r in db.execute('SELECT * FROM environments')}
    source_files={r['id']:dict(r) for r in db.execute('SELECT * FROM files')}
    symbols=[{**dict(r),'detail':json.loads(r['payload'])} for r in db.execute('SELECT * FROM symbols WHERE external=0 ORDER BY id')]
    types=[s for s in symbols if s['kind']=='type'];methods=defaultdict(list)
    for s in symbols:
        if s['kind']=='method':methods[(s['environment_id'],s['detail'].get('owner'))].append(s)
    library=FrameworkLibraries(envs,index.root);edges=defaultdict(list)
    if 'type_edges' in tables:
        for row in db.execute("SELECT * FROM type_edges WHERE kind='EXTENDS' ORDER BY id"):
            value=json.loads(row['payload']);loc=value['location']
            owners=[t for t in types if t['file_id']==row['file_id'] and t['detail']['start']<=loc['start']<t['detail'].get('header_end',t['detail']['end'])]
            if owners:edges[min(owners,key=lambda t:t['detail']['end']-t['detail']['start'])['id']].append({'id':row['id'],**value})
    def chain(t,seen):
        if t['id'] in seen:return None,'HIERARCHY_CYCLE'
        for edge in edges[t['id']]:
            if edge['status']!='COMPILER_BOUND':continue
            target=edge.get('target') or {};identity=library.identity(target,t['environment_id'])
            if identity and target.get('owner')=='junit.framework.TestCase':return ([t],[edge['id']],identity),None
            origin=target.get('origin',{});loc=origin.get('declaration',{})
            if origin.get('kind')!='SOURCE':continue
            candidates=[p for p in types if p['detail']['id']==target.get('owner') and source_files[p['file_id']]['path']==loc.get('file')]
            same=[p for p in candidates if p['environment_id']==t['environment_id']]
            if same:candidates=same
            else:
                env=envs[t['environment_id']]
                candidates=[p for p in candidates if envs[p['environment_id']]['sourceSet']=='main' and (envs[p['environment_id']]['moduleId']==env['moduleId'] or envs[p['environment_id']]['moduleId'] in env.get('visibleModules',[]))]
            if len(candidates)==1:
                result,reason=chain(candidates[0],seen|{t['id']})
                if result:return ([t]+result[0],[edge['id']]+result[1],result[2]),None
        return None,'TESTCASE_INHERITANCE_NOT_CONFIRMED'
    selected=set(files) if files is not None else set(manifest.get('scopeLock',{}).get('translationFiles',[]))
    tests=[];rejected=[];boundaries=[]
    for t in types:
        file=source_files[t['file_id']];env=envs[t['environment_id']]
        if env['sourceSet']!='test' or selected and file['path'] not in selected:continue
        result,reason=chain(t,set())
        own=methods[(t['environment_id'],t['detail']['id'])]
        if not result:
            for method in own:
                if method['detail']['name'].startswith('test'):rejected.append({'symbolId':method['id'],'name':method['detail']['name'],'reason':reason})
            continue
        hierarchy,edge_ids,identity=result
        if 'abstract' in t['detail'].get('modifiers',[]):
            boundaries.append({'classId':t['id'],'code':'ABSTRACT_CLASS_NOT_INSTANTIATED'});continue
        effective={}
        for parent in reversed(hierarchy):
            for method in methods[(parent['environment_id'],parent['detail']['id'])]:
                raw=method['detail'];key=(raw['name'],tuple(p['type'] for p in raw.get('parameters',[])))
                effective[key]=method
        fixtures=[]
        for method in effective.values():
            raw=method['detail'];mods=raw.get('modifiers',[])
            if raw['name'] in {'setUp','tearDown'} and not raw.get('parameters') and raw.get('return_type')=='void' and 'static' not in mods and ('protected' in mods or 'public' in mods):
                fixtures.append({'symbolId':method['id'],'role':raw['name'],'annotations':['JUnit3:'+raw['name']]})
            if raw['name']=='suite':boundaries.append({'classId':t['id'],'symbolId':method['id'],'code':'CUSTOM_SUITE_NOT_EXECUTED'})
        for method in effective.values():
            raw=method['detail'];mods=raw.get('modifiers',[])
            if not raw['name'].startswith('test'):continue
            eligible='public' in mods and 'static' not in mods and not raw.get('parameters') and raw.get('return_type')=='void' and raw.get('body_start') is not None
            if not eligible:
                rejected.append({'symbolId':method['id'],'name':raw['name'],'reason':'JUNIT3_METHOD_SIGNATURE_INELIGIBLE'});continue
            tests.append({'testId':uid(manifest['snapshot'],t['id'],method['id'],'JUnit3'),'symbolId':method['id'],
                          'classId':t['id'],'className':t['detail']['id'],'name':raw['name'],'framework':'JUnit3',
                          'declarationFile':source_files[method['file_id']]['path'],'selectionFile':file['path'],
                          'environmentId':t['environment_id'],'declaredEnvironmentId':method['environment_id'],
                          'inherited':method['detail']['owner']!=t['detail']['id'],'status':'STATIC_DECLARATION_CONFIRMED',
                          'hierarchySymbolIds':[p['id'] for p in hierarchy],'typeEdgeIds':edge_ids,'library':identity,
                          'fixtures':fixtures,'runtimeInstances':'NOT_ESTABLISHED','suiteExecution':'NOT_PERFORMED'})
    return {'schemaVersion':'jtcc-test-discovery-v1','sourceSnapshotId':manifest['snapshot'],
            'tests':sorted(tests,key=lambda t:(t['selectionFile'],t['className'],t['name'],t['testId'])),
            'rejected':sorted(rejected,key=lambda t:(t['name'],t['symbolId'])),'boundaries':boundaries,
            'limitations':['JUnit3 declaration discovery, not complete JUnit suite simulation','runtime class instantiation and extensions not established','JUnit4/5 existing annotation discovery remains unchanged; D2 assertion delivery currently targets JUnit3']}


def discover_tests(index,manifest=None,files=None):
    """Add finite, directly annotated Jupiter declarations; retain v1 for legacy inputs."""
    manifest=manifest or json.loads((index.root/'project.json').read_text(encoding='utf-8'))
    result=discover_junit3(index,manifest,files);db=index.db
    selected=set(files) if files is not None else set(manifest.get('scopeLock',{}).get('translationFiles',[]))
    source_files={r['id']:dict(r) for r in db.execute('SELECT * FROM files')}
    envs={r['id']:json.loads(r['payload']) for r in db.execute('SELECT * FROM environments')}
    symbols=[{**dict(r),'detail':json.loads(r['payload'])} for r in db.execute('SELECT * FROM symbols WHERE external=0')]
    types=[s for s in symbols if s['kind']=='type'];library=FrameworkLibraries(envs,index.root)
    edges=defaultdict(list)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='type_edges'").fetchone():return result
    for r in db.execute("SELECT * FROM type_edges WHERE kind='ANNOTATION'"):
        edges[r['file_id']].append({'id':r['id'],**json.loads(r['payload'])})
    unsupported=[];unresolved=[];added=[];markers={'Test','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate'}
    for s in sorted(symbols,key=lambda s:s['id']):
        if s['kind']!='method' or envs[s['environment_id']]['sourceSet']!='test':continue
        file=source_files[s['file_id']]
        if selected and file['path'] not in selected:continue
        raw=s['detail'];annotations=[a for a in raw.get('annotation_details',[]) if a['name'].rsplit('.',1)[-1] in markers]
        for annotation in annotations:
            found=[e for e in edges[s['file_id']] if annotation['start']<=e['location']['start']<e['location']['end']<=annotation['end'] and ((e.get('target') or {}).get('kind')=='ANNOTATION_TYPE' or e['status']!='COMPILER_BOUND')]
            e=found[0] if len(found)==1 else None;t=(e or {}).get('target') or {}
            lib=library.identity(t,s['environment_id']) if e and e['status']=='COMPILER_BOUND' else None
            classes=[c for c in types if c['file_id']==s['file_id'] and c['detail']['id']==raw['owner']]
            cls=classes[0] if len(classes)==1 else None
            reason=None
            style='JUnit4' if t.get('owner')=='org.junit.Test' and lib and lib['coordinate']=='junit:junit' else 'JUnit5'
            if not e or e['status']!='COMPILER_BOUND':reason='ANNOTATION_BINDING_UNRESOLVED'
            elif not (style=='JUnit4' or t.get('owner')=='org.junit.jupiter.api.Test' and lib and lib['coordinate']=='org.junit.jupiter:junit-jupiter-api'):reason='ANNOTATION_IDENTITY_OR_KIND_UNSUPPORTED'
            elif not cls:reason='DECLARING_CLASS_UNCONFIRMED'
            elif any(c['file_id']==cls['file_id'] and c['id']!=cls['id'] and c['detail']['start']<cls['detail']['start']<c['detail']['end'] for c in types):reason='NESTED_DECLARATION_NOT_SUPPORTED'
            elif raw.get('parameters') or raw.get('return_type')!='void' or {'private','static','abstract'}&set(raw.get('modifiers',[])) or raw.get('body_start') is None or 'abstract' in cls['detail'].get('modifiers',[]) or style=='JUnit4' and ('public' not in raw.get('modifiers',[]) or 'public' not in cls['detail'].get('modifiers',[])):reason='ANNOTATED_DIRECT_SIGNATURE_UNSUPPORTED' if style=='JUnit4' else 'JUPITER_DIRECT_SIGNATURE_UNSUPPORTED'
            if reason:
                candidate={'symbolId':s['id'],'name':raw['name'],'file':file['path'],'annotation':annotation,
                    'typeEdgeIds':[e['id']] if e else [],'reason':reason}
                (unresolved if reason=='ANNOTATION_BINDING_UNRESOLVED' else unsupported).append(candidate);continue
            fixtures=[]
            for method in symbols:
                if method['kind']!='method' or method['file_id']!=s['file_id'] or method['detail']['owner']!=raw['owner']:continue
                for edge in edges[method['file_id']]:
                    mt=method['detail'];target=edge.get('target') or {}
                    if not mt['start']<=edge['location']['start']<mt.get('body_start',mt['end']):continue
                    if target.get('owner') in {'org.junit.jupiter.api.BeforeEach','org.junit.jupiter.api.AfterEach','org.junit.jupiter.api.BeforeAll','org.junit.jupiter.api.AfterAll','org.junit.Before','org.junit.After','org.junit.BeforeClass','org.junit.AfterClass'} and library.identity(target,s['environment_id']):
                        fixtures.append({'symbolId':method['id'],'role':target['name'],'annotations':[target['owner']]})
            advanced=[a for member in [cls,s,*[m for m in symbols if m['file_id']==s['file_id'] and m['kind']=='field' and m['detail'].get('owner')==raw['owner']]] for a in member['detail'].get('annotation_details',[]) if a['name'].split('.')[-1] in {'RunWith','Rule','ClassRule','Ignore','Disabled','ExtendWith','RegisterExtension'}]
            if style=='JUnit4' and '(' in annotation.get('source',''):advanced.append(annotation)
            if advanced:result['boundaries'].append({'classId':cls['id'],'symbolId':s['id'],'code':'UNSUPPORTED_FRAMEWORK_CONFIGURATION','annotations':advanced})
            added.append({'testId':uid(manifest['snapshot'],cls['id'],s['id'],style),'symbolId':s['id'],
                'classId':cls['id'],'className':cls['detail']['id'],'name':raw['name'],'framework':style,
                'declarationFile':file['path'],'selectionFile':file['path'],'environmentId':s['environment_id'],
                'declaredEnvironmentId':s['environment_id'],'inherited':False,'status':'STATIC_DECLARATION_CONFIRMED',
                'hierarchySymbolIds':[cls['id']],'typeEdgeIds':[e['id']],'library':lib,
                'fixtures':sorted(fixtures,key=lambda f:(f['symbolId'],f['role'])),
                'runtimeInstances':'NOT_ESTABLISHED','suiteExecution':'NOT_PERFORMED'})
    if not added and not unsupported and not unresolved:return result
    result['schemaVersion']='jtcc-test-discovery-v2'
    result['tests']=sorted(result['tests']+added,key=lambda t:(t['selectionFile'],t['className'],t['name'],t['testId']))
    accepted={t['symbolId'] for t in added}
    result['rejected']=[r for r in result['rejected'] if r['symbolId'] not in accepted]
    for cls in sorted({t['classId'] for t in added if t['framework']=='JUnit5'}):
        result['boundaries'].append({'classId':cls,'code':'JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED'})
    for cls in sorted({t['classId'] for t in added if t['framework']=='JUnit4'}):result['boundaries'].append({'classId':cls,'code':'JUNIT4_DIRECT_DECLARATIONS_ONLY; RUNNER_AND_INITIALIZATION_NOT_EXECUTED'})
    result['coverageLedger']={'confirmedDeclarations':[t['testId'] for t in result['tests']],
        'unsupportedCandidates':unsupported,'unresolvedCandidates':unresolved}
    result['limitations']=['JUnit3 plus verified direct Jupiter @Test declarations only; no parameterized/nested/factory runtime enumeration',
        'Runtime instances, constructor/extension execution and class/field initialization order are not established']
    if any(t['framework']=='JUnit4' for t in added):result['limitations'][0]='JUnit3 plus verified direct JUnit4/Jupiter @Test declarations; custom runners, inherited annotated tests, parameterized/nested/factory enumeration are unsupported'
    return result
