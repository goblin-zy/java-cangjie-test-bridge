from pathlib import Path
import os,sys,json,tempfile,subprocess,time,fnmatch,shutil
from jtcc_detail.core import load,save,sha,safe,wire
SCRIPTS=Path(__file__).resolve().parents[1]/'tools/jtcc/prototypes/jtcc/scripts'
sys.path.insert(0,str(SCRIPTS))
from source_text import SourceText

GAP_TEXT={
    'NO_SYMBOL_RESOLUTION_OR_ASSERTION_SEMANTICS':'Types, overload targets and assertion argument roles have not been resolved.',
    'INITIALIZATION_AND_DEFERRED_EXECUTION_UNKNOWN':'Initialization effects and the execution of lambdas or callbacks have not been proven.',
    'BUSINESS_SOURCE_MISSING_OR_UNCLASSIFIED':'Business source is absent or its source set is unclassified; local test support alone is not business context.',
    'CROSS_MODULE_AND_REFLECTION_DEPENDENCIES_UNRESOLVED':'Cross-module links, reflection and dependencies outside the bounded candidate set may require additional lookup.'}


def files(root,roots):
    result={}
    if not root.is_dir():raise ValueError('PROJECT_NOT_PRESENT')
    if roots:
        for item in roots:
            item=dict(path=item) if isinstance(item,str) else item
            directory=safe(root,item['path'])
            if not directory.is_dir():raise ValueError('SOURCE_ROOT_NOT_PRESENT:'+item['path'])
            for p in directory.rglob('*.java'):
                rel=p.relative_to(root).as_posix()
                if rel in result:raise ValueError('AMBIGUOUS_SOURCE_ROOT:'+rel)
                result[rel]=dict(module=item.get('module',item['path']),sourceSet=item.get('set','unknown'),root=item['path'])
    else:
        for p in root.rglob('*.java'):
            rel=p.relative_to(root).as_posix();parts=p.relative_to(root).parts
            if any(x in {'.git','target','build','.gradle','node_modules','.idea'} for x in parts):continue
            marker=next((i for i in range(len(parts)-2) if parts[i]=='src' and parts[i+1] in ('main','test') and parts[i+2]=='java'),None)
            result[rel]=dict(module='/'.join(parts[:marker]) or '.' if marker is not None else '.',sourceSet=parts[marker+1] if marker is not None else 'unknown',root='/'.join(parts[:marker+3]) if marker is not None else '.')
    return result


def source_text(root,row):
    raw=safe(root,'lookup/source/'+row['file']).read_bytes()
    if sha(raw)!=row['sourceHash']:raise ValueError('SOURCE_CHANGED')
    st=SourceText.decode(raw,override=row['encoding'])
    a,b=st.byte_span(row['start'],row['end'])
    if [a,b]!=[row['byteStart'],row['byteEnd']]:raise ValueError('SOURCE_RANGE_CHANGED')
    return st.slice_text(row['start'],row['end'])


def checked(root):
    root=Path(root);m=load(root/'source-manifest.json');actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'source-manifest.json'}
    if actual!=set(m['files']):raise ValueError('SOURCE_MANIFEST_SCOPE')
    for n,h in m['files'].items():
        if sha(safe(root,n).read_bytes())!=h:raise ValueError('SOURCE_MANIFEST_HASH')
    return load(root/'context-index.json')


def candidates(row,index,limits):
    members=index['members'];chosen=[];deferred=[];seen={row['id']};todo=[(row,0)];size=0
    by_owner={};by_name={}
    for other in members.values():
        by_owner.setdefault((other['module'],other['owner']),[]).append(other)
        by_name.setdefault(other['name'],[]).append(other)
        if other['kind']=='CONSTRUCTOR':by_name.setdefault(other['owner'].split('.')[-1].split('$')[-1],[]).append(other)
    while todo:
        current,depth=todo.pop(0)
        names={x['name'].split('<',1)[0].split('.')[-1] for x in current['calls']}
        pool={x['id']:x for x in by_owner.get((current['module'],current['owner']),[])}
        parent=current.get('parent','')
        for owner_rows in by_owner.values():
            if owner_rows[0]['module']==current['module'] and parent and (owner_rows[0]['owner']==parent or owner_rows[0]['owner']==current['package']+'.'+parent):
                pool.update((x['id'],x) for x in owner_rows)
        for name in names:pool.update((x['id'],x) for x in by_name.get(name,[]))
        for mid,other in pool.items():
            if mid in seen or other['blocked'] or other['kind'] in ('CLASS','INTERFACE','ENUM','ANNOTATION_TYPE'):continue
            local=other['owner']==current['owner'] and other['module']==current['module']
            inherited=bool(parent) and other['module']==current['module'] and other['owner'] in (parent,current['package']+'.'+parent)
            called=other['name'] in names or other['kind']=='CONSTRUCTOR' and other['owner'].split('.')[-1].split('$')[-1] in names
            if called and other['kind'] in ('METHOD','CONSTRUCTOR'):
                callname=other['name'] if other['kind']=='METHOD' else other['owner'].split('.')[-1].split('$')[-1]
                called=any(c['name'].split('<',1)[0].split('.')[-1]==callname and (c['arity']==other['arity'] or other['varargs'] and c['arity']>=other['arity']-1) for c in current['calls'])
            if not (((local or inherited) and (other['kind'] in ('FIELD','INITIALIZER','CONSTRUCTOR') or other['fixture'])) or called):continue
            # Imported/current-package candidates only; a name is never a binding.
            if not local and other['module']!=row['module']:continue
            same_package=other['package']==current['package'];owner=other['owner'].replace('$','.')
            imported=any(x.replace('static ','').endswith('.*') and owner.startswith(x.replace('static ','')[:-1]) or x.replace('static ','')==owner or x.replace('static ','').startswith(owner+'.') for x in current['imports'])
            if not local and not(same_package or imported or inherited):continue
            seen.add(mid);rawsize=other['byteEnd']-other['byteStart'];reason='Current-class field/initialization/fixture support; effects unknown.' if local and not called else 'Visible call-name candidate; overload, generics and dispatch unresolved.'
            entry=dict(id=mid,reason=reason)
            if depth>=limits['depth'] or len(chosen)>=limits['nodes'] or size+rawsize>limits['bytes']:deferred.append(entry);continue
            chosen.append(entry);size+=rawsize;todo.append((other,depth+1))
    return chosen,deferred


def discover(row):
    if row['kind']!='METHOD' or row['bodyStart'] is None:return 'NON_TEST'
    imported=set(row['imports']);ann=[x[1:].split('(',1)[0] for x in row['annotations']]
    known={'org.junit.Test','org.junit.jupiter.api.Test','org.junit.jupiter.api.RepeatedTest','org.junit.jupiter.params.ParameterizedTest'}
    resolved=[]
    for a in ann:
        names={a} if '.' in a else {x for x in known if x.rsplit('.',1)[-1]==a and (x in imported or x.rsplit('.',1)[0]+'.*' in imported)}
        resolved+=list(names & known)
    if len(resolved)==1:return 'CONFIRMED_SYNTAX'
    junit3=row['parent']=='junit.framework.TestCase' or row['parent']=='TestCase' and bool({'junit.framework.TestCase','junit.framework.*'}&imported)
    if junit3 and row['name'].startswith('test') and row['signature'].endswith('()') and 'public' in row['modifiers']:return 'CONFIRMED_SYNTAX'
    neutral={'Before','BeforeEach','BeforeAll','BeforeClass','After','AfterEach','AfterAll','AfterClass','Override','SuppressWarnings','Deprecated','SafeVarargs'}
    uncertain=[a for a in ann if a.split('.')[-1] not in neutral]
    if uncertain and (row['sourceSet']=='test' or any('Test' in a for a in uncertain)):return 'UNCONFIRMED_CANDIDATE'
    if row['parent'] and row['name'].startswith('test') and row['sourceSet']=='test':return 'UNCONFIRMED_CANDIDATE'
    return 'NON_TEST'


def prepare(request,output):
    request=Path(request).resolve();r=load(request);base=request.parent;project=(base/r['project']).resolve();output=Path(output).resolve()
    if output.exists() or output.is_relative_to(project):raise ValueError('NEW_OUTPUT_OUTSIDE_PROJECT_REQUIRED')
    strategy=r.get('strategy','light');mode=r.get('mode','tests')
    if strategy not in ('source','light','auto'):raise ValueError('SOURCE_STRATEGY')
    if mode not in ('tests','business'):raise ValueError('SOURCE_MODE')
    scope=files(project,r.get('sourceRoots'));selected=r.get('files',[])
    if not isinstance(selected,list) or any(not isinstance(x,str) for x in selected):raise ValueError('INVALID_FILE_SELECTORS')
    if 'tests' in r and (not isinstance(r['tests'],list) or len({wire(x) for x in r['tests']})!=len(r['tests'])):raise ValueError('INVALID_OR_DUPLICATE_TEST_SELECTORS')
    if len(selected)!=len(set(selected)):raise ValueError('DUPLICATE_FILE_SELECTOR')
    missing=[x for x in selected if not any(fnmatch.fnmatch(f,x) for f in scope)]
    expected=sorted(f for f in scope if not selected or any(fnmatch.fnmatch(f,x) for x in selected))
    config=r.get('analysis',{});home=config.get('javaHome') or os.environ.get('JAVA_HOME');home=str((base/home).resolve()) if home else None;java=str(Path(home)/'bin/java.exe') if home and os.name=='nt' else str(Path(home)/'bin/java') if home else 'java';javac=str(Path(java).with_name('javac.exe' if os.name=='nt' else 'javac')) if home else 'javac'
    limits=dict(depth=2,nodes=24,bytes=48000);limits.update(r.get('context',{}));started=time.perf_counter();output.parent.mkdir(parents=True,exist_ok=True)
    total_budget=float(r.get('totalBudgetSeconds',180))
    def remaining(maximum):return max(0.001,min(float(maximum),total_budget-(time.perf_counter()-started)))
    if any(type(v) is not int or v<0 for v in limits.values()):raise ValueError('INVALID_CONTEXT_LIMITS')
    # Frozen before any parser or full backend is run. Never infer a denominator from successes.
    expectation=dict(files=expected,missing=missing,tests=r.get('tests'),sourceFiles={f:sha(safe(project,f).read_bytes()) for f in scope},denominator='EXTERNAL_TEST_LIST' if 'tests' in r else 'FILE_SCOPE_AND_DISCOVERED_CANDIDATES')
    save(output.with_name(output.name+'.expected.json'),expectation)
    with tempfile.TemporaryDirectory(prefix='.source-',dir=output.parent) as tmp:
        tmp=Path(tmp);stage=tmp/'ready';stage.mkdir();normalized=tmp/'input';normalized.mkdir();decoded={};file_rows={};errors=[]
        for f in sorted(scope,key=lambda x:(x not in expected,x)):
            raw=safe(project,f).read_bytes();dest=safe(stage,'lookup/source/'+f);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            file_rows[f]=dict(**scope[f],sha256=sha(raw),status='PENDING',reasonCodes=[])
            try:
                st=SourceText.decode(raw,config.get('encoding'),r.get('encodingOverrides',{}).get(f));decoded[f]=st;p=safe(normalized,f);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(st.text.encode('utf-8'));file_rows[f]['encoding']=st.decision
            except (ValueError,LookupError) as e:
                reason=getattr(e,'code',type(e).__name__)+':'+str(e);file_rows[f].update(status='BLOCKED',reasonCodes=[reason]);errors.append(dict(file=f,reason=reason))
        listing=tmp/'files.txt';listing.write_bytes(('\n'.join(decoded)+'\n').encode('utf-8'));helper=Path(__file__).with_name('ParseCatalog.java')
        compile_cmd=[javac,'-encoding','UTF-8','-d',str(tmp),str(helper)]
        try:p=subprocess.run(compile_cmd,capture_output=True,timeout=remaining(60))
        except (OSError,subprocess.TimeoutExpired) as exc:
            save(output.with_name(output.name+'.failure.json'),dict(stage='CATALOG_COMPILATION',command=compile_cmd,reason=str(exc)));raise ValueError('CATALOG_JDK_UNAVAILABLE_OR_TIMEOUT') from exc
        if p.returncode:
            save(output.with_name(output.name+'.failure.json'),dict(stage='CATALOG_COMPILATION',command=compile_cmd,stderr=p.stderr.decode('utf-8',errors='replace'),exitCode=p.returncode));raise ValueError('CATALOG_JDK_FAILED')
        command=[java,'-Xmx768m','-cp',str(tmp),'ParseCatalog',str(normalized),str(listing),str(config.get('release',17))];timed=False
        try:p=subprocess.run(command,capture_output=True,timeout=remaining(r.get('parseBudgetSeconds',90)));raw=p.stdout;stderr=p.stderr
        except subprocess.TimeoutExpired as e:raw=e.stdout or b'';stderr=e.stderr or b'';timed=True
        save(stage/'parse-log.json',dict(argv=command,compiler=compile_cmd,timedOut=timed,exitCode=None if timed else p.returncode,stderr=stderr.decode('utf-8',errors='replace'),analysis=config,peakProcessMemory='NOT_MEASURED',classPathUsed=False,attributionRun=False))
        snapshot=sha(wire(dict(files={f:v['sha256'] for f,v in file_rows.items()},roots=scope,analysis=config)))
        members={}
        for line in raw.decode('utf-8',errors='strict').splitlines():
            try:data=json.loads(line)
            except ValueError:continue
            f=data['path'];st=decoded[f];file_rows[f].update(status='BLOCKED' if data['errors'] else 'SOURCE',reasonCodes=data['errors'])
            for row in data['members']:
                try:a,b=st.byte_span(row['start'],row['end'])
                except ValueError:continue
                mid='S'+sha(wire([snapshot,f,row['owner'],row['kind'],row['signature'],a,b]))[:24]
                row.update(id=mid,file=f,module=scope[f]['module'],sourceSet=scope[f]['sourceSet'],package=data['package'],imports=data['imports'],sourceHash=file_rows[f]['sha256'],encoding=st.decision['encoding'],byteStart=a,byteEnd=b,blocked=bool(data['errors']))
                row['fixture']=any(x.lstrip('@').split('(',1)[0].split('.')[-1] in ['Before','BeforeEach','BeforeAll','BeforeClass','After','AfterEach','AfterAll','AfterClass'] for x in row['annotations']) or row['name'] in ['setUp','tearDown']
                row['discovery']=discover(row);members[mid]=row
        for f,v in file_rows.items():
            if v['status']=='PENDING':v.update(status='BLOCKED',reasonCodes=['PARSE_BUDGET_OR_NO_RESULT'])
        changed={f for f in scope if not safe(project,f).is_file() or sha(safe(project,f).read_bytes())!=file_rows[f]['sha256']}
        for f in changed:file_rows[f].update(status='BLOCKED',reasonCodes=['SOURCE_CHANGED_DURING_PARSE'])
        for row in members.values():
            if row['file'] in changed:row['blocked']=True
        index=dict(schema='jtcc-source-context-v1',snapshot=snapshot,files=file_rows,members=members,tasks=[],selection=expectation,binding='UNRESOLVED_PARSE_ONLY',detailExport=dict(available=False,reason='SOURCE_LIGHT_NOT_REPRESENTABLE_AS_TRUSTED_DETAIL_V1'))
        external=[]
        if r.get('tests') is not None:
            for selector in r['tests']:
                hits=[m for m in members.values() if m['file'] in expected and m['kind']=='METHOD' and m['bodyStart'] is not None and test_match(m,selector)]
                external.append((selector,hits))
                if len(hits)==1:hits[0]['discovery']='CONFIRMED_EXTERNAL'
            index['selection']['unexpectedDiscovered']=[m['id'] for m in members.values() if m['file'] in expected and m['discovery']!='NON_TEST' and not any(m in hits for _,hits in external)]
        business=any(v['sourceSet']=='main' for v in file_rows.values()) or mode=='business'
        for mid,row in members.items():
            if row['file'] not in expected or row['discovery']=='NON_TEST' or mode=='business':continue
            if r.get('tests') is not None and not any(len(hits)==1 and hits[0]['id']==mid for _,hits in external):continue
            blocked=row['blocked'] or row['discovery'] not in ('CONFIRMED_SYNTAX','CONFIRMED_EXTERNAL');support,deferred=candidates(row,index,limits) if strategy!='source' else ([],[])
            gaps=['NO_SYMBOL_RESOLUTION_OR_ASSERTION_SEMANTICS','INITIALIZATION_AND_DEFERRED_EXECUTION_UNKNOWN','CROSS_MODULE_AND_REFLECTION_DEPENDENCIES_UNRESOLVED']+(['BUSINESS_SOURCE_MISSING_OR_UNCLASSIFIED'] if not business else [])
            role=dict(id=mid,name=row['name'],member=mid,status='BLOCKED' if blocked else 'SOURCE' if strategy=='source' else 'LIGHT',sourceReady=not row['blocked'],businessContext='CANDIDATES' if any(members[x['id']]['sourceSet']=='main' for x in support) else 'LOCAL_SUPPORT_ONLY' if support else 'UNAVAILABLE',skeletonReady=not blocked,fragmentReady=False,detailReady=False,reasonCodes=gaps+(['UNCONFIRMED_OR_BLOCKED_TEST_IDENTITY'] if blocked else ['WAITING_TARGET_SLOTS']),support=support,deferred=deferred,primary='primary/tests/'+mid+'.md')
            index['tasks'].append(role)
            if not blocked:
                text='# '+row['owner']+'.'+row['signature']+'\n\n## Source\n```java\n'+source_text(stage,row)+'\n```\n\n## Required source context\n'
                text+='Enclosing type: '+row['owner']+('; extends '+row['parent'] if row['parent'] else '')+'. Import/type identities are syntax only.\n```java\n'+('package '+row['package']+';\n' if row['package'] else '')+'\n'.join('import '+x+';' for x in row['imports'])+'\n```\n'
                for item in support:text+=item['reason']+'\n```java\n'+source_text(stage,members[item['id']])+'\n```\n'
                text+='\n## Additional semantics\nDeclarations are parsed without type resolution. Candidate calls are not bindings.\n\n## Gaps and lookup\n'+'\n'.join('- '+GAP_TEXT[x] for x in gaps)+'\nDeferred members: '+', '.join(x['id'] for x in deferred)+'\n'
                text+='\nQuery complete declaration or file from the tool directory:\n```powershell\npython -m jtcc query --root "'+str(output)+'" --task "'+mid+'" --member "'+mid+'"\npython -m jtcc query --root "'+str(output)+'" --task "'+mid+'" --file "'+row['file']+'"\n```\nUse the same member command with any support/deferred identifier. Catalog and facts are queried on demand; no full index reading is required.\n'
                p=safe(stage,role['primary']);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(text.encode())
        if r.get('tests') is not None:
            for selector,hits in external:
                if len(hits)!=1:
                    index['tasks'].append(dict(id='M'+sha(wire(selector))[:24],member=None,name=str(selector),status='BLOCKED',sourceReady=False,skeletonReady=False,fragmentReady=False,detailReady=False,reasonCodes=['MISSING_OR_AMBIGUOUS_EXTERNAL_TEST_SELECTOR'],candidates=[x['id'] for x in hits],support=[],deferred=[]))
        save(stage/'context-index.json',index)
        usable=any(not v['blocked'] and v['file'] in expected for v in members.values())
        result=dict(status='SOURCE_READY' if mode=='business' and usable else 'WITH_GAPS' if any(t['skeletonReady'] for t in index['tasks']) else 'BLOCKED',schema=index['schema'],mode=mode,strategy=strategy,snapshot=snapshot,files=len(scope),selectedFiles=len(expected),tasks=index['tasks'],failedFiles=[f for f,v in file_rows.items() if v['status']=='BLOCKED'],missing=missing,seconds=time.perf_counter()-started,fullEnhancement='NOT_RUN',modelInvocation='NOT_RUN',coverage='DISABLED')
        if strategy=='auto' and selected and time.perf_counter()-started<total_budget:
            from .process_tree import run as run_tree,cleanup
            work=Path(tempfile.mkdtemp(prefix='.enhance-',dir=output.parent))
            original=dict(r);original.pop('strategy',None);original.pop('mode',None);original['project']=str(project)
            original['analysis']=dict(config)
            if home:original['analysis']['javaHome']=home
            original['analysis']['classpath']=[str((base/cp).resolve()) for cp in config.get('classpath',[])]
            save(work/'request.json',original)
            cmd=[sys.executable,'-m','orchestrator.prepare_java','--request',str(work/'request.json'),'--output',str(work/'full')]
            lifecycle=run_tree(cmd,Path(__file__).resolve().parents[1],remaining(r.get('enhancementBudgetSeconds',5)),work/'process-logs')
            state=lifecycle['status'];out=(work/'process-logs/stdout.log').read_bytes() if (work/'process-logs/stdout.log').exists() else b'';err=(work/'process-logs/stderr.log').read_bytes() if (work/'process-logs/stderr.log').exists() else b''
            if state=='COMPLETED':
                try:
                    full_index=load(work/'full/java/context-index.json')
                    if any(f['sourcePath'] not in file_rows or f['sourceHash']!=file_rows[f['sourcePath']]['sha256'] for f in full_index['fragments']):state='REJECTED_SNAPSHOT_MISMATCH'
                    elif lifecycle['treeStopped']:shutil.copytree(work/'full',stage/'full')
                except (OSError,KeyError,ValueError) as exc:state='REJECTED_FULL_OUTPUT';lifecycle['validationError']=str(exc)
            if not lifecycle['treeStopped']:state='CONTROL_FAILED'
            # Failure evidence survives; incomplete work/SQLite files never enter the sealed bundle.
            for file in work.rglob('*'):
                if file.is_file() and file.suffix in ('.json','.jsonl','.log') and not file.is_relative_to(work/'full'):
                    dest=stage/'lookup/enhancement'/file.relative_to(work);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,dest)
            removal=cleanup(work,output.parent) if lifecycle['treeStopped'] else dict(status='RETAINED',path=str(work),reason='PROCESS_TREE_NOT_CONFIRMED_STOPPED')
            result['fullEnhancement']=state;save(stage/'enhancement-log.json',dict(argv=cmd,status=state,exitCode=lifecycle['exitCode'],process=lifecycle,cleanup=removal,stdout=out.decode('utf-8',errors='replace'),stderr=err.decode('utf-8',errors='replace'),publication='SEPARATE_FULL_BUNDLE_NOT_PROMOTED'))
            # An enhancement is separate; no SOURCE candidate is relabelled TRUSTED.
        elif strategy=='auto':
            result['fullEnhancement']='SKIPPED_BUDGET_OR_EXPLICIT_FILES_REQUIRED';save(stage/'enhancement-log.json',dict(status=result['fullEnhancement']))
        changed={f for f in scope if expectation['sourceFiles'][f]!=file_rows[f]['sha256'] or not safe(project,f).is_file() or sha(safe(project,f).read_bytes())!=file_rows[f]['sha256']}
        for f in changed:file_rows[f].update(status='BLOCKED',reasonCodes=['SOURCE_CHANGED_BEFORE_PUBLICATION'])
        for row in members.values():
            if row['file'] in changed:row['blocked']=True
        for task in index['tasks']:
            involved=[task['member']]+[x['id'] for x in task['support']]
            if any(mid and members[mid]['file'] in changed for mid in involved):task.update(status='BLOCKED',sourceReady=False,skeletonReady=False,reasonCodes=['SOURCE_CHANGED_BEFORE_PUBLICATION'])
        result['failedFiles']=[f for f,v in file_rows.items() if v['status']=='BLOCKED']
        if result['status']=='WITH_GAPS' and not any(t['skeletonReady'] for t in index['tasks']):result['status']='BLOCKED'
        for task in index['tasks']:
            if task['skeletonReady']:
                task['request']='requests/'+task['id']+'.json';save(stage/task['request'],dict(mode='java_before',java='..',task=task['id']))
        result['seconds']=time.perf_counter()-started
        save(stage/'context-index.json',index);save(stage/'preparation.json',result);save(stage/'source-manifest.json',dict(files={p.relative_to(stage).as_posix():sha(p.read_bytes()) for p in stage.rglob('*') if p.is_file()}));stage.rename(output)
    return result


def test_match(row,selector):
    if isinstance(selector,str):return selector in (row['id'],row['owner']+'#'+row['signature'])
    if not isinstance(selector,dict) or not selector or any(k not in ('file','owner','signature','module','id') for k in selector):raise ValueError('INVALID_TEST_SELECTOR')
    return all(row.get(k)==v for k,v in selector.items())


def query(root,member=None,owner=None,module=None,file=None,task=None):
    index=checked(root);rows=list(index['members'].values())
    if file:
        info=index['files'].get(file)
        if not info or info['status']=='BLOCKED':raise ValueError('SOURCE_FILE_BLOCKED_OR_MISSING')
        raw=safe(root,'lookup/source/'+file).read_bytes()
        if sha(raw)!=info['sha256']:raise ValueError('SOURCE_CHANGED')
        return dict(file=file,source=SourceText.decode(raw,override=info['encoding']['encoding']).text,metadata=info)
    if task:
        matches=[x for x in index['tasks'] if x['id']==task]
        if len(matches)!=1:raise ValueError('UNIQUE_TASK_REQUIRED')
        taskrow=matches[0];ids=[taskrow['member']]+[x['id'] for x in taskrow['support']+taskrow['deferred']]
        return dict(task=taskrow,declarations=[dict(member=index['members'][mid],source=source_text(root,index['members'][mid])) for mid in dict.fromkeys(ids) if mid],semantics='UNAVAILABLE_PARSE_ONLY',assertionCount=None)
    if module:rows=[x for x in rows if x['module']==module]
    if owner:rows=[x for x in rows if x['owner']==owner]
    if member:rows=[x for x in rows if member in (x['id'],x['signature'],x['name'])]
    if not member:return dict(snapshot=index['snapshot'],members=[{k:x[k] for k in ['id','owner','signature','kind','file','module','blocked']} for x in rows])
    if len(rows)!=1:raise ValueError('AMBIGUOUS_OR_UNKNOWN_MEMBER:'+','.join(x['id'] for x in rows))
    row=rows[0]
    if row['blocked']:raise ValueError('SOURCE_FILE_BLOCKED')
    support,deferred=candidates(row,index,dict(depth=2,nodes=24,bytes=48000)) if row['kind'] not in ('CLASS','INTERFACE','ENUM','ANNOTATION_TYPE') else ([],[])
    return dict(member=row,source=source_text(root,row),requiredSourceContext=[dict(**x,source=source_text(root,index['members'][x['id']])) for x in support],deferred=deferred,confidence='SOURCE_ONLY',semantics='UNAVAILABLE_PARSE_ONLY')
