"""Canonical fact pointers and task-scoped, self-contained R06.1 queries."""
import json
from collections import defaultdict,deque
from r06.context import load,safe,hash_bytes

TABLES={'event':('contract','events'),'value':('contract','values'),'symbol':('contract','symbols'),
        'reference':('contract','referenceTokens'),'evidence':('evidenceMap','entries'),
        'origin':('origins','values'),'reference_origin':('origins','references'),'business':('business','summaries'),
        'binding':('bindings',),'syntax':('syntax',)}

def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,dict):
        for k,v in value.items():yield k;yield from strings(v)
    elif isinstance(value,list):
        for v in value:yield from strings(v)

def tables(doc):
    result={}
    for kind,path in TABLES.items():
        value=doc
        for key in path:value=value.get(key,{})
        result[kind]=value
    return result

def closure(doc,test_ids,candidates=()):
    """Traverse exact identities in normative tables; no source-name/text matching."""
    selected=[t for t in doc['contract']['tests'] if t['testId'] in test_ids]
    registry=tables(doc);aliases=defaultdict(set)
    for kind,rows in registry.items():
        for key,value in rows.items():
            aliases[key].add((kind,key))
            if kind=='event' and value.get('eventId'):aliases[value['eventId']].add((kind,key))
    roots={'tests':selected,'originTests':[t for t in doc['origins']['tests'] if t['testId'] in test_ids],
           'assertions':[a for a in doc['assertions']['assertions'] if a['testId'] in test_ids],
           'unsupportedAssertions':[a for a in doc['assertions']['uninterpretedCandidates'] if a.get('testId') in test_ids]}
    coverage=doc['assertions'].get('discoveryCoverage',{})
    roots['discoveryBoundaries']=[row for key in ['unresolvedCandidates','unsupportedCandidates'] for row in coverage.get(key,[]) if row.get('symbolId') in candidates]
    events={key for key,v in registry['event'].items() if v['testId'] in test_ids}
    values={key for key,v in registry['value'].items() if v['testId'] in test_ids}
    roots['businessApplications']=[a for a in doc['business']['applications'] if a.get('eventRef') in events]
    todo=deque([*strings(roots),*events,*values,*candidates]);seen=set();result={kind:{} for kind in registry}
    while todo:
        identity=todo.popleft()
        for kind,key in sorted(aliases.get(identity,())):
            if (kind,key) in seen:continue
            value=registry[kind][key]
            if kind in {'event','value','origin'} and value.get('testId') and value['testId'] not in test_ids:raise ValueError('CROSS_TASK_FACT_REFERENCE')
            seen.add((kind,key));result[kind][key]=value;todo.extend(strings(value))
    return {'tests':selected,**{k:v for k,v in roots.items() if k!='tests'},'facts':result,
            'scope':{'testIds':sorted(test_ids),'candidateSymbols':sorted(candidates)},
            'limitations':['STATIC_ONLY_NOT_EXECUTED','DYNAMIC_DISPATCH_AND_EFFECTS_NOT_PROVED']}

def register_facts(index,path,doc,fragment_specs):
    """Facts live once in the audit document; resource entries contain pointers only."""
    filekey=hash_bytes(path.encode())[:16]
    for fid,spec in fragment_specs.items():
        closed=closure(doc,set(spec['testIds']),spec['candidates'])
        rid='contract:'+fid
        index['resources'][rid]={'kind':'fragment_contract','path':path,'fileHash':spec['fileHash'],
            'fragmentIds':[fid],'testIds':spec['testIds'],'candidates':spec['candidates']}
        for kind,rows in closed['facts'].items():
            for key,value in rows.items():
                rid=kind+':'+filekey+':'+key
                r=index['resources'].setdefault(rid,{'kind':kind,'path':path,'fileHash':spec['fileHash'],
                    'pointer':[*TABLES[kind],key],'fragmentIds':[],'identity':key})
                if fid not in r['fragmentIds']:r['fragmentIds'].append(fid)
                aliases=[key,*([value['eventId']] if kind=='event' and value.get('eventId') else [])]
                for alias in aliases:
                    group=index['aliases'].setdefault(alias,[])
                    if rid not in group:group.append(rid)

def query61(out,rid,fragment=None,kind=None,snapshot=None,max_bytes=2000000,_index=None):
    out=__import__('pathlib').Path(out);index=_index if _index is not None else load(out/'context-index.json')
    if snapshot is not None and snapshot!=index['snapshot']:raise ValueError('STALE_QUERY_SNAPSHOT')
    candidates=[rid] if rid in index['resources'] else index.get('aliases',{}).get(rid,[])
    if fragment is not None and fragment not in {t['fragmentId'] for t in index['fragments']}:raise ValueError('UNKNOWN_QUERY_FRAGMENT')
    candidates=[key for key in candidates if (kind is None or index['resources'][key]['kind']==kind) and
                (fragment is None or fragment in index['resources'][key].get('fragmentIds',[]))]
    if not candidates:raise ValueError('UNKNOWN_OR_OUT_OF_SCOPE_RESOURCE')
    if len(candidates)!=1:raise ValueError('AMBIGUOUS_QUERY_USE_KIND_AND_FRAGMENT')
    rid=candidates[0];r=index['resources'][rid];raw=safe(out,r['path']).read_bytes()
    if hash_bytes(raw)!=r['fileHash']:raise ValueError('RESOURCE_HASH')
    if r['kind']=='source_member':
        a,b=r['byteSpan']['start'],r['byteSpan']['end']
        if not 0<=a<b<=len(raw) or hash_bytes(raw[a:b])!=r['contentHash']:raise ValueError('RESOURCE_RANGE')
        content=raw[a:b].decode(r['encoding'],errors='strict')
    elif r['kind']=='resource':
        try:content=raw.decode('utf-8')
        except UnicodeDecodeError:
            import base64
            content={'encoding':'base64','data':base64.b64encode(raw).decode()}
    elif r['kind']=='fragment_contract':content=closure(json.loads(raw),set(r['testIds']),r['candidates'])
    elif 'pointer' in r:
        content=json.loads(raw)
        for part in r['pointer']:
            if isinstance(content,list):
                if not isinstance(part,int) or not 0<=part<len(content):raise ValueError('MISSING_FACT_POINTER')
            elif not isinstance(content,dict) or part not in content:raise ValueError('MISSING_FACT_POINTER')
            content=content[part]
    else:content=json.loads(raw)
    response={'resourceId':rid,'kind':r['kind'],'snapshot':index['snapshot'],'fragmentIds':[fragment] if fragment else r['fragmentIds'],'content':content}
    if len(json.dumps(response,ensure_ascii=False).encode())>max_bytes:raise ValueError('QUERY_TOO_LARGE_REQUEST_EXPLICIT_MAX_BYTES')
    return response
