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
from static_partition import partition_file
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
        for f in self.files.values():
            for r in self.view.material.references(f['id']):
                self.refs[r['sourceSymbolId']].append(r)
        self.discovery=discover_tests(self.view.material.index,self.view.manifest)
        self.fixture_ids={f['symbolId'] for t in self.discovery['tests'] for f in t['fixtures']}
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
        if not paths:raise ValueError('EXPLICIT_SOURCE_SCOPE_REQUIRED')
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
        incoming=external.get('tasks');expected={t['fragmentId']:t for t in tasks}
        if not isinstance(incoming,list) or len(incoming)!=len(tasks):raise ValueError('EXTERNAL_SCOPE_COVERAGE')
        seen=set();consumer=set();result=[]
        for row in incoming:
            fid=row.get('fragmentId')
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
    def fragment_text(self,t):return self.source(t['fileId']).slice_text(t['span']['start'],t['span']['end'])
    def resolve(self,target,environment):
        origin=(target or {}).get('origin',{});d=origin.get('declaration') or {}
        if origin.get('kind')!='SOURCE':return None
        kind={'METHOD':'method','CONSTRUCTOR':'constructor','FIELD':'field','CLASS':'type','INTERFACE':'type','ENUM':'type','ANNOTATION_TYPE':'type','RECORD':'type'}.get(target.get('kind'))
        caller=self.envs[environment];found=[]
        for sid,s in self.symbols.items():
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
        s=self.symbols[sid];owner=s['detail'].get('owner');owners={owner};pending=[owner]
        # Static superclass declarations only, never runtime fixture-effect inference.
        while pending:
            current=pending.pop()
            for row in self.view.db.execute("SELECT file_id,payload FROM type_edges WHERE kind='EXTENDS'"):
                edge=json.loads(row['payload']);types=[v for v in self.symbols.values() if v['kind']=='type' and v['file_id']==row['file_id'] and v['detail'].get('owner')==current]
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
        if root is None:return {'items':[],'gaps':[{'code':'WHOLE_FILE_CONTEXT_NOT_ANALYZED'}],'externalDeclarations':[],'limitations':['NOT_EXECUTED']}
        queue=deque([(root,0,'CURRENT_FRAGMENT'),*[(s,0,r) for s,r in self.preparation(t)]])
        seen=set();items=[];gaps=[];externals=[];cycles=[]
        while queue:
            sid,depth,reason=queue.popleft()
            if sid in seen:
                cycles.append(sid);continue
            if depth>max_depth:gaps.append({'code':'CONTEXT_DEPTH_LIMIT','symbolId':sid});continue
            if len(seen)>=max_nodes:gaps.append({'code':'CONTEXT_NODE_LIMIT','symbolId':sid});continue
            seen.add(sid);s=self.symbols[sid]
            if sid!=root:items.append({'symbolId':sid,'kind':s['kind'],'signature':s['declared_signature'],'sourcePath':self.files[s['file_id']]['path'],
                'environmentId':s['environment_id'],'sourceHash':self.files[s['file_id']]['source_hash'],'span':self.span(s),'source':self.symbol_source(sid),'relation':reason})
            edges,missing,ext=self.edges(sid);gaps.extend(missing);externals.extend(ext)
            queue.extend((d,depth+1,r) for d,r in edges)
        limitations=['STATIC_SOURCE_RELATIONS_ONLY','NOT_EXECUTED','DYNAMIC_DISPATCH_AND_GLOBAL_EFFECTS_NOT_CLOSED']
        if self.preparation(t):limitations.append('FIXTURE_EFFECT_NOT_ANALYZED')
        return {'items':items,'gaps':gaps,'externalDeclarations':list({json.dumps(x,sort_keys=True):x for x in externals}.values()),'limitations':limitations,'repeatedDependencies':sorted(set(cycles))}

def generate(project,out,paths,external=None,max_depth=8,max_nodes=128):
    out=Path(out).resolve()
    if out.exists() or out.is_relative_to(project.index) or project.index.is_relative_to(out):raise ValueError('OUTPUT_NEW_AND_DISJOINT_REQUIRED')
    tasks=project.catalog(paths,external);out.mkdir(parents=True)
    index={'schemaVersion':'jtcc-r06-context-v1','snapshot':project.snapshot,'files':paths,'fragments':[],'resources':{},'execution':'NOT_RUN'}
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
        for item in context['items']:item['resourceId']=resource(item['symbolId'])
        if t['ownerSymbolId']:resource(t['ownerSymbolId'])
        detail={'task':t,'source':project.fragment_text(t),**context,'limits':{'maxDepth':max_depth,'maxNodes':max_nodes}}
        save(out/analysis,detail);rid='A'+fid;index['resources'][rid]={'kind':'analysis','path':analysis,'fileHash':hash_bytes((out/analysis).read_bytes())}
        header=project.symbols[t['ownerSymbolId']]['declared_signature'] if t['ownerSymbolId'] else t['sourcePath']
        lines=['# '+header,'','## Current source','', '```java',detail['source'],'```','','## Required source context','']
        for item in context['items']:
            lines+=['### '+item['signature'],'','Source: '+item['sourcePath']+'; relation: '+item['relation']+'; understanding context, not this translation unit.','',
                    '```java',item['source'],'```','']
        lines+=['## Additional semantics','',*['- '+x for x in context['limitations']],
                *['- Bound external declaration: '+str(x['signature'])+' ('+str(x['origin'])+')' for x in context['externalDeclarations']],
                '', '## Available context','', '- Full current member and dependencies: source resources in context-index.json.', '- Full collected analysis: '+rid,
                *['- Gap: '+g['code']+'; '+str(g.get('name') or g.get('symbolId') or g.get('signature') or '') for g in context['gaps']],'']
        write(out/rel,'\n'.join(lines))
        index['fragments'].append({**t,'primary':rel,'analysis':analysis,'status':'WITH_GAPS' if context['gaps'] else 'READY',
            'primaryHash':hash_bytes((out/rel).read_bytes()),'limits':detail['limits']})
    save(out/'context-index.json',index)
    write(out/'README.md','# R06 source materials\n\nRead context-index.json for current fragment views and complete source/analysis lookup. No Agent/target protocol. Source relations do not prove runtime state.\n')
    save(out/'manifest.json',{'artifacts':{p.relative_to(out).as_posix():hash_bytes(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}})
    return index

def query(out,rid):
    out=Path(out);index=load(out/'context-index.json')
    if rid not in index['resources']:raise ValueError('UNKNOWN_RESOURCE')
    r=index['resources'][rid];raw=safe(out,r['path']).read_bytes()
    if hash_bytes(raw)!=r['fileHash']:raise ValueError('RESOURCE_HASH')
    if r['kind']=='source_member':
        a,b=r['byteSpan']['start'],r['byteSpan']['end']
        if not 0<=a<b<=len(raw) or hash_bytes(raw[a:b])!=r['contentHash']:raise ValueError('RESOURCE_RANGE')
        content=raw[a:b].decode(r['encoding'],errors='strict')
    else:content=raw.decode('utf-8')
    return {'resourceId':rid,'kind':r['kind'],'content':content,'limitations':['STATIC_ONLY_NOT_EXECUTED']}

def verify(project,out):
    """Independent traversal over frozen source refs; does not call collect/generate."""
    out=Path(out);index=load(out/'context-index.json');manifest=load(out/'manifest.json')
    for rel,h in manifest['artifacts'].items():
        if hash_bytes(safe(out,rel).read_bytes())!=h:raise ValueError('ARTIFACT_HASH:'+rel)
    if index['snapshot']!=project.snapshot:raise ValueError('SNAPSHOT')
    expected=project.catalog(index['files']);by_id={t['fragmentId']:t for t in expected}
    if {t['fragmentId'] for t in index['fragments']}!=set(by_id) or len(index['fragments'])!=len(expected):raise ValueError('FRAGMENT_COVERAGE')
    for row in index['fragments']:
        t=by_id[row['fragmentId']];d=load(safe(out,row['analysis']))
        for key in ['sourceHash','span','byteSpan','ownerSymbolId','environmentId']:
            if row[key]!=t[key] or d['task'][key]!=t[key]:raise ValueError('FRAGMENT_IDENTITY')
        if d['source']!=project.fragment_text(t):raise ValueError('FRAGMENT_SOURCE')
        root=t['ownerSymbolId'];todo=[(root,0)] if root else [];todo.extend((s,0) for s,_ in project.preparation(t));seen=set();required=set()
        limit=d['limits']
        if limit!=row['limits']:raise ValueError('CONTEXT_LIMIT_IDENTITY')
        while todo:
            sid,depth=todo.pop(0)
            if sid in seen or depth>limit['maxDepth'] or len(seen)>=limit['maxNodes']:continue
            seen.add(sid)
            if sid!=root:required.add(sid)
            # Resolve independently from archived references, never the selector's item list.
            for r in project.refs[sid]:
                if r['trusted'] and (r.get('target') or {}).get('origin',{}).get('kind')=='SOURCE':
                    target=project.resolve(r['target'],project.symbols[sid]['environment_id'])
                    if target and project.symbols[target]['kind']!='type':todo.append((target,depth+1))
        actual=[i['symbolId'] for i in d['items']]
        if set(actual)!=required or len(actual)!=len(set(actual)):raise ValueError('CONTEXT_COVERAGE')
        text=safe(out,row['primary']).read_text('utf-8')
        if hash_bytes(safe(out,row['primary']).read_bytes())!=row['primaryHash']:raise ValueError('PRIMARY_HASH')
        if d['source'] not in text:raise ValueError('PRIMARY_SOURCE')
        for item in d['items']:
            if item['source']!=project.symbol_source(item['symbolId']) or item['source'] not in text:raise ValueError('CONTEXT_SOURCE')
            if query(out,item['resourceId'])['content']!=item['source']:raise ValueError('CONTEXT_RESOURCE')
        for value in d['limitations']:
            if value not in text:raise ValueError('SEMANTIC_LIMITATION')
    return {'status':'PASS','fragments':len(expected),'scope':'source coverage, context closure, references and integrity; not runtime equivalence'}
