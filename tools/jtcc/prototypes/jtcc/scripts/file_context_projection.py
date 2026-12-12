"""File structure and shared facts, without embedding all method-body observations."""
from dependency_resolver import resolve_required_closure


def inside(span,other):
    return all(isinstance(other.get(k),int) for k in ['start','end']) and span['start']<=other['start']<=other['end']<=span['end']


def collect_file_structure(file_id,store):
    return sorted(key for key in store.fileFacts[file_id] if store.facts[key]['kind'] in {'FILE','SYMBOL','GAP'})


def collect_required_type_facts(file_id,store,units):
    result=[]
    for identifier in sorted(store.fileFacts[file_id]):
        fact=store.facts[identifier]
        if fact['fileId']!=file_id or fact['kind'] not in {'TYPE','REFERENCE'}:continue
        span=fact['value'].get('data',{}).get('location',{}) if fact['kind']=='TYPE' else fact['value'].get('span',{})
        if not any(inside(unit['span'],span) for unit in units):result.append(identifier)
    return sorted(result)


def collect_shared_fixtures(file_id,store):
    return sorted(key for key,fact in store.facts.items() if fact['fileId']==file_id and fact['kind']=='SYMBOL' and fact['value'].get('role')=='LIFECYCLE_CANDIDATE')


def build_file_projection(file_id,store,graph,units):
    roots=collect_file_structure(file_id,store)+collect_required_type_facts(file_id,store,units)
    required,missing=resolve_required_closure(roots,graph,store,expand_bodies=False)
    return {'schemaVersion':'jtcc-reading-projection-v1','kind':'FILE','fileId':file_id,'file':store.files[file_id]['path'],
            'requiredFactIds':required,'sharedFactIds':[],'missingDependencies':missing,
            'status':store.files[file_id]['status'],'source':store.files[file_id]['source']}
