"""Independent direct-Jupiter declaration coverage checker; no discovery imports."""
import json
from semantic_index import uid


def check_jupiter(view,discovery,files):
    expected={};unsupported=[];unresolved=[];boundaries=[]
    types={s['detail']['id']:s for s in view.symbols.values() if s['kind']=='type'}
    annotations={}
    for row in view.db.execute("SELECT id,file_id,payload FROM type_edges WHERE kind='ANNOTATION'"):
        annotations.setdefault(row['file_id'],[]).append({'id':row['id'],**json.loads(row['payload'])})
    for s in sorted(view.symbols.values(),key=lambda s:s['id']):
        if s['kind']!='method' or view.files[s['file_id']]['path'] not in files or view.environments[s['environment_id']]['sourceSet']!='test':continue
        raw=s['detail'];file=view.files[s['file_id']]
        for a in raw.get('annotation_details',[]):
            if a['name'].split('.')[-1] not in ['Test','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate']:continue
            candidates=[e for e in annotations.get(s['file_id'],[]) if a['start']<=e['location']['start'] and e['location']['end']<=a['end'] and ((e.get('target') or {}).get('kind')=='ANNOTATION_TYPE' or e['status']!='COMPILER_BOUND')]
            edge=candidates[0] if len(candidates)==1 else None
            target=(edge or {}).get('target') or {};lib=view.libraries.identity(target,s['environment_id']) if edge and edge['status']=='COMPILER_BOUND' else None
            cls=types.get(raw['owner']);reason=None
            style='JUnit4' if target.get('owner')=='org.junit.Test' and lib and lib['coordinate']=='junit:junit' else 'JUnit5'
            if edge is None or edge['status']!='COMPILER_BOUND':reason='ANNOTATION_BINDING_UNRESOLVED'
            elif not (style=='JUnit4' or lib and lib['coordinate']=='org.junit.jupiter:junit-jupiter-api' and target.get('owner')=='org.junit.jupiter.api.Test'):reason='ANNOTATION_IDENTITY_OR_KIND_UNSUPPORTED'
            elif not cls or cls['file_id']!=s['file_id']:reason='DECLARING_CLASS_UNCONFIRMED'
            elif any(p['file_id']==cls['file_id'] and p['id']!=cls['id'] and p['detail']['start']<cls['detail']['start']<p['detail']['end'] for p in types.values()):reason='NESTED_DECLARATION_NOT_SUPPORTED'
            elif raw.get('return_type')!='void' or raw.get('parameters') or raw.get('body_start') is None or any(m in raw.get('modifiers',[]) for m in ['static','private','abstract']) or 'abstract' in cls['detail'].get('modifiers',[]) or style=='JUnit4' and ('public' not in raw.get('modifiers',[]) or 'public' not in cls['detail'].get('modifiers',[])):reason='ANNOTATED_DIRECT_SIGNATURE_UNSUPPORTED' if style=='JUnit4' else 'JUPITER_DIRECT_SIGNATURE_UNSUPPORTED'
            if reason:
                item={'symbolId':s['id'],'name':raw['name'],'file':file['path'],'annotation':a,
                    'typeEdgeIds':[edge['id']] if edge else [],'reason':reason}
                (unresolved if reason=='ANNOTATION_BINDING_UNRESOLVED' else unsupported).append(item);continue
            fixtures=[]
            for m in view.symbols.values():
                if m['kind']!='method' or m['file_id']!=s['file_id'] or m['detail']['owner']!=raw['owner']:continue
                d=m['detail']
                for e in annotations.get(m['file_id'],[]):
                    t=e.get('target') or {}
                    if d['start']<=e['location']['start']<d.get('body_start',d['end']) and t.get('owner') in ['org.junit.jupiter.api.BeforeEach','org.junit.jupiter.api.BeforeAll','org.junit.jupiter.api.AfterEach','org.junit.jupiter.api.AfterAll','org.junit.Before','org.junit.After','org.junit.BeforeClass','org.junit.AfterClass'] and view.libraries.identity(t,s['environment_id']):
                        fixtures.append({'symbolId':m['id'],'role':t['name'],'annotations':[t['owner']]})
            tid=uid(view.manifest['snapshot'],cls['id'],s['id'],style)
            advanced=[]
            for member in [cls,s,*[m for m in view.symbols.values() if m['file_id']==s['file_id'] and m['kind']=='field' and m['detail'].get('owner')==raw['owner']]]:
                advanced.extend(a for a in member['detail'].get('annotation_details',[]) if a['name'].split('.')[-1] in ['RunWith','Rule','ClassRule','Ignore','Disabled','ExtendWith','RegisterExtension'])
            if style=='JUnit4' and '(' in a.get('source',''):advanced.append(a)
            if advanced:boundaries.append({'classId':cls['id'],'symbolId':s['id'],'code':'UNSUPPORTED_FRAMEWORK_CONFIGURATION','annotations':advanced})
            expected[tid]={'testId':tid,'symbolId':s['id'],'classId':cls['id'],'className':raw['owner'],'name':raw['name'],'framework':style,
                'declarationFile':file['path'],'selectionFile':file['path'],'environmentId':s['environment_id'],'declaredEnvironmentId':s['environment_id'],
                'inherited':False,'status':'STATIC_DECLARATION_CONFIRMED','hierarchySymbolIds':[cls['id']],'typeEdgeIds':[edge['id']],
                'library':lib,'fixtures':sorted(fixtures,key=lambda f:(f['symbolId'],f['role'])),
                'runtimeInstances':'NOT_ESTABLISHED','suiteExecution':'NOT_PERFORMED'}
    observed={t['testId']:t for t in discovery['tests'] if t['framework'] in ['JUnit4','JUnit5']}
    if observed!=expected or len(observed)!=sum(t['framework'] in ['JUnit4','JUnit5'] for t in discovery['tests']):raise ValueError('JUPITER_DECLARATION_COVERAGE_OR_PROOF_FAILED')
    for cls in sorted({t['classId'] for t in expected.values() if t['framework']=='JUnit5'}):
        boundaries.append({'classId':cls,'code':'JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED'})
    for cls in sorted({t['classId'] for t in expected.values() if t['framework']=='JUnit4'}):boundaries.append({'classId':cls,'code':'JUNIT4_DIRECT_DECLARATIONS_ONLY; RUNNER_AND_INITIALIZATION_NOT_EXECUTED'})
    ledger={'confirmedDeclarations':[t['testId'] for t in discovery['tests']],
        'unsupportedCandidates':unsupported,'unresolvedCandidates':unresolved}
    if discovery.get('coverageLedger')!=ledger:raise ValueError('JUPITER_CANDIDATE_LEDGER_MISMATCH')
    actual=[b for b in discovery['boundaries'] if b.get('code','').startswith(('JUPITER_DIRECT','JUNIT4_DIRECT')) or b.get('code')=='UNSUPPORTED_FRAMEWORK_CONFIGURATION']
    if actual!=boundaries:raise ValueError('JUPITER_BOUNDARY_OVERCLAIM')
