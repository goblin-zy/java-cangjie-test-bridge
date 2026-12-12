"""Traceable static test facts from merged observations; no runtime or translation claims."""
from collections import defaultdict,Counter
import json
import jtcc as core
from semantic_index import uid,encoded


def build_contracts(index,manifest,output):
    symbols={r['id']:{**dict(r),'raw':json.loads(r['payload'])} for r in index.db.execute('SELECT * FROM symbols WHERE external=0')}
    files={r['id']:dict(r) for r in index.db.execute('SELECT * FROM files')}
    by_path=defaultdict(list)
    for symbol in symbols.values():by_path[files[symbol['file_id']]['path']].append(symbol)
    main_files={p for env in manifest['environments'] if env['sourceSet']=='main' for p in env['files']}
    selected=set(manifest.get('scopeLock',{}).get('translationFiles',[]))
    from framework_identity import FrameworkLibraries
    libraries=FrameworkLibraries({e['environmentId']:e for e in manifest['environments']})
    refs=defaultdict(list);annotations=defaultdict(list);type_edges=defaultdict(list)
    for row in index.db.execute('SELECT r.*,m.payload AS merged FROM refs r JOIN merged_bindings m ON r.id=m.reference_id'):
        refs[row['source_symbol_id']].append({**dict(row),'raw':json.loads(row['payload']),'merged':json.loads(row['merged'])})
    for row in index.db.execute("SELECT file_id,payload FROM compiler_observations WHERE family='annotation'"):
        annotations[row['file_id']].append(json.loads(row['payload']))
    for row in index.db.execute('SELECT file_id,payload FROM type_edges'):type_edges[row['file_id']].append(json.loads(row['payload']))
    def annotation_evidence(symbol):
        raw=symbol['raw'];end=raw.get('signature_end',raw.get('header_end',raw['end']))
        return [r for r in annotations[symbol['file_id']] if raw['start']<=r['location']['start']<end]
    def source_target(target,environment):
        loc=target.get('origin',{}).get('declaration')
        if not loc:return None
        candidates=[s for s in by_path.get(loc['file'],[]) if s['environment_id']==environment and s['kind'] in {'method','constructor'} and loc['start']<=s['raw']['start']<loc['end'] and (s['raw'].get('name')==target.get('name') or s['kind']=='constructor' and target.get('name')=='<init>')]
        if len(candidates)==1:return candidates[0]['id']
        # main declarations reside in main's environment, while attribution
        # uses test's visible source units. Require identical file/span, not names.
        candidates=[s for s in by_path.get(loc['file'],[]) if s['kind'] in {'method','constructor'} and s['raw']['start']==loc['start'] and s['raw']['end']==loc['end']]
        return candidates[0]['id'] if len(candidates)==1 else None
    gaps=[];contracts=[]
    for test in index.db.execute('SELECT * FROM tests ORDER BY symbol_id').fetchall():
        symbol=symbols[test['symbol_id']]
        if selected and files[symbol['file_id']]['path'] not in selected:continue
        annotation_rows=annotation_evidence(symbol)
        discovery=json.loads(test['payload']) if test['framework']=='JUnit3' else None
        junit3=bool(discovery and discovery.get('typeEdgeIds') and discovery.get('status')=='STATIC_DECLARATION_CONFIRMED')
        junit=[r for r in annotation_rows if r['status']=='COMPILER_BOUND' and (r.get('target') or {}).get('declaredSignature','').startswith('org.junit.')]
        prior=index.get_test_fixtures(symbol['id']);fixtures=prior[0].get('fixtures',[]) if prior else []
        fixture_rows=[{**f,'annotationEvidence':annotation_evidence(symbols[f['symbolId']])} for f in fixtures if f['symbolId'] in symbols]
        pending=[(symbol['id'],'DIRECT',0)]+[(f['symbolId'],'FIXTURE',0) for f in fixture_rows];seen=set();critical=[];calls=[];test_gaps=[];boundaries=[]
        if not junit and not junit3:test_gaps.append({'kind':'TEST_ANNOTATION_UNCONFIRMED','symbolId':symbol['id']})
        for fixture in fixture_rows:
            if not junit3 and not any(r['status']=='COMPILER_BOUND' and (r.get('target') or {}).get('declaredSignature','').startswith('org.junit.') for r in fixture['annotationEvidence']):
                test_gaps.append({'kind':'FIXTURE_ANNOTATION_UNCONFIRMED','symbolId':fixture['symbolId']})
        while pending:
            sid,relation,depth=pending.pop(0)
            if sid in seen:continue
            seen.add(sid)
            if depth>5:boundaries.append({'kind':'HELPER_DEPTH_LIMIT','symbolId':sid});continue
            for ref in refs.get(sid,[]):
                merged=ref['merged'];target=merged.get('compilerTarget') or {};owner=target.get('owner','');category='SEMANTIC_REFERENCE'
                executable=ref['kind'] in {'method','constructor','method_reference'}
                if executable:
                    if owner.startswith(('org.junit.','org.assertj.','org.hamcrest.')) or owner.startswith('junit.framework.') and merged['trusted'] and libraries.identity(target,symbol['environment_id']):category='ASSERTION' if target.get('name','').startswith(('assert','is','has','contains','does','matches','verify','satisfies')) else 'FRAMEWORK_CALL'
                    elif target.get('origin',{}).get('declaration',{}).get('file') in main_files:category='TESTED_METHOD'
                    else:category='INPUT_OR_HELPER_CALL'
                item={'referenceId':ref['id'],'sourceAnchor':ref['raw']['sourceAnchor'],'category':category,'relation':relation,
                      'status':merged['status'],'trusted':merged['trusted'],'role':merged.get('role'),'elementKey':target.get('elementKey'),
                      'declaredSignature':target.get('declaredSignature'),'inferredType':merged.get('inferredType'),'origin':target.get('origin')}
                critical.append(item)
                index.db.execute('INSERT OR IGNORE INTO critical_references VALUES(?,?,?,?)',(symbol['id'],ref['id'],category,relation))
                if executable:calls.append(item)
                if not merged['trusted']:test_gaps.append({**item,'kind':'BINDING_GAP','cause':merged['primaryCause'],'action':merged['action']})
                if merged['trusted'] and executable:
                    child=source_target(target,symbol['environment_id'])
                    if child and target.get('origin',{}).get('declaration',{}).get('file') not in main_files:pending.append((child,'TRANSITIVE_HELPER',depth+1))
                    if ref['kind']=='method_reference':boundaries.append({'kind':'DEFERRED_METHOD_REFERENCE','referenceId':ref['id']})
        raw=symbol['raw'];types=[edge for edge in type_edges[symbol['file_id']] if raw['start']<=edge['location']['start']<raw['end']]
        for edge in types:
            if edge['status']!='COMPILER_BOUND':test_gaps.append({'kind':'TYPE_EVIDENCE_GAP','edge':edge})
        contract={'schemaVersion':'trusted-test-semantics-v1','testSymbolId':symbol['id'],'sourceSnapshotId':manifest['snapshot'],'file':files[symbol['file_id']]['path'],
                  'declaration':symbol['declared_signature'],'testAnnotations':junit,'fixtures':fixture_rows,'calls':calls,'references':critical,'typeEdges':types,
                  'gaps':test_gaps,'boundaries':boundaries,'status':'STATIC_SEMANTICS_BOUND' if not test_gaps else 'BOUND_WITH_GAPS',
                  'executionStatus':'NOT_EXECUTED','translationStatus':'NOT_ATTEMPTED','instanceStatus':'DECLARATION_ONLY',
                  'limitations':['Framework call categories are candidates based on bound owner and member, not assertion-effect proofs','Extensions, dynamic test discovery and fixture runtime effects are not established']}
        if junit3:contract['frameworkDiscovery']=discovery
        index.db.execute('INSERT INTO test_semantic_contracts VALUES(?,?,?)',(symbol['id'],contract['status'],encoded(contract)))
        contracts.append(contract);gaps.extend({'testSymbolId':symbol['id'],**gap} for gap in test_gaps)
    core.write(output/'trusted-test-contracts.json',contracts)
    core.md(output/'critical-gaps.jsonl',''.join(encoded(gap)+'\n' for gap in gaps))
    core.write(output/'critical-summary.json',{'tests':len(contracts),'statuses':dict(Counter(c['status'] for c in contracts)),
                'uniqueReferences':index.db.execute('SELECT count(DISTINCT reference_id) FROM critical_references').fetchone()[0],
                'gaps':len(gaps),'callCategories':dict(Counter(call['category'] for c in contracts for call in c['calls']))})


def context_for_symbol(index,symbol_id):
    if not index.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='test_semantic_contracts'").fetchone():return None
    row=index.db.execute('SELECT payload FROM test_semantic_contracts WHERE symbol_id=?',(symbol_id,)).fetchone()
    if row is None:
        references=[json.loads(r[0]) for r in index.db.execute('SELECT m.payload FROM merged_bindings m JOIN refs r ON m.reference_id=r.id WHERE r.source_symbol_id=? ORDER BY r.id',(symbol_id,))]
        return {'status':'REFERENCE_FACTS_ONLY','testSymbolId':None,'sourceSymbolId':symbol_id,'testAnnotations':[],'fixtures':[],
                'calls':[{'referenceId':r['referenceId'],'status':r['status'],'trusted':r['trusted'],'target':r.get('compilerTarget'),'inferredType':r.get('inferredType')} for r in references],
                'gaps':[r for r in references if not r['trusted']],'boundaries':[],'executionStatus':'NOT_EXECUTED','translationStatus':'NOT_ATTEMPTED'}
    contract=json.loads(row[0])
    return {k:contract[k] for k in ['status','testSymbolId','declaration','testAnnotations','fixtures','calls','gaps','boundaries','executionStatus','translationStatus']}
