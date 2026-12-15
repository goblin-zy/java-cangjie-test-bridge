"""Independent candidate traversal and rule checks; never invokes the selector/collector."""
import json,tempfile
from collections import Counter,deque
from pathlib import Path
from r06.context import load,safe,hash_bytes,build_semantics
from r06.lookup import query61,strings,TABLES
from r06.selection import Syntax,call_contexts
from r06.gaps import initialization_boundaries,reading_summary,unsupported_framework_calls,stable
from r06.render61 import semantic_text,direct_bindings

def candidate_oracle(project,task,limits):
    root=task['ownerSymbolId'];queue=deque([(root,0)] if root else []);queue.extend((s,0) for s,_ in project.preparation(task))
    seen=set();required=set();budget=[]
    while queue:
        sid,depth=queue.popleft()
        if sid in seen:continue
        if depth>limits['maxDepth']:budget.append({'code':'CONTEXT_DEPTH_LIMIT','symbolId':sid,'resourceId':'S'+sid});continue
        if len(seen)>=limits['maxNodes']:budget.append({'code':'CONTEXT_NODE_LIMIT','symbolId':sid,'resourceId':'S'+sid});continue
        seen.add(sid)
        if sid!=root:required.add(sid)
        s=project.symbols[sid]
        if s['kind'] in {'field','constructor'}:queue.extend((k,depth+1) for k,_ in project.preparation({'ownerSymbolId':sid}))
        for ref in project.refs[sid]:
            if not ref['trusted'] or (ref.get('target') or {}).get('origin',{}).get('kind')!='SOURCE':continue
            target=project.resolve(ref['target'],s['environment_id'])
            if target and project.symbols[target]['kind']!='type':queue.append((target,depth+1))
    return required,seen,budget

def check_choices(project,task,detail,text,tests,doc,enabled):
    items={i['symbolId']:i for i in detail['items']};choices=detail['selection']
    if len(choices)!=len(items) or {c['symbolId'] for c in choices}!=set(items):raise ValueError('SELECTION_COVERAGE')
    sx=Syntax(project);contexts=call_contexts(project,task,{'items':detail['items']},sx)
    for choice in choices:
        sid=choice['symbolId'];s=project.symbols[sid];mode=choice['mode'];proof=choice['proof'] or {}
        if mode=='FULL':
            if project.symbol_source(sid) not in text:raise ValueError('MISSING_REQUIRED_SOURCE')
            continue
        if not enabled or project.envs[s['environment_id']]['sourceSet']!='main':raise ValueError('UNSAFE_SUPPORT_DEFERRAL')
        if mode=='OPTIONAL':
            if s['kind']!='constructor' or sid in contexts or items[sid]['relation']!='DECLARING_TYPE_INITIALIZATION' or proof.get('rule')!='UNINVOKED_CONSTRUCTOR_DECLARATION':raise ValueError('UNSAFE_CONSTRUCTOR_DEFERRAL')
        elif mode=='EXCERPT':
            if not any(a['comparison'].get('expectedExceptionType') for t in tests for a in t['assertions']):raise ValueError('WRONG_ASSERTION_GOAL_FOR_EXCERPT')
            if sid not in doc['business']['summaries'] or not contexts.get(sid):raise ValueError('UNSUPPORTED_GUARD_PROOF')
            body=sx.body(sid);statement=sx.node(s['file_id'],body['statements'][0]) if body and body.get('statements') else {}
            if statement.get('kind')!='IfStmt' or statement.get('elseId') is not None or proof.get('nodeId')!=statement['globalId']:raise ValueError('NOT_LEADING_GUARD')
            params=sx.params(sid);ids={n['nodeId'] for n in params}
            if not sx.pure_condition(s['file_id'],statement['conditionId'],ids):raise ValueError('IMPURE_ENTRY_CONDITION')
            for args in contexts[sid]:
                if len(args)!=len(params) or sx.value(s['file_id'],statement['conditionId'],{p['nodeId']:v for p,v in zip(params,args)})!=('BOOL',True):raise ValueError('GUARD_CONTEXT_NOT_PROVED')
            branch=sx.node(s['file_id'],statement['thenId'])
            if branch.get('kind')=='BlockStmt':
                if len(branch.get('statements',[]))!=1:raise ValueError('GUARD_HAS_PRECEDING_EFFECTS')
                branch=sx.node(s['file_id'],branch['statements'][0])
            if branch.get('kind')!='ThrowStmt':raise ValueError('GUARD_NOT_ABRUPT')
            span={'start':statement['location']['start'],'end':statement['location']['end'],'unit':'utf16'}
            expected=project.source(s['file_id']).slice_text(span['start'],span['end'])
            if proof.get('span')!=span or proof.get('source')!=expected or expected not in text:raise ValueError('GUARD_SOURCE')
            if proof.get('contexts')!=json.loads(json.dumps(sorted([list(v) for v in contexts[sid]],key=str))):raise ValueError('GUARD_CONTEXT_IDENTITY')
        else:raise ValueError('UNKNOWN_SELECTION_MODE')

def closed_oracle(doc,tests,candidates):
    """A separate fixed-point walk over canonical registries for checking query output."""
    tids={t['testId'] for t in tests};registry={}
    for kind,path in TABLES.items():
        node=doc
        for key in path:node=node.get(key,{})
        registry[kind]=node
    roots=[tests,[t for t in doc['origins']['tests'] if t['testId'] in tids],
           [a for a in doc['assertions']['assertions'] if a['testId'] in tids],
           [a for a in doc['assertions']['uninterpretedCandidates'] if a.get('testId') in tids]]
    eventkeys={k for k,v in registry['event'].items() if v['testId'] in tids}
    valuekeys={k for k,v in registry['value'].items() if v['testId'] in tids}
    roots.append([a for a in doc['business']['applications'] if a.get('eventRef') in eventkeys])
    roots.append([r for key in ['unresolvedCandidates','unsupportedCandidates'] for r in doc['assertions'].get('discoveryCoverage',{}).get(key,[]) if r.get('symbolId') in candidates])
    reachable=set(strings(roots))|eventkeys|valuekeys|set(candidates);actual={kind:{} for kind in registry}
    changed=True
    while changed:
        changed=False
        for kind,rows in registry.items():
            for key,value in rows.items():
                if key in actual[kind]:continue
                if key not in reachable and not (kind=='event' and value.get('eventId') in reachable):continue
                if kind in {'event','value','origin'} and value.get('testId') and value['testId'] not in tids:raise ValueError('QUERY_CROSS_TASK_CLOSURE')
                actual[kind][key]=value;reachable.update(strings(value));changed=True
    return actual

def verify61(project,out):
    from r06.consumer61 import revision
    out=Path(out);idx=load(out/'context-index.json');manifest=load(out/'manifest.json')
    if idx['consumerCodeHash']!=revision():raise ValueError('CONSUMER_CODE_VERSION_REGENERATE_FROM_FROZEN_INDEX')
    if idx['snapshot']!=project.snapshot:raise ValueError('SNAPSHOT')
    actualfiles={p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file() and p.name!='manifest.json'}
    if actualfiles!=set(manifest['artifacts']):raise ValueError('MANIFEST_FILE_COVERAGE')
    for rel,h in manifest['artifacts'].items():
        if hash_bytes(safe(out,rel).read_bytes())!=h:raise ValueError('ARTIFACT_HASH:'+rel)
    expected=project.catalog(idx['files']);native={t['fragmentId']:t for t in expected}
    if len(idx['fragments'])!=len(native) or {t['fragmentId'] for t in idx['fragments']}!=set(native):raise ValueError('FRAGMENT_COVERAGE')
    with tempfile.TemporaryDirectory(prefix='jtcc-r061-verify-') as tmp:
        sem=build_semantics(project,idx['files'],tmp) if idx['semanticsStatus']=='AVAILABLE' else None
    checked_docs={};reference_truth={r['id']:r for refs in project.refs.values() for r in refs}
    syntax_ids={r[0] for r in project.view.db.execute('SELECT id FROM nodes')};scopes={}
    def scope(rid,fid):scopes.setdefault(rid,set()).add(fid)
    for row in idx['fragments']:
        fid=row['fragmentId'];task=native[fid];d=load(safe(out,row['analysis']));text=safe(out,row['primary']).read_bytes().decode()
        if hash_bytes(safe(out,row['primary']).read_bytes())!=row['primaryHash']:raise ValueError('PRIMARY_HASH')
        for key in ['sourceHash','span','byteSpan','ownerSymbolId','environmentId','nestedMembers']:
            if task[key]!=row[key] or task[key]!=d['task'][key]:raise ValueError('FRAGMENT_IDENTITY')
        if query61(out,d['sourceResource'],fragment=fid,_index=idx)['content']!=project.fragment_text(task) or project.fragment_text(task) not in text:raise ValueError('FRAGMENT_SOURCE')
        if d['limits']!=row['limits']:raise ValueError('CONTEXT_LIMIT_IDENTITY')
        required,seen,budget=candidate_oracle(project,task,d['limits']);items={i['symbolId']:i for i in d['items']}
        if len(d['items'])!=len(items) or set(items)!=required:raise ValueError('CONTEXT_COVERAGE')
        for sid,item in items.items():
            if query61(out,item['resourceId'],fragment=fid,_index=idx)['content']!=project.symbol_source(sid):raise ValueError('CONTEXT_RESOURCE')
        owner_declarations={};root_owner=project.symbols[task['ownerSymbolId']]['detail'].get('owner') if task['ownerSymbolId'] else None
        for sid,item in items.items():
            symbol=project.symbols[sid];owner=symbol['detail'].get('owner')
            if symbol['file_id']==task['fileId'] and owner==root_owner:continue
            declarations=[s for s in project.symbols.values() if s['kind']=='type' and s['file_id']==symbol['file_id'] and s['detail'].get('owner')==owner]
            if len(declarations)!=1 or not declarations[0]['detail'].get('header_end'):continue
            declaration=declarations[0];dd=declaration['detail'];span={'start':dd['start'],'end':dd['header_end'],'unit':'utf16'}
            owner_declarations[declaration['id']]={'owner':owner,'sourcePath':item['sourcePath'],'span':span,'sourceHash':item['sourceHash']}
            if any(c['symbolId']==sid and c['mode']!='OPTIONAL' for c in d['selection']) and project.source(symbol['file_id']).slice_text(span['start'],span['end']) not in text:raise ValueError('OWNER_DECLARATION_SOURCE')
        if d.get('ownerDeclarations')!=owner_declarations:raise ValueError('OWNER_DECLARATION_IDENTITY')
        source_symbols=required|({task['ownerSymbolId']} if task['ownerSymbolId'] else set())|{g['symbolId'] for g in budget}
        for sid in source_symbols:
            rid='S'+sid;s=project.symbols[sid];f=project.files[s['file_id']];raw=project.source(s['file_id']);span=project.span(s);a,b=raw.byte_span(span['start'],span['end'])
            r=idx['resources'].get(rid,{})
            if r.get('symbolId')!=sid or r.get('environmentId')!=s['environment_id'] or r.get('path')!='lookup/source/'+f['path'] or r.get('sourceHash')!=f['source_hash'] or r.get('fileHash')!=f['source_hash'] or r.get('byteSpan')!={'start':a,'end':b}:raise ValueError('SOURCE_RESOURCE_IDENTITY')
            scope(rid,fid)
        for rid in [d['sourceResource'],'F'+task['fileId'],'task:'+fid,d['contractResource']]:scope(rid,fid)
        for rid in [d['sourceResource'],'F'+task['fileId']]:
            if idx['resources'][rid]['fileHash']!=task['sourceHash'] or idx['resources'][rid]['path']!='lookup/source/'+task['sourcePath']:raise ValueError('CURRENT_FILE_SOURCE_IDENTITY')
        if row['lookup'].get('contract')!=d['contractResource'] or row['lookup'].get('currentSource')!=d['sourceResource'] or row['lookup'].get('members')!={i['signature']:i['resourceId'] for i in d['items']}:raise ValueError('LOOKUP_ROUTE_IDENTITY')
        contract_entry=idx['resources'][d['contractResource']];path=contract_entry['path']
        if path not in checked_docs:
            doc=load(safe(out,path));checked_docs[path]=doc
            if sem is not None and any(doc.get(k)!=v for k,v in sem[task['sourcePath']].items()):raise ValueError('SEMANTIC_PARENT_COVERAGE')
            needed=set(strings({k:v for k,v in doc.items() if k not in {'bindings','syntax'}}))
            if set(doc.get('bindings',{}))!=set(reference_truth)&needed or set(doc.get('syntax',{}))!=syntax_ids&needed:raise ValueError('D1_AUXILIARY_COVERAGE')
            for key,value in doc.get('bindings',{}).items():
                if reference_truth.get(key)!=value:raise ValueError('BINDING_EVIDENCE')
            for key,value in doc.get('syntax',{}).items():
                record=project.view.db.execute('SELECT file_id,kind,start,end FROM nodes WHERE id=?',(key,)).fetchone();f=project.files[record['file_id']] if record else {}
                truth={'nodeId':key,'kind':record['kind'],'sourceAnchor':{'path':f['path'],'sourceHash':f['source_hash'],'environmentId':f['environment_id'],'span':{'start':record['start'],'end':record['end'],'unit':'utf16'}}} if record else None
                if truth!=value:raise ValueError('SYNTAX_EVIDENCE')
        doc=checked_docs[path];tests=[t for t in doc['contract']['tests'] if t['symbolId'] in {task['ownerSymbolId'],*task['nestedMembers']}]
        packet=query61(out,d['contractResource'],fragment=fid,max_bytes=64000000,_index=idx)['content']
        query_symbols=required|({task['ownerSymbolId']} if task['ownerSymbolId'] else set())
        if packet['tests']!=tests or packet['facts']!=closed_oracle(doc,tests,query_symbols):raise ValueError('QUERY_CLOSURE_COVERAGE')
        for kind,records in packet['facts'].items():
            for key,value in records.items():
                matches=[idx['resources'][rid] for rid in idx['aliases'].get(key,[]) if idx['resources'][rid]['kind']==kind and fid in idx['resources'][rid]['fragmentIds']]
                if len(matches)!=1 or matches[0].get('pointer')!=[*TABLES[kind],key] or matches[0]['path']!=path:raise ValueError('QUERY_FACT_IDENTITY')
                rid=kind+':'+hash_bytes(path.encode())[:16]+':'+key
                if rid not in idx['resources'] or rid not in idx['aliases'].get(key,[]):raise ValueError('QUERY_IDENTITY_ALIAS')
                scope(rid,fid)
                if kind=='event' and value.get('eventId') and rid not in idx['aliases'].get(value['eventId'],[]):raise ValueError('RAW_EVENT_ALIAS')
        # Expected origins are assembled from frozen facts, not the producer's gap list.
        source=[]
        if task['ownerSymbolId'] is None:source.append({'code':'WHOLE_FILE_CONTEXT_NOT_ANALYZED'})
        for sid in seen:source.extend(project.edges(sid)[1]);source.extend(project.source_resources(sid)[1])
        source.extend(budget)
        expected_resources={}
        for sid in seen:
            for resource in project.source_resources(sid)[0]:expected_resources[resource['path']]=resource
        if {r['path'] for r in d['resources']}!=set(expected_resources):raise ValueError('RESOURCE_COVERAGE')
        for resource in d['resources']:
            if any(resource.get(k)!=v for k,v in expected_resources[resource['path']].items()):raise ValueError('RESOURCE_SOURCE')
            response=query61(out,resource['resourceId'],fragment=fid,max_bytes=64000000,_index=idx)
            if resource['display'] is not None and (resource['display'] not in text or response['content']!=resource['display']):raise ValueError('RESOURCE_CONTENT')
            scope(resource['resourceId'],fid)
        unique=lambda v:json.dumps(v,sort_keys=True,ensure_ascii=False)
        if {unique(g) for g in source}!={unique(g) for g in d['sourceGaps']}:raise ValueError('SOURCE_GAP_COVERAGE')
        init=initialization_boundaries(project,task,{'items':d['items']})
        if init!=d['initialization']:raise ValueError('INITIALIZATION_ROLE_COVERAGE')
        origins=[('source','source',g) for g in source]
        for t in tests:
            origins.extend((t['testId'],'semantic',g) for g in t.get('coverageGaps',[]))
            origins.extend((t['testId'],'discovery',g) for g in t.get('discoveryBoundaries',[]))
        tids={t['testId'] for t in tests}
        origins.extend((g['testId'],'unsupported_assertion',g) for g in doc['assertions']['uninterpretedCandidates'] if g.get('testId') in tids)
        origins.extend(('preparation','initialization',g) for g in init)
        origins.extend((fid,'unsupported_assertion',g) for g in unsupported_framework_calls(project,task,doc))
        for key in ['unresolvedCandidates','unsupportedCandidates']:
            for row_candidate in doc['assertions'].get('discoveryCoverage',{}).get(key,[]):
                if row_candidate.get('symbolId') in {task['ownerSymbolId'],*task.get('nestedMembers',[])}:
                    origins.append((fid,'discovery',{'code':row_candidate.get('reason','DISCOVERY_UNSUPPORTED'),**row_candidate}))
        if {unique([a,b,c]) for a,b,c in origins}!={unique([g['scope'],g['kind'],g['origin']]) for g in d['gaps']}:raise ValueError('UNIFIED_GAP_COVERAGE')
        for n,g in enumerate(d['gaps']):
            code=g['origin'].get('code') or g['origin'].get('status') or 'UNSUPPORTED_ASSERTION';rid=g['origin'].get('resourceId')
            identity='G'+stable({'scope':g['scope'],'kind':g['kind'],'code':code,'origin':g['origin']})
            if g.get('code')!=code or g.get('id')!=identity or g.get('reason')!=g['origin'].get('reason',code) or g.get('impact')!='Interpretation is bounded; this record does not establish execution or state.' or g.get('queryResource')!=rid or g.get('availability')!=('REQUIRED_QUERY' if rid else 'UNPROVEN') or g.get('blocksSelfContainedClaim') is not True:raise ValueError('GAP_CLASSIFICATION')
            resource_id='gap:'+fid+':'+identity;scope(resource_id,fid)
            resource=idx['resources'].get(resource_id,{})
            if resource.get('pointer')!=['gaps',n] or resource.get('path')!=row['analysis']:raise ValueError('GAP_QUERY_COVERAGE')
        r=reading_summary(d['gaps']);r['requiredQueries']=sorted(set(r['requiredQueries'])|{v['resourceId'] for v in d['resources'] if v['display'] is None})
        if any(row['reading'].get(k)!=v for k,v in r.items()):raise ValueError('READING_GAP_OR_REQUIRED_QUERY_COVERAGE')
        if row['status']!=('WITH_GAPS' if d['gaps'] else 'READY'):raise ValueError('CONTEXT_STATUS')
        for rid in r['requiredQueries']:query61(out,rid,fragment=fid,max_bytes=64000000,_index=idx)
        if d['contextHeader']!=project.context_header(task) or d['contextHeader'] not in text:raise ValueError('DECLARATION_CONTEXT')
        if d['directBindings']!=direct_bindings(project,task):raise ValueError('DIRECT_BINDING_COVERAGE')
        for line in semantic_text(tests,d['directBindings']):
            if line not in text:raise ValueError('SEMANTIC_CONTENT')
        from r06.reading62 import gap_text,reason,entries,route,quote
        for gap in d['gaps']:
            if gap_text(gap) not in text:raise ValueError('PRIMARY_GAP_COVERAGE')
        for item in d['items']:
            if any(c['symbolId']==item['symbolId'] and c['mode']!='OPTIONAL' for c in d['selection']) and reason(item) not in text:raise ValueError('SUPPORT_REASON_COVERAGE')
        for label,lookup in entries(idx,row,d):
            if label+':' not in text or '--lookup '+quote(lookup) not in text:raise ValueError('READING_QUERY_COVERAGE')
            route(out,row['primary'],lookup,max_bytes=64000000,_index=idx)
        check_choices(project,task,d,text,tests,doc,idx['taskSelection'])
    if len(idx['skeletonContexts'])!=len(idx['files']):raise ValueError('SKELETON_FILE_COVERAGE')
    if set(scopes)!=set(idx['resources']):raise ValueError('RESOURCE_CATALOG_COVERAGE')
    for rid,allowed in scopes.items():
        if set(idx['resources'][rid]['fragmentIds'])!=allowed:raise ValueError('RESOURCE_TASK_SCOPE')
    for entry in idx['skeletonContexts']:
        text=safe(out,entry['primary']).read_bytes().decode();fileid=entry['fileId']
        for edge in project.view.material.type_edges(fileid):
            if edge['status']=='COMPILER_BOUND':
                value=edge['data'];target=value.get('target') or {}
                line=edge['kind']+': '+str(target.get('declaredSignature') or target.get('owner') or value.get('source','bound type'))
            else:line=edge['kind']+': binding unconfirmed; retain the source declaration and consult lookup boundaries.'
            if line not in text:raise ValueError('SKELETON_TYPE_BINDING_COVERAGE')
        for doc in checked_docs.values():
            for test in doc['contract']['tests']:
                if project.symbols[test['symbolId']]['file_id']==fileid and test['name']+': '+test['framework']['style']+' test declaration' not in text:raise ValueError('SKELETON_ROLE_COVERAGE')
        for symbol in project.symbols.values():
            if symbol['file_id']!=fileid:continue
            d=symbol['detail']
            # Nested declarations inside an executable fragment belong to that fragment,
            # and correctly disappear with its body from the declaration-only view.
            if any(t['fileId']==fileid and t['kind']!='whole_file' and t['span']['start']<=d['start'] and d['end']<=t['span']['end'] for t in expected):continue
            if symbol['kind']=='type':end=d.get('header_end',d['end'])
            else:end=d.get('body_start') or d.get('initializer_start') or d['end']
            declaration=project.source(fileid).slice_text(d['start'],end)
            if declaration and declaration not in text:raise ValueError('SKELETON_DECLARATION_COVERAGE')
    return {'status':'PASS','fragments':len(native),'scope':'bounded static context, task fact closure, source excerpts and semantic obligations; not runtime equivalence'}
