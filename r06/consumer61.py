"""R06.1 public materials. Original R06 candidate collection and D0-D7 are retained."""
import copy,json
from pathlib import Path
from r06.context import save,write,hash_bytes,safe,partition_file,reconstruct_skeleton
from r06.gaps import unified_gaps,reading_summary,initialization_boundaries,discovery_boundaries,unsupported_framework_calls
from r06.lookup import register_facts,strings
from r06.selection import select
from r06.render61 import render_fragment,direct_bindings,render_skeleton

def revision():
    paths=[Path(__file__),*[Path(__file__).with_name(n) for n in ['context.py','gaps.py','lookup.py','selection.py','render61.py','verify61.py','reading62.py']]]
    return hash_bytes(b''.join(p.name.encode()+p.read_bytes() for p in paths))

def augment(project,record):
    """Referenced D1 evidence only; normative source text stays in source resources."""
    doc=copy.deepcopy(record);needed=set(strings(doc));doc['syntax']={};doc['bindings']={}
    for row in project.view.db.execute('SELECT id,file_id,kind,payload FROM nodes'):
        if row['id'] not in needed:continue
        n=json.loads(row['payload']);f=project.files[row['file_id']];loc=n['location']
        doc['syntax'][row['id']]={'nodeId':row['id'],'kind':row['kind'],'sourceAnchor':{'path':f['path'],'sourceHash':f['source_hash'],'environmentId':f['environment_id'],'span':{'start':loc['start'],'end':loc['end'],'unit':'utf16'}}}
    for refs in project.refs.values():
        for r in refs:
            if r['id'] in needed:doc['bindings'][r['id']]=r
    return doc

def generate61(project,out,paths,external=None,max_depth=8,max_nodes=128,semantics=None,task_selection=True):
    out=Path(out).resolve()
    if out.exists() or out.is_relative_to(project.index) or project.index.is_relative_to(out):raise ValueError('OUTPUT_NEW_AND_DISJOINT_REQUIRED')
    tasks=project.catalog(paths,external);out.mkdir(parents=True)
    index={'schemaVersion':'jtcc-r061-context-v1','consumerCodeHash':revision(),'snapshot':project.snapshot,'files':paths,
        'fragments':[],'resources':{},'aliases':{},'skeletonContexts':[],'execution':'NOT_RUN','taskSelection':task_selection,
        'semanticsStatus':'AVAILABLE' if semantics is not None else 'NOT_REQUESTED_SOURCE_CONTEXT_ONLY',
        'environmentBoundaries':{eid:{k:e.get(k) for k in ['completeness','missingDependencies','platformApiStatus']} for eid,e in project.envs.items()}}
    def source_file(fileid,fid):
        f=project.files[fileid];src=project.source(fileid);rel='lookup/source/'+f['path'];dest=safe(out,rel)
        if dest.exists() and dest.read_bytes()!=src.raw:raise ValueError('SOURCE_PATH_ENVIRONMENT_CONTENT_CONFLICT')
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(src.raw)
        return rel,src
    def source_resource(sid,fid):
        s=project.symbols[sid];rel,src=source_file(s['file_id'],fid);sp=project.span(s);a,b=src.byte_span(sp['start'],sp['end']);rid='S'+sid
        r=index['resources'].setdefault(rid,{'kind':'source_member','path':rel,'fileHash':hash_bytes(src.raw),'sourceHash':project.files[s['file_id']]['source_hash'],
            'environmentId':s['environment_id'],'symbolId':sid,'byteSpan':{'start':a,'end':b},'encoding':src.decision['encoding'],'contentHash':hash_bytes(src.raw[a:b]),'fragmentIds':[]})
        if fid not in r['fragmentIds']:r['fragmentIds'].append(fid)
        if rid not in index['aliases'].setdefault(sid,[]):index['aliases'][sid].append(rid)
        return rid
    docs={};specs={};details={}
    for path in paths:
        docs[path]=augment(project,(semantics or {}).get(path,{'contract':{'tests':[],'events':{},'values':{},'symbols':{},'referenceTokens':{}},
            'origins':{'tests':[],'values':{},'references':{}},'assertions':{'assertions':[],'uninterpretedCandidates':[]},'evidenceMap':{'entries':{}},'business':{'summaries':{},'applications':[]}}))
        rel='lookup/facts/'+hash_bytes(path.encode())[:20]+'.json';save(out/rel,docs[path]);specs[path]={'path':rel,'fileHash':hash_bytes((out/rel).read_bytes()),'fragments':{}}
    for task in tasks:
        fid=task['fragmentId'];ctx=project.collect(task,max_depth,max_nodes);doc=docs[task['sourcePath']]
        tests=[t for t in doc['contract']['tests'] if t['symbolId'] in {task['ownerSymbolId'],*task['nestedMembers']}]
        rel,src=source_file(task['fileId'],fid);a,b=src.byte_span(task['span']['start'],task['span']['end']);current='fragment-source:'+fid
        index['resources'][current]={'kind':'source_member','path':rel,'fileHash':hash_bytes(src.raw),'byteSpan':{'start':a,'end':b},'encoding':src.decision['encoding'],'contentHash':hash_bytes(src.raw[a:b]),'fragmentIds':[fid]}
        file_rid='F'+task['fileId'];r=index['resources'].setdefault(file_rid,{'kind':'source_member','path':rel,'fileHash':hash_bytes(src.raw),'byteSpan':{'start':0,'end':len(src.raw)},'encoding':src.decision['encoding'],'contentHash':hash_bytes(src.raw),'fragmentIds':[]});r['fragmentIds'].append(fid)
        if task['ownerSymbolId']:source_resource(task['ownerSymbolId'],fid)
        for item in ctx['items']:item['resourceId']=source_resource(item['symbolId'],fid)
        for gap in ctx['gaps']:
            if gap.get('symbolId') in project.symbols:gap['resourceId']=source_resource(gap['symbolId'],fid)
        for res in ctx.get('resources',[]):
            data=safe(project.index/'source',res['path']).read_bytes()
            if hash_bytes(data)!=res['sha256']:raise ValueError('RESOURCE_CHANGED')
            p=out/'lookup/resources'/res['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);rid='R'+res['sha256'];res['resourceId']=rid
            r=index['resources'].setdefault(rid,{'kind':'resource','path':p.relative_to(out).as_posix(),'fileHash':res['sha256'],'fragmentIds':[]});r['fragmentIds'].append(fid)
        init=initialization_boundaries(project,task,ctx)
        gaps=unified_gaps(ctx,tests,doc['assertions']['uninterpretedCandidates'],init,[*discovery_boundaries(doc,task),*unsupported_framework_calls(project,task,doc)],fid)
        decisions=select(project,task,ctx,tests,doc) if task_selection else [{'symbolId':i['symbolId'],'mode':'FULL','reason':'Candidate-only validation mode','proof':None} for i in ctx['items']]
        reading=reading_summary(gaps);reading['requiredQueries']=sorted(set(reading['requiredQueries'])|{r['resourceId'] for r in ctx.get('resources',[]) if r['display'] is None})
        primary='primary/fragments/'+fid+'.md';analysis='lookup/tasks/'+fid+'.json';reading['provided']=[primary]
        members={i['signature']:i['resourceId'] for i in ctx['items']}
        lookup={'contract':'contract:'+fid,'currentSource':current,'sourceFile':file_rid,'members':members,'gaps':[]}
        source=project.fragment_text(task);header=project.context_header(task);bindings=direct_bindings(project,task)
        title=project.symbols[task['ownerSymbolId']]['declared_signature'] if task['ownerSymbolId'] else task['sourcePath']
        owners={};owner_text={};root_owner=project.symbols[task['ownerSymbolId']]['detail'].get('owner') if task['ownerSymbolId'] else None
        for item in ctx['items']:
            symbol=project.symbols[item['symbolId']];owner=symbol['detail'].get('owner')
            if symbol['file_id']==task['fileId'] and owner==root_owner:continue
            declarations=project.types_by_file_owner.get((symbol['file_id'],owner),[])
            if len(declarations)!=1 or not declarations[0]['detail'].get('header_end'):continue
            declaration=declarations[0];d=declaration['detail'];span={'start':d['start'],'end':d['header_end'],'unit':'utf16'}
            owners[declaration['id']]={'owner':owner,'sourcePath':item['sourcePath'],'span':span,'sourceHash':item['sourceHash']}
            owner_text[(item['sourcePath'],owner)]=project.source(symbol['file_id']).slice_text(span['start'],span['end'])
        text=render_fragment(title,source,header,ctx['items'],decisions,tests,bindings,gaps,ctx.get('resources',[]),reading['requiredQueries'],owner_text);write(out/primary,text)
        detail={'task':task,'sourceResource':current,'contextHeader':header,'items':[{k:v for k,v in i.items() if k!='source'} for i in ctx['items']],
            'sourceGaps':ctx['gaps'],'gaps':gaps,'initialization':init,'selection':decisions,'contractResource':'contract:'+fid,
            'resources':ctx.get('resources',[]),'limits':{'maxDepth':max_depth,'maxNodes':max_nodes},'directBindings':bindings,'ownerDeclarations':owners}
        save(out/analysis,detail);details[fid]=detail
        index['resources']['task:'+fid]={'kind':'task','path':analysis,'fileHash':hash_bytes((out/analysis).read_bytes()),'fragmentIds':[fid]}
        for n,gap in enumerate(gaps):
            rid='gap:'+fid+':'+gap['id'];lookup['gaps'].append(rid)
            index['resources'][rid]={'kind':'gap','path':analysis,'fileHash':hash_bytes((out/analysis).read_bytes()),'pointer':['gaps',n],'fragmentIds':[fid],'identity':gap['id']}
            index['aliases'].setdefault(gap['id'],[]).append(rid)
        reading['optionalQueries']=['contract:'+fid,'task:'+fid,file_rid,*members.values()]
        index['fragments'].append({**task,'primary':primary,'analysis':analysis,'primaryHash':hash_bytes((out/primary).read_bytes()),'status':'WITH_GAPS' if gaps else 'READY','reading':reading,'lookup':lookup,'limits':detail['limits']})
        specs[task['sourcePath']]['fragments'][fid]={'testIds':[t['testId'] for t in tests],'candidates':sorted({i['symbolId'] for i in ctx['items']}|({task['ownerSymbolId']} if task['ownerSymbolId'] else set())),'fileHash':specs[task['sourcePath']]['fileHash']}
    for path,spec in specs.items():register_facts(index,spec['path'],docs[path],spec['fragments'])
    from r06.reading62 import lookup_text
    for task in index['fragments']:
        path=out/task['primary'];text=path.read_bytes().decode('utf-8')
        text=text.replace('- Full sources, contract, events, origins and evidence: this fragment’s [lookup](../../context-index.json).',lookup_text(index,task,details[task['fragmentId']]))
        write(path,text);task['primaryHash']=hash_bytes(path.read_bytes())
    for path in paths:
        f=next(f for f in project.files.values() if f['path']==path and project.envs[f['environment_id']]['sourceSet']=='test');src=project.source(f['id'])
        part=partition_file(f['id'],project.view.material.symbols(f['id']),src);_,skeleton,_=reconstruct_skeleton(src,part)
        roles=[]
        for t in docs[path]['contract']['tests']:roles.append(t['name']+': '+t['framework']['style']+' test declaration; runtime extensions not established.')
        test_members={t['symbolId'] for t in docs[path]['contract']['tests']}
        for sid,symbol in project.symbols.items():
            if symbol['file_id']!=f['id'] or sid in test_members:continue
            detail=symbol['detail'];name=detail.get('name',detail.get('owner','declaration'))
            if symbol['kind']=='field':roles.append(name+': '+('static' if 'static' in detail.get('modifiers',[]) else 'instance')+' field; declared type '+str(detail.get('field_type','UNKNOWN'))+'; initializer '+('present' if detail.get('initializer_start') is not None else 'absent')+'.')
            elif symbol['kind'] in {'constructor','initializer'}:roles.append(str(name)+': '+symbol['kind']+' declaration; effects not executed.')
            elif symbol['kind']=='method':roles.append(str(name)+': source method; framework role '+('unconfirmed' if detail.get('annotations') else 'not asserted')+'.')
        for unit in part['units']:
            if unit.get('sourcePlaceholder'):skeleton=skeleton.replace(unit['sourcePlaceholder'],'/* body/initializer in fragment material */' if unit['kind']=='field' else '{ /* body in fragment material */ }')
        types=[]
        for edge in project.view.material.type_edges(f['id']):
            if edge['status']=='COMPILER_BOUND':
                value=edge['data'];target=value.get('target') or {};types.append(edge['kind']+': '+str(target.get('declaredSignature') or target.get('owner') or value.get('source','bound type')))
            else:types.append(edge['kind']+': binding unconfirmed; retain the source declaration and consult lookup boundaries.')
        rel='primary/skeleton/'+f['id']+'.md';write(out/rel,render_skeleton(path,skeleton,sorted(set(roles)),sorted(set(types))))
        index['skeletonContexts'].append({'sourcePath':path,'fileId':f['id'],'primary':rel})
    save(out/'context-index.json',index)
    counts={}
    for d in details.values():
        for gap in d['gaps']:counts[gap['kind']]=counts.get(gap['kind'],0)+1
    write(out/'README.md','# R06.1 static source context\n\n'+str(len(tasks))+' fragments; '+str(sum(t['status']=='WITH_GAPS' for t in index['fragments']))+' WITH_GAPS.\n\nGap occurrences by kind: '+json.dumps(counts,sort_keys=True)+'. These are occurrences, not independent defect counts.\n\nRead the current fragment primary view, satisfy all requiredQueries, and use scoped lookup for full facts. Unknown effects remain unknown after lookup. No input test or model was executed.\n')
    save(out/'manifest.json',{'artifacts':{p.relative_to(out).as_posix():hash_bytes(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}})
    return index
