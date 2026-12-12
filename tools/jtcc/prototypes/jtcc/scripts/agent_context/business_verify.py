"""Independent D5 proof checker. Does not import builder/summarizer/application code."""
import json
from pathlib import Path
import jtcc as core
from semantic_index import uid
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.business_queries import BusinessQueries
from agent_context.contract_verify import verify_contract


def nodes(value):
    if isinstance(value,dict):
        if 'op' in value:yield value
        for key,item in value.items():
            if key!='binding':yield from nodes(item)
    elif isinstance(value,list):
        for item in value:yield from nodes(item)


def verify_method(q,summary):
    symbol=summary['methodSymbol'];fp=q.fingerprint(symbol)
    for key,value in fp.items():
        if summary.get(key)!=value:raise ValueError('BUSINESS_CACHE_OR_SOURCE_IDENTITY_MISMATCH')
    if summary['summaryId']!=uid(fp):raise ValueError('BUSINESS_SUMMARY_ID_MISMATCH')
    proof={};unknown=[];count=[0]
    def expected(node):
        if node is None:return None
        count[0]+=1
        if count[0]>400:raise ValueError('BUSINESS_METHOD_NODE_BUDGET')
        row=q.nodes[node];p=row['data'];kind=row['kind'];kids=q.children[node];e=q.query.expression_by_node(node)
        proof[node]=q.anchor(node);out={'nodeId':node,'op':kind}
        def read(key):return expected(e['links'].get(key))
        try:
            if kind=='IfStmt':out.update(condition=expected(q.role(node,'conditionId')),then=expected(q.role(node,'thenId')),otherwise=expected(q.role(node,'elseId')))
            elif kind=='BlockStmt':
                child_ids=[q.local[(row['file_id'],n)] for n in p['statements']]
                if child_ids!=kids:raise ValueError('BUSINESS_BLOCK_COVERAGE')
                out['statements']=[expected(k) for k in child_ids]
            elif kind in ('ExpressionStmt','ReturnStmt','ThrowStmt'):
                if len(kids)!=1:raise ValueError('BUSINESS_STATEMENT_ARITY')
                out['value']=expected(kids[0])
            elif kind in ('NameExpr','FieldAccessExpr'):
                decl=e['links'].get('declarationId')
                if decl and q.query.is_local(decl):out.update(declarationId=decl,name=e['name'])
                else:out.update(binding=q.binding(node),receiver=read('receiverId'))
            elif kind=='ThisExpr':pass
            elif 'LiteralExpr' in kind:out.update(literalKind=e['literalKind'],literalValue=e.get('literalValue'),representation=e['literalRepresentation'])
            elif kind in ('MethodCallExpr','ObjectCreationExpr'):
                out.update(binding=q.binding(node),receiver=read('receiverId'),arguments=[expected(k) for k in e['links'].get('argumentIds',[])])
                if kind=='ObjectCreationExpr' and e.get('anonymousBody'):raise ValueError('BUSINESS_ANONYMOUS_UNSUPPORTED')
            elif kind in ('BinaryExpr','AssignExpr'):
                left,right=('leftId','rightId') if kind=='BinaryExpr' else ('assignmentTargetId','valueId')
                out.update(operator=e['operator'],left=read(left),right=read(right))
            elif kind in ('UnaryExpr','EnclosedExpr','CastExpr'):
                if kind=='UnaryExpr' and e.get('operator') not in ('!','-','+','~'):raise ValueError('BUSINESS_UNARY_WRITE_UNSUPPORTED')
                type_node=e['links'].get('typeId')
                out.update(operator=e.get('operator'),typeSyntax=q.query.source_for_node(type_node) if type_node else e.get('typeSyntax'),value=read('operandId' if kind=='UnaryExpr' else 'innerId'))
            elif kind=='VariableDeclarator':out.update(name=p.get('defines'),initializer=read('initializerId'))
            elif kind=='VariableDeclarationExpr':out['declarations']=[expected(k) for k in e['links']['declarationIds']]
            else:raise ValueError('BUSINESS_NODE_UNSUPPORTED: '+kind)
        except (ValueError,KeyError) as error:
            unknown.append({'nodeId':node,'reason':str(error),'sourceAnchor':q.anchor(node)})
            return {'nodeId':node,'op':'UNKNOWN','originalKind':kind}
        return out
    body=expected(q.body(symbol))
    if core.digest(body)!=core.digest(summary['body']):raise ValueError('BUSINESS_BODY_ROLE_OR_BINDING_MISMATCH')
    if unknown!=summary['unresolved'] or summary['status']!=('PARTIAL' if unknown else 'BOUNDED_STRUCTURAL_RELATIONS'):raise ValueError('BUSINESS_UNKNOWN_PROMOTION')
    allnodes=list(nodes(body));fields=[n for n in allnodes if n.get('binding',{}).get('target',{}).get('kind')=='FIELD']
    writes={n['left']['binding']['target']['elementKey'] for n in allnodes if n['op']=='AssignExpr' and n['left'].get('binding',{}).get('target',{}).get('kind')=='FIELD'}
    for n in allnodes:
        t=n.get('binding',{}).get('target',{});args=n.get('arguments',[])
        if n['op']=='MethodCallExpr' and t.get('owner')=='java.util.Collections' and t.get('name')=='sort' and t.get('origin',{}).get('kind')=='PLATFORM' and args and args[0].get('binding',{}).get('target',{}).get('kind')=='FIELD':writes.add(args[0]['binding']['target']['elementKey'])
    statements=body.get('statements',[]);rule='GUARDED_SYMBOLIC_BODY';aliases=[];ret={'kind':'CONDITIONAL_BODY','bodyRef':body['nodeId']}
    def receiver_field(n):
        target=n.get('binding',{}).get('target',{})
        return target.get('kind')=='FIELD' and 'static' not in target.get('modifiers',[]) and (n.get('receiver') is None or n['receiver']['op']=='ThisExpr')
    if len(statements)==1 and statements[0]['op']=='ReturnStmt' and receiver_field(statements[0]['value']):
        rule='RETURN_FIELD';ret={'kind':'SAME_FIELD_VALUE','field':statements[0]['value']['binding']['target']['elementKey'],'receiver':'THIS_ON_NORMAL_COMPLETION'}
    elif q.members[symbol]['kind']=='constructor' and statements and all(n['op']=='ExpressionStmt' and n['value']['op']=='AssignExpr' and n['value']['operator']=='=' and receiver_field(n['value']['left']) and 'declarationId' in n['value']['right'] and q.nodes[n['value']['right']['declarationId']]['kind']=='Parameter' for n in statements):
        rule='ASSIGN_PARAMETERS_TO_FIELDS';ret={'kind':'CONSTRUCTED_THIS_ON_NORMAL_COMPLETION'}
        aliases=[{'field':n['value']['left']['binding']['target']['elementKey'],'parameterDeclarationId':n['value']['right']['declarationId'],'relation':'SAME_VALUE; REFERENCE_VALUES_NOT_COPIED'} for n in statements]
    elif len(statements)==2 and statements[0]['op']=='ExpressionStmt' and statements[0]['value']['op']=='MethodCallExpr' and statements[1]['op']=='ReturnStmt':
        call=statements[0]['value'];t=call['binding']['target'];args=call['arguments'];returned=statements[1]['value']
        if t.get('owner')=='java.util.Collections' and t.get('name')=='sort' and t.get('origin',{}).get('kind')=='PLATFORM' and len(args)==2 and receiver_field(args[0]) and receiver_field(returned) and args[0]['binding']['target'].get('elementKey')==returned['binding']['target'].get('elementKey'):
            rule='SORT_THEN_RETURN_FIELD';field=args[0]['binding']['target']['elementKey'];writes.add(field);ret={'kind':'SAME_INTERNAL_FIELD_REFERENCE','field':field,'order':'SORT_ATTEMPT_BEFORE_RETURN','direction':'REQUIRES_COMPARATOR_SUMMARY'}
    calls=[{'nodeId':n['nodeId'],'target':n['binding']['target'],'effect':'CALLEE_AND_USER_CALLBACK_EFFECTS_NOT_CLOSED','sourceSymbolId':n['binding']['sourceSymbolId']} for n in allnodes if n['op'] in ('MethodCallExpr','ObjectCreationExpr')]
    direct_write_nodes={n['left']['nodeId'] for n in allnodes if n['op']=='AssignExpr' and n['operator']=='='}
    checks={'ruleId':rule,'returnRelation':ret,'aliasRelations':aliases,'readPaths':sorted({n['binding']['target']['elementKey'] for n in fields if n['nodeId'] not in direct_write_nodes}),
        'mayWritePaths':sorted(writes),'calls':calls,'evidenceRefs':sorted(proof),
        'preconditions':['DECLARED_IMPLEMENTATION_ONLY; DYNAMIC_DISPATCH_MAY_OVERRIDE','NORMAL_COMPLETION_FOR_RETURN_RELATIONS'],
        'possibleThrows':'EXPLICIT_THROW_PATHS_AND_UNMODELED_IMPLICIT_OR_CALLEE_EXCEPTIONS','effectClosure':'UNKNOWN_GLOBAL_EFFECTS_RETAINED'}
    for k,v in checks.items():
        if summary.get(k)!=v:raise ValueError('BUSINESS_EFFECT_OR_RELATION_MISMATCH: '+k)
    if set(summary)!=set(fp)|set(checks)|{'summaryId','body','unresolved','status'}:raise ValueError('BUSINESS_SUMMARY_EXTRA_FIELDS')
    return proof


def verify_business(index,bundle,golden=None):
    root=Path(bundle).resolve();m=core.read(root/'manifest.json');doc=core.read(root/'business-semantics.json')
    core.validate(doc,'business-semantics.schema.json')
    if m['contentId']!=core.digest({k:v for k,v in m.items() if k!='contentId'}):raise ValueError('BUSINESS_MANIFEST_MISMATCH')
    for name,sha in m['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('BUSINESS_ARTIFACT_HASH_MISMATCH')
    verify_contract(index,root/'contract');parent=core.read(root/'contract/manifest.json');contract=core.read(root/'contract/contract.json')
    linked=None
    if doc['schemaVersion']=='jtcc-business-semantics-v2':
        from agent_context.source_link_verify import verify as verify_links
        verify_links(index,root/'contract',root/'source-links')
        linked=core.read(root/'source-links/source-links.json')
        if core.read(root/'source-links/manifest.json')['contentId']!=doc.get('sourceLinkContentId'):raise ValueError('BUSINESS_SOURCE_PROOF_PARENT')
    if doc['parentD4ContentId']!=parent['contentId'] or m['parentD4ContentId']!=parent['contentId']:raise ValueError('BUSINESS_PARENT_MISMATCH')
    if doc['newAssertions'] or doc['newExecutionEvents'] or doc['executionStatus']!='NOT_EXECUTED' or doc['globalEffectClosure']!='NOT_PROVEN' or doc['originalD4Policy']!='BYTE_IDENTICAL; NO_UNKNOWN_OR_BARRIER_REMOVAL':raise ValueError('BUSINESS_INVENTED_RUNTIME_OR_ASSERTION')
    with EvidenceView(index) as view:
        q=BusinessQueries(view);evidence={}
        def resolve_source(target,env):
            direct=q.source_member(target,env)
            if direct or not linked:return direct
            # Independently verified R03 proof; never enable the producer's fallback.
            candidates=[(mid,m) for mid,m in linked['matches'].items() if mid==core.digest([target,env]) and m['status']=='EXACT']
            if len(candidates)!=1:return None
            match=candidates[0][1]
            proofs=[p for p in linked['proofs'].values() if p['callerEnvironmentId']==env and p['declarationElementKey']==target.get('elementKey') and p['permitsConditionalDeclarationReference'] is True and p['permitsRuntimeEquivalence'] is False]
            if len(proofs)!=1 or match['symbolId'] not in q.members:return None
            return match['symbolId']
        for k,s in doc['summaries'].items():
            if k!=s['methodSymbol']:raise ValueError('BUSINESS_METHOD_KEY_MISMATCH')
            evidence.update(verify_method(q,s))
        if core.digest(evidence)!=core.digest(core.read(root/'business-evidence-map.json')):raise ValueError('BUSINESS_EVIDENCE_MISMATCH')
        # Independently derive applications from D4. No builder, summarizer or rule registry.
        apps=[];seeds=set();gaps=[]
        for event_id,event in contract['events'].items():
            t=contract['symbols'].get(event['symbolRef'],{}).get('target',{})
            if t.get('origin',{}).get('kind')!='SOURCE' or t.get('kind') not in ('METHOD','CONSTRUCTOR'):continue
            env=contract['symbols'][event['symbolRef']]['environmentId'];symbol=resolve_source(t,env)
            if symbol:
                seeds.add(symbol);apps.append({'kind':'EXPLICIT_CALL','eventRef':event_id,'assertionRef':None,'methodSymbol':symbol,'receiverValueId':event['receiverValueId'],'argumentValueIds':event['orderedArgumentValueIds'],'dispatchStatus':'DECLARED_TARGET_ONLY; OVERRIDES_NOT_EXCLUDED','applicability':'CONDITIONAL_IMPLEMENTATION_FACTS; NOT_EXECUTED'})
            else:gaps.append({'kind':'SOURCE_TARGET_NOT_UNIQUELY_RESOLVED','eventRef':event_id,'target':t})
        for test in contract['tests']:
            for a in test['assertions']:
                if a['comparison']['kind']!='OBJECT_EQUALS' or a['observation']=='EXACT_RUNTIME_CLASS':continue
                v=contract['values'].get(a['expectedValueId'],{});seen=set()
                while v.get('kind')=='LOCAL_VERSION' and v['valueId'] not in seen:
                    seen.add(v['valueId']);v=contract['values'].get(v['origin']['definitionValueId'],{})
                if v.get('kind')!='CONSTRUCTOR_RESULT':gaps.append({'kind':'EXPECTED_RUNTIME_TYPE_NOT_ESTABLISHED','assertionRef':a['assertionId']});continue
                target=contract['symbols'][v['symbolRef']];ctor=resolve_source(target['target'],target['environmentId']);env=q.members[ctor]['environment_id'] if ctor else None
                matches=[k for k,s in q.members.items() if s['environment_id']==env and s['declaration_owner']==target['target']['owner'] and s['detail']['name']=='equals' and [p['type'] for p in s['detail']['parameters']]==['Object']]
                if len(matches)!=1:gaps.append({'kind':'EXPECTED_EQUALS_DECLARATION_UNAVAILABLE','assertionRef':a['assertionId']});continue
                symbol=matches[0];seeds.add(symbol);apps.append({'kind':'EXPECTED_EQUALS','eventRef':None,'assertionRef':a['assertionId'],'methodSymbol':symbol,'receiverValueId':a['expectedValueId'],'argumentValueIds':[a['actualValueId']],'dispatchStatus':'EXACT_CONSTRUCTED_EXPECTED_TYPE_ON_NORMAL_COMPLETION','applicability':'JUNIT_EXPECTED_TO_ACTUAL_IF_NON_NULL_AND_COMPARE_REACHED; NOT_EXECUTED'})
        for app in apps:
            app['summaryRef']=doc['summaries'].get(app['methodSymbol'],{}).get('summaryId')
            if not app['summaryRef']:app['applicability']='SUMMARY_UNAVAILABLE; ORIGINAL_UNKNOWN_RETAINED'
        if apps!=doc['applications']:raise ValueError('BUSINESS_APPLICATION_COVERAGE_OR_DISPATCH')
        if linked:
            expected_conditions={};occurrences={r['eventRef']:r for r in linked['occurrences']}
            for app in apps:
                if app['eventRef'] not in occurrences:continue
                r=occurrences[app['eventRef']]
                expected_conditions[app['eventRef']]={'proofId':r['proofId'],'testId':r['testId'],'regionId':r['regionId'],'executionMode':r['executionMode'],
                    'deferredTriggers':r['deferredTriggers'],'condition':'IF_SOURCE_CALL_IS_REACHED_IN_BODY','scope':'CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE','executionStatus':'NOT_EXECUTED'}
            if doc.get('applicationConditions')!=expected_conditions:raise ValueError('BUSINESS_DEFERRED_OR_PROOF_APPLICATION_CONDITION')
        # Verify each dependency against a proven call or final comparator initializer.
        required=[];reached=set(seeds)
        for symbol,s in doc['summaries'].items():
            for call in s['calls']:
                callee=q.source_member(call['target'],s['environmentId'])
                if callee:required.append({'kind':'DELEGATES_OR_CALLS','fromMethod':symbol,'nodeId':call['nodeId'],'toMethod':callee,'condition':'ONLY_IF_THIS_SOURCE_CALL_IS_REACHED'})
            for n in nodes(s['body']):
                t=n.get('binding',{}).get('target',{})
                if n['op']!='MethodCallExpr' or t.get('owner')!='java.util.Collections' or t.get('name')!='sort' or len(n['arguments'])!=2:continue
                b=n['arguments'][1].get('binding',{});f=q.view.symbols.get(b.get('sourceSymbolId'))
                if not f or not {'final','static'}<=set(b.get('target',{}).get('modifiers',[])):continue
                e=q.query.expression_by_node(f['node_id']);init=q.query.expression_by_node(e['links'].get('initializerId')) if e else None
                if not init or init['kind']!='ObjectCreationExpr':continue
                try:target=q.binding(init['nodeId'])['target']
                except ValueError:continue
                candidates=[k for k,s2 in q.members.items() if s2['environment_id']==s['environmentId'] and s2['declaration_owner']==target['owner'] and s2['detail']['name']=='compare' and len(s2['detail']['parameters'])==2]
                if len(candidates)==1:required.append({'kind':'SORT_COMPARATOR','fromMethod':symbol,'nodeId':n['nodeId'],'toMethod':candidates[0],'condition':'FINAL_STATIC_FIELD_INITIALIZER; NORMAL_INITIALIZATION','fieldSymbol':f['id'],'initializerNodeId':init['nodeId']})
        canonical=lambda values:sorted(json.dumps(v,sort_keys=True) for v in values)
        if canonical(required)!=canonical(doc['dependencies']):raise ValueError('BUSINESS_DEPENDENCY_PROOF_MISMATCH')
        depth={k:0 for k in seeds}
        for _ in range(6):
            for edge in required:
                if edge['fromMethod'] in depth:depth[edge['toMethod']]=min(depth.get(edge['toMethod'],999),depth[edge['fromMethod']]+1)
        for k in sorted(depth):
            if depth[k]>5 or (k not in doc['summaries'] and len(doc['summaries'])>=64):
                gaps.append({'kind':'DEPENDENCY_BUDGET_STOP','methodSymbol':k,'depth':depth[k]});continue
            if k not in doc['summaries']:
                try:q.body(k)
                except ValueError as err:gaps.append({'kind':'MEMBER_SUMMARY_UNAVAILABLE','methodSymbol':k,'reason':str(err)});continue
                raise ValueError('BUSINESS_REACHABLE_SUMMARY_OMITTED')
        if any(k not in depth or depth[k]>5 for k in doc['summaries']):raise ValueError('BUSINESS_UNRELATED_SUMMARY')
        if canonical(gaps)!=canonical(doc['coverageGaps']):raise ValueError('BUSINESS_GAP_COVERAGE')
        for key in ('sourceSnapshotId','compilerEvidenceRevision'):
            if doc[key]!=contract[key] or m[key]!=contract[key]:raise ValueError('BUSINESS_REVISION_MISMATCH')
        if m['inputDatabaseSha256']!=view.databaseHash:raise ValueError('BUSINESS_DATABASE_IDENTITY')
        expected_report={'status':'GENERATED_PENDING_INDEPENDENT_VALIDATION','summaries':len(doc['summaries']),'applications':len(apps),'dependencies':len(required),'gaps':len(gaps),'executionStatus':'NOT_EXECUTED','parentD4Unchanged':True}
        if core.read(root/'report.json')!=expected_report:raise ValueError('BUSINESS_REPORT_MISMATCH')
        from agent_context.business_preview import preview
        if (root/'business.preview.md').read_text(encoding='utf-8')!=preview(doc):raise ValueError('BUSINESS_PREVIEW_MISMATCH')
        if golden:verify_golden(core.read(golden),doc,q)
        if hashfile(view.root/'index/semantic.db')!=view.databaseHash:raise ValueError('BUSINESS_DATABASE_CHANGED')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','summaries':len(doc['summaries']),'applications':len(apps),'gaps':len(gaps),'executionStatus':'NOT_EXECUTED','inputUnchanged':True}


def verify_golden(golden,doc,q):
    for path,sha in golden['sourceHashes'].items():
        if q.view.manifest['sourceHashes'].get(path)!=sha:raise ValueError('BUSINESS_GOLDEN_SOURCE_MISMATCH')
    by_signature={s['signature']:s for s in doc['summaries'].values()}
    for signature,oracle in golden['methods'].items():
        if signature not in by_signature:raise ValueError('BUSINESS_GOLDEN_METHOD_MISSING: '+signature)
        s=by_signature[signature]
        if s['ruleId']!=oracle['ruleId'] or s['readPaths']!=oracle['readPaths'] or s['mayWritePaths']!=oracle['mayWritePaths']:raise ValueError('BUSINESS_GOLDEN_RULE_OR_FIELD: '+signature)
        if 'body' in oracle and core.digest(normalize(s['body']))!=core.digest(oracle['body']):raise ValueError('BUSINESS_GOLDEN_BODY: '+signature)
    counts={}
    for a in doc['applications']:
        signature=q.members[a['methodSymbol']]['declared_signature'];key=a['kind']+':'+signature;counts[key]=counts.get(key,0)+1
    for key,value in golden['applicationCounts'].items():
        if counts.get(key,0)!=value:raise ValueError('BUSINESS_GOLDEN_APPLICATION_COUNT')


def normalize(n):
    if n is None:return None
    op=n['op']
    if op=='BlockStmt':return [normalize(s) for s in n['statements']]
    if op=='IfStmt':return {'if':normalize(n['condition']),'then':normalize(n['then']),'else':normalize(n['otherwise'])}
    if op in ('ReturnStmt','ThrowStmt','ExpressionStmt'):return {op:normalize(n['value'])}
    if op=='ThisExpr':return 'this'
    if 'literalKind' in n:return {'literal':n['literalValue'],'kind':n['literalKind']}
    if op in ('NameExpr','FieldAccessExpr'):
        b=n.get('binding',{}).get('target',{})
        return {'field':b['elementKey'],'receiver':normalize(n['receiver'])} if b.get('kind')=='FIELD' else b.get('declaredSignature',n.get('name'))
    if op in ('BinaryExpr','AssignExpr'):return [n['operator'],normalize(n['left']),normalize(n['right'])]
    if op in ('MethodCallExpr','ObjectCreationExpr'):return {'new' if op=='ObjectCreationExpr' else 'call':n['binding']['target']['declaredSignature'],'receiver':normalize(n['receiver']),'args':[normalize(a) for a in n['arguments']]}
    if op in ('CastExpr','UnaryExpr','EnclosedExpr'):return {n.get('operator') or op:normalize(n['value'])}
    if op=='VariableDeclarationExpr':return [{'define':d['name'],'value':normalize(d['initializer'])} for d in n['declarations']]
    return {'unknown':op}
