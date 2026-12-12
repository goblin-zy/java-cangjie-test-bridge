"""Source-first task coverage over verified D6, with task-scoped business closure."""
from semantic_index import uid
from agent_context.delta_summary import encode


def make_tasks(view,model,contract,business,evidence):
    units=model['partition']['units'];all_tests=model['tests'];tasks={}
    specs=[('file',all_tests,None)]+[(u['id'],[t for t in all_tests if t['fragmentId']==u['id']],u) for u in units]
    file=view.files[model['fileId']];source,_=view.material.source(file)
    for key,tests,unit in specs:
        tids={t['testId'] for t in tests};events={e for t in tests for e in next(c['retainedEventSet'] for c in contract['tests'] if c['testId']==t['testId'])}
        aids={o['assertionId'] for t in tests for o in t['operations'].values() if o['assertionId']}
        apps=[i for i,a in enumerate(business['applications']) if a['eventRef'] in events or a['assertionRef'] in aids]
        reached={business['applications'][i]['methodSymbol'] for i in apps if business['applications'][i]['summaryRef']}
        for _ in range(len(business['summaries'])+1):
            expanded=reached|{d['toMethod'] for d in business['dependencies'] if d['fromMethod'] in reached and d['toMethod'] in business['summaries']}
            if expanded==reached:break
            reached=expanded
        summaries=sorted(reached,key=lambda s:(business['summaries'][s]['signature'],s))
        deps=[i for i,d in enumerate(business['dependencies']) if d['fromMethod'] in reached]
        frontier=reached|{business['dependencies'][i]['toMethod'] for i in deps}
        gaps=[i for i,g in enumerate(business['coverageGaps']) if g.get('methodSymbol') in frontier or g.get('eventRef') in events or g.get('assertionRef') in aids or not set(g)&{'methodSymbol','eventRef','assertionRef'}]
        source_path='expanded/source.java' if unit is None else 'expanded/fragments/'+unit['id']+'/source.java'
        span={'start':0,'end':len(source.boundaries)-1,'unit':'utf16'} if unit is None else unit['span']
        start,end=source.byte_span(span['start'],span['end'])
        scope={'path':source_path,'originalPath':file['path'],'sourceHash':file['source_hash'],'span':span,'byteSpan':{'start':start,'end':end}}
        codes={s:encode(business['summaries'][s]) for s in summaries}
        reasons=[]
        if not tests:reasons.append('NO_DIRECT_TEST_CONTRACT; FIXTURE_HELPER_OR_INITIALIZER_NOT_ANALYZED')
        if any(not business['applications'][i]['summaryRef'] for i in apps):reasons.append('APPLICATION_SUMMARY_UNAVAILABLE')
        for t in tests:
            if any(not r['ordered'] or r['kind']=='DEFERRED' for r in t['regions']):reasons.append('PARTIAL_OR_DEFERRED_REGION: '+t['label'])
            if any(o['originOperation']=='ASSIGN' for o in t['operations'].values()):reasons.append('LOCAL_REASSIGNMENT_VERSION_DETAIL: '+t['label'])
            if any(g['code']!='MAY_WRITE_BARRIER' for g in t['gaps']):reasons.append('NON_POLICY_TEST_GAP: '+t['label'])
            if t['fixtures'] or t['discoveryBoundaries']:reasons.append('FIXTURE_OR_DISCOVERY_BOUNDARY: '+t['label'])
        if any(code is None for code in codes.values()):reasons.append('UNSUPPORTED_BUSINESS_BODY')
        policies=[]
        original=[t for t in contract['tests'] if t['testId'] in tids]
        comparisons=sorted({a['comparison']['kind'] for t in original for a in t['assertions']})
        if any(not c.startswith('ASSERTJ_') for c in comparisons):policies.append('JUNIT_COMPARISON')
        if any(c.startswith('ASSERTJ_') for c in comparisons):policies.append('ASSERTJ_COMPARISON')
        if any(a['observation']=='EXACT_RUNTIME_CLASS' for t in original for a in t['assertions']):policies.append('EXACT_CLASS')
        if any(t['effects'] for t in original):policies.append('MAY_WRITE_AND_STATE')
        policies.append('CONDITIONAL_DISPATCH_AND_IDENTITY')
        event_values={contract['events'][e]['originValueId'] for e in events}
        collection_rules=sorted({contract['values'][v]['historicalConstruction']['construction'] for v in event_values if contract['values'][v]['historicalConstruction']})
        bindings=sorted({o['symbolRef'] for t in tests for o in t['operations'].values() if o['symbolRef'] and contract['symbols'][o['symbolRef']]['target'].get('origin',{}).get('kind')=='SOURCE'},key=lambda s:contract['symbols'][s]['target'].get('elementKey',''))
        applied_types={sid:sorted({contract['values'][vid]['type']['type'] for vid in event_values if contract['values'][vid]['symbolRef']==sid and contract['values'][vid]['type'].get('status')=='COMPILER_BOUND' and contract['values'][vid]['type'].get('type')}) for sid in bindings}
        selected_members=[m['id'] for m in model['members'] if unit is None or m['id']==unit['ownerSymbolId'] or m['id'] in unit['nestedMembers']]
        rows=[]
        def row(category,identifier,channel,anchor=None,tid=None,reference=None):
            out={'factKey':uid(category,str(identifier),tid),'category':category,'id':str(identifier),'testId':tid,'channel':channel}
            if anchor:out['sourceProof']={'requiredSource':source_path,'anchor':anchor,'claim':'SYNTAX_OCCURRENCE_ONLY; SEMANTICS_IN_DELTA_OR_POLICY'}
            if reference is not None:out['reference']=reference
            rows.append(out)
        for record in model['factMap']:
            cat=record['category'];rid=record['id'];tid=record.get('testId');anchor=None
            if tid is not None and tid not in tids:continue
            if cat=='application' and int(rid) not in apps or cat=='summary' and rid not in summaries or cat=='dependency' and int(rid) not in deps or cat=='d5gap' and int(rid) not in gaps or cat=='member' and rid not in selected_members:continue
            if cat=='event':anchor=evidence['entries'][contract['events'][rid]['sourceAnchorRef']]['anchor']
            elif cat=='value':anchor=evidence['entries'][contract['values'][rid]['sourceAnchorRef']]['anchor']
            elif cat=='assertion':anchor=evidence['entries'][next(a['sourceAnchorRef'] for t in original for a in t['assertions'] if a['assertionId']==rid)]['anchor']
            if cat in {'event','value','assertion'}:channel='SOURCE_VISIBLE'
            elif cat in {'effect','d4gap'}:channel='GROUPED_POLICY' if cat=='effect' or next(t for t in original if t['testId']==tid)['coverageGaps'][int(rid)].get('code')=='MAY_WRITE_BARRIER' else 'FALLBACK_REQUIRED'
            elif cat=='region':channel='GROUPED_POLICY'
            elif cat=='member':channel='SOURCE_VISIBLE' if unit is None else 'EXPLICIT_DELTA'
            elif cat=='summary':channel='EXPLICIT_DELTA' if codes[rid] is not None else 'FALLBACK_REQUIRED'
            elif cat=='d5gap':channel='GROUPED_POLICY'
            else:channel='EXPLICIT_DELTA'
            if cat=='member' and channel=='SOURCE_VISIBLE':
                m=next(m for m in model['members'] if m['id']==rid);a,b=source.byte_span(m['span']['start'],m['span']['end'])
                anchor={'path':file['path'],'sourceHash':file['source_hash'],'span':m['span'],'byteSpan':{'start':a,'end':b}}
            row(cat,rid,channel,anchor,tid)
        for t in tests:
            for eid,o in t['operations'].items():
                anchor=evidence['entries'][contract['events'][eid]['sourceAnchorRef']]['anchor']
                row('operation',eid,'SOURCE_VISIBLE',anchor,t['testId'])
                row('state',eid,'GROUPED_POLICY',tid=t['testId'],reference='MAY_WRITE_AND_STATE' if 'MAY_WRITE_AND_STATE' in policies else 'CONDITIONAL_DISPATCH_AND_IDENTITY')
            for a in next(t0['assertions'] for t0 in original if t0['testId']==t['testId']):row('assertionSemantics',a['assertionId'],'EXPLICIT_DELTA',tid=t['testId'],reference='ASSERTJ_COMPARISON' if a['comparison']['kind'].startswith('ASSERTJ_') else 'EXACT_CLASS' if a['observation']=='EXACT_RUNTIME_CLASS' else 'JUNIT_COMPARISON')
        for sid in bindings:row('binding',sid,'EXPLICIT_DELTA')
        fallback=['delta/details/'+key+'.required.md'] if reasons else []
        body_sources=[]
        for sid,code in codes.items():
            if code is None:body_sources.append({'methodSymbol':sid,'path':'delta/details/'+key+'-'+sid+'.java','anchor':business['summaries'][sid]['sourceAnchor']})
        fallback.extend(s['path'] for s in body_sources)
        tasks[key]={'taskId':key,'testIds':[t['testId'] for t in tests],'source':scope,'members':selected_members,
            'applications':apps,'summaries':summaries,'dependencies':deps,'businessGaps':gaps,'codes':codes,'bindings':bindings,
            'appliedTypes':applied_types,
            'comparisons':comparisons,'collectionRules':collection_rules,'policies':policies,'coverage':rows,
            'fallbackReasons':reasons,'fallbackRequired':fallback,'bodySources':body_sources,
            'deltaPath':'delta/file.delta.md' if unit is None else 'delta/fragments/'+key+'.delta.md'}
    return tasks
