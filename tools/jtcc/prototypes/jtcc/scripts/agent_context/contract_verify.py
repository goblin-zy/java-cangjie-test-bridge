"""Independent D4 mapping checker. Never imports contract_builder or entry selector."""
from pathlib import Path
import jtcc as core
from semantic_index import uid
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.origin_verify import verify_origins


def verify_contract(index,bundle,golden=None,origins=None):
    root=Path(bundle).resolve();manifest=core.read(root/'manifest.json')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('CONTRACT_MANIFEST_ID_MISMATCH')
    for name,sha in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('CONTRACT_ARTIFACT_HASH_MISMATCH')
    parent=root/'origins';d3m=core.read(parent/'manifest.json');d2m=core.read(parent/'assertions/manifest.json')
    if origins and core.read(Path(origins)/'manifest.json')['contentId']!=d3m['contentId']:raise ValueError('CONTRACT_EXTERNAL_PARENT_MISMATCH')
    verify_origins(index,parent)
    contract=core.read(root/'contract.json');emap=core.read(root/'evidence-map.json');core.validate(contract,'test-contract.schema.json')
    graph=core.read(parent/'value-origins.json');discovery=core.read(parent/'assertions/test-discovery.json');facts=core.read(parent/'assertions/assertion-facts.json');slices=core.read(parent/'semantic-slices.json')
    with EvidenceView(index) as view:
        for key,expected in [('sourceSnapshotId',graph['sourceSnapshotId']),('compilerEvidenceRevision',graph['compilerEvidenceRevision']),('parentD2ContentId',d2m['contentId']),('parentD3ContentId',d3m['contentId'])]:
            if contract[key]!=expected or manifest[key]!=expected:raise ValueError('CONTRACT_PARENT_IDENTITY_MISMATCH')
        if manifest['inputDatabaseSha256']!=view.databaseHash:raise ValueError('CONTRACT_INDEX_HASH_MISMATCH')
        query=view.prepare_expressions(d2m['files']);expected_evidence={};symbols={};events={};tokens={}
        def eref(t,e):return uid(t,e,'contract-event')
        def evidence(kind,identifier,anchor,**extra):
            key=uid(graph['sourceSnapshotId'],'contract-evidence',kind,identifier)
            expected_evidence[key]={'kind':kind,'id':identifier,'anchor':anchor,**extra};return key
        if contract['values'].keys()!=graph['values'].keys():raise ValueError('CONTRACT_VALUE_COVERAGE_FAILED')
        for vid,v in graph['values'].items():
            cv=contract['values'][vid];symbol=None
            if v['target']:
                symbol=uid(v['anchor']['environmentId'],v['target'],'contract-symbol');symbols[symbol]={'environmentId':v['anchor']['environmentId'],'target':v['target']}
            proof=evidence('VALUE_ORIGIN',vid,v['anchor'],document='origins/value-origins.json',exprId=v['exprId'],referenceIds=v['referenceEvidenceIds'])
            scalar=None
            if v['kind']=='LITERAL':
                decoded=v['literalRepresentation']=='DECODED_VALUE';raw=v['literalValue'];decimal=False
                if v['literalKind']=='INTEGER' and isinstance(raw,str):decimal=bool(raw) and all(c in '0123456789' for c in raw) and (raw=='0' or raw[0]!='0')
                scalar={'literalKind':v['literalKind'],'typedValue':raw if decoded else int(raw) if decimal else None,'javaToken':None if decoded else raw,
                        'status':'DECODED_LITERAL' if decoded else 'EXACT_DECIMAL_TOKEN' if decimal else 'PRESERVED_JAVA_TOKEN'}
                if cv['literal'] and type(cv['literal']['typedValue']) is not type(scalar['typedValue']):raise ValueError('CONTRACT_LITERAL_TYPE_MISMATCH')
            expected={'valueId':vid,'testId':v['testId'],'classId':v['classId'],'kind':v['kind'],'status':v['status'],'type':v['type'],'literal':scalar,
                'classLiteralSyntax':v.get('typeSyntax'),'origin':{k:v[k] for k in ['exprId','eventId','regionId','memberId','definitionValueId','declarationNodeId','version','operation','inputs','dependencies','reason']},
                'symbolRef':symbol,'bindingStatus':v['bindingStatus'],'referenceToken':v['referenceIdentityId'],'historicalConstruction':v['collection'],
                'stateAtEvaluation':v['stateAtEvaluation'],'invocationState':{'arguments':v['argumentObservations'],'receiver':v['receiverObservation']},'sourceAnchorRef':proof}
            if cv!=expected:raise ValueError('CONTRACT_VALUE_DERIVATION_MISMATCH: '+vid)
            e=query.data['events'][v['eventId']];ref=eref(v['testId'],v['eventId'])
            proof=evidence('EVALUATION_EVENT',ref,e['anchor'],document='index/semantic.db',table='nodes',nodeId=query.expression(v['exprId'])['nodeId'])
            events[ref]={'contractEventId':ref,'testId':v['testId'],'eventId':e['eventId'],'regionId':e['regionId'],
                'orderWithinRegion':e['orderWithinRegion'],'predecessorRefs':[eref(v['testId'],p) for p in e['predecessors']],
                'eventKind':e['eventKind'],'executionMode':e['executionMode'],'sourceResultToken':e['resultId'],'originValueId':vid,
                'receiverValueId':v['inputs']['receiver'],'orderedArgumentValueIds':v['inputs']['arguments'],'symbolRef':symbol,
                'bindingStatus':v['bindingStatus'],'sourceAnchorRef':proof}
        if contract['symbols']!=symbols:raise ValueError('CONTRACT_SYMBOL_CONTENT_MISMATCH')
        if contract['events']!=events:raise ValueError('CONTRACT_EVENT_COVERAGE_OR_ORDER_MISMATCH')
        for ref,r in graph['references'].items():
            tokens[ref]={'originValueId':r['originValueId'],'eventRef':eref(graph['values'][r['originValueId']]['testId'],r['eventId']),
                         'identityPolicy':r['identityPolicy'],'initialConstructionValueId':r['originValueId'] if r['initialCollection'] else None}
        if contract['referenceTokens']!=tokens:raise ValueError('CONTRACT_REFERENCE_POLICY_MISMATCH')
        tests={t['testId']:t for t in contract['tests']}
        if len(tests)!=len(contract['tests']) or set(tests)!={t['testId'] for t in discovery['tests']}:raise ValueError('CONTRACT_TEST_COVERAGE_FAILED')
        def ancestors(roots):
            result=set();pending=list(roots)
            while pending:
                value=pending.pop()
                if value is not None and value not in result:result.add(value);pending.extend(graph['values'][value]['dependencies'])
            return result
        for t in discovery['tests']:
            ct=tests[t['testId']];record=next(r for r in graph['tests'] if r['testId']==t['testId']);regions={}
            required=core.read(core.HOME/'schemas/test-contract.schema.json')['properties']['tests']['items']['required']
            if set(ct)!=set(required):raise ValueError('CONTRACT_TEST_FIELDS_INVALID')
            source_symbol=view.symbols[t['symbolId']];proof=evidence('TEST_DECLARATION',t['testId'],query.data['nodes'][source_symbol['node_id']]['anchor'],document='origins/assertions/test-discovery.json',symbolId=t['symbolId'])
            for key,expected in [('classId',t['classId']),('symbolId',t['symbolId']),('className',t['className']),('name',t['name']),('framework',{'style':t['framework'],'library':t['library']}),('sourceAnchorRef',proof),('executionStatus','NOT_EXECUTED'),('implementationSemantics','NOT_SUMMARIZED_IN_D4')]:
                if ct[key]!=expected:raise ValueError('CONTRACT_TEST_CONTEXT_MISMATCH')
            for rid in record['regionIds']:
                r=query.data['regions'][rid];ordered=r['status']=='STRUCTURED';refs=[eref(t['testId'],e['eventId']) for e in query.events_in_region(rid)]
                regions[rid]={'regionId':rid,'kind':r['kind'],'status':r['status'],'parentRegionId':r['parentRegionId'],
                    'entryCondition':'DEFERRED_INVOCATION_NOT_ESTABLISHED' if r['kind']=='DEFERRED' else 'NORMAL_COMPLETION_ONLY' if ordered else 'CONTROL_FLOW_NOT_ESTABLISHED',
                    'eventSequence':refs if ordered else None,'eventSet':sorted(refs),'sequenceScope':'REGION_LOCAL_POTENTIAL_ORDER' if ordered else 'NO_PROVEN_LINEAR_ORDER'}
            if ct['regions']!=regions:raise ValueError('CONTRACT_REGION_SEQUENCE_MISMATCH')
            parent_links={l['assertionId']:l for l in record['assertions']};actual={a['assertionId']:a for a in ct['assertions']}
            selected=[a for a in facts['assertions'] if a['testId']==t['testId']]
            if len(actual)!=len(ct['assertions']) or set(actual)!={a['assertionId'] for a in selected}:raise ValueError('CONTRACT_ASSERTION_COVERAGE_FAILED')
            role_dependencies={}
            for a in selected:
                l=parent_links[a['assertionId']];roles=l['roles'];proof=evidence('ASSERTION',a['assertionId'],a['anchor'],document='origins/assertions/assertion-facts.json')
                role_dependencies[a['assertionId']]={role:ancestors([v]) for role,v in roles.items()}
                expected={'assertionId':a['assertionId'],'callEventRef':eref(t['testId'],a['eventId']),'regionId':a['regionId'],'kind':a['comparison']['kind'],
                    'comparison':a['comparison'],'observation':a['observation'],'roleValueIds':roles,'expectedValueId':roles.get('expected'),'actualValueId':roles.get('actual'),
                    'messageValueId':roles.get('message'),'observationStates':l['observations'],'evaluationStatus':l['status'],'sourceAnchorRef':proof,
                    'actualOriginClosureIds':sorted(role_dependencies[a['assertionId']].get('actual',set()))}
                if a['rule'].get('roleSources'):
                    expected['roleSources']=l['roleSources'];expected['originObservationStates']=l['originObservations']
                if actual[a['assertionId']]!=expected:raise ValueError('CONTRACT_ASSERTION_ROLE_OR_STATE_MISMATCH')
            nodes=[graph['values'][v] for v in record['valueIds']];main=[v for v in nodes if v['kind']=='CALL_RESULT' and v.get('callRole')=='PROJECT_MAIN_CALL']
            candidates=[];inputs=[]
            for v in sorted(main,key=lambda n:(n['anchor']['span']['start'],n['valueId'])):
                reach=[{'assertionId':aid,'roles':sorted(role for role,values in deps.items() if v['valueId'] in values)} for aid,deps in role_dependencies.items()]
                reach=[r for r in reach if r['roles']];dependency=ancestors(v['dependencies']);is_root=not any(n['valueId'] in dependency for n in main);ref=eref(t['testId'],v['eventId'])
                candidates.append({'eventRef':ref,'valueId':v['valueId'],'isDataflowRoot':is_root,'assertionReachability':reach,'status':'SYMBOLIC_PROJECT_CALL_CANDIDATE; NOT_PROVEN_TESTED_API'})
                if is_root:
                    for i,arg in enumerate(v['inputs']['arguments']):inputs.append({'entryEventRef':ref,'argumentIndex':i,'valueId':arg,'stateAtInvocation':v['argumentObservations'][i],
                        'historicalConstructionValueIds':sorted(x for x in ancestors([arg]) if graph['values'][x]['collection'])})
            if ct['projectCallCandidates']!=candidates or ct['setupInputs']!=inputs or ct['entryPolicy']!='ALL_PROJECT_MAIN_CALLS_WITH_ROOT_AND_ASSERTION_RELATIONS; NO_UNIQUE_API_ASSUMPTION':raise ValueError('CONTRACT_PROJECT_INPUT_RELATION_MISMATCH')
            expected_calls={eref(t['testId'],v['eventId']):{'valueId':v['valueId'],'kind':v['kind'],'callRole':v.get('callRole'),'isAssertion':v['exprId'] in {a['exprId'] for a in selected}} for v in nodes if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}}
            if ct['calls']!=expected_calls:raise ValueError('CONTRACT_CALL_OCCURRENCE_COVERAGE_FAILED')
            effects=[{**e,'eventRef':eref(t['testId'],e['eventId']),'phase':'POTENTIAL_CALL_EFFECT_OR_WRITE'} for e in record['barriers']]
            if ct['effects']!=effects or ct['coverageGaps']!=record['gaps']:raise ValueError('CONTRACT_EFFECT_OR_GAP_COVERAGE_FAILED')
            boundaries=[b for b in discovery['boundaries'] if b.get('classId') in t['hierarchySymbolIds']]
            if ct['discoveryBoundaries']!=boundaries:raise ValueError('CONTRACT_DISCOVERY_BOUNDARY_MISMATCH')
            fixtures=[]
            for f in t['fixtures']:
                s=view.symbols[f['symbolId']];file=view.files[s['file_id']];raw=s['detail'];source=view.material.source(file)[0];a,b=source.byte_span(raw['start'],raw['end'])
                anchor={'snapshotId':graph['sourceSnapshotId'],'environmentId':s['environment_id'],'fileId':s['file_id'],'path':file['path'],'sourceHash':file['source_hash'],
                        'span':{'start':raw['start'],'end':raw['end'],'unit':'utf16'},'byteSpan':{'start':a,'end':b}}
                fixtures.append({**f,'sourceAnchorRef':evidence('FIXTURE_DECLARATION',f['symbolId'],anchor,document='index/semantic.db',table='symbols',symbolId=f['symbolId'])})
            if ct['fixtures']!=fixtures:raise ValueError('CONTRACT_FIXTURE_EVIDENCE_MISMATCH')
            retained=next(s for s in slices['tests'] if s['testId']==t['testId'])['eventIds']
            if ct['retainedEventSet']!=sorted(eref(t['testId'],e) for e in retained):raise ValueError('CONTRACT_TRAILING_EVENT_COVERAGE_FAILED')
        if emap!={'schemaVersion':'jtcc-contract-evidence-v1','sourceSnapshotId':graph['sourceSnapshotId'],'entries':expected_evidence}:raise ValueError('CONTRACT_EVIDENCE_MAP_MISMATCH')
        # Shared presentation codec only; all model semantics checked independently above.
        from agent_context.contract_preview import render_contract_preview
        if (root/'contract.preview.md').read_text(encoding='utf-8')!=render_contract_preview(contract):raise ValueError('CONTRACT_PREVIEW_MISMATCH')
        report=core.read(root/'report.json')
        expected_report={'status':'GENERATED_PENDING_INDEPENDENT_GOLDEN','tests':len(tests),'assertions':sum(len(t['assertions']) for t in tests.values()),
                         'events':len(events),'values':len(graph['values']),'effects':sum(len(t['effects']) for t in tests.values()),
                         'executionStatus':'NOT_EXECUTED','implementationSemantics':'NOT_SUMMARIZED_IN_D4','defaultAgentContext':'NOT_DELIVERED_IN_D4','inputDatabaseUnchanged':True}
        if report!=expected_report:raise ValueError('CONTRACT_REPORT_MISMATCH')
        if golden:verify_golden(core.read(golden),view,contract)
        if hashfile(view.root/'index/semantic.db')!=view.databaseHash:raise ValueError('CONTRACT_INPUT_CHANGED')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','tests':len(tests),'assertions':sum(len(t['assertions']) for t in tests.values()),
                'events':len(events),'values':len(graph['values']),'effects':sum(len(t['effects']) for t in tests.values()),
                'goldenCoverage':'INDEPENDENT_CONTRACT_RELATIONS_MATCH' if golden else 'NOT_ESTABLISHED_WITHOUT_GOLDEN','executionStatus':'NOT_EXECUTED','inputUnchanged':True}


def describe_value(doc,value_id,entry=None):
    if value_id is None:return {'unknown':'NO_VALUE'}
    v=doc['values'][value_id];origin=v['origin']
    if v['kind']=='LOCAL_VERSION':return describe_value(doc,origin['definitionValueId'],entry)
    if value_id==entry:return {'entry':True}
    if v['literal']:
        l=v['literal'];return {'literal':l['typedValue'] if l['status']!='PRESERVED_JAVA_TOKEN' else {'javaToken':l['javaToken']},'kind':l['literalKind']}
    if v['kind']=='CLASS_LITERAL':return {'class':v['classLiteralSyntax']}
    if v['historicalConstruction']:
        c=v['historicalConstruction'];return {'collection':c['construction'],'mutability':c['mutability'],'elements':[describe_value(doc,i,entry) for i in c['elements']] if c['elements'] is not None else None}
    if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
        target=doc['symbols'].get(v['symbolRef'],{}).get('target',{});new=v['kind']=='CONSTRUCTOR_RESULT'
        result={'new' if new else 'call':target.get('owner','?')+('' if new else '.'+target.get('name','?')),'arguments':[describe_value(doc,i,entry) for i in origin['inputs']['arguments']]}
        if not new:result['receiver']=describe_value(doc,origin['inputs']['receiver'],entry) if origin['inputs']['receiver'] else None
        return result
    return {'unknown':origin['reason']} if v['kind']=='UNKNOWN' else {'symbolic':origin['operation']}


def verify_golden(gold,view,doc):
    for file,sha in gold['sourceHashes'].items():
        if view.manifest['sourceHashes'].get(file)!=sha:raise ValueError('CONTRACT_GOLDEN_SOURCE_MISMATCH')
    tests={(t['className'],t['name']):t for t in doc['tests']}
    if set(tests)!={(t['className'],t['name']) for t in gold['tests']}:raise ValueError('CONTRACT_GOLDEN_TEST_COVERAGE_FAILED')
    for expected in gold['tests']:
        t=tests[(expected['className'],expected['name'])];values=[v for v in doc['values'].values() if v['testId']==t['testId']]
        entries=[v for v in values if v['kind']=='CALL_RESULT' and doc['symbols'].get(v['symbolRef'],{}).get('target',{}).get('owner')==expected['entryOwner'] and doc['symbols'].get(v['symbolRef'],{}).get('target',{}).get('name')==expected['entryName']]
        if len(entries)!=1:raise ValueError('CONTRACT_GOLDEN_ENTRY_MISMATCH')
        entry=entries[0];args=[{'initialOrigin':describe_value(doc,v),'contentAtCall':s['state']['contentStatus'] if s['state'] else 'UNKNOWN'} for v,s in zip(entry['origin']['inputs']['arguments'],entry['invocationState']['arguments'])]
        if args!=expected['entryArguments']:raise ValueError('CONTRACT_GOLDEN_INPUT_MISMATCH')
        for count in expected.get('callCounts',[]):
            calls=[v for v in values if v['kind']=='CALL_RESULT' and doc['symbols'].get(v['symbolRef'],{}).get('target',{}).get('owner')==count['owner'] and doc['symbols'].get(v['symbolRef'],{}).get('target',{}).get('name')==count['name']]
            if len(calls)!=count['count']:raise ValueError('CONTRACT_GOLDEN_CALL_COUNT_MISMATCH')
        rows=[]
        assertions=sorted(t['assertions'],key=lambda a:doc['events'][a['callEventRef']]['orderWithinRegion'] if doc['events'][a['callEventRef']]['orderWithinRegion'] is not None else 0)
        for a in assertions:rows.append({'comparison':a['comparison']['kind'],'observation':a['observation'],'roles':{r:describe_value(doc,i,entry['valueId']) for r,i in a['roleValueIds'].items()}})
        if rows!=expected['assertions']:raise ValueError('CONTRACT_GOLDEN_ASSERTION_MISMATCH: '+t['name'])
