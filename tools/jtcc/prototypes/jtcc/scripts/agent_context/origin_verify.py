"""Independent D3 proof checker. Never imports tracer, collection rules or slicer."""
from pathlib import Path
import jtcc as core
from semantic_index import uid
from agent_context.evidence_view import EvidenceView
from agent_context.assertion_verify import verify_assertions
from agent_context.expression_facts import hashfile

PRIMITIVES={'void','boolean','byte','char','short','int','long','float','double'}


def compact_origin(values,value_id,entry=None,seen=None):
    """Golden-only normalization of an already independently checked graph."""
    if value_id is None:return {'unknown':'NO_VALUE'}
    seen=set() if seen is None else seen
    if value_id in seen:raise ValueError('ORIGIN_VALUE_CYCLE')
    v=values[value_id];seen=seen|{value_id}
    if v['kind']=='LOCAL_VERSION':return compact_origin(values,v['definitionValueId'],entry,seen)
    if value_id==entry:return {'entry':True}
    if v['kind']=='LITERAL':return {'literal':v['literalValue'],'kind':v['literalKind']}
    if v['kind']=='CLASS_LITERAL':return {'class':v['typeSyntax']}
    if v['collection']:
        c=v['collection'];return {'collection':c['construction'],'mutability':c['mutability'],
                                'elements':[compact_origin(values,i,entry,seen) for i in c['elements']] if c['elements'] is not None else None}
    if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
        t=v['target'] or {};result={'new' if v['kind']=='CONSTRUCTOR_RESULT' else 'call':t.get('owner','?')+('' if v['kind']=='CONSTRUCTOR_RESULT' else '.'+t.get('name','?')),
                                  'arguments':[compact_origin(values,i,entry,seen) for i in v['inputs']['arguments']]}
        if v['kind']=='CALL_RESULT':result['receiver']=compact_origin(values,v['inputs']['receiver'],entry,seen) if v['inputs']['receiver'] else None
        return result
    return {'unknown':v['reason']} if v['kind']=='UNKNOWN' else {'symbolic':v['operation']}


def verify_origins(index,bundle,golden=None,assertions=None):
    root=Path(bundle).resolve();manifest=core.read(root/'manifest.json')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('ORIGIN_MANIFEST_ID_MISMATCH')
    for name,sha in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('ORIGIN_ARTIFACT_HASH_MISMATCH')
    parent=core.safe(root,manifest['parentAssertions']);d2_manifest=core.read(parent/'manifest.json')
    if d2_manifest['contentId']!=manifest['parentAssertionContentId']:raise ValueError('ORIGIN_D2_PARENT_MISMATCH')
    if assertions and core.read(Path(assertions)/'manifest.json')['contentId']!=manifest['parentAssertionContentId']:raise ValueError('ORIGIN_EXTERNAL_PARENT_MISMATCH')
    verify_assertions(index,parent)
    discovery=core.read(parent/'test-discovery.json');facts=core.read(parent/'assertion-facts.json')
    data=core.read(root/'value-origins.json');slices=core.read(root/'semantic-slices.json');core.validate(data,'value-origins.schema.json')
    with EvidenceView(index) as view:
        if manifest['inputDatabaseSha256']!=view.databaseHash:raise ValueError('ORIGIN_INDEX_HASH_MISMATCH')
        if data['sourceSnapshotId']!=view.manifest['snapshot'] or manifest['sourceSnapshotId']!=view.manifest['snapshot']:raise ValueError('ORIGIN_SNAPSHOT_MISMATCH')
        if data['compilerEvidenceRevision']!=d2_manifest['compilerEvidenceRevision'] or manifest['compilerEvidenceRevision']!=data['compilerEvidenceRevision']:raise ValueError('ORIGIN_COMPILER_REVISION_MISMATCH')
        q=view.prepare_expressions(d2_manifest['files']);values=data['values'];records={r['testId']:r for r in data['tests']}
        if len(records)!=len(data['tests']) or set(records)!={t['testId'] for t in discovery['tests']}:raise ValueError('ORIGIN_TEST_COVERAGE_FAILED')
        expected_values=set();expected_refs={};all_barriers={};expected_links={}
        def identifier(test,event):return uid(test['testId'],event['eventId'],'origin')
        def input_id(test,node_id):
            expr=q.expression_by_node(node_id);event=q.event_for_expression(expr['exprId']) if expr else None
            return identifier(test,event) if event and event['memberId']==test['symbolId'] else None
        def local_write(event):
            e=q.expression(event['exprId']);decl=None
            if e['kind']=='VariableDeclarator':decl=e['links'].get('declarationId')
            if e['kind']=='AssignExpr':
                target=q.expression_by_node(e['links']['assignmentTargetId']);decl=target['links'].get('declarationId') if target and target['kind']=='NameExpr' else None
            if e['kind']=='UnaryExpr' and e.get('operator') in {'++','--'}:
                target=q.expression_by_node(e['links']['operandId']);decl=target['links'].get('declarationId') if target else None
            return decl if q.is_local(decl) else None
        for test in discovery['tests']:
            record=records[test['testId']];expected_barriers=[];expected_gaps=[]
            region_list=sorted([r for r in q.data['regions'].values() if r['memberId']==test['symbolId']],key=lambda r:r['regionId'])
            if record['classId']!=test['classId'] or record['name']!=test['name'] or record['regionIds']!=[r['regionId'] for r in region_list]:raise ValueError('ORIGIN_TEST_CONTEXT_MISMATCH')
            assertions_by_expr={a['exprId']:a for a in facts['assertions'] if a['testId']==test['testId']}
            for region in region_list:
                linear=region['kind']=='DIRECT' and region['status']=='STRUCTURED';events=q.events_in_region(region['regionId'])
                if not linear:expected_gaps.append({'code':'DEFERRED_ENTRY_UNKNOWN' if region['kind']=='DEFERRED' else 'REGION_ORDER_UNSUPPORTED','testId':test['testId'],'regionId':region['regionId'],'anchor':region['anchor']})
                for event in events:
                    key=identifier(test,event);expected_values.add(key)
                    if key not in values:raise ValueError('ORIGIN_VALUE_COVERAGE_FAILED')
                    v=values[key];e=q.expression(event['exprId']);kind=e['kind'];links=e['links'];b=q.binding(e['exprId']);target=(b['merged'].get('compilerTarget') or {}) if b else None
                    for name,expected in [('valueId',key),('testId',test['testId']),('classId',test['classId']),('exprId',e['exprId']),('eventId',event['eventId']),('regionId',region['regionId']),('memberId',event['memberId']),('anchor',e['anchor']),('source',e['source']),('binding',b),('target',target),('type',q.expression_type(e['exprId']))]:
                        if v[name]!=expected:raise ValueError('ORIGIN_PROVENANCE_MISMATCH: '+name)
                    if v.get('bindingStatus')!=('TRUSTED' if b else 'NO_TRUSTED_BINDING') or v.get('referenceEvidenceIds')!=[r['referenceId'] for r in e['bindings']]:raise ValueError('ORIGIN_BINDING_STATUS_MISMATCH')
                    if kind in {'MethodCallExpr','ObjectCreationExpr','ExplicitConstructorInvocationStmt'} and b is None:expected_gaps.append({'code':'UNTRUSTED_CALL_BINDING','testId':test['testId'],'eventId':event['eventId'],'anchor':event['anchor']})
                    receiver=input_id(test,links.get('receiverId'));args=[input_id(test,n) for n in links.get('argumentIds',[])]
                    operands=[]
                    if kind=='VariableDeclarator':operands=[input_id(test,links.get('initializerId'))]
                    elif kind=='AssignExpr':operands=[input_id(test,links.get('valueId'))]
                    else:
                        operands=[input_id(test,links.get(n)) for n in ['operandId','innerId','leftId','rightId','arrayId','indexId']]
                        operands += [input_id(test,n) for n in links.get('valueIds',[])]
                    operands=[i for i in operands if i is not None];inputs={'receiver':receiver,'arguments':args,'operands':operands}
                    if v['inputs']!=inputs:raise ValueError('ORIGIN_ARGUMENT_OR_RECEIVER_MISMATCH')
                    deps=list(dict.fromkeys(i for i in [receiver,*args,*operands] if i is not None));definition=None;ref=None;collection=None;version=None;operation=None;decl=None
                    expected_kind='SYMBOLIC';status='SYMBOLIC_ORIGIN';reason=None;effect=None
                    if not linear:
                        expected_kind='CALL_RESULT' if kind=='MethodCallExpr' else 'CONSTRUCTOR_RESULT' if kind=='ObjectCreationExpr' else 'UNKNOWN'
                        status='UNKNOWN_REGION_CONTEXT';reason='DEFERRED_OR_UNSUPPORTED_REGION'
                        if kind in {'MethodCallExpr','ObjectCreationExpr','AssignExpr','ExplicitConstructorInvocationStmt'}:effect='REGION_EFFECT_UNKNOWN'
                    elif 'literalKind' in e:
                        expected_kind='LITERAL';status='LITERAL_SYNTAX'
                        if any(v.get(k)!=e[k] for k in ['literalKind','literalValue','literalRepresentation']):raise ValueError('ORIGIN_LITERAL_MISMATCH')
                    elif kind=='ClassExpr':
                        expected_kind='CLASS_LITERAL';status='LITERAL_SYNTAX'
                        if v.get('typeNodeId')!=links['typeId'] or v.get('typeSyntax')!=q.source_for_node(links['typeId']):raise ValueError('ORIGIN_CLASS_LITERAL_MISMATCH')
                    elif kind=='NameExpr':
                        decl=links.get('declarationId')
                        reaching=[d for d in events if d['orderWithinRegion']<event['orderWithinRegion'] and local_write(d)==decl] if q.is_local(decl) else []
                        if reaching:
                            previous=max(reaching,key=lambda d:d['orderWithinRegion']);definition=identifier(test,previous)
                            expected_kind='LOCAL_VERSION';status='LINKED_DEFINITION';operation='READ';version=len(reaching);deps=[definition];ref=values[definition]['referenceIdentityId']
                        else:
                            expected_kind='UNKNOWN';status='UNKNOWN';reason='NO_REACHING_LOCAL_DEFINITION'
                            expected_gaps.append({'code':'UNKNOWN_LOCAL_FIELD_OR_ENTRY','testId':test['testId'],'eventId':event['eventId'],'anchor':event['anchor'],'declarationNodeId':decl})
                    elif kind in {'VariableDeclarator','AssignExpr'}:
                        decl=local_write(event)
                        if decl:
                            expected_kind='LOCAL_VERSION';status='LINKED_DEFINITION';operation='DEFINE' if kind=='VariableDeclarator' else 'ASSIGN'
                            definition=operands[0] if operands else None
                            version=sum(local_write(d)==decl for d in events if d['orderWithinRegion']<=event['orderWithinRegion'])
                            ref=values[definition]['referenceIdentityId'] if definition else None
                        else:expected_kind='UNKNOWN';status='UNKNOWN';reason='HEAP_OR_NONLOCAL_WRITE';effect='HEAP_WRITE'
                    elif kind in {'MethodCallExpr','ObjectCreationExpr','ExplicitConstructorInvocationStmt'}:
                        expected_kind='CALL_RESULT' if kind=='MethodCallExpr' else 'CONSTRUCTOR_RESULT';status='SYMBOLIC_RESULT'
                        platform=q.platform_target(e['exprId']);element=platform.get('elementKey') if platform else None
                        choices={'java.util.Arrays#asList([Ljava/lang/Object;)Ljava/util/List;':('ARRAYS_AS_LIST','FIXED_SIZE_ARRAY_VIEW'),
                                 'java.util.Collections#emptyList()Ljava/util/List;':('COLLECTIONS_EMPTY_LIST','IMMUTABLE_EMPTY'),
                                 'java.util.ArrayList#<init>()V':('ARRAYLIST_EMPTY_CONSTRUCTOR','MUTABLE')}
                        if element in choices and not e.get('anonymousBody'):
                            construction,mutability=choices[element];syntax_args=[q.expression_by_node(n) for n in links['argumentIds']]
                            known=not syntax_args or construction=='ARRAYS_AS_LIST' and all(a and 'literalKind' in a for a in syntax_args) and not (len(syntax_args)==1 and syntax_args[0].get('literalKind')=='NULL')
                            collection={'ruleId':'jdk-collection-origins-v1:'+element,'construction':construction,'mutability':mutability,
                                        'elementsKnown':known,'shapeStatus':'LITERAL_VARARGS_OR_EMPTY' if known else 'UNSUPPORTED_VARARGS_SHAPE',
                                        'platformEvidence':platform['origin'],'elements':args if known and construction=='ARRAYS_AS_LIST' else [] if known else None}
                            if not known:expected_gaps.append({'code':'UNSUPPORTED_COLLECTION_ARGUMENT_SHAPE','testId':test['testId'],'eventId':event['eventId'],'anchor':event['anchor']})
                        else:
                            a=assertions_by_expr.get(e['exprId']);pure=element=='java.lang.Object#getClass()Ljava/lang/Class;' or a and a['comparison']['kind'] in {'IS_NULL','NOT_NULL','BOOLEAN_EQUALS','REFERENCE_SAME','REFERENCE_DIFFERENT','PRIMITIVE_EQUALS','ASSERTJ_INTEGER_EQUALS','ASSERTJ_IS_NULL'}
                            if not pure:effect='ASSERTION_USER_CALLBACK' if a and a['comparison']['kind']=='ASSERTJ_THROWS' else 'ASSERTION_OBJECT_EQUALS_CALLBACK' if a else 'UNKNOWN_CALL_OR_CONSTRUCTOR'
                        if kind=='ObjectCreationExpr' or kind=='MethodCallExpr' and (target is None or target.get('returnType') not in PRIMITIVES):
                            ref=uid(test['testId'],event['eventId'],'reference')
                            expected_refs[ref]={'referenceIdentityId':ref,'originValueId':key,'eventId':event['eventId'],'regionId':region['regionId'],
                                                'identityPolicy':'FRESH_IF_CONSTRUCTION_COMPLETES' if kind=='ObjectCreationExpr' else 'CALL_RESULT_TOKEN_NOT_PROVEN_DISTINCT','initialCollection':collection}
                        mains={p for env in view.environments.values() if env['sourceSet']=='main' for p in env['files']}
                        source_call=target and target.get('origin',{}).get('kind')=='SOURCE'
                        call_role=('PROJECT_MAIN_CALL' if target['origin'].get('declaration',{}).get('file') in mains else 'PROJECT_TEST_HELPER_CALL') if source_call else 'LIBRARY_OR_UNRESOLVED_CALL'
                        if v.get('callRole')!=call_role:raise ValueError('ORIGIN_CALL_ROLE_MISMATCH')
                        if call_role=='PROJECT_TEST_HELPER_CALL':expected_gaps.append({'code':'HELPER_BODY_NOT_ANALYZED','testId':test['testId'],'eventId':event['eventId'],'anchor':event['anchor']})
                    elif kind in {'EnclosedExpr','CastExpr'}:
                        operation=kind;t=q.data['nodes'].get(links.get('typeId'),{})
                        if operands and (kind=='EnclosedExpr' or t.get('kind') not in {'PrimitiveType','VoidType'}):ref=values[operands[0]]['referenceIdentityId']
                    elif kind=='UnaryExpr' and e.get('operator') in {'++','--'}:
                        operand=q.expression_by_node(links['operandId']);decl=operand['links'].get('declarationId') if operand else None
                        expected_kind='UNKNOWN';status='UNKNOWN';reason='PREFIX_POSTFIX_UPDATE_NOT_INTERPRETED';operation='UPDATE_UNKNOWN';effect='UNMODELED_UPDATE'
                        if q.is_local(decl):version=sum(local_write(d)==decl for d in events if d['orderWithinRegion']<=event['orderWithinRegion'])
                    elif kind in {'LambdaExpr','MethodReferenceExpr'}:reason='DEFERRED_TARGET_NOT_INVOKED';operation=kind
                    else:reason='EXPRESSION_NOT_EVALUATED';operation=kind
                    for name,expected in [('kind',expected_kind),('status',status),('reason',reason),('dependencies',deps),('definitionValueId',definition),('declarationNodeId',decl),('version',version),('operation',operation),('referenceIdentityId',ref),('collection',collection)]:
                        if v[name]!=expected:raise ValueError('ORIGIN_DERIVATION_MISMATCH: '+name)
                    if effect:
                        affected=sorted(r for r,record_ref in expected_refs.items() if values[record_ref['originValueId']]['testId']==test['testId'] and record_ref['regionId']==region['regionId'] and q.data['events'][record_ref['eventId']]['orderWithinRegion']<event['orderWithinRegion']) if linear else []
                        expected_barriers.append({'barrierId':uid(test['testId'],event['eventId'],'may-write'),'eventId':event['eventId'],'regionId':region['regionId'],
                                                  'reason':effect,'affectedReferenceIds':affected,'policy':'INVALIDATE_ALL_KNOWN_REFERENCES','status':'POSSIBLE_EFFECT_NOT_EXECUTION'})
                        expected_gaps.append({'code':'MAY_WRITE_BARRIER','testId':test['testId'],'eventId':event['eventId'],'anchor':event['anchor'],'reason':effect})
            if test.get('fixtures'):expected_gaps.append({'code':'FIXTURE_EFFECT_NOT_ANALYZED','testId':test['testId'],'fixtures':test['fixtures']})
            for candidate in facts['uninterpretedCandidates']:
                if candidate['testId']==test['testId']:expected_gaps.append({'code':'UNINTERPRETED_ASSERTION_CALL','testId':test['testId'],'exprId':candidate['exprId'],'anchor':candidate['anchor'],'status':candidate['status']})
            if sorted(core.digest(g) for g in record['gaps'])!=sorted(core.digest(g) for g in expected_gaps):raise ValueError('ORIGIN_GAP_COVERAGE_FAILED')
            if record['barriers']!=expected_barriers:raise ValueError('ORIGIN_EFFECT_BARRIER_COVERAGE_FAILED')
            all_barriers[test['testId']]=expected_barriers
            expected_links[test['testId']]=assertions_by_expr
            if set(record['valueIds'])!={identifier(test,e) for r in region_list for e in q.events_in_region(r['regionId'])}:raise ValueError('ORIGIN_TEST_VALUE_INDEX_MISMATCH')
        if set(values)!=expected_values:raise ValueError('ORIGIN_VALUE_COVERAGE_FAILED')
        if data['references']!=expected_refs:raise ValueError('ORIGIN_REFERENCE_IDENTITY_MISMATCH')
        def state_at(ref,event,inclusive):
            if ref is None:return None
            birth=expected_refs[ref];born=q.data['events'][birth['eventId']];vid=birth['originValueId'];test_id=values[vid]['testId']
            barriers=[b['eventId'] for b in all_barriers[test_id] if b['regionId']==event['regionId'] and born['orderWithinRegion']<q.data['events'][b['eventId']]['orderWithinRegion'] and (q.data['events'][b['eventId']]['orderWithinRegion']<=event['orderWithinRegion'] if inclusive else q.data['events'][b['eventId']]['orderWithinRegion']<event['orderWithinRegion'])]
            collection=birth['initialCollection'];known=collection and collection['elementsKnown'] and not barriers
            return {'epoch':len(barriers),'contentStatus':'KNOWN_INITIAL_ELEMENTS' if known else 'UNKNOWN','barrierEventIds':barriers}
        def observed(value_id,event):
            ref=values[value_id]['referenceIdentityId'] if value_id else None
            return {'valueId':value_id,'referenceIdentityId':ref,'state':state_at(ref,event,False)}
        for v in values.values():
            event=q.data['events'][v['eventId']];region=q.data['regions'][event['regionId']];linear=region['kind']=='DIRECT' and region['status']=='STRUCTURED'
            if v['stateAtEvaluation']!=state_at(v['referenceIdentityId'],event,True):raise ValueError('ORIGIN_STALE_OBJECT_STATE')
            kind=q.expression(v['exprId'])['kind']
            if linear and kind in {'MethodCallExpr','ObjectCreationExpr','ExplicitConstructorInvocationStmt'}:
                if v['argumentObservations']!=[observed(i,event) for i in v['inputs']['arguments']] or v['receiverObservation']!=(observed(v['inputs']['receiver'],event) if v['inputs']['receiver'] else None):raise ValueError('ORIGIN_CALL_OBSERVATION_MISMATCH')
        for test in discovery['tests']:
            record=records[test['testId']];links={a['assertionId']:a for a in record['assertions']}
            expected=[a for a in facts['assertions'] if a['testId']==test['testId']]
            if len(links)!=len(record['assertions']) or set(links)!={a['assertionId'] for a in expected}:raise ValueError('ORIGIN_ASSERTION_COVERAGE_FAILED')
            for a in expected:
                event=q.data['events'][a['eventId']];region=q.data['regions'][event['regionId']]
                roles={role:input_id(test,arg['nodeId']) for role,arg in a['roles'].items()};link=links[a['assertionId']]
                if link['roles']!=roles or link['eventId']!=a['eventId'] or link['regionId']!=a['regionId']:raise ValueError('ORIGIN_ASSERTION_ROLE_MISMATCH')
                expected_status='REGION_LOCAL_LINKS' if region['kind']=='DIRECT' and region['status']=='STRUCTURED' else 'UNKNOWN_REGION_CONTEXT'
                if link['status']!=expected_status:raise ValueError('ORIGIN_ASSERTION_STATUS_MISMATCH')
                observations={role:observed(vid,event) for role,vid in roles.items()}
                if link['observations']!=observations:raise ValueError('ORIGIN_ASSERTION_OBSERVATION_MISMATCH')
                if a['rule'].get('roleSources'):
                    origins={}
                    for role,ref in a['rule']['roleSources'].items():
                        origin=q.data['events'][ref['originEventId']]
                        origins[role]=observed(roles[role],origin)
                    if link.get('originObservations')!=origins or link.get('roleSources')!=a['rule']['roleSources']:raise ValueError('ORIGIN_ROLE_SOURCE_OR_TIME_MISMATCH')
        check_slices(q,discovery,origins=data,slices=slices,facts=facts)
        check_preview(root,discovery,facts,data)
        report=core.read(root/'report.json')
        expected_report={'scope':data['scope'],'executionStatus':'NOT_EXECUTED','tests':len(records),'assertions':len(facts['assertions']),
                         'values':len(values),'referenceTokens':len(expected_refs),'barriers':sum(len(b) for b in all_barriers.values()),
                         'gaps':sum(len(t['gaps']) for t in records.values()),'inputDatabaseUnchanged':True}
        if any(report.get(k)!=v for k,v in expected_report.items()):raise ValueError('ORIGIN_REPORT_MISMATCH')
        if golden:check_golden(core.read(golden),view,discovery,facts,data)
        if hashfile(view.root/'index/semantic.db')!=view.databaseHash:raise ValueError('ORIGIN_INDEX_CHANGED')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','tests':len(records),
                'assertions':sum(len(t['assertions']) for t in records.values()),'values':len(values),'barriers':sum(len(b) for b in all_barriers.values()),
                'goldenCoverage':'INDEPENDENT_ORIGIN_RELATIONS_MATCH' if golden else 'NOT_ESTABLISHED_WITHOUT_GOLDEN','inputUnchanged':True,'executionStatus':'NOT_EXECUTED'}


def check_slices(query,discovery,origins,slices,facts):
    if slices['sourceSnapshotId']!=origins['sourceSnapshotId']:raise ValueError('SLICE_SNAPSHOT_MISMATCH')
    actual={a['assertionId']:a for a in slices['assertions']};merged={a['testId']:a for a in slices['tests']}
    if len(actual)!=len(slices['assertions']) or set(actual)!={a['assertionId'] for a in facts['assertions']}:raise ValueError('SLICE_ASSERTION_COVERAGE_FAILED')
    if len(merged)!=len(slices['tests']) or set(merged)!={t['testId'] for t in discovery['tests']}:raise ValueError('SLICE_TEST_COVERAGE_FAILED')
    for test in discovery['tests']:
        events=[e for e in query.data['events'].values() if e['memberId']==test['symbolId']];all_ids=sorted(e['eventId'] for e in events)
        record=next(t for t in origins['tests'] if t['testId']==test['testId'])
        expected_merged={'testId':test['testId'],'eventIds':all_ids,'policy':'WHOLE_MEMBER_RETAINED_INCLUDING_TRAILING_EFFECTS','fixtureSymbolIds':[f['symbolId'] for f in test.get('fixtures',[])],'barrierEventIds':[b['eventId'] for b in record['barriers']]}
        if merged[test['testId']]!=expected_merged:raise ValueError('SLICE_MEMBER_OR_EFFECT_COVERAGE_FAILED')
        for link in record['assertions']:
            event=query.data['events'][link['eventId']];region=query.data['regions'][event['regionId']];linear=region['kind']=='DIRECT' and region['status']=='STRUCTURED'
            retained=[e['eventId'] for e in query.events_in_region(region['regionId']) if e['orderWithinRegion']<=event['orderWithinRegion']] if linear else all_ids
            roots=list(link['roles'].values());closure=set()
            while roots:
                v=roots.pop()
                if v is not None and v not in closure:closure.add(v);roots.extend(origins['values'][v]['dependencies'])
            expected={'assertionId':link['assertionId'],'testId':test['testId'],'regionId':event['regionId'],'rootValueIds':link['roles'],
                      'valueIds':sorted(closure),'eventIds':retained,'policy':'REGION_PREFIX_NO_PRUNING' if linear else 'WHOLE_MEMBER_NO_GLOBAL_ORDER',
                      'barrierEventIds':[b['eventId'] for b in record['barriers'] if b['eventId'] in retained]}
            if actual[link['assertionId']]!=expected:raise ValueError('SLICE_PROVENANCE_OR_PREFIX_MISMATCH')


def check_golden(gold,view,discovery,facts,origins):
    for file,sha in gold['sourceHashes'].items():
        if view.manifest['sourceHashes'].get(file)!=sha:raise ValueError('ORIGIN_GOLDEN_SOURCE_MISMATCH')
    actual={(t['className'],t['name']):t for t in discovery['tests']}
    if set(actual)!={(t['className'],t['name']) for t in gold['tests']}:raise ValueError('ORIGIN_GOLDEN_TEST_COVERAGE_FAILED')
    values=origins['values']
    for expected in gold['tests']:
        test=actual[(expected['className'],expected['name'])];record=next(t for t in origins['tests'] if t['testId']==test['testId'])
        nodes=[v for v in values.values() if v['testId']==test['testId']]
        entries=[v for v in nodes if v['kind']=='CALL_RESULT' and v['target'] and v['target'].get('owner')==expected['entryOwner'] and v['target'].get('name')==expected['entryName']]
        if len(entries)!=1:raise ValueError('ORIGIN_GOLDEN_ENTRY_CALL_MISMATCH')
        entry=entries[0]
        observed_args=[{'initialOrigin':compact_origin(values,i),'contentAtCall':o['state']['contentStatus'] if o['state'] else 'UNKNOWN'} for i,o in zip(entry['inputs']['arguments'],entry['argumentObservations'])]
        if observed_args!=expected['entryArguments']:raise ValueError('ORIGIN_GOLDEN_INPUT_MISMATCH: '+test['name'])
        for counter in expected.get('callCounts',[]):
            calls=[v for v in nodes if v['kind']=='CALL_RESULT' and v['target'] and v['target'].get('owner')==counter['owner'] and v['target'].get('name')==counter['name']]
            if len(calls)!=counter['count']:raise ValueError('ORIGIN_GOLDEN_CALL_COUNT_MISMATCH')
        assertions=sorted([a for a in facts['assertions'] if a['testId']==test['testId']],key=lambda a:a['anchor']['span']['start'])
        rows=[]
        for a in assertions:
            link=next(l for l in record['assertions'] if l['assertionId']==a['assertionId'])
            rows.append({'comparison':a['comparison']['kind'],'observation':a['observation'],'roles':{r:compact_origin(values,i,entry['valueId']) for r,i in link['roles'].items()}})
        if rows!=expected['assertions']:raise ValueError('ORIGIN_GOLDEN_ASSERTION_RELATION_MISMATCH: '+test['name'])


def check_preview(root,discovery,facts,origins):
    values=origins['values'];records={t['testId']:t for t in origins['tests']}
    def label(i):
        if i is None:return 'UNKNOWN'
        v=values[i]
        if v['kind']=='LITERAL':return repr(v['literalValue'])
        if v['kind']=='CLASS_LITERAL':return v['typeSyntax']+'.class'
        if v['kind']=='LOCAL_VERSION':return 'local v'+str(v['version'])+' -> '+label(v['definitionValueId'])
        if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
            t=v['target'] or {};prefix=label(v['inputs']['receiver'])+'.' if v['inputs']['receiver'] else ''
            return prefix+t.get('owner','?')+'.'+t.get('name','?')+'('+', '.join(label(a) for a in v['inputs']['arguments'])+')'
        return v['kind']+': '+str(v.get('reason'))
    rows=['# D3 origin preview','','Static provenance only; calls and assertions were not executed.','Unknown calls invalidate current contents; original construction evidence remains historical.','']
    for t in discovery['tests']:
        record=records[t['testId']];rows.extend(['## '+t['className']+'#'+t['name'],''])
        for a in sorted((a for a in facts['assertions'] if a['testId']==t['testId']),key=lambda a:a['anchor']['span']['start']):
            link=next(l for l in record['assertions'] if l['assertionId']==a['assertionId'])
            rows.append('- '+a['comparison']['kind']+': '+'; '.join(k+' = '+label(v) for k,v in link['roles'].items()))
        rows.append('- retained may-write barriers: '+str(len(record['barriers']))+'; gaps: '+str(len(record['gaps'])))
        rows.append('')
    if (root/'origins.preview.md').read_text(encoding='utf-8')!='\n'.join(rows)+'\n':raise ValueError('ORIGIN_PREVIEW_MISMATCH')
