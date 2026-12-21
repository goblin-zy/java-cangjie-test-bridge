"""Cangjie 1.2 syntax extraction, conservative direct candidates and scoped queries."""
import argparse,hashlib,json,subprocess,tempfile,sys
import shutil
from pathlib import Path
from .decoder import decode_dump,spelling,token_value

HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(Path(p).read_bytes())
def save(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode())
def safe(root,rel):
    p=(Path(root)/rel).resolve()
    if not p.is_relative_to(Path(root).resolve()) or Path(rel).is_absolute():raise ValueError('UNSAFE_RESOURCE_PATH')
    return p
def run(args):
    p=subprocess.run(list(map(str,args)),capture_output=True,timeout=120)
    if p.returncode:raise ValueError('PARSER_FAILED: '+p.stderr.decode(errors='replace'))
    return p.stdout
def walk(n,path=()):
    yield n,list(path)
    for i,c in enumerate(n.children):yield from walk(c,(*path,i))
def at(root,path):
    for i in path:root=root.children[i]
    return root

def offset(raw,line,column):
    """SDK 1.2 profile: one-based UTF-8 byte columns, including tabs as one byte."""
    lines=raw.splitlines(keepends=True)
    if not 1<=line<=len(lines) or not 1<=column<=len(lines[line-1])+1:raise ValueError('BAD_SDK_POSITION')
    p=sum(map(len,lines[:line-1]))+column-1
    raw[:p].decode('utf-8') # reject coordinates inside a codepoint
    return p

def parse(raw,dump,path):
    full,records=dump.split('CJCTX_MEMBERS\n',1)
    program=decode_dump(full.split('CJCTX_PROGRAM\n',1)[1]);package=spelling(program.first('packageHeader')).replace('package ','').strip()
    if package in ('public default','default'):package=''
    result=[];gaps=[]
    for block in records.split('CJCTX_MEMBER|')[1:]:
        owner,block=block.split('\n',1);tokens,ast=block.split('CJCTX_AST\n',1);ast=ast.split('\nCJCTX_END',1)[0]
        root=decode_dump(ast);node=root.children[0];name=token_value(node.first('identifier'))
        if not name:name=node.kind
        params=[{'name':token_value(p.first('identifier')),'type':spelling(p.first('paramType')),'syntax':spelling(p)} for p in node.children_named('funcParams')]
        signature=name+'('+','.join(p['type'] for p in params)+')' if node.kind in {'FuncDecl','PrimaryCtorDecl'} else name
        groups={};bridge_gaps=[]
        for row in tokens.splitlines():
            if row.startswith('CJCTX_ISSUE|'):
                bridge_gaps.append(row.split('|',1)[1]);continue
            if not row.startswith('CJCTX_TOKEN|'):raise ValueError('BAD_BRIDGE_RECORD')
            _,label,line,col,kind,value=row.split('|',5);value=bytes(int(x) for x in value.split(',') if x)
            if not value.strip() or int(line)==0:continue
            groups.setdefault(label,[]).append((offset(raw,int(line),int(col)),value,kind))
        def bounds(label):
            positions=groups.get(label,[])
            if not positions:return None
            first=min(positions);last=max(positions)
            # Do not invent string literal endpoints from decoded token values.
            if raw[first[0]:].startswith(first[1]) and raw[last[0]:].startswith(last[1]):return {'start':first[0],'end':last[0]+len(last[1])}
            return None
        def original(label):
            b=bounds(label)
            return raw[b['start']:b['end']].decode('utf-8') if b else None
        span=bounds('declaration');body=bounds('body')
        for i,p in enumerate(params):
            p['type']=original('type'+str(i)) or p['type']
            p['syntax']=original('param'+str(i)) or p['syntax']
        signature=name+'('+','.join(p['type'] for p in params)+')' if node.kind in {'FuncDecl','PrimaryCtorDecl'} else name
        owner=(package+owner).strip('.');identity={'file':path,'owner':owner,'kind':node.kind,'signature':signature,'span':span}
        mid='M'+sha(json.dumps(identity,sort_keys=True).encode())[:24]
        facts=[];refs=[];callee_paths=set()
        for n,nodepath in walk(node):
            if node.kind in {'ClassDecl','StructDecl','InterfaceDecl','EnumDecl','ExtendDecl'}:continue
            if n.kind in {'CallExpr','RefExpr','MemberAccess'}:
                callee=(n.first('callFunc') or n.first('baseFunc') or n.first('callee')) if n.kind=='CallExpr' else n
                if n.kind=='CallExpr' and callee is not None:callee_paths.add(tuple(nodepath+[n.children.index(callee)]))
                if tuple(nodepath) in callee_paths:continue
                identifier=token_value(callee.first('identifier') or callee.first('field')) if callee else ''
                local=n.kind=='RefExpr' and identifier in {p['name'] for p in params}
                refs.append({'nodePath':nodepath,'expression':spelling(callee),'identifier':identifier,
                             'kind':'call' if n.kind=='CallExpr' else 'field','status':'LEXICAL_PARAMETER' if local else 'SYNTAX_ONLY','candidates':[],
                             'argumentCount':len(n.children_named('arguments')) if n.kind=='CallExpr' else None, 'receiver':spelling(callee.first('baseExpr')) if callee else '', 'evidence':'MEMBER_AST_NODE_PATH'})
            if n.kind in {'IfExpr','ReturnExpr','ThrowExpr','AssignExpr','VarDecl'}:
                expr=n.first('condition') if n.kind=='IfExpr' else n.first('expr')
                facts.append({'kind':n.kind,'nodePath':nodepath,'expression':spelling(expr or n),'representation':'AST_TOKEN_SPELLING',
                              'evidence':'raw AST node path within exact declaration; expression byte range not exported','boundTarget':None})
        if span is None:gaps.append({'member':mid,'code':'PRECISE_DECLARATION_RANGE_UNAVAILABLE','fileQuery':path})
        result.append({'id':mid,**identity,'name':name,'parameters':params,'returnType':spelling(node.first('declType') or node.first('returnType')),
                       'modifiers':[spelling(c) for c in node.children_named('modifiers')],'references':refs,'facts':facts,
                       'ast':ast,'sourceHash':sha(raw),'binding':'SYNTAX_ONLY','genericSyntax':spelling(node.first('genericParam'))})
        result[-1]['returnType']=original('return') or result[-1]['returnType']
        result[-1]['bodySpan']=body
        result[-1]['originalHeader']=raw[span['start']:body['start']].decode('utf-8') if span and body else None
        result[-1]['declaredType']=spelling(node.first('declType')) if node.kind in {'VarDecl','PropDecl'} else None
        result[-1]['discoveryGaps']=sorted({n.kind for n,_ in walk(node) if n.kind.startswith('MacroExpand') or n.kind in {'EnumDecl','ExtendDecl','PrimaryCtorDecl'}})
        result[-1]['discoveryGaps']+=bridge_gaps
    return result,gaps,program

def index(project,out,cjc,files=None,dependencies=(),c03=None):
    project=Path(project).resolve();out=Path(out).resolve()
    if out.exists() or out.is_relative_to(project):raise ValueError('NEW_EXTERNAL_OUTPUT_REQUIRED')
    files=files or sorted(p.relative_to(project).as_posix() for p in (project/'src').rglob('*.cj') if not p.name.endswith('_test.cj'))
    if not files:raise ValueError('NO_BUSINESS_SOURCE_FILES')
    configs={p.relative_to(project).as_posix():sha(p.read_bytes()) for pattern in ('cjpm*.toml','cjpm*.lock') for p in project.glob(pattern)}
    config={'files':files,'projectConfig':configs,'dependencies':{str(Path(p).resolve()):sha(Path(p).read_bytes()) for p in dependencies},'c03Hash':sha(Path(c03).read_bytes()) if c03 else None}
    version=run([cjc,'--version']).decode();manifest={};members={};gaps=[]
    if '1.2.0' not in version:raise ValueError('UNVERIFIED_SDK_PROFILE_REQUIRES_1_2_0')
    # All publication remains staged until extraction succeeds.
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cjctx-') as tmp:
        stage=Path(tmp)
        if not str(stage).isascii():raise ValueError('ASCII_TEMP_DIRECTORY_REQUIRED_SET_TMP')
        adapter=stage/'adapter.cj';adapter.write_bytes((HERE/'adapter.cj').read_bytes())
        exe=stage/'adapter.exe';run([cjc,adapter,'-o',exe])
        for rel in files:
            raw=safe(project,rel).read_bytes();raw.decode('utf-8');manifest[rel]=sha(raw)
            transport=stage/'input.cj';transport.write_bytes(raw)
            result=run([exe,transport]);text=result.decode('utf-8').replace('\r\n','\n')
            decls,issues,_=parse(raw,text,rel);gaps+=issues
            for d in decls:members[d['id']]=d
            dest=safe(stage/'source',rel);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            (stage/('raw-'+sha(rel.encode())[:16]+'.ast')).write_bytes(result)
        for d in members.values():
            for ref in d['references']:
                # Candidate enumeration only. Unique names are NEVER binding evidence.
                ref['candidates']=[] if ref['status']=='LEXICAL_PARAMETER' else [m['id'] for m in members.values() if (m['name']==ref['identifier'] and m['kind'] in ({'FuncDecl'} if ref['kind']=='call' else {'VarDecl','PropDecl'})) or (ref['kind']=='call' and m['name']=='init' and m['owner'].split('.')[-1]==ref['identifier'])]
                ref['reason']='Syntax-name candidates only; receiver/type/overload/dynamic dispatch not resolved.'
        fingerprint={'sources':manifest,'config':config,'sdk':version,'compilerHash':sha(Path(cjc).read_bytes()),'adapterHash':sha((HERE/'adapter.cj').read_bytes()),'readerHash':sha(Path(__file__).read_bytes()),'decoderHash':sha((HERE/'decoder.py').read_bytes()),'consumerHashes':{p.name:sha(p.read_bytes()) for p in HERE.glob('*.py')}}
        doc={'schema':'cj-context-index-v1','snapshot':sha(json.dumps(fingerprint,sort_keys=True).encode()),'profile':'SDK1.2-UTF8_BYTE_COLUMN_1_BASED','fingerprint':fingerprint,'members':members,'gaps':gaps,'execution':'NOT_RUN','factsHash':sha(json.dumps([members,gaps],sort_keys=True).encode())}
        save(stage/'index.json',doc)
        # Executable is not part of the portable resource index.
        exe.unlink();transport.unlink();adapter.unlink()
        for artifact in stage.glob('*.cjo'):artifact.unlink()
        shutil.copytree(stage,out)
    return {'status':'PASS_SYNTAX_INDEX','snapshot':doc['snapshot'],'members':len(members),'gaps':len(gaps)}

def check_sources(root,doc,independent=None):
    if sha(json.dumps(doc['fingerprint'],sort_keys=True).encode())!=doc['snapshot']:raise ValueError('INDEX_SNAPSHOT_HASH')
    if sha(json.dumps([doc['members'],doc['gaps']],sort_keys=True).encode())!=doc['factsHash']:raise ValueError('INDEX_FACTS_HASH')
    for rel,h in doc['fingerprint']['sources'].items():
        raw=safe(Path(root)/'source',rel).read_bytes()
        if sha(raw)!=h:raise ValueError('SOURCE_HASH')
        if independent is not None and safe(independent,rel).read_bytes()!=raw:raise ValueError('INDEPENDENT_SOURCE_MISMATCH')

def member(doc,key):
    if key in doc['members']:return doc['members'][key]
    found=[m for m in doc['members'].values() if m['signature']==key or m['name']==key]
    if len(found)>1:raise ValueError('AMBIGUOUS_MEMBER: '+','.join(m['id'] for m in found))
    raise ValueError('EXACT_MEMBER_ID_REQUIRED')

def source(root,doc,mid):
    m=member(doc,mid);raw=safe(Path(root)/'source',m['file']).read_bytes()
    if sha(raw)!=m['sourceHash']:raise ValueError('SOURCE_HASH')
    if m['span'] is None:raise ValueError('DECLARATION_RANGE_UNAVAILABLE_USE_FILE')
    a,b=m['span']['start'],m['span']['end']
    if not 0<=a<b<=len(raw):raise ValueError('RESOURCE_RANGE')
    return raw[a:b].decode('utf-8')

def validate_call(binding):
    supported={('method','METHOD_CALL','METHOD'),('constructor','CONSTRUCTOR_CALL','CONSTRUCTOR')}
    triple=(binding.get('kind'),binding.get('role'),binding.get('target',{}).get('kind'))
    evidence=binding.get('bindingEvidence',{})
    if (triple not in supported or evidence.get('compilerStatus')!='COMPILER_BOUND' or binding.get('trusted') is not True
        or evidence.get('compilerTarget',{}).get('kind')!=binding.get('target',{}).get('kind')
        or evidence.get('compilerTarget',{}).get('elementKey')!=binding.get('target',{}).get('elementKey')):
        raise ValueError('JAVA_CALL_KIND_OR_EVIDENCE_REQUIRED')

def validate_mapping(mapping,java_bundle,task):
    """Read frozen Java evidence without importing or changing Java analysis code."""
    if not isinstance(mapping.get('parameterAdaptation'),str) or not mapping['parameterAdaptation'].strip():raise ValueError('PARAMETER_ADAPTATION_REQUIRED')
    if not java_bundle:raise ValueError('JAVA_BUNDLE_REQUIRED_FOR_MAPPING')
    root=Path(java_bundle);index=load(root/'context-index.json')
    if mapping['javaSnapshot']!=index['snapshot'] or mapping['javaTask']!=task:raise ValueError('JAVA_MAPPING_SNAPSHOT_OR_TASK')
    fragments=[f for f in index['fragments'] if f['fragmentId']==task]
    if len(fragments)!=1:raise ValueError('JAVA_TASK_NOT_FOUND')
    fragment=fragments[0];resource=index['resources']['contract:'+task]
    raw=safe(root,resource['path']).read_bytes()
    if sha(raw)!=resource['fileHash']:raise ValueError('JAVA_FACTS_HASH')
    facts=json.loads(raw);binding=facts['bindings'][mapping['javaBindingId']]
    validate_call(binding)
    a,b=fragment['byteSpan']['start'],fragment['byteSpan']['end'];span=binding['byteSpan']
    if (binding.get('trusted') is not True or binding['target']['elementKey']!=mapping['javaElementKey']
        or binding['sourceSymbolId']!=fragment['ownerSymbolId'] or not a<=span['start']<span['end']<=b):raise ValueError('JAVA_BUSINESS_BINDING_UNCONFIRMED')
    source_raw=safe(root/'lookup/source',fragment['sourcePath']).read_bytes()
    if sha(source_raw)!=fragment['sourceHash']:raise ValueError('JAVA_SOURCE_HASH')
    origin=binding['target']['origin']
    if origin['kind']!='SOURCE':raise ValueError('JAVA_SOURCE_TARGET_REQUIRED')
    decl=origin['declaration'];business=safe(root/'lookup/source',decl['file']).read_bytes()
    if sha(business)!=decl['sourceHash']:raise ValueError('JAVA_BUSINESS_SOURCE_HASH')
    return {'validation':'TRUSTED_JAVA_CALL_AND_MANUAL_API_MAPPING','javaSnapshot':index['snapshot'],
            'javaFragment':fragment,'javaBinding':binding,'factsResource':resource,'crossLanguageEquivalence':'NOT_PROVED'}

def context(root,out,task,entry,mapping=None,java_bundle=None):
    root=Path(root).resolve();out=Path(out).resolve();doc=load(root/'index.json');check_sources(root,doc);m=member(doc,entry)
    if out.exists():raise ValueError('NEW_OUTPUT_REQUIRED')
    selected={entry};why={entry:'Current explicitly selected business entry'}
    for ref in m['references']:
        for mid in ref['candidates']:
            selected.add(mid)
            if mid!=entry:why[mid]='Direct syntax candidate; not a confirmed binding'
    if mapping is not None:
        if not isinstance(mapping,dict) or not mapping:raise ValueError('INVALID_EXPLICIT_MAPPING')
        if not isinstance(mapping.get('parameterAdaptation'),str) or not mapping['parameterAdaptation'].strip():raise ValueError('PARAMETER_ADAPTATION_REQUIRED')
        if mapping['cangjieSnapshot']!=doc['snapshot'] or mapping['cangjieMember']!=entry or mapping['confirmation']!='MANUAL_REVIEWED':raise ValueError('MAPPING_IDENTITY')
        mapping_evidence=validate_mapping(mapping,java_bundle,task)
    defaults=set(selected);todo=list(selected)
    while todo:
        current=todo.pop()
        for ref in doc['members'][current]['references']:
            for mid in ref['candidates']:
                if mid not in selected:selected.add(mid);todo.append(mid)
    out.mkdir(parents=True);(out/'primary').mkdir();(out/'lookup').mkdir()
    # Canonical source and facts once; material is independent of original index location.
    shutil.copytree(root,out/'lookup/index')
    if mapping is not None:save(out/'lookup/business-mapping-evidence.json',mapping_evidence)
    task_gaps=[g for g in doc['gaps'] if g['member'] in selected]
    unresolved=[{'member':mid,**r} for mid in sorted(selected) for r in doc['members'][mid]['references'] if r['status']!='LEXICAL_PARAMETER' and not r['candidates']]
    detail={'task':task,'snapshot':doc['snapshot'],'entry':entry,'allowedMembers':sorted(selected),'defaultMembers':sorted(defaults),'reasons':why,'mapping':mapping,'gaps':['TYPE_AND_OVERLOAD_BINDING_UNPROVEN','RUNTIME_EFFECTS_NOT_PROVED','TRANSITIVE_DEPENDENCIES_QUERY_ONLY','LOCAL_SHADOWING_AND_IMPORT_RESOLUTION_INCOMPLETE','EXPRESSION_BYTE_RANGES_NOT_EXPORTED'],'sourceGaps':task_gaps,'semanticGaps':[{'member':mid,'gaps':doc['members'][mid]['discoveryGaps']} for mid in sorted(selected) if doc['members'][mid]['discoveryGaps']],'unresolvedReferences':unresolved,'execution':'NOT_RUN'}
    save(out/'context-index.json',detail)
    detail['mode']='mapped' if mapping is not None else 'standalone'
    save(out/'context-index.json',detail)
    from .presentation import render
    for rel,data in render(out,doc,detail).items():safe(out,rel).write_bytes(data)
    save(out/'material-manifest.json',{rel:sha(safe(out,rel).read_bytes()) for rel in ['primary/fragment.md','primary/skeleton.md','context-index.json']+(['lookup/business-mapping-evidence.json'] if mapping is not None else [])})
    return {'status':'PARTIAL_SYNTAX_CONTEXT','members':len(defaults),'queryableMembers':len(selected),'task':task,'snapshot':doc['snapshot']}

def read(bundle,task,mid=None,file=None,snapshot=None,max_bytes=2000000,view='source',_wire=False):
    bundle=Path(bundle);ctx=load(bundle/'context-index.json');doc=load(bundle/'lookup/index/index.json')
    if task!=ctx['task']:raise ValueError('OUT_OF_SCOPE_TASK')
    if ctx['snapshot']!=doc['snapshot']:raise ValueError('CONTEXT_SNAPSHOT_MISMATCH')
    if mid and file:raise ValueError('ONE_RESOURCE_REQUIRED')
    if snapshot and snapshot!=ctx['snapshot']:raise ValueError('STALE_SNAPSHOT')
    check_sources(bundle/'lookup/index',doc)
    if file:
        allowed={doc['members'][m]['file'] for m in ctx['allowedMembers']}
        if file not in allowed:raise ValueError('OUT_OF_SCOPE_FILE')
        content=safe(bundle/'lookup/index/source',file).read_bytes().decode('utf-8')
    elif mid:
        member(doc,mid)
        if mid not in ctx['allowedMembers']:raise ValueError('OUT_OF_SCOPE_MEMBER')
        m=doc['members'][mid]
        content=source(bundle/'lookup/index',doc,mid) if view=='source' else m if view=='declaration' else m[{'facts':'facts','references':'references','evidence':'ast'}[view]]
    else:content={'context':ctx if view=='contract' else {k:ctx.get(k) for k in ('task','entry','snapshot','mode')},'members':[{k:doc['members'][m][k] for k in ('id','owner','signature','file','span','returnType','binding')} for m in ctx['allowedMembers']]}
    response={'task':task,'snapshot':ctx['snapshot'],'content':content}
    wire=encode_response(response)
    if len(wire)>max_bytes:raise ValueError('QUERY_TOO_LARGE')
    return wire if _wire else response

def encode_response(value):
    return (json.dumps(value,ensure_ascii=False,indent=2)+"\n").encode("utf-8")

def verify(bundle,independent,expected):
    bundle=Path(bundle);ctx=load(bundle/'context-index.json');doc=load(bundle/'lookup/index/index.json');check_sources(bundle/'lookup/index',doc,independent)
    # Independent, reviewed requirement list; never regenerate expected members via selector.
    e=load(expected)
    if not set(e['required'])<=set(ctx['defaultMembers']):raise ValueError('MISSING_DEFAULT_MEMBER')
    if set(e.get('forbidden',[])) & set(ctx['defaultMembers']):raise ValueError('UNRELATED_DEFAULT_MEMBER')
    if ctx['task']!=e['task'] or ctx['entry']!=e['entry'] or not set(e['required'])<=set(ctx['allowedMembers']):raise ValueError('MISSING_REQUIRED_MEMBER')
    from .validation import validate_material
    text=(bundle/'primary/fragment.md').read_bytes().decode('utf-8')
    for mid in e['required']:
        m=doc['members'][mid]
        if m['span'] is None:
            raw=safe(independent,m['file']).read_bytes()
            if e.get('fallbacks',{}).get(mid)!=sha(raw):raise ValueError('FALLBACK_EXPECTATION_REQUIRED')
            if not any(g['member']==mid and g['fileQuery']==m['file'] for g in ctx['sourceGaps']):raise ValueError('FALLBACK_GAP_REQUIRED')
            if read(bundle,ctx['task'],file=m['file'])['content'].encode()!=raw:raise ValueError('FALLBACK_FILE_MISMATCH')
            continue
        value=read(bundle,ctx['task'],mid=mid,snapshot=ctx['snapshot'])['content']
        raw=safe(independent,m['file']).read_bytes();a,b=e['ranges'][mid]
        if raw[a:b].decode('utf-8')!=value or value not in text:raise ValueError('INDEPENDENT_RANGE_OR_PRIMARY_SOURCE')
    for snippet in e.get('mustContain',[]):
        if snippet not in text:raise ValueError('MISSING_SEMANTICS')
    for mid,kind,expression in e.get('facts',[]):
        if not any(f['kind']==kind and f['expression']==expression for f in doc['members'][mid]['facts']):raise ValueError('MISSING_EXPECTED_FACT')
    for mid,identifier,target in e.get('references',[]):
        if not any(r['identifier']==identifier and target in r['candidates'] for r in doc['members'][mid]['references']):raise ValueError('MISSING_EXPECTED_REFERENCE')
    if not set(e.get('gaps',[]))<=set(ctx['gaps']):raise ValueError('MISSING_EXPECTED_GAP')
    validate_material(bundle,doc,ctx,e,independent)
    return {'status':'WITH_GAPS' if any(doc['members'][m]['span'] is None for m in e['required']) else 'PASS_BOUNDED_STATIC','execution':'NOT_RUN','requiredMembers':len(e['required'])}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('index');a.add_argument('--project',required=True);a.add_argument('--output',required=True);a.add_argument('--cjc',required=True);a.add_argument('--file',action='append');a.add_argument('--dependency',action='append',default=[]);a.add_argument('--c03')
    a=sub.add_parser('context');a.add_argument('--index',required=True);a.add_argument('--output',required=True);a.add_argument('--task',required=True);a.add_argument('--member',required=True);a.add_argument('--mapping');a.add_argument('--java-bundle')
    a=sub.add_parser('read');a.add_argument('--bundle',required=True);a.add_argument('--task',required=True);a.add_argument('--member');a.add_argument('--file');a.add_argument('--snapshot');a.add_argument('--max-bytes',type=int,default=2000000);a.add_argument('--view',choices=['source','declaration','facts','references','evidence','contract'],default='source')
    a=sub.add_parser('verify');a.add_argument('--bundle',required=True);a.add_argument('--source',required=True);a.add_argument('--expected',required=True)
    a=p.parse_args()
    try:
        if a.command=='index':r=index(a.project,a.output,a.cjc,a.file,a.dependency,a.c03)
        elif a.command=='context':r=context(a.index,a.output,a.task,a.member,load(a.mapping) if a.mapping else None,a.java_bundle)
        elif a.command=='read':r=read(a.bundle,a.task,a.member,a.file,a.snapshot,a.max_bytes,a.view,True)
        else:r=verify(a.bundle,a.source,a.expected)
        sys.stdout.buffer.write(r if isinstance(r,bytes) else encode_response(r));return 0
    except Exception as e:print(json.dumps({'status':'BLOCKED','error':str(e)},ensure_ascii=False));return 2
