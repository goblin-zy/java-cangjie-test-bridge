"""Typed static dependency graph. No dispatch, target mappings or execution state."""
from collections import defaultdict
from semantic_fact_index import SemanticFactIndex
import jtcc as core


def build_dependency_graph(store):
    index=SemanticFactIndex(store.facts,store.targets);edges=[];seen=set()
    def edge(source,target,kind,evidence,required=True):
        key=(source,target,kind,evidence,required)
        if key in seen:return
        seen.add(key);edges.append({'source':source,'target':target,'kind':kind,'evidence':evidence,'required':required})
    for identifier,fact in store.facts.items():
        kind=fact['kind'];value=fact['value'];owner='symbol:'+fact['owner'] if fact.get('owner') else None
        if kind=='SYMBOL':edge('file:'+fact['fileId'],identifier,'DECLARES',identifier,False)
        elif kind=='REFERENCE':
            if owner:edge(owner,identifier,'HAS_REFERENCE',identifier)
            target=value.get('targetId')
            if target:edge(identifier,target,'CALLS' if value['kind'] in {'method','constructor','method_reference'} else 'READS_OR_VALUE','ref:'+value['id'])
        elif kind=='TYPE':
            target=value.get('data',{}).get('targetId')
            if target:edge(identifier,target,value['kind'],identifier)
            location=value.get('data',{}).get('location',{});start,end=location.get('start'),location.get('end')
            if isinstance(start,int) and isinstance(end,int):
                candidates=[s for s in index.declarations.get(store.files[fact['fileId']]['path'],[]) if isinstance(s['value'].get('span',{}).get('start'),int) and s['value']['span']['start']<=start<=end<=s['value']['span']['end']]
                if candidates:
                    declaration=min(candidates,key=lambda s:s['value']['span']['end']-s['value']['span']['start'])
                    body_local=any(isinstance(body.get('start'),int) and isinstance(body.get('end'),int) and body['start']<=start<=end<=body['end'] for body in [declaration['value'].get('bodySpan') or {},declaration['value'].get('initializerSpan') or {}])
                    edge(declaration['id'],identifier,'BODY_TYPE' if body_local else 'DECLARATION_TYPE',identifier)
        elif kind in {'FLOW','CONTRACT'}:
            if owner:edge(owner,identifier,'TEST_CONTRACT' if kind=='CONTRACT' else 'FLOW_FACT',identifier)
            if kind=='CONTRACT':
                for fixture in value.get('fixtures',[]):
                    sid='symbol:'+fixture['symbolId']
                    if sid in store.facts:edge(identifier,sid,'USES_FIXTURE',identifier)
                for row in value.get('references',[]):
                    rid='ref:'+row['referenceId']
                    if rid in store.facts:edge(identifier,rid,'ASSERTS' if row.get('category')=='ASSERTION' else 'CONTRACT_REFERENCE',identifier)
                for row in value.get('typeEdges',[]):
                    if isinstance(row,str) and row in store.facts:edge(identifier,row,'CONTRACT_TYPE',identifier)
        elif kind=='GAP':
            rid='ref:'+str(value.get('referenceId',''))
            if rid in store.facts:edge(identifier,rid,'EVIDENCE_GAP_REFERENCE',identifier)
    for identifier,target in sorted(store.targets.items()):
        sid=index.source_declaration(target)
        if sid:edge(identifier,sid,'SOURCE_DECLARATION',identifier)
    return {'version':'typed-static-dependencies-v1','nodes':sorted(set(store.facts)|set(store.targets)|{e[k] for e in edges for k in ['source','target']}),
            'edges':sorted(edges,key=lambda e:(e['source'],e['target'],e['kind'],e['evidence'])),
            'boundaries':store.boundaries,'inference':'Only archived static identities; no dynamic effect or resource semantics inferred'}


def detect_dependency_cycles(graph):
    # Iterative Kosaraju avoids Python recursion limits on large projects.
    outgoing=defaultdict(list);incoming=defaultdict(list)
    for edge in graph['edges']:
        if not edge['required']:continue
        outgoing[edge['source']].append(edge['target']);incoming[edge['target']].append(edge['source'])
    visited=set();order=[]
    for node in graph['nodes']:
        if node in visited:continue
        pending=[(node,False)]
        while pending:
            current,done=pending.pop()
            if done:order.append(current);continue
            if current in visited:continue
            visited.add(current);pending.append((current,True));pending.extend((child,False) for child in outgoing[current] if child not in visited)
    visited=set();groups=[]
    for node in reversed(order):
        if node in visited:continue
        pending=[node];group=[];visited.add(node)
        while pending:
            current=pending.pop();group.append(current)
            for child in incoming[current]:
                if child not in visited:visited.add(child);pending.append(child)
        if len(group)>1 or node in outgoing[node]:groups.append(sorted(group))
    return sorted(groups)
