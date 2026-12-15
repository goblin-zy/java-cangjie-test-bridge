"""Frozen-fact source catalogs and supporting-source selection; no target/model dependency."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from collections import defaultdict,deque

REPO=Path(__file__).resolve().parents[1]
SCRIPTS=REPO/'tools/jtcc/prototypes/jtcc/scripts'
sys.path.insert(0,str(SCRIPTS))
import jtcc as core
import jtcc_v03 as native
from agent_context.evidence_view import EvidenceView
from static_partition import partition_file,reconstruct_skeleton
from static_test_discovery import discover_tests

def hash_bytes(raw):return hashlib.sha256(raw).hexdigest()
def load(p):return json.loads(Path(p).read_bytes())
def save(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
def write(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(value.encode('utf-8'))
def safe(root,rel):
    if not isinstance(rel,str) or not rel or '\\' in rel or ':' in rel or Path(rel).is_absolute() or '..' in Path(rel).parts:raise ValueError('RESOURCE_PATH')
    p=(Path(root)/rel).resolve()
    if not p.is_relative_to(Path(root).resolve()):raise ValueError('RESOURCE_PATH')
    return p

class Project:
    def __init__(self,index):
        self.index=Path(index).resolve();self.view=EvidenceView(self.index)
        self.symbols=self.view.symbols;self.files=self.view.files;self.envs=self.view.environments
        self.snapshot=self.view.manifest['snapshot'];self.cache={};self.refs=defaultdict(list)
        self.rawrefs={r['id']:json.loads(r['payload']) for r in self.view.db.execute('SELECT id,payload FROM refs')}
        self.declaration_candidates=defaultdict(list)
        self.types_by_file_owner=defaultdict(list)
        for sid,s in self.symbols.items():
            f=self.files[s['file_id']];self.declaration_candidates[(s['kind'],f['path'],f['source_hash'])].append(sid)
            if s['kind']=='type':self.types_by_file_owner[(s['file_id'],s['detail'].get('owner'))].append(s)
        self.extends_edges=[(row['file_id'],json.loads(row['payload'])) for row in self.view.db.execute("SELECT file_id,payload FROM type_edges WHERE kind='EXTENDS'")]
        for f in self.files.values():
            for r in self.view.material.references(f['id']):
                self.refs[r['sourceSymbolId']].append(r)
        self.discovery=discover_tests(self.view.material.index,self.view.manifest)
        self.fixture_ids={f['symbolId'] for t in self.discovery['tests'] for f in t['fixtures']}
        self.preparation_cache={}
    def close(self):self.view.close()
    def source(self,file_id):
        if file_id not in self.cache:self.cache[file_id]=self.view.material.source(self.files[file_id])[0]
        return self.cache[file_id]
    def span(self,s):
        d=s['detail'];return {'start':d.get('read_start',d['start']) if s['kind']=='field' else d['start'],
                             'end':d.get('read_end',d['end']) if s['kind']=='field' else d['end'],'unit':'utf16'}
    def symbol_source(self,sid):
        s=self.symbols[sid];span=self.span(s);return self.source(s['file_id']).slice_text(span['start'],span['end'])
    def catalog(self,paths,external=None):
        tasks=[]
        if not paths or len(paths)!=len(set(paths)):raise ValueError('EXPLICIT_DISTINCT_SOURCE_SCOPE_REQUIRED')
        for path in paths:
            files=[f for f in self.files.values() if f['path']==path and self.envs[f['environment_id']]['sourceSet']=='test']
            if len(files)!=1:raise ValueError('FILE_ENVIRONMENT_AMBIGUOUS_OR_MISSING:'+path)
            f=files[0];symbols=self.view.material.symbols(f['id']);view=self.source(f['id'])
            part=partition_file(f['id'],symbols,view,position_trusted=json.loads(f['payload']).get('encodingDecision',{}).get('positionTrusted',False))
            for u in part['units']:
                tasks.append({'fragmentId':u['id'],'consumerFragmentId':None,'sourceSnapshotId':self.snapshot,
                    'environmentId':f['environment_id'],'fileId':f['id'],'sourcePath':path,'sourceHash':f['source_hash'],
                    'ownerSymbolId':u['ownerSymbolId'],'kind':u['kind'],'span':u['span'],'byteSpan':u['byteSpan'],
                    'nestedMembers':u['nestedMembers'],'partitionReason':u['partitionReason']})
        if external is None:return tasks
        if 'members' in external:external=self.adapt_members(external,tasks,paths)
        incoming=external.get('tasks');expected={t['fragmentId']:t for t in tasks}
        if not isinstance(incoming,list) or len(incoming)!=len(tasks):raise ValueError('EXTERNAL_SCOPE_COVERAGE')
        seen=set();consumer=set();result=[]
        for row in incoming:
            fid=row.get('fragmentId')
            if fid is None:
                candidates=[t for t in tasks if all(row.get(k)==t[k] for k in ['sourcePath','environmentId','ownerSymbolId','kind','span'])]
                if len(candidates)!=1:raise ValueError('EXTERNAL_IDENTITY_AMBIGUOUS')
                fid=candidates[0]['fragmentId']
            if fid not in expected or fid in seen:raise ValueError('EXTERNAL_FRAGMENT_DUPLICATE_OR_UNKNOWN')
            seen.add(fid);t=expected[fid]
            for key in ['sourceSnapshotId','environmentId','sourcePath','sourceHash','ownerSymbolId','kind']:
                if row.get(key)!=t[key]:raise ValueError('EXTERNAL_IDENTITY:'+key)
            for key in ['span','byteSpan']:
                if row.get(key)!=t[key]:raise ValueError('EXTERNAL_RANGE:'+key)
            cid=row.get('consumerFragmentId')
            if not isinstance(cid,str) or not cid or cid in consumer:raise ValueError('EXTERNAL_CONSUMER_ID')
            consumer.add(cid);result.append({**t,'consumerFragmentId':cid})
        return result
    def adapt_members(self,external,tasks,paths):
        """Source-only adapter for the team's javac members.json; no skeleton hash/target dependency."""
        if external.get('offset_unit')!='UTF-16 code units; end offsets exclusive; line/column 1-based':raise ValueError('EXTERNAL_COORDINATE_PROTOCOL')
        if external.get('summary',{}).get('errors'):raise ValueError('EXTERNAL_EXTRACTOR_ERRORS')
        records=external.get('files',[])
        if {r['source_file'] for r in records}!=set(paths) or len(records)!=len(paths):raise ValueError('EXTERNAL_SCOPE_COVERAGE')
        original={r['original_file']:r for r in records};rows=[];seen=set()
        for m in external['members']:
            if m.get('id') in seen:raise ValueError('EXTERNAL_CONSUMER_ID')
            seen.add(m.get('id'));loc=m.get('source_location',{});f=original.get(loc.get('file'))
            if not f:raise ValueError('EXTERNAL_SOURCE_FILE')
            candidates=[]
            for sid,s in self.symbols.items():
                file=self.files[s['file_id']];span=self.span(s)
                if file['path']!=f['source_file'] or file['source_hash']!=f['source_sha256'] or s['kind']!=m['kind'] or s['detail'].get('owner')!=m.get('owner'):continue
                if span['start']!=loc.get('start_offset_utf16') or span['end']!=loc.get('end_offset_utf16_exclusive'):continue
                if s['kind']!='constructor' and s['detail'].get('name')!=m.get('name'):continue
                if self.envs[s['environment_id']]['sourceSet']=='test':candidates.append(sid)
            if len(candidates)!=1:raise ValueError('EXTERNAL_DECLARATION_IDENTITY')
            sid=candidates[0];unit=[t for t in tasks if t['ownerSymbolId']==sid]
            if not unit:
                if any(sid in t['nestedMembers'] for t in tasks):raise ValueError('EXTERNAL_NESTED_MEMBER_IS_NOT_SEPARATE_UNIT')
                continue
            t=unit[0];body=m.get('initializer') if m['kind']=='field' else m.get('original_body')
            if body!=self.fragment_text(t):raise ValueError('EXTERNAL_BODY_SOURCE')
            if m['kind']!='field':
                span=m.get('body_source_location',{})
                if (span.get('start_offset_utf16'),span.get('end_offset_utf16_exclusive'))!=(t['span']['start'],t['span']['end']):raise ValueError('EXTERNAL_BODY_RANGE')
            rows.append({**t,'consumerFragmentId':m['id']})
        return {'tasks':rows}
    def fragment_text(self,t):return self.source(t['fileId']).slice_text(t['span']['start'],t['span']['end'])
    def resolve(self,target,environment):
        origin=(target or {}).get('origin',{});d=origin.get('declaration') or {}
        if origin.get('kind')!='SOURCE':return None
        kind={'METHOD':'method','CONSTRUCTOR':'constructor','FIELD':'field','CLASS':'type','INTERFACE':'type','ENUM':'type','ANNOTATION_TYPE':'type','RECORD':'type'}.get(target.get('kind'))
        caller=self.envs[environment];found=[]
        for sid in self.declaration_candidates.get((kind,d.get('file'),d.get('sourceHash')),[]):
            s=self.symbols[sid]
            f=self.files[s['file_id']];v=s['detail'];env=self.envs[s['environment_id']]
            if s['kind']!=kind or f['path']!=d.get('file') or f['source_hash']!=d.get('sourceHash'):continue
            if v.get('owner')!=target.get('owner') or (kind not in {'type','constructor'} and v.get('name')!=target.get('name')):continue
            if not isinstance(d.get('start'),int) or not d['start']<=v['start']<v['end']<=d['end']:continue
            if not any(f['path'].startswith(p.rstrip('/')+'/') for p in caller['sourceRoots']):continue
            if env['moduleId']!=caller['moduleId'] and env['moduleId'] not in caller.get('visibleModules',[]):continue
            if any(env.get(k)!=caller.get(k) for k in ['javaRelease','platformApiHash']):continue
            found.append(sid)
        local=[sid for sid in found if self.symbols[sid]['environment_id']==environment]
        found=local or found
        return found[0] if len(found)==1 else None
    def preparation(self,task):
        sid=task['ownerSymbolId']
        if sid is None:return []
        s=self.symbols[sid];owner=s['detail'].get('owner');cache_key=(s['environment_id'],owner)
        if cache_key in self.preparation_cache:return self.preparation_cache[cache_key]
        owners={owner};pending=[owner]
        # Static superclass declarations only, never runtime fixture-effect inference.
        while pending:
            current=pending.pop()
            for file_id,edge in self.extends_edges:
                types=self.types_by_file_owner.get((file_id,current),[])
                if not types or edge['status']!='COMPILER_BOUND':continue
                if not types[0]['detail']['start']<=edge['location']['start']<types[0]['detail'].get('header_end',types[0]['detail']['end']):continue
                parent=self.resolve(edge.get('target'),s['environment_id'])
                if parent:
                    name=self.symbols[parent]['detail']['owner']
                    if name not in owners:owners.add(name);pending.append(name)
        seeds=[]
        for key,v in self.symbols.items():
            if v['detail'].get('owner') not in owners:continue
            # Environments must match; parent declarations in other source sets remain a gap.
            if v['environment_id']!=s['environment_id']:continue
            if key in self.fixture_ids or v['kind'] in {'constructor','initializer'}:seeds.append((key,'INITIALIZATION_DECLARATION'))
            elif v['kind'] in {'method','field'}:
                if v['kind']=='field' and v['detail'].get('initializer_start') is not None:
                    d=v['detail'];a,b=d['initializer_start'],d['initializer_end'];potential=False
                    for row in self.view.db.execute("SELECT kind,payload FROM nodes WHERE file_id=? AND kind IN ('MethodCallExpr','ObjectCreationExpr','AssignExpr','UnaryExpr')",(v['file_id'],)):
                        n=json.loads(row['payload']);location=n.get('location',{});start,end=location.get('start'),location.get('end')
                        if isinstance(start,int) and isinstance(end,int) and a<=start<=end<=b and (row['kind']!='UnaryExpr' or n.get('expression',{}).get('operator') in {'++','--'}):potential=True;break
                    if potential:seeds.append((key,'POTENTIAL_INITIALIZER_EFFECT'))
                d=v['detail'];end=d.get('body_start') or d.get('initializer_start') or d['end']
                for row in self.view.db.execute("SELECT payload FROM type_edges WHERE file_id=? AND kind='ANNOTATION'",(v['file_id'],)):
                    edge=json.loads(row['payload']);target=edge.get('target') or {}
                    if edge['status']!='COMPILER_BOUND' or not d.get('read_start',d['start'])<=edge['location']['start']<end:continue
                    if target.get('owner') not in {'org.junit.Before','org.junit.After','org.junit.BeforeClass','org.junit.AfterClass','org.junit.Rule','org.junit.ClassRule','org.junit.jupiter.api.BeforeEach','org.junit.jupiter.api.AfterEach','org.junit.jupiter.api.BeforeAll','org.junit.jupiter.api.AfterAll','org.junit.jupiter.api.extension.RegisterExtension'}:continue
                    if self.view.libraries.identity(target,v['environment_id']):seeds.append((key,'FRAMEWORK_PREPARATION_DECLARATION'));break
        self.preparation_cache[cache_key]=seeds
        return seeds
    def edges(self,sid):
        out=[];gaps=[];external=[]
        s=self.symbols[sid]
        for r in self.refs[sid]:
            if not r['trusted']:
                if r['kind'] in {'method','constructor','field','identifier','member_select','method_reference'}:gaps.append({'code':'UNTRUSTED_REFERENCE','referenceId':r['id'],'name':r['name'],'status':r['status']})
                continue
            target=r['target'] or {};origin=target.get('origin',{})
            if target.get('kind') in {'LOCAL_VARIABLE','PARAMETER','TYPE_PARAMETER'}:continue
            if origin.get('kind')=='SOURCE':
                dst=self.resolve(target,s['environment_id'])
                if dst and self.symbols[dst]['kind']!='type':out.append((dst,'SOURCE_REFERENCE'))
                elif not dst:gaps.append({'code':'SOURCE_DECLARATION_UNRESOLVED','referenceId':r['id'],'target':target})
            elif target.get('kind') in {'METHOD','CONSTRUCTOR','FIELD'}:
                external.append({'signature':target.get('declaredSignature'),'origin':origin.get('kind'),'kind':target.get('kind')})
                if origin.get('kind')=='ARTIFACT' and not (target.get('owner') or '').startswith(('org.junit.','junit.framework.','org.assertj.')):
                    gaps.append({'code':'DEPENDENCY_SOURCE_UNAVAILABLE','referenceId':r['id'],'signature':target.get('declaredSignature')})
        return out,gaps,external
    def collect(self,t,max_depth=8,max_nodes=128):
        root=t['ownerSymbolId']
        if root is None:return {'items':[],'gaps':[{'code':'WHOLE_FILE_CONTEXT_NOT_ANALYZED'}],'externalDeclarations':[],
                               'limitations':['STATIC_SOURCE_RELATIONS_ONLY','NOT_EXECUTED','DYNAMIC_DISPATCH_AND_GLOBAL_EFFECTS_NOT_CLOSED']}
        queue=deque([(root,0,'CURRENT_FRAGMENT'),*[(s,0,r) for s,r in self.preparation(t)]])
        seen=set();items=[];gaps=[];externals=[];cycles=[];resources={}
        while queue:
            sid,depth,reason=queue.popleft()
            if sid in seen:
                cycles.append(sid);continue
            if depth>max_depth:gaps.append({'code':'CONTEXT_DEPTH_LIMIT','symbolId':sid});continue
            if len(seen)>=max_nodes:gaps.append({'code':'CONTEXT_NODE_LIMIT','symbolId':sid});continue
            seen.add(sid);s=self.symbols[sid]
            if s['kind'] in {'field','constructor'}:
                queue.extend((other,depth+1,'DECLARING_TYPE_INITIALIZATION') for other,_ in self.preparation({'ownerSymbolId':sid}))
            if sid!=root:items.append({'symbolId':sid,'kind':s['kind'],'signature':s['declared_signature'],'sourcePath':self.files[s['file_id']]['path'],
                'environmentId':s['environment_id'],'sourceHash':self.files[s['file_id']]['source_hash'],'span':self.span(s),'source':self.symbol_source(sid),'relation':reason})
            edges,missing,ext=self.edges(sid);gaps.extend(missing);externals.extend(ext)
            resource_rows,resource_gaps=self.source_resources(sid);gaps.extend(resource_gaps)
            resources.update({r['path']:r for r in resource_rows})
            queue.extend((d,depth+1,r) for d,r in edges)
        limitations=['STATIC_SOURCE_RELATIONS_ONLY','NOT_EXECUTED','DYNAMIC_DISPATCH_AND_GLOBAL_EFFECTS_NOT_CLOSED']
        if self.preparation(t):limitations.append('FIXTURE_EFFECT_NOT_ANALYZED')
        return {'items':items,'gaps':gaps,'resources':list(resources.values()),'externalDeclarations':list({json.dumps(x,sort_keys=True):x for x in externals}.values()),'limitations':limitations,'repeatedDependencies':sorted(set(cycles))}

    def source_resources(self,sid):
        result=[];gaps=[]
        for ref in self.refs[sid]:
            target=ref.get('target') or {};raw=self.rawrefs[ref['id']]
            if not ref['trusted'] or target.get('owner')!='java.lang.Class' or target.get('name') not in {'getResource','getResourceAsStream'}:continue
            literal=raw.get('literal_path');package=raw.get('class_resource_package')
            if literal is None or (not literal.startswith('/') and package is None):
                gaps.append({'code':'RESOURCE_PATH_DYNAMIC_OR_CLASS_ANCHOR_UNKNOWN','referenceId':ref['id']});continue
            relative=literal.lstrip('/') if literal.startswith('/') else package.replace('.','/')+'/'+literal
            candidates=[]
            for folder in ['src/test/resources','src/main/resources']:
                try:path=safe(self.index/'source',folder+'/'+relative)
                except ValueError:continue
                if path.is_file():candidates.append(path)
            if len(candidates)!=1:
                gaps.append({'code':'RESOURCE_MISSING_OR_AMBIGUOUS','referenceId':ref['id'],'path':relative});continue
            path=candidates[0];data=path.read_bytes()
            try:content=data.decode('utf-8');display=content if len(data)<=4096 else None
            except UnicodeDecodeError:display=None
            result.append({'path':path.relative_to(self.index/'source').as_posix(),'sha256':hash_bytes(data),'bytes':len(data),'display':display,
                           'referenceId':ref['id'],'limitation':'Literal class-resource source location; runtime classloader behavior not established'})
        return result,gaps

    def context_header(self,t):
        meta=json.loads(self.files[t['fileId']]['payload']);parts=[]
        if meta.get('package'):parts.append('package '+meta['package']+';')
        for imp in meta.get('imports',[]):parts.append('import '+('static ' if imp.get('static') else '')+imp['name']+';')
        if t['ownerSymbolId']:
            owner=self.symbols[t['ownerSymbolId']]['detail'].get('owner')
            types=[s for s in self.symbols.values() if s['kind']=='type' and s['file_id']==t['fileId'] and s['detail'].get('owner')==owner]
            for s in types:
                d=s['detail'];end=d.get('header_end',d['end']);parts.append(self.source(t['fileId']).slice_text(d['start'],end))
            member=self.symbols[t['ownerSymbolId']];d=member['detail']
            declaration_start=d.get('read_start',d['start']) if member['kind']=='field' else d['start']
            if declaration_start<t['span']['start']:parts.append(self.source(t['fileId']).slice_text(declaration_start,t['span']['start']))
        return '\n'.join(parts)

def generate(project,out,paths,external=None,max_depth=8,max_nodes=128,semantics=None):
    out=Path(out).resolve()
    if out.exists() or out.is_relative_to(project.index) or project.index.is_relative_to(out):raise ValueError('OUTPUT_NEW_AND_DISJOINT_REQUIRED')
    tasks=project.catalog(paths,external);out.mkdir(parents=True)
    index={'schemaVersion':'jtcc-r06-context-v1','consumerCodeHash':hash_bytes(Path(__file__).read_bytes()),'snapshot':project.snapshot,'files':paths,'fragments':[],'resources':{},'execution':'NOT_RUN','semanticsStatus':'AVAILABLE' if semantics is not None else 'NOT_REQUESTED_SOURCE_CONTEXT_ONLY'}
    def resource(sid):
        s=project.symbols[sid];f=project.files[s['file_id']];rid='S'+sid
        raw=project.source(s['file_id']).raw;rel='lookup/source/'+f['path'];dest=safe(out,rel)
        if dest.exists() and dest.read_bytes()!=raw:raise ValueError('SOURCE_PATH_ENVIRONMENT_CONTENT_CONFLICT')
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        span=project.span(s);view=project.source(s['file_id']);a,b=view.byte_span(span['start'],span['end'])
        index['resources'][rid]={'kind':'source_member','path':rel,'fileHash':hash_bytes(raw),'byteSpan':{'start':a,'end':b},'encoding':view.decision['encoding'],
            'sourceHash':f['source_hash'],'environmentId':s['environment_id'],'symbolId':sid,'contentHash':hash_bytes(raw[a:b])}
        return rid
    for t in tasks:
        context=project.collect(t,max_depth,max_nodes);fid=t['fragmentId'];rel='primary/fragments/'+fid+'.md';analysis='lookup/analysis/'+fid+'.json'
        file_source=project.source(t['fileId']);raw=file_source.raw;file_path='lookup/source/'+t['sourcePath'];p=safe(out,file_path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        index['resources']['F'+t['fileId']]={'kind':'source_member','path':file_path,'fileHash':hash_bytes(raw),'byteSpan':{'start':0,'end':len(raw)},'encoding':file_source.decision['encoding'],'contentHash':hash_bytes(raw)}
        for item in context['items']:item['resourceId']=resource(item['symbolId'])
        for gap in context['gaps']:
            if gap.get('symbolId') in project.symbols:gap['resourceId']=resource(gap['symbolId'])
        if t['ownerSymbolId']:resource(t['ownerSymbolId'])
        for res in context.get('resources',[]):
            raw=safe(project.index/'source',res['path']).read_bytes()
            if hash_bytes(raw)!=res['sha256']:raise ValueError('RESOURCE_CHANGED')
            relpath='lookup/resources/'+res['path'];p=safe(out,relpath);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
            rid='R'+res['sha256'];res['resourceId']=rid;index['resources'][rid]={'kind':'resource','path':relpath,'fileHash':res['sha256']}
        contracts=(semantics or {}).get(t['sourcePath'],{}).get('contract',{})
        selected=[x for x in contracts.get('tests',[]) if x['symbolId'] in {t['ownerSymbolId'],*t['nestedMembers']}]
        semantic_view={'tests':selected,'limitation':'BOUNDED_STATIC_CONTRACT_NOT_RUNTIME_EQUIVALENCE'}
        detail={'task':t,'source':project.fragment_text(t),'contextHeader':project.context_header(t),**context,'semantics':semantic_view,'limits':{'maxDepth':max_depth,'maxNodes':max_nodes}}
        save(out/analysis,detail);rid='A'+fid;index['resources'][rid]={'kind':'analysis','path':analysis,'fileHash':hash_bytes((out/analysis).read_bytes())}
        required_queries=sorted({g['resourceId'] for g in context['gaps'] if g.get('resourceId')}|{r['resourceId'] for r in context.get('resources',[]) if r['display'] is None})
        unavailable=sorted({g['code'] for g in context['gaps'] if not g.get('resourceId')})
        reading={'provided':[rel],'requiredQueries':required_queries,'optionalQueries':[rid,'F'+t['fileId']], 'unavailable':unavailable}
        header=project.symbols[t['ownerSymbolId']]['declared_signature'] if t['ownerSymbolId'] else t['sourcePath']
        lines=['# '+header,'','## Current source','', '```java',detail['source'],'```','','## Required source context','',
               'Source declaration environment (not an additional translation unit):','', '```java',detail['contextHeader'],'```','']
        for item in context['items']:
            lines+=['### '+item['signature'],'','Source: '+item['sourcePath']+'; relation: '+item['relation']+'; understanding context, not this translation unit.','',
                    '```java',item['source'],'```','']
        for res in context.get('resources',[]):
            lines+=['### Resource: '+res['path'],'',res['limitation'],'',
                    '````text',res['display'] if res['display'] is not None else 'Binary/large resource: query '+res['resourceId'],'````','']
        lines+=['## Additional semantics','',*['- '+x for x in context['limitations']],
                *['- Bound external declaration: '+str(x['signature'])+' ('+str(x['origin'])+')' for x in context['externalDeclarations']],
                *semantic_lines(selected),'', '## Available context','', '- Full current member and dependencies: source resources in context-index.json.', '- Full collected analysis: '+rid,
                *['- REQUIRED_QUERY: '+q for q in required_queries],*['- UNAVAILABLE: '+code for code in unavailable],
                *['- Gap: '+g['code']+'; '+str(g.get('name') or g.get('symbolId') or g.get('signature') or '') for g in context['gaps']],'']
        write(out/rel,'\n'.join(lines))
        index['fragments'].append({**t,'primary':rel,'analysis':analysis,'status':'WITH_GAPS' if context['gaps'] or any(x['coverageGaps'] or x['discoveryBoundaries'] for x in selected) else 'READY',
            'primaryHash':hash_bytes((out/rel).read_bytes()),'limits':detail['limits'],'reading':reading})
    if semantics:
        for path,record in semantics.items():
            key=hash_bytes(path.encode())[:20];rel='lookup/analysis/'+key+'.complete.json';save(out/rel,record)
            index['resources']['D'+key]={'kind':'analysis','path':rel,'fileHash':hash_bytes((out/rel).read_bytes())}
    # File-level source declaration view, without external skeleton or member IDs.
    index['skeletonContexts']=[]
    for path in paths:
        f=next(f for f in project.files.values() if f['path']==path and project.envs[f['environment_id']]['sourceSet']=='test')
        declarations=project.view.material.symbols(f['id']);src=project.source(f['id'])
        part=partition_file(f['id'],declarations,src)
        _,skeleton,_=reconstruct_skeleton(src,part)
        rel='primary/skeleton/'+f['id']+'.md';write(out/rel,'# Source declarations\n\n'+path+'\n\n```java\n'+skeleton+'\n```\n\nStatic source partition, not a target translation skeleton. Full source and selected member resources are in lookup. No initialization or test was executed.\n')
        index['skeletonContexts'].append({'sourcePath':path,'primary':rel,'fileId':f['id']})
    save(out/'context-index.json',index)
    write(out/'README.md','# R06 source materials\n\nRead context-index.json for current fragment views and complete source/analysis lookup. No Agent/target protocol. Source relations do not prove runtime state.\n')
    save(out/'manifest.json',{'artifacts':{p.relative_to(out).as_posix():hash_bytes(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}})
    return index

def query(out,rid,fragment=None,kind=None,snapshot=None,max_bytes=2000000):
    out=Path(out);index=load(out/'context-index.json')
    if index.get('schemaVersion')=='jtcc-r061-context-v1':
        from r06.lookup import query61
        return query61(out,rid,fragment,kind,snapshot,max_bytes)
    if rid not in index['resources']:raise ValueError('UNKNOWN_RESOURCE')
    r=index['resources'][rid];raw=safe(out,r['path']).read_bytes()
    if hash_bytes(raw)!=r['fileHash']:raise ValueError('RESOURCE_HASH')
    if r['kind']=='source_member':
        a,b=r['byteSpan']['start'],r['byteSpan']['end']
        if not 0<=a<b<=len(raw) or hash_bytes(raw[a:b])!=r['contentHash']:raise ValueError('RESOURCE_RANGE')
        content=raw[a:b].decode(r['encoding'],errors='strict')
    elif r['kind']=='resource':
        import base64
        try:content=raw.decode('utf-8')
        except UnicodeDecodeError:return {'resourceId':rid,'kind':'resource','encoding':'base64','content':base64.b64encode(raw).decode('ascii')}
    else:content=raw.decode('utf-8')
    return {'resourceId':rid,'kind':r['kind'],'content':content,'limitations':['STATIC_ONLY_NOT_EXECUTED']}

def verify(project,out):
    """Independent traversal over frozen source refs; does not call collect/generate."""
    out=Path(out);index=load(out/'context-index.json');manifest=load(out/'manifest.json')
    if index.get('schemaVersion')=='jtcc-r061-context-v1':
        from r06.verify61 import verify61
        return verify61(project,out)
    if index.get('consumerCodeHash')!=hash_bytes(Path(__file__).read_bytes()):raise ValueError('CONSUMER_CODE_VERSION_REGENERATE_FROM_FROZEN_INDEX')
    for rel,h in manifest['artifacts'].items():
        if hash_bytes(safe(out,rel).read_bytes())!=h:raise ValueError('ARTIFACT_HASH:'+rel)
    if index['snapshot']!=project.snapshot:raise ValueError('SNAPSHOT')
    expected=project.catalog(index['files']);by_id={t['fragmentId']:t for t in expected}
    if {t['fragmentId'] for t in index['fragments']}!=set(by_id) or len(index['fragments'])!=len(expected):raise ValueError('FRAGMENT_COVERAGE')
    expected_semantics=None
    if index.get('semanticsStatus')=='AVAILABLE':
        with tempfile.TemporaryDirectory(prefix='jtcc-r06-verify-') as tmp:expected_semantics=build_semantics(project,index['files'],tmp)
    for row in index['fragments']:
        t=by_id[row['fragmentId']];d=load(safe(out,row['analysis']))
        for key in ['sourceHash','span','byteSpan','ownerSymbolId','environmentId']:
            if row[key]!=t[key] or d['task'][key]!=t[key]:raise ValueError('FRAGMENT_IDENTITY')
        if d['source']!=project.fragment_text(t):raise ValueError('FRAGMENT_SOURCE')
        root=t['ownerSymbolId'];todo=[(root,0)] if root else [];todo.extend((s,0) for s,_ in project.preparation(t));seen=set();required=set()
        limit=d['limits']
        if limit!=row['limits']:raise ValueError('CONTEXT_LIMIT_IDENTITY')
        budget_gaps=[]
        while todo:
            sid,depth=todo.pop(0)
            if sid in seen:continue
            if depth>limit['maxDepth']:budget_gaps.append(('CONTEXT_DEPTH_LIMIT',sid));continue
            if len(seen)>=limit['maxNodes']:budget_gaps.append(('CONTEXT_NODE_LIMIT',sid));continue
            seen.add(sid)
            if sid!=root:required.add(sid)
            if project.symbols[sid]['kind'] in {'field','constructor'}:
                todo.extend((other,depth+1) for other,_ in project.preparation({'ownerSymbolId':sid}))
            # Resolve independently from archived references, never the selector's item list.
            for r in project.refs[sid]:
                if r['trusted'] and (r.get('target') or {}).get('origin',{}).get('kind')=='SOURCE':
                    target=project.resolve(r['target'],project.symbols[sid]['environment_id'])
                    if target and project.symbols[target]['kind']!='type':todo.append((target,depth+1))
        actual=[i['symbolId'] for i in d['items']]
        if set(actual)!=required or len(actual)!=len(set(actual)):raise ValueError('CONTEXT_COVERAGE')
        text=safe(out,row['primary']).read_bytes().decode('utf-8')
        if hash_bytes(safe(out,row['primary']).read_bytes())!=row['primaryHash']:raise ValueError('PRIMARY_HASH')
        if d['source'] not in text:raise ValueError('PRIMARY_SOURCE')
        for item in d['items']:
            if item['source']!=project.symbol_source(item['symbolId']) or item['source'] not in text:raise ValueError('CONTEXT_SOURCE')
            if query(out,item['resourceId'])['content']!=item['source']:raise ValueError('CONTEXT_RESOURCE')
        for value in d['limitations']:
            if value not in text:raise ValueError('SEMANTIC_LIMITATION')
        expected_limits={'STATIC_SOURCE_RELATIONS_ONLY','NOT_EXECUTED','DYNAMIC_DISPATCH_AND_GLOBAL_EFFECTS_NOT_CLOSED'}
        if project.preparation(t):expected_limits.add('FIXTURE_EFFECT_NOT_ANALYZED')
        if expected_limits!=set(d['limitations']):raise ValueError('SEMANTIC_LIMITATION')
        expected_gaps=[]
        for sid in seen:expected_gaps.extend(project.edges(sid)[1])
        for gap in expected_gaps:
            if gap not in d['gaps']:raise ValueError('MISSING_CONTEXT_GAP')
        expected_resources={}
        for sid in seen:
            resources,gaps=project.source_resources(sid)
            expected_resources.update({r['path']:r for r in resources})
            if any(g not in d['gaps'] for g in gaps):raise ValueError('MISSING_RESOURCE_GAP')
        if {r['path'] for r in d.get('resources',[])}!=set(expected_resources):raise ValueError('RESOURCE_COVERAGE')
        for r in d.get('resources',[]):
            expected_r=expected_resources[r['path']]
            if any(r.get(k)!=v for k,v in expected_r.items()):raise ValueError('RESOURCE_SOURCE')
            response=query(out,r['resourceId'])
            if r['display'] is not None and (r['display'] not in text or response['content']!=r['display']):raise ValueError('RESOURCE_CONTENT')
        for code,sid in budget_gaps:
            if not any(g['code']==code and g.get('symbolId')==sid for g in d['gaps']):raise ValueError('MISSING_BUDGET_GAP')
        expected_queries=sorted({'S'+sid for _,sid in budget_gaps}|{r['resourceId'] for r in d.get('resources',[]) if r['display'] is None})
        reading=row.get('reading',{})
        if reading.get('requiredQueries')!=expected_queries:raise ValueError('REQUIRED_QUERY_COVERAGE')
        if reading.get('provided')!=[row['primary']] or reading.get('optionalQueries')!=['A'+row['fragmentId'],'F'+t['fileId']]:raise ValueError('READING_IDENTITY')
        if reading.get('unavailable')!=sorted({g['code'] for g in d['gaps'] if not g.get('resourceId')}):raise ValueError('UNAVAILABLE_GAP_COVERAGE')
        for q in expected_queries:
            if q not in index['resources'] or '- REQUIRED_QUERY: '+q not in text:raise ValueError('MISSING_REQUIRED_RESOURCE')
            query(out,q)
        if d.get('contextHeader')!=project.context_header(t) or d['contextHeader'] not in text:raise ValueError('DECLARATION_CONTEXT')
        for line in semantic_lines(d.get('semantics',{}).get('tests',[])):
            if line not in text:raise ValueError('SEMANTIC_CONTENT')
        if expected_semantics is not None:
            expected_tests=[x for x in expected_semantics[t['sourcePath']]['contract']['tests'] if x['symbolId'] in {t['ownerSymbolId'],*t['nestedMembers']}]
            if d['semantics']['tests']!=expected_tests:raise ValueError('SEMANTIC_PARENT_COVERAGE')
        expected_status='WITH_GAPS' if d['gaps'] or any(x['coverageGaps'] or x['discoveryBoundaries'] for x in d.get('semantics',{}).get('tests',[])) else 'READY'
        if row['status']!=expected_status:raise ValueError('CONTEXT_STATUS')
    if len(index.get('skeletonContexts',[]))!=len(index['files']):raise ValueError('SKELETON_FILE_COVERAGE')
    for entry in index['skeletonContexts']:
        f=project.files[entry['fileId']];source=project.source(f['id']);partition=partition_file(f['id'],project.view.material.symbols(f['id']),source)
        _,original_skeleton,_=reconstruct_skeleton(source,partition)
        if original_skeleton not in safe(out,entry['primary']).read_bytes().decode('utf-8'):raise ValueError('SKELETON_SOURCE')
    return {'status':'PASS','fragments':len(expected),'scope':'source coverage, context closure, references and integrity; not runtime equivalence'}

def semantic_lines(tests):
    """Readable bounded projection. Full original contract remains queryable."""
    rows=[]
    for test in tests:
        rows.append('- Framework: '+json.dumps(test['framework'],ensure_ascii=False))
        for a in test['assertions']:
            comparison=a['comparison'];small={k:v for k,v in comparison.items() if k!='deferredInvocationLinks'}
            rows.append('- Assertion '+a['kind']+': '+json.dumps(small,ensure_ascii=False,sort_keys=True))
            if comparison.get('deferredInvocationLinks'):
                rows.append('- DEFERRED: callable body runs only if the assertion terminal is reached and the framework invokes it; USER_CODE_MAY_WRITE_OR_THROW; NOT_EXECUTED.')
        if test.get('effects'):rows.append('- MAY_WRITE: user calls, constructors or equality callbacks may invalidate known reference contents; effects are not closed.')
        codes=sorted({g.get('code','UNKNOWN') for g in test.get('coverageGaps',[])})
        if codes:rows.append('- Static gaps: '+', '.join(codes))
        for boundary in test.get('discoveryBoundaries',[]):rows.append('- Discovery boundary: '+str(boundary))
    return rows

def build_semantics(project,paths,work):
    """Call unchanged D2-D5 producers and their parent verifiers, never parse Markdown."""
    from agent_context.assertion_pipeline import build_assertions
    from agent_context.origin_pipeline import build_origins
    from agent_context.contract_pipeline import publish_contract
    from agent_context.business_pipeline import publish_business
    from agent_context.business_verify import verify_business
    result={};work=Path(work)
    for path in paths:
        key=hash_bytes(path.encode())[:20];base=work/key
        build_assertions(project.index,base/'d2',[path])
        build_origins(project.index,base/'d2',base/'d3')
        publish_contract(project.index,base/'d3',base/'d4')
        publish_business(project.index,base/'d4',base/'d5')
        verify_business(project.index,base/'d5')
        result[path]={'contract':load(base/'d4/contract.json'),'evidenceMap':load(base/'d4/evidence-map.json'),
                      'assertions':load(base/'d2/assertion-facts.json'),'origins':load(base/'d3/value-origins.json'),
                      'business':load(base/'d5/business-semantics.json')}
    return result

def main(argv=None):
    import time,zipfile
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for name in ['generate','catalog','query','read','verify','package']:
        p=sub.add_parser(name)
        if name in {'generate','catalog','verify','package'}:p.add_argument('--index')
        if name in {'generate','catalog'}:p.add_argument('--file',action='append',default=[])
        if name=='generate':
            p.add_argument('--config')
            p.add_argument('--project');p.add_argument('--mode',choices=['STATIC_ONLY','BUILD_MODEL'],default='STATIC_ONLY');p.add_argument('--release',type=int)
            p.add_argument('--classpath',action='append',default=[]);p.add_argument('--maven');p.add_argument('--source-encoding')
            p.add_argument('--external');p.add_argument('--max-depth',type=int,default=8);p.add_argument('--max-nodes',type=int,default=128)
            p.add_argument('--format',choices=['r06','r06.1'],default='r06.1')
        if name in {'generate','query','verify','package'}:p.add_argument('--output',required=name!='generate')
        if name=='query':
            p.add_argument('--resource',required=True);p.add_argument('--fragment');p.add_argument('--kind');p.add_argument('--snapshot');p.add_argument('--max-bytes',type=int,default=2000000)
        if name=='read':
            p.add_argument('--output',default='.');p.add_argument('--primary',required=True);p.add_argument('--lookup',required=True);p.add_argument('--max-bytes',type=int,default=2000000)
        if name=='package':p.add_argument('--archive',required=True)
    args=parser.parse_args(argv);started=time.monotonic()
    try:
        if args.command=='generate' and args.config:
            config_path=Path(args.config).resolve();cfg=load(config_path);base=config_path.parent
            def configured_path(value):return str((base/value).resolve()) if value and not Path(value).is_absolute() else value
            for key in ['project','index','output','external']:
                if getattr(args,key) is None:setattr(args,key,configured_path(cfg.get(key)))
            if not args.file:args.file=cfg.get('files',[])
            if not args.classpath:args.classpath=[configured_path(p) for p in cfg.get('analysis',{}).get('classpath',[])]
            opts=set(argv or sys.argv[1:])
            for key,flag in [('mode','--mode'),('release','--release'),('source_encoding','--source-encoding'),('max_depth','--max-depth'),('max_nodes','--max-nodes')]:
                group=cfg.get('context',{}) if key.startswith('max_') else cfg.get('analysis',{})
                if flag not in opts and key in group:setattr(args,key,group[key])
            if args.maven is None:args.maven=configured_path(cfg.get('analysis',{}).get('maven'))
            env=cfg.get('environment',{});envbase=base
            if cfg.get('environmentProfile'):
                profilepath=Path(configured_path(cfg['environmentProfile']));env=load(profilepath);envbase=profilepath.parent
            def environment_path(value):return str((envbase/value).resolve()) if value and not Path(value).is_absolute() else value
            if env.get('javaHome'):
                home=environment_path(env['javaHome'])
                if not (Path(home)/'bin/javac.exe').is_file() and not (Path(home)/'bin/javac').is_file():raise ValueError('FIXED_JDK_MISSING')
                os.environ['JAVA_HOME']=home;os.environ['PATH']=str(Path(home)/'bin')+os.pathsep+os.environ.get('PATH','')
            if env.get('mavenRepository'):
                repository=environment_path(env['mavenRepository'])
                if not Path(repository).is_dir() or any(c in repository for c in ['"','\n','\r']):raise ValueError('MAVEN_REPOSITORY')
                os.environ['MAVEN_OPTS']=os.environ.get('MAVEN_OPTS','')+' "-Dmaven.repo.local='+repository+'"'
        if args.command=='generate' and not args.output:raise ValueError('OUTPUT_REQUIRED')
        if args.command=='read':
            from r06.reading62 import route
            result=route(args.output,args.primary,args.lookup,args.max_bytes)
        elif args.command=='query':result=query(args.output,args.resource,args.fragment,args.kind,args.snapshot,args.max_bytes)
        else:
            if args.command=='generate' and args.project:
                if args.index:raise ValueError('PROJECT_OR_INDEX_NOT_BOTH')
                work=Path(args.output).resolve().with_name(Path(args.output).name+'.work')
                if work.exists():raise ValueError('NEW_WORK_DIRECTORY_REQUIRED')
                work.mkdir(parents=True)
                native.analyze(args.project,work/'analysis',mode=args.mode,release=args.release,classpath=args.classpath,mvn=args.maven,source_encoding=args.source_encoding,selectors=args.file)
                from compiler_evidence import analyze_snapshot
                analyze_snapshot(work/'analysis',work/'compiler');args.index=str(work/'compiler')
            if not args.index:raise ValueError('INDEX_REQUIRED')
            project=Project(args.index)
            try:
                if args.command=='catalog':result={'schemaVersion':'jtcc-source-fragments-v1','tasks':project.catalog(args.file)}
                elif args.command=='generate':
                    if args.max_depth<0 or args.max_nodes<1:raise ValueError('POSITIVE_CONTEXT_BUDGET_REQUIRED')
                    semwork=Path(args.output).resolve().with_name(Path(args.output).name+'.semantics')
                    if semwork.exists():raise ValueError('NEW_SEMANTICS_DIRECTORY_REQUIRED')
                    semantics=build_semantics(project,args.file,semwork)
                    if args.format=='r06':
                        generate(project,args.output,args.file,load(args.external) if args.external else None,args.max_depth,args.max_nodes,semantics)
                        result=verify(project,args.output)
                    else:
                        from r06.consumer61 import generate61
                        destination=Path(args.output).resolve()
                        if destination.exists():raise ValueError('OUTPUT_NEW_AND_DISJOINT_REQUIRED')
                        destination.parent.mkdir(parents=True,exist_ok=True)
                        with tempfile.TemporaryDirectory(prefix='.jtcc-r061-',dir=destination.parent) as tmp:
                            staging=Path(tmp)/'materials'
                            try:
                                generate61(project,staging,args.file,load(args.external) if args.external else None,args.max_depth,args.max_nodes,semantics)
                                result=verify(project,staging);os.replace(staging,destination)
                            except Exception as error:
                                save(destination.with_name(destination.name+'.failure.json'),{'status':'BLOCKED','error':str(error),'published':False});raise
                elif args.command=='verify':result=verify(project,args.output)
                else:
                    verify(project,args.output);archive=Path(args.archive).resolve();root=Path(args.output).resolve()
                    if archive.is_relative_to(root):raise ValueError('ARCHIVE_OUTSIDE_OUTPUT_REQUIRED')
                    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
                        for path in sorted(root.rglob('*')):
                            if path.is_file():z.write(path,path.relative_to(root).as_posix())
                    with zipfile.ZipFile(archive) as z:
                        if z.testzip() is not None:raise ValueError('ZIP_CRC')
                        for rel,h in load(root/'manifest.json')['artifacts'].items():
                            if hash_bytes(z.read(rel))!=h:raise ValueError('ZIP_CONTENT')
                    result={'status':'PASS','archive':str(archive),'sha256':hash_bytes(archive.read_bytes())}
            finally:project.close()
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except Exception as error:
        print(json.dumps({'status':'BLOCKED','error':str(error),'type':type(error).__name__,'seconds':round(time.monotonic()-started,3)},ensure_ascii=False));return 2
