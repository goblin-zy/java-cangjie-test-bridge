"""Queue closure with typed expansion and explicit incomplete source-body evidence."""
from collections import defaultdict,deque


def adjacency(graph):
    result=defaultdict(list)
    for edge in graph['edges']:
        if edge['required']:result[edge['source']].append(edge)
    return result


def resolve_direct_dependencies(symbol_id,graph):
    return [edge for edge in graph['edges'] if edge['source']==symbol_id]


def resolve_required_closure(root_ids,graph,store,expand_bodies=True):
    cache=getattr(store,'_requiredDependencyCache',None)
    if cache is None or cache[0] is not graph or cache[1]!=len(graph['edges']):
        cache=(graph,len(graph['edges']),adjacency(graph));store._requiredDependencyCache=cache
    links=cache[2];pending=deque(sorted(root_ids));seen=set();missing=[]
    while pending:
        current=pending.popleft()
        if current in seen:continue
        seen.add(current);fact=store.facts.get(current)
        if fact and fact['kind']=='SYMBOL':
            value=fact['value'];file_id=fact['fileId']
            # Business implementation bodies are a documented static boundary,
            # not an invitation to traverse all production calls as test helpers.
            test_source=store.files.get(file_id,{}).get('sourceSet')=='test' or value.get('role') in {'LIFECYCLE_CANDIDATE','TEST','TEST_CANDIDATE'}
            if expand_bodies and test_source and file_id not in store.contexts and value.get('kind') in {'method','constructor','initializer','field'}:missing.append({'kind':'HELPER_REFERENCE_GRAPH_UNAVAILABLE','symbolId':value['id'],'file':value['file']})
            for edge in links[current]:
                if edge['kind'] in {'HAS_REFERENCE','FLOW_FACT','TEST_CONTRACT','BODY_TYPE'} and (not expand_bodies or not test_source):continue
                pending.append(edge['target'])
        else:pending.extend(edge['target'] for edge in links[current])
    return sorted(seen),missing


def resolve_optional_dependencies(root_ids,graph):
    roots=set(root_ids)
    return sorted({e['target'] for e in graph['edges'] if not e['required'] and e['source'] in roots})


def build_support_index(required_ids,graph,store):
    declarations=[]
    for identifier in sorted(required_ids):
        fact=store.facts.get(identifier)
        if fact and fact['kind']=='SYMBOL':
            value=fact['value'];source=value.get('source') or store.files.get(fact['fileId'],{}).get('source')
            declarations.append({'factId':identifier,'symbolId':value['id'],'file':value['file'],'span':value.get('span'),'source':'archive/'+source if source else None})
    return {'declarations':declarations,'boundaries':graph['boundaries']}
