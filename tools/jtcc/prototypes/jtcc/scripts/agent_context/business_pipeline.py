"""D5 additive layer over frozen D4. No changes to prior uncertainty or events."""
import os,shutil
from pathlib import Path
import jtcc as core
from semantic_index import uid
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.business_queries import BusinessQueries
from agent_context.method_summarizer import summarize,walk
from agent_context.contract_verify import verify_contract


def assemble(query,contract,parent_id):
    summaries={};evidence={};applications=[];dependencies=[];gaps=[];pending=[];queued=set()
    def enqueue(symbol,depth=0):
        if symbol not in queued:queued.add(symbol);pending.append((symbol,depth))
    for event_id,event in contract['events'].items():
        target=contract['symbols'].get(event['symbolRef'],{}).get('target',{})
        if target.get('origin',{}).get('kind')!='SOURCE' or target.get('kind') not in {'METHOD','CONSTRUCTOR'}:continue
        env=contract['values'][event['originValueId']]['testId'];environment=next(t for t in contract['tests'] if t['testId']==env)
        eid=contract['symbols'][event['symbolRef']]['environmentId'];symbol=query.source_member(target,eid)
        if symbol:
            enqueue(symbol);applications.append({'kind':'EXPLICIT_CALL','eventRef':event_id,'assertionRef':None,'methodSymbol':symbol,
                'receiverValueId':event['receiverValueId'],'argumentValueIds':event['orderedArgumentValueIds'],
                'dispatchStatus':'DECLARED_TARGET_ONLY; OVERRIDES_NOT_EXCLUDED','applicability':'CONDITIONAL_IMPLEMENTATION_FACTS; NOT_EXECUTED'})
        else:gaps.append({'kind':'SOURCE_TARGET_NOT_UNIQUELY_RESOLVED','eventRef':event_id,'target':target})
    for test in contract['tests']:
        for a in test['assertions']:
            if a['comparison']['kind']!='OBJECT_EQUALS' or a['observation']=='EXACT_RUNTIME_CLASS':continue
            expected=contract['values'].get(a['expectedValueId'],{});seen=set()
            while expected.get('kind')=='LOCAL_VERSION' and expected['valueId'] not in seen:
                seen.add(expected['valueId']);expected=contract['values'].get(expected['origin']['definitionValueId'],{})
            target=contract['symbols'].get(expected.get('symbolRef'),{}).get('target',{})
            if expected.get('kind')!='CONSTRUCTOR_RESULT':
                gaps.append({'kind':'EXPECTED_RUNTIME_TYPE_NOT_ESTABLISHED','assertionRef':a['assertionId']});continue
            env=contract['symbols'][expected['symbolRef']]['environmentId']
            constructor=query.source_member(target,env)
            declaration_env=query.members[constructor]['environment_id'] if constructor else None
            matches=[k for k,s in query.members.items() if s['environment_id']==declaration_env and s['declaration_owner']==target.get('owner') and s['detail']['name']=='equals' and [p['type'] for p in s['detail']['parameters']]==['Object']]
            if len(matches)!=1:
                gaps.append({'kind':'EXPECTED_EQUALS_DECLARATION_UNAVAILABLE','assertionRef':a['assertionId']});continue
            symbol=matches[0];enqueue(symbol)
            applications.append({'kind':'EXPECTED_EQUALS','eventRef':None,'assertionRef':a['assertionId'],'methodSymbol':symbol,
                'receiverValueId':a['expectedValueId'],'argumentValueIds':[a['actualValueId']],
                'dispatchStatus':'EXACT_CONSTRUCTED_EXPECTED_TYPE_ON_NORMAL_COMPLETION','applicability':'JUNIT_EXPECTED_TO_ACTUAL_IF_NON_NULL_AND_COMPARE_REACHED; NOT_EXECUTED'})
    while pending:
        symbol,depth=pending.pop(0)
        if depth>5 or len(summaries)>=64:
            gaps.append({'kind':'DEPENDENCY_BUDGET_STOP','methodSymbol':symbol,'depth':depth});continue
        try:summary,proof=summarize(query,symbol)
        except ValueError as error:
            gaps.append({'kind':'MEMBER_SUMMARY_UNAVAILABLE','methodSymbol':symbol,'reason':str(error)});continue
        summaries[symbol]=summary;evidence.update(proof)
        for call in summary['calls']:
            callee=query.source_member(call['target'],summary['environmentId'])
            if callee:
                dependencies.append({'kind':'DELEGATES_OR_CALLS','fromMethod':symbol,'nodeId':call['nodeId'],'toMethod':callee,'condition':'ONLY_IF_THIS_SOURCE_CALL_IS_REACHED'})
                enqueue(callee,depth+1)
        # A final static comparator field with a single bound constructor initializer.
        for node in walk(summary['body']):
            target=node.get('binding',{}).get('target',{})
            if node['op']!='MethodCallExpr' or target.get('owner')!='java.util.Collections' or target.get('name')!='sort' or len(node.get('arguments',[]))!=2:continue
            comparator=node['arguments'][1];binding=comparator.get('binding',{});field=target_field=binding.get('target',{})
            fs=query.view.symbols.get(binding.get('sourceSymbolId'),{})
            if not {'static','final'}<=set(field.get('modifiers',[])) or not fs:continue
            expr=query.query.expression_by_node(fs['node_id'])
            init=query.query.expression_by_node(expr['links'].get('initializerId')) if expr else None
            if not init or init['kind']!='ObjectCreationExpr':continue
            try:constructed=query.binding(init['nodeId'])['target']
            except ValueError:continue
            candidates=[k for k,s in query.members.items() if s['environment_id']==summary['environmentId'] and s['declaration_owner']==constructed.get('owner') and s['detail']['name']=='compare' and len(s['detail']['parameters'])==2]
            if len(candidates)==1:
                callee=candidates[0];dependencies.append({'kind':'SORT_COMPARATOR','fromMethod':symbol,'nodeId':node['nodeId'],'toMethod':callee,
                    'condition':'FINAL_STATIC_FIELD_INITIALIZER; NORMAL_INITIALIZATION','fieldSymbol':fs['id'],'initializerNodeId':init['nodeId']});enqueue(callee,depth+1)
    for app in applications:
        app['summaryRef']=summaries.get(app['methodSymbol'],{}).get('summaryId')
        if not app['summaryRef']:app['applicability']='SUMMARY_UNAVAILABLE; ORIGINAL_UNKNOWN_RETAINED'
    return {'schemaVersion':'jtcc-business-semantics-v1','parentD4ContentId':parent_id,
        'sourceSnapshotId':contract['sourceSnapshotId'],'compilerEvidenceRevision':contract['compilerEvidenceRevision'],
        'executionStatus':'NOT_EXECUTED','originalD4Policy':'BYTE_IDENTICAL; NO_UNKNOWN_OR_BARRIER_REMOVAL',
        'summaries':summaries,'applications':applications,'dependencies':dependencies,'coverageGaps':gaps,
        'newAssertions':[],'newExecutionEvents':[],'globalEffectClosure':'NOT_PROVEN'},evidence


from agent_context.business_preview import preview


def publish_business(index,contract,output,source_links=None):
    index=Path(index).resolve();parent=Path(contract).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,parent]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_contract(index,parent);manifest=core.read(parent/'manifest.json')
    if source_links:
        from agent_context.source_link_verify import verify
        verify(index,parent,source_links)
    with EvidenceView(index) as view:
        query=BusinessQueries(view)
        if source_links:query.sourceLinks=core.read(Path(source_links)/'source-links.json')
        contract_doc=core.read(parent/'contract.json');doc,evidence=assemble(query,contract_doc,manifest['contentId'])
        if source_links:
            doc['schemaVersion']='jtcc-business-semantics-v2';doc['sourceLinkContentId']=core.read(Path(source_links)/'manifest.json')['contentId'];doc['applicationConditions']={}
            by_event={r['eventRef']:r for r in query.sourceLinks['occurrences']}
            for app in doc['applications']:
                if app['eventRef'] not in by_event:continue
                row=by_event[app['eventRef']]
                doc['applicationConditions'][app['eventRef']]={'proofId':row['proofId'],'testId':row['testId'],'regionId':row['regionId'],'executionMode':row['executionMode'],
                    'deferredTriggers':row['deferredTriggers'],'condition':'IF_SOURCE_CALL_IS_REACHED_IN_BODY',
                    'scope':'CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE','executionStatus':'NOT_EXECUTED'}
        core.validate(doc,'business-semantics.schema.json')
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir()
            core.write(stage/'business-semantics.json',doc);core.write(stage/'business-evidence-map.json',evidence)
            core.md(stage/'business.preview.md',preview(doc));shutil.copytree(parent,stage/'contract')
            if source_links:shutil.copytree(source_links,stage/'source-links')
            report={'status':'GENERATED_PENDING_INDEPENDENT_VALIDATION','summaries':len(doc['summaries']),'applications':len(doc['applications']),
                    'dependencies':len(doc['dependencies']),'gaps':len(doc['coverageGaps']),'executionStatus':'NOT_EXECUTED','parentD4Unchanged':True}
            core.write(stage/'report.json',report)
            m={'schemaVersion':'jtcc-business-delivery-v1','parentD4ContentId':manifest['contentId'],'sourceSnapshotId':doc['sourceSnapshotId'],
               'compilerEvidenceRevision':doc['compilerEvidenceRevision'],'inputDatabaseSha256':view.databaseHash,'rulesVersion':'bounded-business-v1',
               'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            m['contentId']=core.digest(m);core.write(stage/'manifest.json',m);os.replace(stage,out)
        if hashfile(index/'index/semantic.db')!=view.databaseHash:raise ValueError('BUSINESS_INPUT_CHANGED')
        return report
