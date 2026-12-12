"""Independent D6 semantic projection/read-closure checker; no producer imports."""
from pathlib import Path
import json
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.business_verify import verify_business
from static_context_model import member_summary
from static_partition import partition_file,reconstruct_skeleton


def equal(a,b,reason):
    if core.digest(a)!=core.digest(b):raise ValueError(reason)


def verify_reading(index,bundle,golden=None):
    root=Path(bundle).resolve();manifest=core.read(root/'manifest.json');model=core.read(root/'projection-map.json')
    equal(manifest['contentId'],core.digest({k:v for k,v in manifest.items() if k!='contentId'}),'READING_MANIFEST_ID')
    for name,sha in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('READING_ARTIFACT_HASH')
    parent=root/'parents/business';verify_business(index,parent)
    business=core.read(parent/'business-semantics.json');contract=core.read(parent/'contract/contract.json');evidence=core.read(parent/'contract/evidence-map.json')
    d5=core.read(parent/'manifest.json');d4=core.read(parent/'contract/manifest.json')
    with EvidenceView(index) as view:
        for key,value in [('parentD4ContentId',d4['contentId']),('parentD5ContentId',d5['contentId']),('sourceSnapshotId',contract['sourceSnapshotId']),('compilerEvidenceRevision',contract['compilerEvidenceRevision'])]:
            equal(model[key],value,'READING_PARENT_IDENTITY');equal(manifest[key],value,'READING_MANIFEST_PARENT')
        if manifest['inputDatabaseSha256']!=view.databaseHash:raise ValueError('READING_INDEX_IDENTITY')
        file=view.files[model['fileId']]
        if file['path']!=manifest['sourceFile']:raise ValueError('READING_SOURCE_SELECTION')
        source,metadata=view.material.source(file);symbols=view.material.symbols(file['id'])
        partition=partition_file(file['id'],symbols,source,'members',metadata.get('positionTrusted',False));_,skeleton,_=reconstruct_skeleton(source,partition)
        members=[member_summary(s,partition['units'],source) for s in symbols]
        for key,value in [('path',file['path']),('sourceHash',file['source_hash']),('environmentId',file['environment_id']),('members',members),('partition',partition),('package',metadata.get('package','')),('imports',[{'name':i['name'],'static':i.get('static',False)} for i in metadata.get('imports',[])])]:equal(model[key],value,'READING_STRUCTURE_OR_MEMBER_COVERAGE')
        if (root/'source.java').read_bytes().decode('utf-8')!=source.text or (root/'source.skeleton.java').read_bytes().decode('utf-8')!=skeleton:raise ValueError('READING_SOURCE_OR_SKELETON_BYTES')
        selected=[t for t in contract['tests'] if view.symbols[t['symbolId']]['file_id']==file['id']]
        selected.sort(key=lambda t:(view.symbols[t['symbolId']]['detail']['start'],t['className'],t['testId']))
        if [t['testId'] for t in model['tests']]!=[t['testId'] for t in selected]:raise ValueError('READING_TEST_COVERAGE')
        expected_map=[];values=contract['values']
        for number,(original,test) in enumerate(zip(selected,model['tests']),1):
            unit=next(u for u in partition['units'] if original['symbolId']==u['ownerSymbolId'] or original['symbolId'] in u['nestedMembers'])
            for k,v in [('label','T'+str(number)),('name',original['name']),('className',original['className']),('symbolId',original['symbolId']),('fragmentId',unit['id']),('framework',original['framework']),('fixtures',original['fixtures']),('discoveryBoundaries',original['discoveryBoundaries'])]:equal(test[k],v,'READING_TEST_CONTEXT')
            ordered=[];regions=[]
            for rid,r in original['regions'].items():
                ids=r['eventSequence'] if r['eventSequence'] is not None else r['eventSet'];keep=[]
                for eid in ids:
                    v=values[contract['events'][eid]['originValueId']]
                    if v['kind'] not in ('LITERAL','CLASS_LITERAL') and not (v['kind']=='LOCAL_VERSION' and v['origin']['operation'] in ('READ','DEFINE') and v['origin']['definitionValueId'] is not None):keep.append(eid);ordered.append(eid)
                regions.append({'regionId':rid,'kind':r['kind'],'status':r['status'],'condition':r['entryCondition'],'ordered':r['eventSequence'] is not None,'operations':keep})
            equal(test['regions'],regions,'READING_REGION_ORDER_OR_CONDITION')
            if set(test['operations'])!=set(ordered):raise ValueError('READING_OPERATION_OCCURRENCE_COVERAGE')
            aliases={contract['events'][eid]['originValueId']:'v'+str(i+1) for i,eid in enumerate(ordered)}
            def term(vid):
                if vid is None:return None
                visited=set()
                while values[vid]['kind']=='LOCAL_VERSION' and values[vid]['origin']['operation'] in ('READ','DEFINE') and values[vid]['origin']['definitionValueId'] is not None:
                    if vid in visited:raise ValueError('READING_ALIAS_CYCLE')
                    visited.add(vid);vid=values[vid]['origin']['definitionValueId']
                v=values[vid]
                if v['literal']:return {'kind':'literal',**v['literal']}
                if v['kind']=='CLASS_LITERAL':return {'kind':'class','syntax':v['classLiteralSyntax']}
                return {'kind':'ref','valueId':vid,'label':aliases[vid]}
            assertions={a['callEventRef']:a for a in original['assertions']}
            for eid in ordered:
                e=contract['events'][eid];v=values[e['originValueId']];a=assertions.get(eid);states=v['invocationState']
                wanted={'eventRef':eid,'valueId':v['valueId'],'label':aliases[v['valueId']],'kind':'ASSERTION' if a else v['kind'],'symbolRef':v['symbolRef'],
                    'receiver':term(e['receiverValueId']),'arguments':[term(i) for i in e['orderedArgumentValueIds']],
                    'assertionId':a['assertionId'] if a else None,'comparison':a['comparison'] if a else None,'roles':{k:term(i) for k,i in a['roleValueIds'].items()} if a else {},
                    'observation':a['observation'] if a else None,'invocationContent':{'receiver':states['receiver']['state']['contentStatus'] if states['receiver'] and states['receiver'].get('state') else None,
                    'arguments':[s['state']['contentStatus'] if s and s.get('state') else None for s in states['arguments']]},'sourceAnchorRef':v['sourceAnchorRef'],'reason':v['origin']['reason'],'status':v['status']}
                wanted.update(originOperation=v['origin']['operation'],version=v['origin']['version'],definition=term(v['origin']['definitionValueId']) if v['origin']['definitionValueId'] else None)
                equal(test['operations'][eid],wanted,'READING_OPERATION_ROLE_LITERAL_STATE_OR_BINDING')
            equal(test['effectIds'],[e['barrierId'] for e in original['effects']],'READING_EFFECT_COVERAGE')
            equal(test['gaps'],[{'index':i,'code':g.get('code','UNKNOWN'),'reason':g.get('reason'),'eventId':g.get('eventId')} for i,g in enumerate(original['coverageGaps'])],'READING_GAP_COVERAGE')
            if set(test)!=set(['testId','label','name','className','symbolId','fragmentId','framework','regions','operations','effectIds','gaps','fixtures','discoveryBoundaries']):raise ValueError('READING_EXTRA_TEST_FACTS')
            files=['fragments/'+unit['id']+'/fragment.read.md','file.read.md']
            for eid in original['retainedEventSet']:
                v=values[contract['events'][eid]['originValueId']];mode='DISPLAY' if eid in ordered else 'INLINE_LITERAL' if v['kind'] in ('LITERAL','CLASS_LITERAL') else 'FOLD_LOCAL_DEFINITION'
                expected_map.extend([{'category':'event','id':eid,'testId':test['testId'],'disposition':mode,'reason':'ONE_BINDING_PER_OCCURRENCE' if mode=='DISPLAY' else 'TYPED_LITERAL_OR_LOCAL_REFERENCE_ONLY','displayFiles':files},
                    {'category':'value','id':v['valueId'],'testId':test['testId'],'disposition':mode,'reason':'SEE_EVENT_MAPPING','displayFiles':files}])
            expected_map.extend({'category':'assertion','id':a['assertionId'],'testId':test['testId'],'disposition':'DISPLAY','displayFiles':files} for a in original['assertions'])
            expected_map.extend({'category':'region','id':rid,'testId':test['testId'],'disposition':'DISPLAY_CONDITION','displayFiles':files} for rid in original['regions'])
            expected_map.extend({'category':'effect','id':e['barrierId'],'testId':test['testId'],'disposition':'GROUPED_AT_EVENTS','eventRef':e['eventRef'],'displayFiles':files} for e in original['effects'])
            expected_map.extend({'category':'d4gap','id':str(i),'testId':test['testId'],'disposition':'GROUPED_WITH_SOURCE_ANCHOR','displayFiles':files} for i,_ in enumerate(original['coverageGaps']))
        tids={t['testId'] for t in selected};aids={a['assertionId'] for t in selected for a in t['assertions']}
        apps=[i for i,a in enumerate(business['applications']) if a['assertionRef'] in aids or a['eventRef'] and contract['events'][a['eventRef']]['testId'] in tids]
        reachable={business['applications'][i]['methodSymbol'] for i in apps if business['applications'][i]['summaryRef']}
        for _ in range(6):reachable|={d['toMethod'] for d in business['dependencies'] if d['fromMethod'] in reachable and d['toMethod'] in business['summaries']}
        summaries=sorted(reachable,key=lambda k:(business['summaries'][k]['signature'],k));deps=[i for i,d in enumerate(business['dependencies']) if d['fromMethod'] in reachable]
        for key,value in [('applications',apps),('summaries',summaries),('dependencies',deps),('businessGapIndices',list(range(len(business['coverageGaps']))))]:equal(model[key],value,'READING_BUSINESS_APPLICATION_DEPENDENCY_OR_GAP')
        for category,ids,disposition in [('application',map(str,apps),'CONDITIONAL_REFERENCE'),('summary',summaries,'SHARED_ONCE'),('dependency',map(str,deps),'CONDITIONAL_REFERENCE'),('d5gap',map(str,range(len(business['coverageGaps']))),'SHARED_BOUNDARY')]:
            expected_map.extend({'category':category,'id':i,'disposition':disposition,'displayFiles':['agent-context.md']} for i in ids)
        expected_map.extend({'category':'member','id':m['id'],'disposition':'STRUCTURE','displayFiles':['skeleton.read.md']} for m in members)
        equal(model['factMap'],expected_map,'READING_PROJECTION_MAP_COVERAGE')
        if model['executionStatus']!='NOT_EXECUTED' or model['schemaVersion']!='jtcc-agent-reading-v1' or model['selectionPolicy']!='ALL_TEST_ASSERTIONS_CALLS_EFFECTS_GAPS; ONLY_TYPED_LITERALS_AND_LOCAL_REFS_FOLDED':raise ValueError('READING_SCOPE_PROMOTION')
        allowed={'fileId','path','sourceHash','environmentId','package','imports','members','partition','schemaVersion','parentD4ContentId','parentD5ContentId','sourceSnapshotId','compilerEvidenceRevision','tests','applications','summaries','dependencies','businessGapIndices','factMap','executionStatus','selectionPolicy'}
        if set(model)!=allowed:raise ValueError('READING_EXTRA_ROOT_FACTS')
        reading=core.read(root/'read-plan.json')
        expected_plan={'schemaVersion':'jtcc-reading-plan-v1','file':model['path'],'sourceRequiredForTranslation':True,'optionalEvidence':['projection-map.json','parents/business/manifest.json'],
            'modes':{'skeleton':{'required':['skeleton.read.md','source.skeleton.java'],'sourceRequired':True},'file':{'required':['agent-context.md','file.read.md','source.java'],'sourceRequired':True},
                'fragments':{u['id']:{'required':['agent-context.md','fragments/'+u['id']+'/fragment.read.md','fragments/'+u['id']+'/source.java'],'sourceRequired':True,'otherFragmentsRequired':False} for u in partition['units']}}}
        equal(reading,expected_plan,'READING_REQUIRED_CLOSURE_OR_SOURCE_POLICY')
        for u in partition['units']:
            equal((root/'fragments'/u['id']/'source.java').read_bytes().decode('utf-8'),source.slice_text(u['span']['start'],u['span']['end']),'READING_FRAGMENT_SOURCE')
        # Model semantics above are independent. Shared codec below checks display consistency only.
        from agent_context.compact_renderer import render_files
        rendered=render_files(model,contract,business,evidence,view)
        for name,text in rendered.items():
            if core.safe(root,name).read_bytes().decode('utf-8')!=text:raise ValueError('READING_MARKDOWN_MISMATCH: '+name)
        report=core.read(root/'report.json');budget=report['budget']
        def stats(paths):
            if len(paths)!=len(set(paths)):raise ValueError('READING_DUPLICATE_COST')
            cost={p:core.tokens(core.safe(root,p).read_bytes().decode('utf-8')) for p in paths}
            return {'required':paths,'tokensByFile':cost,'markdownTokens':sum(v for k,v in cost.items() if k.endswith('.md')),'sourceTokens':sum(v for k,v in cost.items() if k.endswith('.java')),'totalTokens':sum(cost.values())}
        fm={k:stats(v['required']) for k,v in reading['modes']['fragments'].items()};file_cost=stats(reading['modes']['file']['required']);soft=manifest['softBudget']
        expected_budget={'tokenizer':'cl100k_base','scope':'ACTUAL_UNIQUE_REQUIRED_CLOSURES; SOURCE_REPORTED_SEPARATELY','skeleton':stats(reading['modes']['skeleton']['required']),
            'file':file_cost,'fragments':fm,'allFragmentsSharedOnce':stats(list(dict.fromkeys(p for k,v in sorted(reading['modes']['fragments'].items()) for p in v['required']))),
            'allFragmentsReloadingSharedEachTimeTokens':sum(v['totalTokens'] for v in fm.values()),
            'repeatFragmentSharedCached':{k:{'incrementalRequired':[p for p in v['required'] if p!='agent-context.md'],'incrementalTokens':sum(n for p,n in v['tokensByFile'].items() if p!='agent-context.md')} for k,v in fm.items()},
            'fileMarkdownSoftTarget':soft,'softTargetStatus':'MET' if file_cost['markdownTokens']<=soft else 'EXCEEDED_WITH_REQUIRED_SEMANTICS_RETAINED',
            'sourcePlusMarkdownStatus':'MET' if file_cost['totalTokens']<=soft else 'EXCEEDED','overBudgetReasons':[] if file_cost['markdownTokens']<=soft else ['All call occurrences, assertions, conditional summaries, source anchors and unknown effects retained; D7 optimizations deferred'],'agentApiUsageMeasured':False}
        equal(budget,expected_budget,'READING_BUDGET_UNIQUE_CLOSURE_MISMATCH')
        expected_report={'status':'GENERATED_PENDING_INDEPENDENT_READING_ORACLE','tests':len(selected),'assertions':sum(len(t['assertions']) for t in selected),
            'operations':sum(len(t['operations']) for t in model['tests']),'effects':sum(len(t['effects']) for t in selected),'fragments':len(partition['units']),
            'applications':len(apps),'summaries':len(summaries),'executionStatus':'NOT_EXECUTED','budget':budget}
        equal(report,expected_report,'READING_REPORT_MISMATCH')
        if golden:verify_golden(core.read(golden),model,contract,business,root)
        if hashfile(view.root/'index/semantic.db')!=view.databaseHash:raise ValueError('READING_INPUT_CHANGED')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','tests':len(selected),'assertions':expected_report['assertions'],'operations':expected_report['operations'],
            'effects':expected_report['effects'],'applications':len(apps),'executionStatus':'NOT_EXECUTED','inputUnchanged':True,'fileMarkdownTokens':file_cost['markdownTokens'],'fileWithSourceTokens':file_cost['totalTokens'],'softTargetStatus':budget['softTargetStatus']}


def verify_golden(gold,model,contract,business,root):
    if gold['sourceHashes'].get(model['path'])!=model['sourceHash']:raise ValueError('READING_GOLDEN_SOURCE')
    tests={(t['className'],t['name']):t for t in model['tests']}
    if set(tests)!={(t['className'],t['name']) for t in gold['tests']}:raise ValueError('READING_GOLDEN_TEST_SET')
    for expected in gold['tests']:
        t=tests[(expected['className'],expected['name'])];ops={o['valueId']:o for o in t['operations'].values()}
        targets=lambda o:contract['symbols'].get(o['symbolRef'],{}).get('target',{})
        entries=[o for o in ops.values() if targets(o).get('owner')==expected['entryOwner'] and targets(o).get('name')==expected['entryName']]
        if len(entries)!=1:raise ValueError('READING_GOLDEN_ENTRY')
        entry=entries[0]
        def describe(a,stop=False):
            if a is None:return {'unknown':'NO_VALUE'}
            if a['kind']=='literal':return {'literal':a['typedValue'] if a['status']!='PRESERVED_JAVA_TOKEN' else {'javaToken':a['javaToken']},'kind':a['literalKind']}
            if a['kind']=='class':return {'class':a['syntax']}
            if stop and a['valueId']==entry['valueId']:return {'entry':True}
            o=ops[a['valueId']];v=contract['values'][a['valueId']];c=v['historicalConstruction']
            if c:
                by_value={contract['events'][e]['originValueId']:contract['events'][e] for e in t['operations']}
                # Collection elements are already the literal argument terms for supported constructors.
                return {'collection':c['construction'],'mutability':c['mutability'],'elements':[describe(arg,stop) for arg in o['arguments']] if c['elements'] is not None else None}
            new=o['kind']=='CONSTRUCTOR_RESULT';target=targets(o)
            out={'new' if new else 'call':target.get('owner','?')+('' if new else '.'+target.get('name','?')),'arguments':[describe(x,stop) for x in o['arguments']]}
            if not new:out['receiver']=describe(o['receiver'],stop) if o['receiver'] else None
            return out
        args=[{'initialOrigin':describe(a),'contentAtCall':s or 'UNKNOWN'} for a,s in zip(entry['arguments'],entry['invocationContent']['arguments'])]
        equal(args,expected['entryArguments'],'READING_GOLDEN_INPUTS')
        for count in expected.get('callCounts',[]):
            if sum(targets(o).get('owner')==count['owner'] and targets(o).get('name')==count['name'] for o in ops.values())!=count['count']:raise ValueError('READING_GOLDEN_REPEATED_CALLS')
        rows=[{'comparison':o['comparison']['kind'],'observation':o['observation'],'roles':{k:describe(a,True) for k,a in o['roles'].items()}} for r in t['regions'] for e in r['operations'] for o in [t['operations'][e]] if o['kind']=='ASSERTION']
        equal(rows,expected['assertions'],'READING_GOLDEN_ASSERTION_MEANING')
    for path,phrases in gold.get('markdownContains',{}).items():
        text=(root/path).read_bytes().decode('utf-8')
        for phrase in phrases:
            if phrase not in text:raise ValueError('READING_HUMAN_MARKDOWN_ORACLE: '+phrase)
    # Independently count Markdown operation rows and assertion roles, not only renderer equality.
    text=(root/'file.read.md').read_bytes().decode('utf-8')
    for t in model['tests']:
        block=text.split('## '+t['label']+' '+t['className']+'#'+t['name']+'\n',1)[1].split('\n## T',1)[0]
        for o in t['operations'].values():
            needle=o['label']+(': assert ' if o['kind']=='ASSERTION' else ' = ')
            if sum(line.startswith(needle) for line in block.splitlines())!=1:raise ValueError('READING_MARKDOWN_BINDING_OCCURRENCE')
