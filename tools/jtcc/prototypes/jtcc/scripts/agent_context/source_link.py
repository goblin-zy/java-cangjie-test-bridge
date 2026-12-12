"""Exact source declaration lookup. This does not authorize a D5 application."""
import json
import jtcc as core

PRIMITIVE={'void':'V','boolean':'Z','byte':'B','short':'S','char':'C','int':'I','long':'J','float':'F','double':'D'}


def declaration_key(view,symbol):
    """Finite descriptor reconstruction from declaration type edges, not caller types."""
    d=symbol['detail'];end=d.get('body_start') or d.get('signature_end') or d['end'];proof=[]
    edges=[]
    for row in view.db.execute("SELECT id,payload FROM type_edges WHERE file_id=? AND kind IN ('PARAM_TYPE','RETURN_TYPE')",(symbol['file_id'],)):
        e=json.loads(row['payload'])
        if d['start']<=e['location']['start']<e['location']['end']<=end:edges.append((row['id'],e))
    def descriptor(syntax,path):
        if syntax in PRIMITIVE:return PRIMITIVE[syntax]
        # Arrays, generic erasure and varargs need a separate proven codec.
        if any(c in syntax for c in '<>[]?') or '...' in syntax:return None
        hits=[(i,e) for i,e in edges if e.get('semanticPath')==path and e['status']=='COMPILER_BOUND' and (e.get('target') or {}).get('kind') in {'CLASS','INTERFACE','ENUM','ANNOTATION_TYPE'}]
        if len(hits)!=1:return None
        i,e=hits[0];owner=e['target'].get('binaryOwner')
        if not owner:return None
        proof.append(i);return 'L'+owner.replace('.','/')+';'
    params=[descriptor(p['type'],['parameter['+str(i)+']','type']) for i,p in enumerate(d.get('parameters',[]))]
    result='V' if symbol['kind']=='constructor' else descriptor(d.get('return_type',''),['return'])
    if None in params or result is None:return None,proof
    name='<init>' if symbol['kind']=='constructor' else d['name']
    return d['owner']+'#'+name+'('+''.join(params)+')'+result,proof


def locate(view,target,caller_environment):
    result={'status':'UNTRUSTED','reason':'SOURCE_ORIGIN_REQUIRED','symbolId':None,'declarationEnvironmentId':None,
        'declarationElementKey':None,'signatureEvidence':[],'sourceAnchor':None}
    origin=target.get('origin',{});decl=origin.get('declaration') or {};caller=view.environments.get(caller_environment)
    if origin.get('kind')!='SOURCE' or not caller:return result
    if target.get('kind') not in {'METHOD','CONSTRUCTOR'}:return result
    found=[]
    for s in view.symbols.values():
        f=view.files[s['file_id']];d=s['detail']
        if s['kind']!=('constructor' if target['kind']=='CONSTRUCTOR' else 'method'):continue
        if f['path']==decl.get('file') and f['source_hash']==decl.get('sourceHash') and d['start']==decl.get('start') and d['end']==decl.get('end') and d.get('owner')==target.get('owner'):found.append(s)
    if not found:return {**result,'status':'MISSING','reason':'SOURCE_DECLARATION_NOT_FOUND'}
    if len(found)!=1:return {**result,'status':'AMBIGUOUS','reason':'SOURCE_DECLARATION_AMBIGUOUS'}
    s=found[0];d=s['detail'];f=view.files[s['file_id']];callee=view.environments[s['environment_id']]
    result.update(symbolId=s['id'],declarationEnvironmentId=s['environment_id'])
    visible=caller['moduleId']==callee['moduleId'] and any(f['path'].startswith(p.rstrip('/')+'/') for p in caller['sourceRoots'])
    if not visible or caller['sourceSet']=='main' and callee['sourceSet']=='test':return {**result,'status':'NOT_VISIBLE','reason':'SOURCE_NOT_VISIBLE'}
    source,_=view.material.source(f);a,b=source.byte_span(d['start'],d['end'])
    anchor={'fileId':f['id'],'path':f['path'],'sourceHash':f['source_hash'],'span':{'start':d['start'],'end':d['end'],'unit':'utf16'},'byteSpan':{'start':a,'end':b}}
    result['sourceAnchor']=anchor
    if decl.get('byteStart')!=a or decl.get('byteEnd')!=b:return {**result,'reason':'SOURCE_BYTE_ANCHOR_CONFLICT'}
    key,proof=declaration_key(view,s);result.update(declarationElementKey=key,signatureEvidence=proof)
    if key is None:return {**result,'reason':'DECLARATION_DESCRIPTOR_UNPROVEN'}
    if key!=target.get('elementKey') or target.get('binaryOwner')!=d['owner']:return {**result,'reason':'DECLARATION_DESCRIPTOR_CONFLICT'}
    return {**result,'status':'EXACT','reason':'EXACT_ANCHOR_HASH_KIND_OWNER_AND_DECLARATION_DESCRIPTOR'}
