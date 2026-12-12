"""V0.3 environment-isolated Java analysis and native SQL context CLI."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import jtcc as core
from maven_resolver import scan,resolve
from semantic_index import SemanticIndex,uid,encoded
from state_store import StateStore
from source_text import SourceText,SourceError,java_charset
from build_trust import freeze_scope,compare_references


def analyze(project,output,mode='STATIC_ONLY',release=None,classpath=(),mvn=None,compiler_check=False,model_offline=True,source_encoding=None,encoding_overrides=None,selectors=(),profiles=(),ablate_dependencies=False):
    root=Path(project).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    if mode=='BUILD_ASSISTED':raise ValueError('BUILD_ASSISTED_NOT_IMPLEMENTED: generation plugins are not run implicitly')
    started=time.monotonic();out.parent.mkdir(parents=True,exist_ok=True)
    with core.staging_directory(out.parent) as temporary:
        stage=Path(temporary)/'published';stage.mkdir()
        original=core.load_project(root)
        if set(encoding_overrides or {})-set(original['source_hashes']):raise ValueError('ENCODING_OVERRIDE_UNKNOWN_SOURCE_PATH')
        shutil.copytree(root,stage/'source',ignore=shutil.ignore_patterns('target','build','.git','.gradle'))
        evidence=None;build_log=[]
        if mode=='BUILD_MODEL':
            if mvn is None:raise ValueError('BUILD_MODEL_REQUIRES_EXPLICIT_MAVEN_EXECUTABLE')
            evidence,build_log=resolve(root,stage/'build-model',mvn,offline=model_offline,profiles=profiles)
        manifest=scan(root,classpath,release,mode,evidence)
        if ablate_dependencies:
            if mode!='BUILD_MODEL':raise ValueError('DEPENDENCY_ABLATION_REQUIRES_BUILD_MODEL')
            for env in manifest['environments']:
                env['omittedArtifactsForExperiment']=env['artifactVerification']
                env['classpath']=[];env['artifactVerification']={'status':'VERIFIED','artifacts':[],'issues':[]}
                env['completeness']='EXPERIMENTAL_DEPENDENCY_ABLATION'
        manifest['implementationVersion']='0.4-R-PR01'
        manifest['dependencyHashes']={a['path']:a.get('sha256') for env in manifest['environments'] for a in env['artifactVerification']['artifacts']}
        manifest['analyzerLibraries']=core.read(core.BASE/'vendor/java-libs/manifest.json')
        manifest['sourceHashes']=original['source_hashes'];manifest['buildCommands']=build_log
        manifest['hostJdk']=subprocess.run(['java','-version'],capture_output=True,check=True).stderr.decode(errors='replace')
        compiler=Path(shutil.which('javac')).resolve()
        platform_file=compiler.parent.parent/'lib/ct.sym'
        platform_hash=hashlib.sha256(platform_file.read_bytes()).hexdigest() if platform_file.exists() else core.digest(manifest['hostJdk'])
        for env in manifest['environments']:
            if source_encoding:env['sourceEncoding']=source_encoding;env['sourceEncodingProvenance']='EXPLICIT_PROJECT_OVERRIDE'
            env['encodingOverrides']=encoding_overrides or {}
            env['toolchainJdk']=str(compiler)
            env['platformApiHash']=platform_hash
            env['platformApiHashKind']='CT_SYM' if platform_file.exists() else 'HOST_VERSION_ONLY'
            configuration={k:v for k,v in env.items() if k not in {'environmentId','buildConfigurationHash'}}
            configuration['dependencyHashes']={p:manifest['dependencyHashes'][p] for p in env['classpath']}
            env['buildConfigurationHash']=core.digest(configuration)
            env['environmentId']='E'+env['buildConfigurationHash'][:24]
        manifest['analyzerHash']=core.digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [core.BASE/'tools/SymbolFacts.java',*sorted((core.HOME/'scripts').glob('*.py'))]})
        manifest['scopeLock']=freeze_scope(manifest,selectors)
        # Temporary build-copy/log locations are provenance, not semantic identity.
        snapshot=core.digest({k:v for k,v in manifest.items() if k!='buildCommands'});manifest['snapshot']=snapshot
        core.write(stage/'project.json',manifest);core.write(stage/'environments.json',manifest['environments'])
        core.write(stage/'scope.lock.json',manifest['scopeLock'])
        index=SemanticIndex(stage,create=True)
        try:
            index.db.execute('INSERT INTO snapshots VALUES(?,?,?)',(snapshot,'0.3',encoded(manifest)))
            for env in manifest['environments']:
                index.db.execute('INSERT INTO environments VALUES(?,?,?,?,?,?)',(env['environmentId'],snapshot,env['moduleId'],env['sourceSet'],env['javaRelease'],encoded(env)))
                for file in env['files']:
                    index.db.execute('INSERT INTO files VALUES(?,?,?,?,?,?)',(uid(env['environmentId'],file),env['environmentId'],file,manifest['sourceHashes'][file],'PENDING','{}'))
            for diagnostic in manifest['diagnostics']:index.diagnostic(diagnostic['kind'],diagnostic, severity=diagnostic['severity'])
            index.db.commit()
            classes=stage/'analyzer-classes';classes.mkdir()
            library=core.BASE/'vendor/java-libs'
            for jar in core.read(library/'manifest.json'):
                if hashlib.sha256((library/jar['file']).read_bytes()).hexdigest()!=jar['sha256']:raise ValueError('ANALYZER_JAR_HASH_MISMATCH')
            command=['javac','-encoding','UTF-8','--release','17','-cp',str(library/'*'),'-d',str(classes),str(core.BASE/'tools/SymbolFacts.java')]
            process=subprocess.run(command,capture_output=True,timeout=120)
            (stage/'javac-helper.stderr.log').write_bytes(process.stderr)
            if process.returncode:raise ValueError('ANALYZER_COMPILE_FAILED: '+process.stderr.decode(errors='replace')[-2000:])
            for env in manifest['environments']:
                folder=stage/'entities'/env['environmentId'];folder.mkdir(parents=True)
                decisions={};file_encodings={};valid_files=[]
                source_settings={p:e for e in manifest['environments'] for p in e['files']}
                for file in sorted({p.relative_to(stage/'source').as_posix() for source in env['sourceRoots'] for p in (stage/'source'/source).rglob('*.java')}):
                    raw=(stage/'source'/file).read_bytes()
                    try:
                        owner=source_settings.get(file,env)
                        view=SourceText.decode(raw,owner.get('sourceEncoding'),env['encodingOverrides'].get(file))
                        decision=view.manifest();file_encodings[str((stage/'source'/file).resolve())]=decision['javaEncoding']
                        if file in env['files']:valid_files.append(str(stage/'source'/file))
                    except (SourceError,LookupError) as exc:
                        decision={'decodeStatus':'FAILED','reasonCode':getattr(exc,'code','UNKNOWN_ENCODING'),'byteOffset':getattr(exc,'offset',None),'message':str(exc),'rawHash':hashlib.sha256(raw).hexdigest(),'positionTrusted':False}
                    decisions[file]=decision
                    if file in env['files']:
                        fid=uid(env['environmentId'],file);payload={'encodingDecision':decision}
                        index.db.execute('UPDATE files SET status=?,payload=? WHERE id=?',('PENDING' if decision['decodeStatus']=='DECODED' else 'decode_failed',encoded(payload),fid))
                        if decision['decodeStatus']=='FAILED':index.diagnostic(decision['reasonCode'],decision,env['environmentId'],fid,severity='ERROR',byteOffset=decision['byteOffset'])
                core.write(folder/'source-encodings.json',decisions)
                # Bad artifacts remain in the manifest and degrade completeness;
                # only verified JARs can be opened by the parser.
                cp=[a['path'] for a in env['artifactVerification']['artifacts'] if a['status']=='VERIFIED']
                job={'source_roots':[str(stage/'source'/p) for p in env['sourceRoots']], 'classpath':cp,
                     'files':valid_files,'source_encoding':'UTF-8','file_encodings':file_encodings,
                     'blocked_source_files':[str((stage/'source'/p).resolve()) for p,d in decisions.items() if d['decodeStatus']=='FAILED'],
                     'java_release':env['javaRelease'],'jsonl':True}
                core.write(folder/'job.json',job)
                command=['java','-Xmx1536m','-Dfile.encoding=UTF-8','-cp',str(classes)+os.pathsep+str(library/'*'),'SymbolFacts',str(folder/'job.json'),str(folder/'semantic.jsonl')]
                process=subprocess.run(command,capture_output=True,timeout=300)
                (folder/'java.stderr.log').write_bytes(process.stderr)
                if process.returncode:raise ValueError('JAVA_ANALYSIS_FAILED: '+process.stderr.decode(errors='replace')[-2000:])
                index.import_stream(folder/'semantic.jsonl',env,stage/'source')
                if compiler_check:check_java(index,env,stage,folder)
            index.bind();index.check();index.db.commit()
            # Content snapshots are immutable; ensure no race changed the original input.
            if core.load_project(root)['source_hashes']!=manifest['sourceHashes']:raise ValueError('SOURCE_CHANGED_DURING_ANALYSIS')
            for path,expected in manifest['dependencyHashes'].items():
                if expected and hashlib.sha256(Path(path).read_bytes()).hexdigest()!=expected:raise ValueError('DEPENDENCY_CHANGED_DURING_ANALYSIS: '+path)
            counts={table:index.db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ['files','nodes','symbols','refs','diagnostics']}
            core.md(stage/'diagnostics.jsonl',''.join(r[0]+'\n' for r in index.db.execute('SELECT payload FROM diagnostics ORDER BY id')))
            result={'schemaVersion':'0.3','sourceSnapshotId':snapshot,'mode':mode,'counts':counts,'analysisSeconds':round(time.monotonic()-started,3),'environmentCompleteness':sorted({e['completeness'] for e in manifest['environments']})}
            core.write(stage/'analysis-report.json',result)
        finally:index.close()
        os.replace(stage,out)
    return result


def check_java(index,env,stage,folder):
    files=[str(stage/'source'/p) for p in env['files']]
    if env.get('encodingOverrides'):
        report={'status':'UNAVAILABLE','reason':'JAVAC_SINGLE_ENCODING_CANNOT_VALIDATE_PER_FILE_OVERRIDES','environmentId':env['environmentId']}
        core.write(folder/'compiler-report.json',report);index.diagnostic('JAVAC_VALIDATION',report,env['environmentId']);return
    command=['javac','-proc:none','-encoding',java_charset(env.get('sourceEncoding') or 'UTF-8'),'--release',str(env['javaRelease']),'-d',str(folder/'compiler-classes'),'-sourcepath',os.pathsep.join(str(stage/'source'/p) for p in env['sourceRoots'])]
    if env['classpath']:command+=['-classpath',os.pathsep.join(env['classpath'])]
    # javac supports @argfiles; quoting avoids command length and spaces issues.
    argfile=folder/'javac.args'
    core.md(argfile,'\n'.join('"'+x.replace('\\','/')+'"' for x in command[1:]+files))
    process=subprocess.run(['javac','@'+str(argfile)],capture_output=True,timeout=120)
    (folder/'compiler.stdout.log').write_bytes(process.stdout);(folder/'compiler.stderr.log').write_bytes(process.stderr)
    report={'environmentId':env['environmentId'],'javaRelease':env['javaRelease'],'status':'COMPILE_VALIDATED' if process.returncode==0 else 'COMPILER_REJECTED_OR_ENV_INCOMPLETE','exitCode':process.returncode,'processors':'DISABLED'}
    env['platformApiStatus']=report['status']
    index.db.execute('UPDATE environments SET payload=? WHERE id=?',(encoded(env),env['environmentId']))
    core.write(folder/'compiler-report.json',report)
    index.diagnostic('JAVAC_VALIDATION',report,env['environmentId'],severity='INFO' if process.returncode==0 else 'WARNING')


def generate(root):
    root=Path(root);index=SemanticIndex(root);manifest=core.read(root/'project.json')
    descriptors=[];test_files=set();skipped=[]
    try:
        from test_semantics import enrich
        enrich(index)
        files=index.db.execute("SELECT f.* FROM files f JOIN environments e ON f.environment_id=e.id WHERE e.source_set='test' ORDER BY f.id").fetchall()
        for file in files:
            if manifest.get('scopeLock') and file['path'] not in manifest['scopeLock']['translationFiles']:continue
            members=index.db.execute("SELECT * FROM symbols WHERE file_id=? AND kind IN ('method','constructor','initializer','field') ORDER BY id",(file['id'],)).fetchall()
            candidates=[]
            for member in members:
                raw=json.loads(member['payload']);start,end=raw.get('body_start'),raw.get('body_end')
                if member['kind']=='field':start,end=raw.get('initializer_start'),raw.get('initializer_end')
                if start is not None:candidates.append((start,end,member,raw))
            outer=[]
            for candidate in sorted(candidates,key=lambda r:(r[0],-r[1])):
                if any(a<=candidate[0] and candidate[1]<=b for a,b,*_ in outer):continue
                if outer and candidate[0]<outer[-1][1]:raise ValueError('OVERLAPPING_FRAGMENTS')
                outer.append(candidate)
            raw_bytes=(root/'source'/file['path']).read_bytes()
            if hashlib.sha256(raw_bytes).hexdigest()!=file['source_hash']:raise ValueError('SOURCE_HASH_MISMATCH: '+file['path'])
            metadata=json.loads(file['payload'])
            try:view=SourceText.decode(raw_bytes,override=metadata.get('encodingDecision',{}).get('encoding'))
            except (SourceError,LookupError) as exc:
                skipped.append({'fileId':file['id'],'file':file['path'],'reason':'UNSUPPORTED_SOURCE_ENCODING'})
                index.diagnostic('UNSUPPORTED_SOURCE_ENCODING',str(exc),file['environment_id'],file['id'],severity='ERROR')
                continue
            if metadata.get('positionTrusted') is False or metadata.get('encodingDecision',{}).get('positionTrusted') is False:
                skipped.append({'fileId':file['id'],'file':file['path'],'reason':'POSITION_UNTRUSTED'});continue
            source=view.text.encode('utf-16-le')
            folder=root/'modules'/uid(file['environment_id'])/'tests'/file['id'];folder.mkdir(parents=True,exist_ok=True);edits=[]
            for start,end,member,raw in outer:
                fid='F'+uid(member['id'],'fragment')[:20]
                desc={'id':fid,'symbolId':member['id'],'kind':member['kind'],'fileId':file['id'],'file':file['path'],'span':{'start':start,'end':end,'unit':'utf16'},'sourceHash':file['source_hash'],'snapshot':manifest['snapshot'],'descriptor':(folder/'fragments'/(fid+'.json')).relative_to(root).as_posix()}
                body=view.slice_text(start,end);a,b=view.byte_span(start,end)
                desc['byteSpan']={'start':a,'end':b};desc['encoding']=view.decision['encoding'];desc['offsetMappingVersion']=view.decision['offsetMappingVersion']
                core.write(root/desc['descriptor'],desc);core.md(folder/'fragments'/(fid+'.java'),body)
                (folder/'fragments'/(fid+'.source.bin')).write_bytes(view.slice_bytes(start,end))
                marker='__JTCC_'+fid+'__' if member['kind']=='field' else '{ /* FRAGMENT_'+fid+' */ }'
                edits.append((start,end,marker,body));descriptors.append(desc);test_files.add(file['id'])
                index.db.execute('INSERT OR REPLACE INTO fragments VALUES(?,?,?,?,?,?,?)',(fid,member['id'],file['id'],start,end,file['source_hash'],encoded(desc)))
            skeleton=source
            for start,end,marker,_ in reversed(edits):skeleton=skeleton[:start*2]+marker.encode('utf-16-le')+skeleton[end*2:]
            restored=skeleton.decode('utf-16-le')
            for _,_,marker,body in edits:
                if restored.count(marker)!=1:raise ValueError('PLACEHOLDER_COLLISION')
                restored=restored.replace(marker,body)
            raw_skeleton=raw_bytes
            for start,end,marker,_ in reversed(edits):
                a,b=view.byte_span(start,end);raw_skeleton=raw_skeleton[:a]+marker.encode(view.decision['encoding'])+raw_skeleton[b:]
            raw_restored=raw_skeleton
            for start,end,marker,_ in edits:
                token=marker.encode(view.decision['encoding'])
                if raw_restored.count(token)!=1:raise ValueError('PLACEHOLDER_COLLISION')
                raw_restored=raw_restored.replace(token,view.slice_bytes(start,end))
            if raw_restored!=raw_bytes or restored!=view.text:raise ValueError('BYTE_ROUNDTRIP_FAILED')
            (folder/'skeleton.source.bin').write_bytes(raw_skeleton)
            core.write(folder/'roundtrip.json',{'status':'PASS','rawHash':file['source_hash'],'restoredHash':hashlib.sha256(raw_restored).hexdigest(),'encoding':view.decision['encoding'],'bomBytes':view.decision['bomBytes']})
            core.md(folder/'skeleton.java',skeleton.decode('utf-16-le'))
            summary={'schemaVersion':'0.3','sourceSnapshotId':manifest['snapshot'],'environmentId':file['environment_id'],'fileId':file['id'],'symbols':[dict(m) for m in members],'fixtures':[json.loads(r[0]) for r in index.db.execute("SELECT facts.payload FROM facts JOIN symbols s ON facts.symbol_id=s.id WHERE s.file_id=? AND facts.kind='TEST_CONTRACT'",(file['id'],))],'unknowns':['arbitrary JUnit extensions and runtime instance counts are not statically proven']}
            core.write(folder/'file.ctx.json',summary);core.md(folder/'file.ctx.md',encoded(summary));core.md(folder/'skeleton.ctx.md',encoded(summary))
        index.db.commit();index.check();core.write(root/'index/fragments.json',descriptors)
        store=StateStore(root,manifest['snapshot'])
        try:
            store.db.execute('DELETE FROM dependencies')
            store.db.executemany('INSERT OR IGNORE INTO dependencies VALUES(?,?)',[(r[0],r[1]) for r in index.db.execute('SELECT a.id,b.id FROM fragments a JOIN refs r ON r.source_symbol_id=a.owner_symbol_id JOIN fragments b ON b.owner_symbol_id=r.target_symbol_id WHERE a.id<>b.id')])
            store.db.commit()
        finally:store.close()
        core.md(root/'project.ctx.md',encoded({'schemaVersion':'0.3','snapshot':manifest['snapshot'],'environments':manifest['environments']}))
        report={'schemaVersion':'0.3','sourceSnapshotId':manifest['snapshot'],'generationToolHash':core.digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((core.HOME/'scripts').glob('*.py'))}),
                'files':len(test_files),'fragments':len(descriptors),'roundtrip':'PASS','skippedFiles':skipped,'diagnosticsSummary':dict(index.db.execute('SELECT kind,count(*) FROM diagnostics GROUP BY kind').fetchall())}
        core.write(root/'generate-report.json',report)
        core.md(root/'diagnostics.jsonl',''.join(r[0]+'\n' for r in index.db.execute('SELECT payload FROM diagnostics ORDER BY id')))
        return report
    finally:index.close()


def skeleton(root,file_id,output):
    root=Path(root);frags=[f for f in core.read(root/'index/fragments.json') if f['fileId']==file_id]
    if not frags:raise ValueError('UNKNOWN_FILE_ID')
    out=Path(output)
    if out.exists():raise ValueError('OUTPUT_EXISTS')
    folder=(root/frags[0]['descriptor']).parent.parent
    core.md(out/'source.skeleton.java',(folder/'skeleton.java').read_bytes().decode('utf-8'))
    core.md(out/'context.md',(folder/'skeleton.ctx.md').read_text(encoding='utf-8'))
    store=StateStore(root,frags[0]['snapshot'])
    try:meta=store.meta()
    finally:store.close()
    task={'schemaVersion':'0.3','snapshot':frags[0]['snapshot'],'fileId':file_id,'fragmentIds':[f['id'] for f in frags],'mappingVersion':meta['mapping_version'],'expectedRevision':meta['revision'],'target':'Cangjie 1.2.0'}
    core.write(out/'task.json',task);core.write(out/'output.schema.json',core.read(core.HOME/'schemas/skeleton.schema.json'))
    return task


def handoff(root,fid,output,budget=4000):
    root=Path(root);out=Path(output)
    if out.exists():raise ValueError('OUTPUT_EXISTS')
    if budget<0:raise ValueError('NEGATIVE_BUDGET')
    index=SemanticIndex(root);store=StateStore(root,core.read(root/'project.json')['snapshot'])
    try:
        row=index.db.execute('SELECT * FROM fragments WHERE id=?',(fid,)).fetchone()
        if row is None:raise ValueError('UNKNOWN_FRAGMENT')
        desc=json.loads(row['payload']);skel=store.skeleton(row['file_id']);registry=store.registry()
        slot=next(s for s in skel['slots'] if s['fragmentId']==fid)
        refs=index.get_fragment_symbols(fid)
        required_ids={s['id'] for s in refs}
        # Internal translated members already have target slots in this file's skeleton.
        covered={r[0] for r in index.db.execute('SELECT owner_symbol_id FROM fragments WHERE file_id=?',(row['file_id'],))}
        required_ids-=covered
        proposals=[m for m in registry['mappings'] if m['sourceSymbolId'] in required_ids]
        mapping_evidence=[e for e in registry['validationEvidence'] if e['subject'].removeprefix('mapping:') in required_ids]
        checked=set()
        for proposal in proposals:
            mapping_hash=hashlib.sha256(encoded(proposal).encode()).hexdigest()
            if any(e['status']=='RULE_CHECKED' and json.loads(e['payload']).get('mappingHash')==mapping_hash and e['subject']=='mapping:'+proposal['sourceSymbolId'] for e in mapping_evidence):checked.add(proposal['sourceSymbolId'])
        gaps=[{'kind':'MAPPING_UNVALIDATED','symbolId':symbol} for symbol in sorted(required_ids-checked)]
        parser_unresolved=index.get_unresolved_refs(row['file_id'])
        unresolved=index.get_active_reference_gaps(row['file_id'])
        contract=index.get_test_fixtures(row['owner_symbol_id'])
        mandatory={'schemaVersion':'0.3','sourceSnapshotId':desc['snapshot'],'fragmentId':fid,'source':index.text(row['file_id'],row['start'],row['end']),
                   'targetSlot':slot,'skeleton':skel['targetCode'],'skeletonScope':'WHOLE_FILE_CONSERVATIVE_FALLBACK','testContract':contract,'directSignatures':[{'id':r['id'],'declaration':r['declared_signature'],'resolved':r['resolved_signature']} for r in refs],
                   'mappings':proposals,'mappingValidationEvidence':mapping_evidence,'gaps':gaps,'unresolved':[{'id':r['id'],'reason':r['unresolved_reason']} for r in unresolved],
                   'constraints':['preserve every assertion, input and exception expectation','modify current slot only','missing target evidence requires PARTIAL/BLOCKED'],
                   'unknowns':['cross-procedure effects and aliases are not proven; compiler and runtime validation are independent']}
        from trusted_test_semantics import context_for_symbol
        compiler_contract=context_for_symbol(index,row['owner_symbol_id'])
        overlay=core.read(root/'compiler-evidence.json') if (root/'compiler-evidence.json').exists() else None
        if compiler_contract:
            mandatory['compilerSemantics']=compiler_contract
            mandatory['compilerEvidenceRevision']=overlay['evidenceRevision']
            gaps.extend({'kind':'COMPILER_SEMANTIC_GAP','details':gap} for gap in compiler_contract['gaps'])
            mandatory['parserUnresolvedObservations']=[{'id':r['id'],'originalEvidence':r['evidence'],'reason':r['unresolved_reason']} for r in parser_unresolved]
            mandatory['constraints'].append('Compiler CONFLICT and COMPARISON_UNKNOWN remain gaps; never silently select one target')
        candidates=[]
        for dependency in refs:
            if not dependency['file_id'] or dependency['kind']=='external':continue
            value=json.loads(dependency['payload'])
            if dependency['file_id']==row['file_id'] and row['start']<=value['start'] and value['end']<=row['end']:continue
            text=index.text(dependency['file_id'],value['start'],value['end'])
            facts=[json.loads(f[0]) for f in index.db.execute('SELECT payload FROM facts WHERE symbol_id=? ORDER BY id',(dependency['id'],))]
            representations=[(4,{'symbolId':dependency['id'],'level':'L4','source':text})]
            if facts:representations.append((2,{'symbolId':dependency['id'],'level':'L2','facts':facts}))
            for fact in facts:
                if fact.get('sliceNodes'):
                    pieces=[]
                    for node_id in fact['sliceNodes']:
                        node=index.db.execute('SELECT file_id,start,end FROM nodes WHERE id=?',(node_id,)).fetchone()
                        if node:pieces.append({'source':index.text(node['file_id'],node['start'],node['end']),'start':node['start']})
                    representations.append((3,{'symbolId':dependency['id'],'level':'L3','pieces':sorted(pieces,key=lambda x:x['start']),'completeness':'PARTIAL','unknowns':fact['unknowns']}))
            candidates.extend({'symbolId':dependency['id'],'gain':gain,'value':value} for gain,value in representations)
        from context_budget import select
        packet,required_cost,omissions=select(mandatory,candidates,budget)
        cost=core.tokens(packet);status='BUDGET_OVERFLOW' if required_cost>budget else 'READY_WITH_GAPS' if gaps or unresolved else 'READY'
        task={'schemaVersion':'0.3','fragmentId':fid,'fileId':row['file_id'],'snapshot':desc['snapshot'],'targetRevision':registry['revision'],'mappingVersion':registry['version'],'mappingGaps':gaps,
              'budget':budget,'tokens':cost,'mandatoryTokens':required_cost,'tokenizer':'cl100k_base','tokenizerVersion':'0.12.0','status':status,'packetHash':hashlib.sha256(packet.encode()).hexdigest()}
        if overlay:task.update(compilerEvidenceRevision=overlay['evidenceRevision'],parserUnresolvedObservationCount=len(parser_unresolved),compilerSemanticGapCount=len(compiler_contract['gaps']) if compiler_contract else None)
        core.md(out/'fragment.ctx.md',packet);core.write(out/'task.json',task);core.md(out/'omissions.jsonl',''.join(encoded(x)+'\n' for x in omissions));core.write(out/'output.schema.json',core.read(core.HOME/'schemas/result.schema.json'))
        store.issue(task)
        return task
    finally:index.close();store.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='command',required=True)
    for name in ['analyze','compare','compiler-evidence','evidence','export-context','verify-context','project-context','verify-projection','assertion-facts','verify-assertions','trace-origins','verify-origins','export-origin-evidence','verify-origin-evidence','delta-preflight','build-delta','verify-delta','export-delta-evidence','verify-delta-evidence','build-reading','verify-reading','export-reading-evidence','verify-reading-evidence','build-business','verify-business','export-business-evidence','verify-business-evidence','build-contract','verify-contract','export-contract-evidence','verify-contract-evidence','generate','query','skeleton','handoff','accept-skeleton','accept-fragment','validate','export-state']:
        p=commands.add_parser(name)
        if name=='analyze':
            p.add_argument('--project',required=True);p.add_argument('--output',required=True);p.add_argument('--mode',choices=['STATIC_ONLY','BUILD_MODEL','BUILD_ASSISTED'],default='STATIC_ONLY');p.add_argument('--release',type=int);p.add_argument('--classpath',action='append',default=[]);p.add_argument('--maven');p.add_argument('--compiler-check',action='store_true');p.add_argument('--online-model',action='store_true')
            p.add_argument('--source-encoding');p.add_argument('--encoding-override',action='append',default=[],metavar='RELATIVE_PATH=CHARSET');p.add_argument('--select-test',action='append',default=[],help='Case-sensitive project-relative file glob; never removes analysis sources');p.add_argument('--profile',action='append',default=[])
            p.add_argument('--ablate-dependencies',action='store_true',help='Controlled BUILD_MODEL experiment: omit resolved JARs, explicitly mark environment incomplete')
        elif name=='compare':p.add_argument('--before',required=True);p.add_argument('--after',required=True);p.add_argument('--output',required=True)
        elif name in {'verify-context','project-context','verify-projection','verify-origin-evidence','verify-contract-evidence','verify-business-evidence','verify-reading-evidence','verify-delta-evidence'}:p.add_argument('--bundle',required=True)
        elif name=='delta-preflight':pass
        else:p.add_argument('--index',required=True)
        if name=='compiler-evidence':p.add_argument('--output',required=True)
        if name=='assertion-facts':p.add_argument('--output',required=True);p.add_argument('--file',action='append')
        if name=='verify-assertions':p.add_argument('--bundle',required=True);p.add_argument('--golden')
        if name=='trace-origins':p.add_argument('--assertions',required=True);p.add_argument('--output',required=True)
        if name in {'verify-origins','export-origin-evidence'}:p.add_argument('--bundle',required=True)
        if name=='verify-origins':p.add_argument('--golden');p.add_argument('--assertions')
        if name=='export-origin-evidence':p.add_argument('--output',required=True)
        if name=='verify-origin-evidence':p.add_argument('--golden')
        if name=='build-contract':p.add_argument('--origins',required=True);p.add_argument('--output',required=True)
        if name in {'verify-contract','export-contract-evidence'}:p.add_argument('--bundle',required=True)
        if name=='verify-contract':p.add_argument('--golden');p.add_argument('--origins')
        if name=='export-contract-evidence':p.add_argument('--output',required=True)
        if name=='verify-contract-evidence':p.add_argument('--golden')
        if name=='build-business':p.add_argument('--contract',required=True);p.add_argument('--output',required=True);p.add_argument('--source-links')
        if name in {'verify-business','export-business-evidence'}:p.add_argument('--bundle',required=True)
        if name in {'verify-business','verify-business-evidence'}:p.add_argument('--golden')
        if name=='export-business-evidence':p.add_argument('--output',required=True)
        if name=='build-reading':p.add_argument('--business',required=True);p.add_argument('--output',required=True);p.add_argument('--file');p.add_argument('--soft-budget',type=int,default=1000)
        if name in {'verify-reading','export-reading-evidence'}:p.add_argument('--bundle',required=True)
        if name in {'verify-reading','verify-reading-evidence'}:p.add_argument('--golden')
        if name=='export-reading-evidence':p.add_argument('--output',required=True)
        if name=='build-delta':p.add_argument('--reading',required=True);p.add_argument('--output',required=True);p.add_argument('--soft-budget',type=int,default=1000)
        if name in {'verify-delta','export-delta-evidence'}:p.add_argument('--bundle',required=True)
        if name in {'verify-delta','verify-delta-evidence'}:p.add_argument('--golden')
        if name=='export-delta-evidence':p.add_argument('--output',required=True)
        if name=='export-context':p.add_argument('--output',required=True);p.add_argument('--fragment-policy',choices=['members','file'],default='members')
        if name=='project-context':
            p.add_argument('--output',required=True);p.add_argument('--profile',choices=['balanced'],default='balanced');p.add_argument('--file-budget',type=int,default=4000);p.add_argument('--fragment-budget',type=int,default=3000);p.add_argument('--index',help='Optional frozen compiler snapshot for complete dependency evidence')
        if name=='evidence':p.add_argument('--reference',required=True,help='Original reference ID or stable source anchor')
        if name in {'skeleton','handoff'}:p.add_argument('--output',required=True)
        if name=='skeleton':p.add_argument('--file-id',required=True)
        if name=='handoff':p.add_argument('--fragment-id','--fragment',dest='fragment_id',required=True);p.add_argument('--budget',type=int,default=4000)
        if name in {'accept-skeleton','accept-fragment'}:p.add_argument('--task',required=True);p.add_argument('--response',required=True);p.add_argument('--expected-revision',required=True,type=int)
        if name=='query':p.add_argument('--symbol',required=True);p.add_argument('--kind',choices=['symbol','references','dependencies','fixtures','unresolved'],default='symbol')
        if name=='validate':p.add_argument('--target',required=True);p.add_argument('--level',choices=['rule','ast','compile','test'],default='compile');p.add_argument('--tool');p.add_argument('--source-symbol')
    args=parser.parse_args()
    try:
        if args.command=='analyze':
            overrides=dict(item.rsplit('=',1) for item in args.encoding_override)
            result=analyze(args.project,args.output,args.mode,args.release,args.classpath,args.maven,args.compiler_check,not args.online_model,args.source_encoding,overrides,args.select_test,args.profile,args.ablate_dependencies)
        elif args.command=='compare':result=compare_references(args.before,args.after);core.write(args.output,result)
        elif args.command=='compiler-evidence':
            from compiler_evidence import analyze_snapshot
            result=analyze_snapshot(args.index,args.output)
        elif args.command=='assertion-facts':
            from agent_context.assertion_pipeline import build_assertions
            result=build_assertions(args.index,args.output,args.file)
        elif args.command=='verify-assertions':
            from agent_context.assertion_verify import verify_assertions
            result=verify_assertions(args.index,args.bundle,args.golden)
        elif args.command=='trace-origins':
            from agent_context.origin_pipeline import build_origins
            result=build_origins(args.index,args.assertions,args.output)
        elif args.command=='verify-origins':
            from agent_context.origin_verify import verify_origins
            result=verify_origins(args.index,args.bundle,args.golden,args.assertions)
        elif args.command=='export-origin-evidence':
            from agent_context.origin_evidence import export_origin_evidence
            result=export_origin_evidence(args.index,args.bundle,args.output)
        elif args.command=='verify-origin-evidence':
            from agent_context.origin_evidence import verify_origin_evidence
            result=verify_origin_evidence(args.bundle,args.golden)
        elif args.command=='delta-preflight':
            from agent_context.delta_preflight import preflight
            result=preflight()
        elif args.command=='build-delta':
            from agent_context.delta_pipeline import publish_delta
            result=publish_delta(args.index,args.reading,args.output,args.soft_budget)
        elif args.command=='verify-delta':
            from agent_context.delta_verify import verify_delta
            result=verify_delta(args.index,args.bundle,args.golden)
        elif args.command=='export-delta-evidence':
            from agent_context.delta_evidence import export_delta_evidence
            result=export_delta_evidence(args.index,args.bundle,args.output)
        elif args.command=='verify-delta-evidence':
            from agent_context.delta_evidence import verify_delta_evidence
            result=verify_delta_evidence(args.bundle,args.golden)
        elif args.command=='build-reading':
            from agent_context.compact_pipeline import publish_reading
            result=publish_reading(args.index,args.business,args.output,args.file,args.soft_budget)
        elif args.command=='verify-reading':
            from agent_context.compact_verify import verify_reading
            result=verify_reading(args.index,args.bundle,args.golden)
        elif args.command=='export-reading-evidence':
            from agent_context.compact_evidence import export_reading_evidence
            result=export_reading_evidence(args.index,args.bundle,args.output)
        elif args.command=='verify-reading-evidence':
            from agent_context.compact_evidence import verify_reading_evidence
            result=verify_reading_evidence(args.bundle,args.golden)
        elif args.command=='build-business':
            from agent_context.business_pipeline import publish_business
            result=publish_business(args.index,args.contract,args.output,source_links=args.source_links)
        elif args.command=='verify-business':
            from agent_context.business_verify import verify_business
            result=verify_business(args.index,args.bundle,args.golden)
        elif args.command=='export-business-evidence':
            from agent_context.business_evidence import export_business_evidence
            result=export_business_evidence(args.index,args.bundle,args.output)
        elif args.command=='verify-business-evidence':
            from agent_context.business_evidence import verify_business_evidence
            result=verify_business_evidence(args.bundle,args.golden)
        elif args.command=='build-contract':
            from agent_context.contract_pipeline import publish_contract
            result=publish_contract(args.index,args.origins,args.output)
        elif args.command=='verify-contract':
            from agent_context.contract_verify import verify_contract
            result=verify_contract(args.index,args.bundle,args.golden,args.origins)
        elif args.command=='export-contract-evidence':
            from agent_context.contract_evidence import export_contract_evidence
            result=export_contract_evidence(args.index,args.bundle,args.output)
        elif args.command=='verify-contract-evidence':
            from agent_context.contract_evidence import verify_contract_evidence
            result=verify_contract_evidence(args.bundle,args.golden)
        elif args.command=='evidence':
            index=SemanticIndex(args.index)
            try:result=index.get_reference_evidence(args.reference)
            finally:index.close()
        elif args.command=='export-context':
            from static_delivery import export_context
            result=export_context(args.index,args.output,args.fragment_policy)
        elif args.command=='verify-context':
            from static_delivery_verify import verify_bundle
            result=verify_bundle(args.bundle)
        elif args.command=='project-context':
            from context_projection import build_projection_bundle
            result=build_projection_bundle(args.bundle,args.output,args.profile,args.file_budget,args.fragment_budget,args.index)
        elif args.command=='verify-projection':
            from projection_verify import verify_projection_bundle
            result=verify_projection_bundle(args.bundle)
        elif args.command=='generate':result=generate(args.index)
        elif args.command=='skeleton':result=skeleton(args.index,args.file_id,args.output)
        elif args.command=='handoff':result=handoff(args.index,args.fragment_id,args.output,args.budget)
        elif args.command=='query':
            index=SemanticIndex(args.index)
            try:result=getattr(index,{'symbol':'get_symbol','references':'get_references','dependencies':'get_dependencies','fixtures':'get_test_fixtures','unresolved':'get_unresolved_refs'}[args.kind])(args.symbol)
            finally:index.close()
        elif args.command=='validate':
            if args.level=='rule':
                store=StateStore(args.index,core.read(Path(args.index)/'project.json')['snapshot'])
                try:result=store.check_mapping_catalog(args.source_symbol,args.target)
                finally:store.close()
            else:
                from validate_target import validate_target
                result=validate_target(args.index,args.target,args.level,args.tool)
        else:
            store=StateStore(args.index,core.read(Path(args.index)/'project.json')['snapshot'])
            try:
                if args.command=='export-state':store.export();result=store.meta()
                elif args.command=='accept-skeleton':result=store.accept_skeleton(core.read(args.task),core.read(args.response),args.expected_revision)
                else:result=store.accept_fragment(core.read(args.task),core.read(args.response),args.expected_revision)
            finally:store.close()
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 2 if isinstance(result,dict) and result.get('status')=='BUDGET_OVERFLOW' else 0
    except Exception as exc:
        print(encoded({'status':'FAILED','type':type(exc).__name__,'reason':str(exc)}),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
