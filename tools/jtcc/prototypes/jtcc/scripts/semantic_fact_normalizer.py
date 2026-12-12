"""Loss-aware normalization: declaration targets are shared; occurrence identities never are."""
import copy
import jtcc as core

VERSION='semantic-facts-v1'


def intern_target(target,environment_id,targets):
    if target is None:return None
    value=copy.deepcopy(target)
    identifier='T'+core.digest({'version':VERSION,'environment':environment_id,'target':value})[:32]
    record={'id':identifier,'environmentId':environment_id,'value':value}
    if identifier in targets and targets[identifier]!=record:raise ValueError('TARGET_ID_COLLISION')
    targets[identifier]=record;return identifier


def normalize_symbol(raw):
    return copy.deepcopy(raw)


def normalize_reference(raw,environment_id,targets,evidence_ids=()):
    value={k:copy.deepcopy(v) for k,v in raw.items() if k not in {'target','bindingEvidence'}}
    value['targetId']=intern_target(raw.get('target'),environment_id,targets)
    binding=raw.get('bindingEvidence')
    value['bindingProof']={k:copy.deepcopy(v) for k,v in (binding or {}).items() if k!='compilerTarget'} if binding is not None else None
    value['compilerTargetState']='ABSENT' if binding is None or 'compilerTarget' not in binding else 'NULL' if binding['compilerTarget'] is None else 'PRESENT'
    value['evidenceIds']=sorted(evidence_ids)
    return value


def normalize_type_edge(raw,environment_id,targets):
    value=copy.deepcopy(raw);data=value.get('data',{})
    if 'target' in data:data['targetId']=intern_target(data.pop('target'),environment_id,targets)
    return value


def normalize_contract(raw,references=None,type_edges=None):
    value=copy.deepcopy(raw)
    if references is None:return value
    def reference_base(reference):
        target=reference.get('target') or {}
        return {'referenceId':reference['id'],'sourceAnchor':reference.get('sourceAnchor'),'status':reference['status'],'trusted':reference['trusted'],
                'role':reference['role'],'elementKey':target.get('elementKey'),'declaredSignature':target.get('declaredSignature'),
                'inferredType':reference.get('inferredType'),'origin':target.get('origin')}
    normalized=[]
    for row in raw.get('references',[]):
        reference=references.get(row['referenceId'])
        if reference is None:normalized.append({'referenceId':row['referenceId'],'standalone':copy.deepcopy(row)});continue
        base=reference_base(reference)
        overlay={k:copy.deepcopy(v) for k,v in row.items() if k=='referenceId' or k not in base or base[k]!=v}
        omitted=sorted(set(base)-set(row))
        if omitted:overlay['omittedFields']=omitted
        normalized.append(overlay)
    value['references']=normalized;value['referenceCodec']='contract-reference-overlay-v1'
    by_reference={row['referenceId']:row for row in raw.get('references',[])}
    value['calls']=[row['referenceId'] if by_reference.get(row['referenceId'])==row else {'standalone':copy.deepcopy(row)} for row in raw.get('calls',[])]
    by_type={}
    for edge in type_edges or []:by_type.setdefault(core.digest(edge['data']),[]).append('type:'+edge['id'])
    value['typeEdges']=[by_type[core.digest(edge)][0] if len(by_type.get(core.digest(edge),[]))==1 else {'standalone':copy.deepcopy(edge)} for edge in raw.get('typeEdges',[])]
    return value


def restore_reference(value,targets):
    raw={k:copy.deepcopy(v) for k,v in value.items() if k not in {'targetId','bindingProof','evidenceIds','compilerTargetState'}}
    raw['target']=copy.deepcopy(targets[value['targetId']]['value']) if value['targetId'] else None
    raw['bindingEvidence']=copy.deepcopy(value['bindingProof'])
    if raw['bindingEvidence'] is not None:
        if value['compilerTargetState']=='PRESENT':raw['bindingEvidence']['compilerTarget']=copy.deepcopy(raw['target'])
        elif value['compilerTargetState']=='NULL':raw['bindingEvidence']['compilerTarget']=None
    return raw


def restore_contract(value,references,type_edges):
    raw=copy.deepcopy(value)
    if raw.pop('referenceCodec',None) is None:return raw
    restored=[]
    for overlay in raw['references']:
        if 'standalone' in overlay:restored.append(overlay['standalone']);continue
        reference=references[overlay['referenceId']];target=reference.get('target') or {}
        row={'referenceId':reference['id'],'sourceAnchor':reference.get('sourceAnchor'),'status':reference['status'],'trusted':reference['trusted'],
             'role':reference['role'],'elementKey':target.get('elementKey'),'declaredSignature':target.get('declaredSignature'),
             'inferredType':reference.get('inferredType'),'origin':target.get('origin')}
        row.update({k:v for k,v in overlay.items() if k!='omittedFields'})
        for key in overlay.get('omittedFields',[]):row.pop(key,None)
        restored.append(row)
    raw['references']=restored;by_reference={row['referenceId']:row for row in restored}
    raw['calls']=[copy.deepcopy(by_reference[row]) if isinstance(row,str) else row['standalone'] for row in raw['calls']]
    raw['typeEdges']=[copy.deepcopy(type_edges[row]['data']) if isinstance(row,str) else row['standalone'] for row in raw['typeEdges']]
    return raw
