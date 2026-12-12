"""D4 uncompressed contract assembly. No business summaries or Java evaluation."""
import copy
from semantic_index import uid


def typed_literal(value):
    if value['kind']!='LITERAL':return None
    kind=value['literalKind'];raw=value['literalValue'];representation=value['literalRepresentation']
    if representation=='DECODED_VALUE':return {'literalKind':kind,'typedValue':raw,'javaToken':None,'status':'DECODED_LITERAL'}
    # Only canonical decimal INTEGER tokens are converted; no Java expression parser.
    decimal=kind=='INTEGER' and isinstance(raw,str) and raw.isascii() and raw.isdecimal() and (raw=='0' or raw[0]!='0')
    return {'literalKind':kind,'typedValue':int(raw) if decimal else None,'javaToken':raw,
            'status':'EXACT_DECIMAL_TOKEN' if decimal else 'PRESERVED_JAVA_TOKEN'}


def closure(values,roots):
    pending=[r for r in roots if r];seen=set()
    while pending:
        value=pending.pop()
        if value in seen:continue
        seen.add(value);pending.extend(values[value]['dependencies'])
    return seen


def build_contracts(view,query,discovery,assertions,origins,slices,d2_id,d3_id):
    document={'schemaVersion':'jtcc-test-contract-v1','sourceSnapshotId':origins['sourceSnapshotId'],
              'compilerEvidenceRevision':origins['compilerEvidenceRevision'],'parentD2ContentId':d2_id,'parentD3ContentId':d3_id,
              'executionStatus':'NOT_EXECUTED','scope':'UNCOMPRESSED_STATIC_TEST_CONTRACT; NO_BUSINESS_RESULT_PREDICTION',
              'tests':[],'symbols':{},'values':{},'events':{},'referenceTokens':{},
              'implementationSemantics':{'status':'NOT_SUMMARIZED_IN_D4','notes':[]}}
    evidence={}
    def proof(kind,identifier,anchor,**extra):
        key=uid(origins['sourceSnapshotId'],'contract-evidence',kind,identifier)
        evidence[key]={'kind':kind,'id':identifier,'anchor':anchor,**extra};return key
    def event_ref(test_id,event_id):return uid(test_id,event_id,'contract-event')
    for value_id,v in sorted(origins['values'].items()):
        symbol=None
        if v['target']:
            symbol=uid(v['anchor']['environmentId'],v['target'],'contract-symbol')
            document['symbols'][symbol]={'environmentId':v['anchor']['environmentId'],'target':copy.deepcopy(v['target'])}
        evidence_id=proof('VALUE_ORIGIN',value_id,v['anchor'],document='origins/value-origins.json',exprId=v['exprId'],referenceIds=v['referenceEvidenceIds'])
        document['values'][value_id]={'valueId':value_id,'testId':v['testId'],'classId':v['classId'],'kind':v['kind'],'status':v['status'],
             'type':copy.deepcopy(v['type']),'literal':typed_literal(v),'classLiteralSyntax':v.get('typeSyntax'),
             'origin':{k:copy.deepcopy(v[k]) for k in ['exprId','eventId','regionId','memberId','definitionValueId','declarationNodeId','version','operation','inputs','dependencies','reason']},
             'symbolRef':symbol,'bindingStatus':v['bindingStatus'],'referenceToken':v['referenceIdentityId'],
             'historicalConstruction':copy.deepcopy(v['collection']),'stateAtEvaluation':copy.deepcopy(v['stateAtEvaluation']),
             'invocationState':{'arguments':copy.deepcopy(v['argumentObservations']),'receiver':copy.deepcopy(v['receiverObservation'])},
             'sourceAnchorRef':evidence_id}
        e=query.data['events'][v['eventId']];ref=event_ref(v['testId'],e['eventId'])
        event_proof=proof('EVALUATION_EVENT',ref,e['anchor'],document='index/semantic.db',table='nodes',nodeId=query.expression(v['exprId'])['nodeId'])
        document['events'][ref]={'contractEventId':ref,'testId':v['testId'],'eventId':e['eventId'],'regionId':e['regionId'],
             'orderWithinRegion':e['orderWithinRegion'],'predecessorRefs':[event_ref(v['testId'],p) for p in e['predecessors']],
             'eventKind':e['eventKind'],'executionMode':e['executionMode'],'sourceResultToken':e['resultId'],
             'originValueId':value_id,'receiverValueId':v['inputs']['receiver'],'orderedArgumentValueIds':list(v['inputs']['arguments']),
             'symbolRef':symbol,'bindingStatus':v['bindingStatus'],'sourceAnchorRef':event_proof}
    for ref,r in sorted(origins['references'].items()):
        document['referenceTokens'][ref]={'originValueId':r['originValueId'],'eventRef':event_ref(origins['values'][r['originValueId']]['testId'],r['eventId']),
                                         'identityPolicy':r['identityPolicy'],'initialConstructionValueId':r['originValueId'] if r['initialCollection'] else None}
    test_slices={r['testId']:r for r in slices['tests']};origin_tests={t['testId']:t for t in origins['tests']}
    for test in discovery['tests']:
        record=origin_tests[test['testId']];symbol=view.symbols[test['symbolId']]
        anchor=query.data['nodes'][symbol['node_id']]['anchor']
        test_proof=proof('TEST_DECLARATION',test['testId'],anchor,document='origins/assertions/test-discovery.json',symbolId=test['symbolId'])
        regions={}
        for rid in record['regionIds']:
            r=query.data['regions'][rid];events=query.events_in_region(rid);ordered=r['status']=='STRUCTURED'
            refs=[event_ref(test['testId'],e['eventId']) for e in events]
            regions[rid]={'regionId':rid,'kind':r['kind'],'status':r['status'],'parentRegionId':r['parentRegionId'],
                 'entryCondition':'DEFERRED_INVOCATION_NOT_ESTABLISHED' if r['kind']=='DEFERRED' else 'NORMAL_COMPLETION_ONLY' if ordered else 'CONTROL_FLOW_NOT_ESTABLISHED',
                 'eventSequence':refs if ordered else None,'eventSet':sorted(refs),
                 'sequenceScope':'REGION_LOCAL_POTENTIAL_ORDER' if ordered else 'NO_PROVEN_LINEAR_ORDER'}
        links={a['assertionId']:a for a in record['assertions']};contracts=[];role_closures={}
        selected=[a for a in assertions['assertions'] if a['testId']==test['testId']]
        for a in selected:
            l=links[a['assertionId']];roles=copy.deepcopy(l['roles'])
            role_closures[a['assertionId']]={role:closure(origins['values'],[v]) for role,v in roles.items()}
            p=proof('ASSERTION',a['assertionId'],a['anchor'],document='origins/assertions/assertion-facts.json')
            contracts.append({'assertionId':a['assertionId'],'callEventRef':event_ref(test['testId'],a['eventId']),'regionId':a['regionId'],
                'kind':a['comparison']['kind'],'comparison':copy.deepcopy(a['comparison']),'observation':a['observation'],
                'roleValueIds':roles,'expectedValueId':roles.get('expected'),'actualValueId':roles.get('actual'),'messageValueId':roles.get('message'),
                'observationStates':copy.deepcopy(l['observations']),'evaluationStatus':l['status'],'sourceAnchorRef':p,
                'actualOriginClosureIds':sorted(role_closures[a['assertionId']].get('actual',set()))})
            if a['rule'].get('roleSources'):
                contracts[-1]['roleSources']=copy.deepcopy(l['roleSources'])
                contracts[-1]['originObservationStates']=copy.deepcopy(l['originObservations'])
        nodes=[origins['values'][v] for v in record['valueIds']]
        main_calls=[v for v in nodes if v['kind']=='CALL_RESULT' and v.get('callRole')=='PROJECT_MAIN_CALL']
        candidates=[];inputs=[]
        for v in sorted(main_calls,key=lambda n:(n['anchor']['span']['start'],n['valueId'])):
            dependencies=closure(origins['values'],v['dependencies']);root=not any(other['valueId'] in dependencies for other in main_calls)
            reach=[{'assertionId':aid,'roles':sorted(role for role,values in roles.items() if v['valueId'] in values)} for aid,roles in role_closures.items()]
            reach=[r for r in reach if r['roles']]
            ref=event_ref(test['testId'],v['eventId'])
            candidates.append({'eventRef':ref,'valueId':v['valueId'],'isDataflowRoot':root,'assertionReachability':reach,
                               'status':'SYMBOLIC_PROJECT_CALL_CANDIDATE; NOT_PROVEN_TESTED_API'})
            if root:
                for i,(argument,observation) in enumerate(zip(v['inputs']['arguments'],v['argumentObservations'])):
                    constructions=sorted(n for n in closure(origins['values'],[argument]) if origins['values'][n]['collection'])
                    inputs.append({'entryEventRef':ref,'argumentIndex':i,'valueId':argument,'stateAtInvocation':copy.deepcopy(observation),
                                   'historicalConstructionValueIds':constructions})
        effects=[{**copy.deepcopy(e),'eventRef':event_ref(test['testId'],e['eventId']),'phase':'POTENTIAL_CALL_EFFECT_OR_WRITE'} for e in record['barriers']]
        boundaries=[copy.deepcopy(b) for b in discovery['boundaries'] if b.get('classId') in test['hierarchySymbolIds']]
        fixtures=[]
        for f in test['fixtures']:
            s=view.symbols[f['symbolId']];file=view.files[s['file_id']];detail=s['detail'];source=view.material.source(file)[0]
            a,b=source.byte_span(detail['start'],detail['end'])
            anchor={'snapshotId':origins['sourceSnapshotId'],'environmentId':s['environment_id'],'fileId':s['file_id'],'path':file['path'],'sourceHash':file['source_hash'],
                    'span':{'start':detail['start'],'end':detail['end'],'unit':'utf16'},'byteSpan':{'start':a,'end':b}}
            fixtures.append({**copy.deepcopy(f),'sourceAnchorRef':proof('FIXTURE_DECLARATION',f['symbolId'],anchor,document='index/semantic.db',table='symbols',symbolId=f['symbolId'])})
        document['tests'].append({'testId':test['testId'],'classId':test['classId'],'symbolId':test['symbolId'],'className':test['className'],'name':test['name'],
           'framework':{'style':test['framework'],'library':copy.deepcopy(test['library'])},'sourceAnchorRef':test_proof,
           'fixtures':fixtures,'regions':regions,'setupInputs':inputs,'projectCallCandidates':candidates,
           'entryPolicy':'ALL_PROJECT_MAIN_CALLS_WITH_ROOT_AND_ASSERTION_RELATIONS; NO_UNIQUE_API_ASSUMPTION',
           'calls':{event_ref(test['testId'],v['eventId']):{'valueId':v['valueId'],'kind':v['kind'],'callRole':v.get('callRole'),'isAssertion':v['exprId'] in {a['exprId'] for a in selected}} for v in nodes if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}},
           'assertions':contracts,'effects':effects,'coverageGaps':copy.deepcopy(record['gaps']),'discoveryBoundaries':boundaries,
           'retainedEventSet':sorted(event_ref(test['testId'],e) for e in test_slices[test['testId']]['eventIds']),
           'executionStatus':'NOT_EXECUTED','implementationSemantics':'NOT_SUMMARIZED_IN_D4'})
    return document,{'schemaVersion':'jtcc-contract-evidence-v1','sourceSnapshotId':origins['sourceSnapshotId'],'entries':evidence}
