"""Complete original member interval plus local semantic atoms and required closure."""
from file_context_projection import inside
from dependency_resolver import resolve_required_closure


def collect_local_facts(fragment_id,store,unit):
    owner_ids=set(unit.get('nestedMembers',[]))|{unit.get('ownerSymbolId')};file_id=unit['fileId'];span=unit['span'];result=[]
    for identifier in sorted(store.fileFacts[file_id]):
        fact=store.facts[identifier]
        if fact['fileId']!=file_id:continue
        value=fact['value'];kind=fact['kind']
        if kind=='REFERENCE' and inside(span,value['span']):result.append(identifier)
        elif kind=='TYPE' and inside(span,value['data'].get('location',{})):result.append(identifier)
        elif kind in {'FLOW','CONTRACT','SYMBOL'} and fact.get('owner') in owner_ids:result.append(identifier)
        elif kind=='GAP':
            gap_span=value.get('span')
            if gap_span and inside(span,gap_span):result.append(identifier)
            elif value.get('testSymbolId') in owner_ids or value.get('kind') in {'COMPILER_EVIDENCE_UNAVAILABLE','COMPILER_EVIDENCE_INTEGRITY_UNVERIFIED','SOURCE_ONLY_UNVERIFIED_STRUCTURE','COMPILER_DIAGNOSTIC'}:result.append(identifier)
    return sorted(set(result))


def subtract_shared_facts(required,file_projection):
    shared=sorted(set(required)&set(file_projection['requiredFactIds']))
    return sorted(set(required)-set(shared)),shared


def build_fragment_projection(fragment_id,store,graph,unit,file_projection):
    roots=collect_local_facts(fragment_id,store,unit);required,missing=resolve_required_closure(roots,graph,store)
    own,shared=subtract_shared_facts(required,file_projection)
    return {'schemaVersion':'jtcc-reading-projection-v1','kind':'FRAGMENT','fragmentId':fragment_id,'fileId':unit['fileId'],
            'file':store.files[unit['fileId']]['path'],'span':unit['span'],'byteSpan':unit['byteSpan'],
            'requiredFactIds':own,'sharedFactIds':shared,'missingDependencies':missing,'status':'WITH_GAPS' if missing and unit['status']=='AVAILABLE' else unit['status'],'source':unit['source']}
