"""Build normalized atoms from immutable PR-03 file contexts, with exact origin pointers."""
from collections import defaultdict
import copy
from pathlib import Path
import jtcc as core
from semantic_fact_normalizer import VERSION,normalize_symbol,normalize_reference,normalize_type_edge,normalize_contract,restore_reference,restore_contract


class FactStore:
    def __init__(self):
        self.facts={};self.targets={};self.files={};self.fragments={};self.contexts={};self.boundaries=[]
        self.fileFacts=defaultdict(set)

    def add(self,identifier,kind,file_id,value,origin,owner=None):
        fact={'id':identifier,'kind':kind,'fileId':file_id,'owner':owner,'value':value,'origin':origin}
        if identifier in self.facts and self.facts[identifier]!=fact:raise ValueError('FACT_ID_COLLISION: '+identifier)
        self.facts[identifier]=fact;self.fileFacts[file_id].add(identifier);return identifier


def ingest_context(store,context,context_path,evidence=None):
    file_id=context['fileId'];store.contexts[file_id]=context;store.files[file_id]={'path':context['file'],'environmentId':context.get('environmentId'),'context':context_path,'status':context['status']}
    env=context.get('environmentId');links=defaultdict(list)
    store.files[file_id]['source']=context.get('source',{}).get('readable')
    for row in (evidence or {}).get('referenceEvidence',[]):links[row['reference_id']].append(row['id'])
    def add(prefix,key,kind,value,position,owner=None):
        return store.add(prefix+key,kind,file_id,value,{'context':context_path,'pointer':position},owner)
    metadata={k:copy.deepcopy(context.get(k)) for k in ['fileId','file','sourceHash','environmentId','package','imports','source','parserIssues','positionIssues','limits','status']}
    add('file:',file_id,'FILE',metadata,'')
    for i,symbol in enumerate(context['members']):
        value=normalize_symbol(symbol);value['file']=context['file']
        add('symbol:',symbol['id'],'SYMBOL',value,'/members/'+str(i),symbol['id'])
    for i,reference in enumerate(context['references']):
        value=normalize_reference(reference,env,store.targets,links[reference['id']])
        add('ref:',reference['id'],'REFERENCE',value,'/references/'+str(i),reference.get('sourceSymbolId'))
    for i,edge in enumerate(context['typeEdges']):
        add('type:',edge['id'],'TYPE',normalize_type_edge(edge,env,store.targets),'/typeEdges/'+str(i))
    for i,fact in enumerate(context['memberFacts']):add('flow:',fact['id'],'FLOW',copy.deepcopy(fact),'/memberFacts/'+str(i),fact['symbolId'])
    for i,contract in enumerate(context['testContracts']):add('contract:'+file_id+':',contract['testSymbolId'],'CONTRACT',normalize_contract(contract,{r['id']:r for r in context['references']},context['typeEdges']),'/testContracts/'+str(i),contract['testSymbolId'])
    for i,gap in enumerate(context['gaps']):add('gap:'+file_id+':',str(i),'GAP',copy.deepcopy(gap),'/gaps/'+str(i))


def build_fact_store(bundle_path):
    root=Path(bundle_path);store=FactStore()
    environments=core.read(root/'project/environments.json')
    skeleton=core.read(root/'stages/skeleton.json');fragments=core.read(root/'stages/fragments.json')
    for entry in skeleton['files']:
        path=entry['fileContextJson'];context=core.read(root/path)
        evidence=core.read(root/context['compilerEvidence']) if context.get('compilerEvidence') else None
        ingest_context(store,context,path,evidence)
    store.fragments={unit['fragmentId']:unit for unit in fragments['units']}
    # A declaration index is not a complete reference graph.
    selected=set(store.files);all_symbols=core.read(root/'project/source-symbols.json')
    for symbol in all_symbols:
        sid='symbol:'+symbol['id']
        if sid in store.facts:continue
        value=copy.deepcopy(symbol)
        store.add(sid,'SYMBOL',symbol['fileId'],value,{'context':'project/source-symbols.json','sourceId':symbol['id']},symbol['id'])
        store.files.setdefault(symbol['fileId'],{'path':symbol['file'],'source':symbol.get('source'),'status':'DECLARATION_LOCATOR_ONLY'})
    for record in store.files.values():
        matches=[env for env in environments if any(record['path'].startswith(root.rstrip('/')+'/') for root in env.get('sourceRoots',[]))]
        sets={env['sourceSet'] for env in matches};record['sourceSet']=next(iter(sets)) if len(sets)==1 else 'UNKNOWN'
    store.boundaries.append({'kind':'REFERENCE_GRAPH_SCOPE','selectedFileCount':len(selected),'statement':'Unselected source declarations are locators, not complete dependency evidence'})
    verify_fact_integrity(store)
    return store


def verify_fact_integrity(store):
    for file_id,context in store.contexts.items():
        for raw in context['references']:
            restored=restore_reference(store.facts['ref:'+raw['id']]['value'],store.targets)
            # compilerTarget may explicitly be null in older archives.
            if restored!=raw:raise ValueError('REFERENCE_NORMALIZATION_LOSS: '+raw['id'])
        for raw in context['members']:
            value=copy.deepcopy(store.facts['symbol:'+raw['id']]['value']);value.pop('file',None)
            if value!=raw:raise ValueError('SYMBOL_NORMALIZATION_LOSS: '+raw['id'])
        for raw in context['testContracts']:
            restored=restore_contract(store.facts['contract:'+file_id+':'+raw['testSymbolId']]['value'],{r['id']:r for r in context['references']},{'type:'+e['id']:e for e in context['typeEdges']})
            if restored!=raw:raise ValueError('CONTRACT_NORMALIZATION_LOSS: '+raw['testSymbolId'])
    return {'status':'PASS','facts':len(store.facts),'targets':len(store.targets),'files':len(store.contexts)}
