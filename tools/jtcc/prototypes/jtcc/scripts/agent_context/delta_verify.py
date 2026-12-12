"""Independent source/semantic-channel/closure checker; never imports Delta selector."""
from pathlib import Path
import json
import jtcc as core
from semantic_index import uid
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.compact_verify import verify_reading
from agent_context.delta_preflight import preflight


def equal(a,b,reason):
    if core.digest(a)!=core.digest(b):raise ValueError(reason)


def body_code(summary):
    if summary['status']!='BOUNDED_STRUCTURAL_RELATIONS' or summary['unresolved']:return None
    def expression(n):
        if n is None:return 'this'
        op=n['op'];t=n.get('binding',{}).get('target',{})
        if op=='ThisExpr':return 'this'
        if 'literalKind' in n:
            text=json.dumps(n['literalValue'],ensure_ascii=False) if n['representation']=='DECODED_VALUE' else str(n['literalValue'])
            return 'CHAR('+text+')' if n['literalKind'] in ('CHAR','CHARACTER') else text
        if op in ('NameExpr','FieldAccessExpr'):
            return expression(n.get('receiver'))+'.'+t['name'] if t.get('kind')=='FIELD' else t.get('name',n.get('name','?'))
        if op=='ObjectCreationExpr':return 'new '+t['owner'].rsplit('.',1)[-1]+'('+','.join(expression(a) for a in n['arguments'])+')'
        if op=='MethodCallExpr':return expression(n['receiver'])+'.'+t['name']+'('+','.join(expression(a) for a in n['arguments'])+')'
        if op in ('AssignExpr','BinaryExpr'):return '('+expression(n['left'])+n['operator']+expression(n['right'])+')'
        if op=='CastExpr':return '('+str(n['typeSyntax'])+')('+expression(n['value'])+')'
        if op in ('UnaryExpr','EnclosedExpr'):return str(n.get('operator') or '')+'('+expression(n['value'])+')'
        raise ValueError('UNSUPPORTED_BODY')
    def statement(n):
        op=n['op']
        if op=='BlockStmt':return ''.join(statement(v) for v in n['statements'])
        if op=='IfStmt':return 'if('+expression(n['condition'])+'){'+statement(n['then'])+'}'+('else{'+statement(n['otherwise'])+'}' if n['otherwise'] else '')
        if op=='ReturnStmt':return 'return '+expression(n['value'])+';'
        if op=='ThrowStmt':return 'throw '+expression(n['value'])+';'
        if op=='ExpressionStmt':
            e=n['value']
            return ''.join(str(d['name'])+'='+expression(d['initializer'])+';' for d in e['declarations']) if e['op']=='VariableDeclarationExpr' else expression(e)+';'
        raise ValueError('UNSUPPORTED_BODY')
    try:return statement(summary['body'])
    except (KeyError,ValueError):return None


def check_task(task,key,tests,unit,model,contract,business,evidence,view,root):
    tids={t['testId'] for t in tests};original=[t for t in contract['tests'] if t['testId'] in tids]
    event_ids={e for t in original for e in t['retainedEventSet']};assertion_ids={a['assertionId'] for t in original for a in t['assertions']}
    apps=[i for i,a in enumerate(business['applications']) if a['eventRef'] in event_ids or a['assertionRef'] in assertion_ids]
    reached={business['applications'][i]['methodSymbol'] for i in apps if business['applications'][i]['summaryRef']};pending=list(reached)
    while pending:
        current=pending.pop()
        for edge in business['dependencies']:
            if edge['fromMethod']==current and edge['toMethod'] in business['summaries'] and edge['toMethod'] not in reached:
                reached.add(edge['toMethod']);pending.append(edge['toMethod'])
    summaries=sorted(reached,key=lambda k:(business['summaries'][k]['signature'],k));deps=[i for i,d in enumerate(business['dependencies']) if d['fromMethod'] in reached]
    frontier=reached|{business['dependencies'][i]['toMethod'] for i in deps}
    gaps=[i for i,g in enumerate(business['coverageGaps']) if g.get('methodSymbol') in frontier or g.get('eventRef') in event_ids or g.get('assertionRef') in assertion_ids or not set(g)&{'methodSymbol','eventRef','assertionRef'}]
    source,_=view.material.source(view.files[model['fileId']]);span={'start':0,'end':len(source.boundaries)-1,'unit':'utf16'} if unit is None else unit['span']
    a,b=source.byte_span(span['start'],span['end']);path='expanded/source.java' if unit is None else 'expanded/fragments/'+unit['id']+'/source.java'
    scope={'path':path,'originalPath':model['path'],'sourceHash':model['sourceHash'],'span':span,'byteSpan':{'start':a,'end':b}}
    equal(task['source'],scope,'DELTA_SOURCE_SCOPE_OR_HASH')
    if core.safe(root,path).read_bytes().decode('utf-8')!=source.slice_text(span['start'],span['end']):raise ValueError('DELTA_REQUIRED_SOURCE_BYTES')
    codes={sid:body_code(business['summaries'][sid]) for sid in summaries}
    reasons=[]
    if not tests:reasons.append('NO_DIRECT_TEST_CONTRACT; FIXTURE_HELPER_OR_INITIALIZER_NOT_ANALYZED')
    if any(not business['applications'][i]['summaryRef'] for i in apps):reasons.append('APPLICATION_SUMMARY_UNAVAILABLE')
    for t in tests:
        if any(not r['ordered'] or r['kind']=='DEFERRED' for r in t['regions']):reasons.append('PARTIAL_OR_DEFERRED_REGION: '+t['label'])
        if any(o['originOperation']=='ASSIGN' for o in t['operations'].values()):reasons.append('LOCAL_REASSIGNMENT_VERSION_DETAIL: '+t['label'])
        if any(g['code']!='MAY_WRITE_BARRIER' for g in t['gaps']):reasons.append('NON_POLICY_TEST_GAP: '+t['label'])
        if t['fixtures'] or t['discoveryBoundaries']:reasons.append('FIXTURE_OR_DISCOVERY_BOUNDARY: '+t['label'])
    if any(c is None for c in codes.values()):reasons.append('UNSUPPORTED_BUSINESS_BODY')
    comparisons=sorted({a['comparison']['kind'] for t in original for a in t['assertions']});policies=[]
    if any(not c.startswith('ASSERTJ_') for c in comparisons):policies.append('JUNIT_COMPARISON')
    if any(c.startswith('ASSERTJ_') for c in comparisons):policies.append('ASSERTJ_COMPARISON')
    if any(a['observation']=='EXACT_RUNTIME_CLASS' for t in original for a in t['assertions']):policies.append('EXACT_CLASS')
    if any(t['effects'] for t in original):policies.append('MAY_WRITE_AND_STATE')
    policies.append('CONDITIONAL_DISPATCH_AND_IDENTITY')
    vids={contract['events'][eid]['originValueId'] for eid in event_ids};collection_rules=sorted({contract['values'][vid]['historicalConstruction']['construction'] for vid in vids if contract['values'][vid]['historicalConstruction']})
    bindings=sorted({o['symbolRef'] for t in tests for o in t['operations'].values() if o['symbolRef'] and contract['symbols'][o['symbolRef']]['target'].get('origin',{}).get('kind')=='SOURCE'},key=lambda sid:contract['symbols'][sid]['target'].get('elementKey',''))
    applied={sid:sorted({contract['values'][vid]['type']['type'] for vid in vids if contract['values'][vid]['symbolRef']==sid and contract['values'][vid]['type'].get('status')=='COMPILER_BOUND' and contract['values'][vid]['type'].get('type')}) for sid in bindings}
    members=[m['id'] for m in model['members'] if unit is None or m['id']==unit['ownerSymbolId'] or m['id'] in unit['nestedMembers']]
    checks={'taskId':key,'testIds':[t['testId'] for t in tests],'members':members,'applications':apps,'summaries':summaries,'dependencies':deps,'businessGaps':gaps,
        'codes':codes,'bindings':bindings,'appliedTypes':applied,'comparisons':comparisons,'collectionRules':collection_rules,'policies':policies,
        'fallbackReasons':reasons,'deltaPath':'delta/file.delta.md' if unit is None else 'delta/fragments/'+key+'.delta.md'}
    for name,value in checks.items():equal(task[name],value,'DELTA_TASK_RELEVANCE_SEMANTICS_OR_POLICY: '+name)
    body_sources=[{'methodSymbol':sid,'path':'delta/details/'+key+'-'+sid+'.java','anchor':business['summaries'][sid]['sourceAnchor']} for sid in summaries if codes[sid] is None]
    required=(['delta/details/'+key+'.required.md'] if reasons else [])+[s['path'] for s in body_sources]
    equal(task['fallbackRequired'],required,'DELTA_REQUIRED_FALLBACK_REMOVED');equal(task['bodySources'],body_sources,'DELTA_REQUIRED_BODY_SOURCE')
    expected_rows=[]
    for record in model['factMap']:
        cat=record['category'];rid=record['id'];tid=record.get('testId')
        if tid is not None and tid not in tids:continue
        if cat=='application' and int(rid) not in apps or cat=='summary' and rid not in summaries or cat=='dependency' and int(rid) not in deps or cat=='d5gap' and int(rid) not in gaps or cat=='member' and rid not in members:continue
        anchor=None
        if cat=='event':anchor=evidence['entries'][contract['events'][rid]['sourceAnchorRef']]['anchor']
        elif cat=='value':anchor=evidence['entries'][contract['values'][rid]['sourceAnchorRef']]['anchor']
        elif cat=='assertion':anchor=evidence['entries'][next(a['sourceAnchorRef'] for t in original for a in t['assertions'] if a['assertionId']==rid)]['anchor']
        if cat in ('event','value','assertion'):channel='SOURCE_VISIBLE'
        elif cat in ('effect','d4gap'):channel='GROUPED_POLICY' if cat=='effect' or next(t for t in original if t['testId']==tid)['coverageGaps'][int(rid)].get('code')=='MAY_WRITE_BARRIER' else 'FALLBACK_REQUIRED'
        elif cat=='region':channel='GROUPED_POLICY'
        elif cat=='member':channel='SOURCE_VISIBLE' if unit is None else 'EXPLICIT_DELTA'
        elif cat=='summary':channel='EXPLICIT_DELTA' if codes[rid] is not None else 'FALLBACK_REQUIRED'
        elif cat=='d5gap':channel='GROUPED_POLICY'
        else:channel='EXPLICIT_DELTA'
        if cat=='member' and channel=='SOURCE_VISIBLE':
            member=next(m for m in model['members'] if m['id']==rid);lo,hi=source.byte_span(member['span']['start'],member['span']['end'])
            anchor={'path':model['path'],'sourceHash':model['sourceHash'],'span':member['span'],'byteSpan':{'start':lo,'end':hi}}
        row={'factKey':uid(cat,str(rid),tid),'category':cat,'id':str(rid),'testId':tid,'channel':channel}
        if anchor:row['sourceProof']={'requiredSource':path,'anchor':anchor,'claim':'SYNTAX_OCCURRENCE_ONLY; SEMANTICS_IN_DELTA_OR_POLICY'}
        expected_rows.append(row)
    for t in tests:
        for eid,o in t['operations'].items():
            anchor=evidence['entries'][contract['events'][eid]['sourceAnchorRef']]['anchor']
            expected_rows.append({'factKey':uid('operation',eid,t['testId']),'category':'operation','id':eid,'testId':t['testId'],'channel':'SOURCE_VISIBLE','sourceProof':{'requiredSource':path,'anchor':anchor,'claim':'SYNTAX_OCCURRENCE_ONLY; SEMANTICS_IN_DELTA_OR_POLICY'}})
            expected_rows.append({'factKey':uid('state',eid,t['testId']),'category':'state','id':eid,'testId':t['testId'],'channel':'GROUPED_POLICY','reference':'MAY_WRITE_AND_STATE' if 'MAY_WRITE_AND_STATE' in policies else 'CONDITIONAL_DISPATCH_AND_IDENTITY'})
        for a in next(t0['assertions'] for t0 in original if t0['testId']==t['testId']):expected_rows.append({'factKey':uid('assertionSemantics',a['assertionId'],t['testId']),'category':'assertionSemantics','id':a['assertionId'],'testId':t['testId'],'channel':'EXPLICIT_DELTA','reference':'ASSERTJ_COMPARISON' if a['comparison']['kind'].startswith('ASSERTJ_') else 'EXACT_CLASS' if a['observation']=='EXACT_RUNTIME_CLASS' else 'JUNIT_COMPARISON'})
    expected_rows.extend({'factKey':uid('binding',sid,None),'category':'binding','id':sid,'testId':None,'channel':'EXPLICIT_DELTA'} for sid in bindings)
    equal(task['coverage'],expected_rows,'DELTA_SOURCE_OR_HIDDEN_SEMANTIC_CLASSIFICATION')
    for row in task['coverage']:
        if row['channel']=='SOURCE_VISIBLE':
            proof=row.get('sourceProof')
            if not proof:raise ValueError('DELTA_SOURCE_VISIBLE_WITHOUT_PROOF')
            anchor=proof['anchor'];s=anchor['span'];lo,hi=source.byte_span(s['start'],s['end'])
            if not span['start']<=s['start']<=s['end']<=span['end'] or anchor['path']!=model['path'] or anchor['sourceHash']!=model['sourceHash'] or anchor['byteSpan']!={'start':lo,'end':hi}:raise ValueError('DELTA_SOURCE_VISIBLE_OUTSIDE_REQUIRED_SOURCE')
    if set(task)!=set(checks)|{'source','coverage','fallbackRequired','bodySources'}:raise ValueError('DELTA_EXTRA_TASK_FACTS')
    return body_sources


def verify_delta(index,bundle,golden=None):
    preflight();index=Path(index).resolve();root=Path(bundle).resolve();manifest=core.read(root/'manifest.json');coverage=core.read(root/'coverage-map.json')
    equal(manifest['contentId'],core.digest({k:v for k,v in manifest.items() if k!='contentId'}),'DELTA_MANIFEST_ID')
    for name,sha in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('DELTA_ARTIFACT_HASH')
    parent=root/'expanded';verify_reading(index,parent);pm=core.read(parent/'manifest.json');model=core.read(parent/'projection-map.json')
    business=core.read(parent/'parents/business/business-semantics.json');contract=core.read(parent/'parents/business/contract/contract.json');evidence=core.read(parent/'parents/business/contract/evidence-map.json')
    for key,value in [('parentD6ContentId',pm['contentId']),('sourceSnapshotId',model['sourceSnapshotId']),('compilerEvidenceRevision',model['compilerEvidenceRevision'])]:equal(coverage[key],value,'DELTA_PARENT_IDENTITY');equal(manifest[key],value,'DELTA_MANIFEST_PARENT')
    equal({k:v for k,v in coverage.items() if k!='tasks'},{'schemaVersion':'jtcc-delta-coverage-v1','parentD6ContentId':pm['contentId'],'sourceSnapshotId':model['sourceSnapshotId'],'compilerEvidenceRevision':model['compilerEvidenceRevision'],
        'sourceFile':model['path'],'newAssertions':[],'newExecutionEvents':[],'executionStatus':'NOT_EXECUTED','scope':'SOURCE_PLUS_DELTA_JOINT_COVERAGE; NO_PARENT_UNKNOWN_REMOVAL'},'DELTA_SCOPE_OR_INVENTED_ASSERTIONS')
    specs=[('file',model['tests'],None)]+[(u['id'],[t for t in model['tests'] if t['fragmentId']==u['id']],u) for u in model['partition']['units']]
    if set(coverage['tasks'])!={k for k,_,_ in specs}:raise ValueError('DELTA_TASK_SET')
    with EvidenceView(index) as view:
        if manifest['inputDatabaseSha256']!=view.databaseHash:raise ValueError('DELTA_DATABASE_IDENTITY')
        for key,tests,unit in specs:
            task=coverage['tasks'][key];bodies=check_task(task,key,tests,unit,model,contract,business,evidence,view,root)
            for body in bodies:
                a=body['anchor'];src,_=view.material.source(view.files[a['fileId']])
                equal(core.safe(root,body['path']).read_bytes().decode('utf-8'),src.slice_text(a['span']['start'],a['span']['end']),'DELTA_FALLBACK_SOURCE_BYTES')
        old=core.read(parent/'read-plan.json')
        prefix=lambda mode:{**mode,'required':['expanded/'+p for p in mode['required']]}
        expected_plan={'schemaVersion':'jtcc-reading-plan-v2','defaultProfile':'DELTA_SOURCE_FIRST','skeleton':prefix(old['modes']['skeleton']),
            'delta':{k:{'required':[t['source']['path'],t['deltaPath'],*t['fallbackRequired']],'sourceRequired':True,'otherFragmentsRequired':False} for k,t in coverage['tasks'].items()},
            'expanded':{'file':prefix(old['modes']['file']),'fragments':{k:prefix(v) for k,v in old['modes']['fragments'].items()}},'optionalEvidence':['coverage-map.json','expanded/projection-map.json','expanded/parents/business/manifest.json']}
        reading=core.read(root/'read-plan-v2.json');equal(reading,expected_plan,'DELTA_REQUIRED_CLOSURE_OR_FALLBACK')
        # Display codec only; all coverage and source obligations were independently checked.
        from agent_context.delta_render import render_task,fallback_detail
        for key,t in coverage['tasks'].items():
            equal(core.safe(root,t['deltaPath']).read_bytes().decode('utf-8'),render_task(t,model,contract,business,view),'DELTA_MARKDOWN_MISMATCH')
            if t['fallbackReasons']:equal(core.safe(root,'delta/details/'+key+'.required.md').read_bytes().decode('utf-8'),fallback_detail(t,model,contract,business,evidence,view),'DELTA_FALLBACK_DETAIL_MISMATCH')
        budget=core.read(root/'budget-report.json')
        def stats(paths):
            if len(paths)!=len(set(paths)):raise ValueError('DELTA_REPEATED_REQUIRED_FILE')
            costs={p:core.tokens(core.safe(root,p).read_bytes().decode('utf-8')) for p in paths}
            return {'required':paths,'tokensByFile':costs,'markdownTokens':sum(v for p,v in costs.items() if p.endswith('.md')),'sourceTokens':sum(v for p,v in costs.items() if p.endswith('.java')),'totalTokens':sum(costs.values())}
        delta={k:stats(v['required']) for k,v in reading['delta'].items()};expanded={'file':stats(reading['expanded']['file']['required']),'fragments':{k:stats(v['required']) for k,v in reading['expanded']['fragments'].items()}}
        fragments=[v for k,v in delta.items() if k!='file'];unique=list(dict.fromkeys(p for v in fragments for p in v['required']));soft=manifest['softBudget']
        expected_budget={'tokenizer':'cl100k_base','measurement':'ACTUAL_REQUIRED_TEXTS; NO_API_OR_AGENT_USAGE','skeleton':stats(reading['skeleton']['required']),'delta':delta,'expanded':expanded,
            'deltaAllFragmentsSharedOnce':stats(unique),'deltaFragmentsReloadEveryTimeTokens':sum(v['totalTokens'] for v in fragments),
            'expandedAllFragmentsSharedOnce':stats(list(dict.fromkeys(p for k,v in sorted(reading['expanded']['fragments'].items()) for p in v['required']))),
            'expandedFragmentsReloadEveryTimeTokens':sum(v['totalTokens'] for v in expanded['fragments'].values()),'optionalLookupFiles':{p:core.tokens(core.safe(root,p).read_bytes().decode('utf-8')) for p in reading['optionalEvidence']},
            'fileMarkdownSoftTarget':soft,'softTargetStatus':'MET' if delta['file']['markdownTokens']<=soft else 'EXCEEDED_WITH_REQUIRED_SEMANTICS_RETAINED',
            'overBudgetReasons':[] if delta['file']['markdownTokens']<=soft else ['Conditional business semantics, bindings, policies or required fallback retained'],'agentBenefitMeasured':False}
        equal(budget,expected_budget,'DELTA_ACTUAL_BUDGET_CLOSURE')
        report=core.read(root/'report.json');expected_report={'status':'GENERATED_PENDING_INDEPENDENT_DELTA_VALIDATION','tasks':len(specs),'fileTests':len(coverage['tasks']['file']['testIds']),
            'fileCoverageFacts':len(coverage['tasks']['file']['coverage']),'requiredFallbackTasks':sum(bool(t['fallbackRequired']) for t in coverage['tasks'].values()),'executionStatus':'NOT_EXECUTED','parentD6Unchanged':True,
            'fileMarkdownTokens':delta['file']['markdownTokens'],'fileTotalTokens':delta['file']['totalTokens'],'softTargetStatus':budget['softTargetStatus']}
        equal(report,expected_report,'DELTA_REPORT_MISMATCH')
        if golden:verify_golden(core.read(golden),coverage,model,business,root)
        if hashfile(index/'index/semantic.db')!=view.databaseHash:raise ValueError('DELTA_DATABASE_CHANGED')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','tests':len(model['tests']),'assertions':sum(r['category']=='assertion' for r in coverage['tasks']['file']['coverage']),
            'operations':sum(r['category']=='operation' for r in coverage['tasks']['file']['coverage']),'effects':sum(r['category']=='effect' for r in coverage['tasks']['file']['coverage']),
            'applications':len(coverage['tasks']['file']['applications']),'summaries':len(coverage['tasks']['file']['summaries']),
            'fileMarkdownTokens':delta['file']['markdownTokens'],'fileTotalTokens':delta['file']['totalTokens'],'softTargetStatus':budget['softTargetStatus'],'executionStatus':'NOT_EXECUTED','inputUnchanged':True}


def verify_golden(gold,coverage,model,business,root):
    if gold['sourceHash']!=model['sourceHash']:raise ValueError('DELTA_GOLDEN_SOURCE')
    for case in gold['tasks']:
        task=coverage['tasks']['file' if case['name']=='file' else next(t['fragmentId'] for t in model['tests'] if t['name']==case['name'])]
        signatures=[business['summaries'][s]['signature'] for s in task['summaries']]
        equal(signatures,case['summaries'],'DELTA_GOLDEN_TASK_RELEVANCE')
        text=core.safe(root,task['deltaPath']).read_bytes().decode('utf-8')
        for phrase in case.get('contains',[]):
            if phrase not in text:raise ValueError('DELTA_HUMAN_ORACLE_MISSING: '+phrase)
        for phrase in case.get('excludes',[]):
            if phrase in text:raise ValueError('DELTA_HUMAN_ORACLE_FORBIDDEN: '+phrase)
        for signature,code in case.get('codes',{}).items():
            sid=next(s for s in task['summaries'] if business['summaries'][s]['signature']==signature)
            equal(task['codes'][sid],code,'DELTA_INDEPENDENT_BODY_ORACLE')
