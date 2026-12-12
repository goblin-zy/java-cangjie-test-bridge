"""D6 thin reading projection. Calls retain occurrence identity; no budget deletion."""
import copy
import jtcc as core
from static_context_model import member_summary
from static_partition import partition_file,reconstruct_skeleton


def select_file(view,contract,path=None):
    anchors=core.read(view.root/'project.json')
    paths={t['sourceAnchorRef'] for t in contract['tests']}
    if path is None:
        ids={view.symbols[t['symbolId']]['file_id'] for t in contract['tests']}
        if len(ids)!=1:raise ValueError('COMPACT_FILE_REQUIRED_FOR_MULTIPLE_SOURCE_FILES')
        return view.files[next(iter(ids))]
    matches=[f for f in view.files.values() if f['path']==path]
    if len(matches)!=1:raise ValueError('COMPACT_SOURCE_FILE_NOT_UNIQUE')
    return matches[0]


def structure(view,file):
    source,meta=view.material.source(file);symbols=view.material.symbols(file['id'])
    partition=partition_file(file['id'],symbols,source,'members',meta.get('positionTrusted',False))
    _,skeleton,_=reconstruct_skeleton(source,partition)
    members=[member_summary(s,partition['units'],source) for s in symbols]
    return {'fileId':file['id'],'path':file['path'],'sourceHash':file['source_hash'],'environmentId':file['environment_id'],
        'package':meta.get('package',''),'imports':[{'name':i['name'],'static':i.get('static',False)} for i in meta.get('imports',[])],
        'members':members,'partition':partition},source,skeleton


def folded(value):return value['kind']=='LOCAL_VERSION' and value['origin']['operation'] in {'READ','DEFINE'} and value['origin']['definitionValueId'] is not None


def project(view,contract,business,file,parents):
    model,source,skeleton=structure(view,file);tests=[];mapping=[]
    selected=[t for t in contract['tests'] if view.symbols[t['symbolId']]['file_id']==file['id']]
    selected.sort(key=lambda t:(view.symbols[t['symbolId']]['detail']['start'],t['className'],t['testId']))
    selected_ids={t['testId'] for t in selected};values=contract['values']
    for number,t in enumerate(selected,1):
        regions=[];operations={};order=[]
        for rid,r in t['regions'].items():
            sequence=r['eventSequence'] if r['eventSequence'] is not None else r['eventSet']
            kept=[]
            for eid in sequence:
                e=contract['events'][eid];v=values[e['originValueId']]
                if v['kind'] not in {'LITERAL','CLASS_LITERAL'} and not folded(v):kept.append(eid);order.append(eid)
            regions.append({'regionId':rid,'kind':r['kind'],'status':r['status'],'condition':r['entryCondition'],'ordered':r['eventSequence'] is not None,'operations':kept})
        labels={values[contract['events'][eid]['originValueId']]['valueId']:'v'+str(i+1) for i,eid in enumerate(order)}
        assertions={a['callEventRef']:a for a in t['assertions']}
        def atom(vid,seen=None):
            if vid is None:return None
            seen=set() if seen is None else seen
            if vid in seen:raise ValueError('COMPACT_ALIAS_CYCLE')
            seen.add(vid);v=values[vid]
            if folded(v):return atom(v['origin']['definitionValueId'],seen)
            if v['literal']:return {'kind':'literal',**copy.deepcopy(v['literal'])}
            if v['kind']=='CLASS_LITERAL':return {'kind':'class','syntax':v['classLiteralSyntax']}
            return {'kind':'ref','valueId':vid,'label':labels[vid]}
        for eid in order:
            e=contract['events'][eid];v=values[e['originValueId']];a=assertions.get(eid)
            operations[eid]={'eventRef':eid,'valueId':v['valueId'],'label':labels[v['valueId']],
                'kind':'ASSERTION' if a else v['kind'],'symbolRef':v['symbolRef'],'receiver':atom(e['receiverValueId']),
                'arguments':[atom(i) for i in e['orderedArgumentValueIds']],
                'assertionId':a['assertionId'] if a else None,'comparison':copy.deepcopy(a['comparison']) if a else None,
                'roles':{k:atom(i) for k,i in a['roleValueIds'].items()} if a else {},'observation':a['observation'] if a else None,
                'invocationContent':{'receiver':v['invocationState']['receiver']['state']['contentStatus'] if v['invocationState']['receiver'] and v['invocationState']['receiver'].get('state') else None,
                    'arguments':[s['state']['contentStatus'] if s and s.get('state') else None for s in v['invocationState']['arguments']]},
                'sourceAnchorRef':v['sourceAnchorRef'],'reason':v['origin']['reason'],'status':v['status']}
            operations[eid].update(originOperation=v['origin']['operation'],version=v['origin']['version'],definition=atom(v['origin']['definitionValueId']) if v['origin']['definitionValueId'] else None)
        unit=next((u for u in model['partition']['units'] if t['symbolId']==u['ownerSymbolId'] or t['symbolId'] in u['nestedMembers']),None)
        if unit is None:raise ValueError('COMPACT_TEST_WITHOUT_SOURCE_UNIT')
        record={'testId':t['testId'],'label':'T'+str(number),'name':t['name'],'className':t['className'],'symbolId':t['symbolId'],
            'fragmentId':unit['id'],'framework':copy.deepcopy(t['framework']),'regions':regions,'operations':operations,
            'effectIds':[e['barrierId'] for e in t['effects']],
            'gaps':[{'index':i,'code':g.get('code','UNKNOWN'),'reason':g.get('reason'),'eventId':g.get('eventId')} for i,g in enumerate(t['coverageGaps'])],
            'fixtures':copy.deepcopy(t['fixtures']),'discoveryBoundaries':copy.deepcopy(t['discoveryBoundaries'])}
        tests.append(record)
        target='fragments/'+unit['id']+'/fragment.read.md'
        for eid in t['retainedEventSet']:
            e=contract['events'][eid];v=values[e['originValueId']]
            mode='DISPLAY' if eid in operations else 'INLINE_LITERAL' if v['kind'] in {'LITERAL','CLASS_LITERAL'} else 'FOLD_LOCAL_DEFINITION'
            mapping.append({'category':'event','id':eid,'testId':t['testId'],'disposition':mode,'reason':'ONE_BINDING_PER_OCCURRENCE' if mode=='DISPLAY' else 'TYPED_LITERAL_OR_LOCAL_REFERENCE_ONLY','displayFiles':[target,'file.read.md']})
            mapping.append({'category':'value','id':v['valueId'],'testId':t['testId'],'disposition':mode,'reason':'SEE_EVENT_MAPPING','displayFiles':[target,'file.read.md']})
        for a in t['assertions']:mapping.append({'category':'assertion','id':a['assertionId'],'testId':t['testId'],'disposition':'DISPLAY','displayFiles':[target,'file.read.md']})
        for r in t['regions']:mapping.append({'category':'region','id':r,'testId':t['testId'],'disposition':'DISPLAY_CONDITION','displayFiles':[target,'file.read.md']})
        for e in t['effects']:mapping.append({'category':'effect','id':e['barrierId'],'testId':t['testId'],'disposition':'GROUPED_AT_EVENTS','eventRef':e['eventRef'],'displayFiles':[target,'file.read.md']})
        for i,g in enumerate(t['coverageGaps']):mapping.append({'category':'d4gap','id':str(i),'testId':t['testId'],'disposition':'GROUPED_WITH_SOURCE_ANCHOR','displayFiles':[target,'file.read.md']})
    applications=[i for i,a in enumerate(business['applications']) if (a['eventRef'] and contract['events'][a['eventRef']]['testId'] in selected_ids) or a['assertionRef'] in {a['assertionId'] for t in selected for a in t['assertions']}]
    reached={business['applications'][i]['methodSymbol'] for i in applications if business['applications'][i]['summaryRef']}
    for _ in range(6):
        reached.update(d['toMethod'] for d in business['dependencies'] if d['fromMethod'] in reached and d['toMethod'] in business['summaries'])
    summaries=sorted(reached,key=lambda s:(business['summaries'][s]['signature'],s));deps=[i for i,d in enumerate(business['dependencies']) if d['fromMethod'] in reached]
    for i in applications:mapping.append({'category':'application','id':str(i),'disposition':'CONDITIONAL_REFERENCE','displayFiles':['agent-context.md']})
    for s in summaries:mapping.append({'category':'summary','id':s,'disposition':'SHARED_ONCE','displayFiles':['agent-context.md']})
    for i in deps:mapping.append({'category':'dependency','id':str(i),'disposition':'CONDITIONAL_REFERENCE','displayFiles':['agent-context.md']})
    for i,g in enumerate(business['coverageGaps']):mapping.append({'category':'d5gap','id':str(i),'disposition':'SHARED_BOUNDARY','displayFiles':['agent-context.md']})
    for m in model['members']:mapping.append({'category':'member','id':m['id'],'disposition':'STRUCTURE','displayFiles':['skeleton.read.md']})
    model.update(schemaVersion='jtcc-agent-reading-v1',parentD4ContentId=parents[0],parentD5ContentId=parents[1],
        sourceSnapshotId=contract['sourceSnapshotId'],compilerEvidenceRevision=contract['compilerEvidenceRevision'],
        tests=tests,applications=applications,summaries=summaries,dependencies=deps,businessGapIndices=list(range(len(business['coverageGaps']))),
        factMap=mapping,executionStatus='NOT_EXECUTED',selectionPolicy='ALL_TEST_ASSERTIONS_CALLS_EFFECTS_GAPS; ONLY_TYPED_LITERALS_AND_LOCAL_REFS_FOLDED')
    return model,source,skeleton
