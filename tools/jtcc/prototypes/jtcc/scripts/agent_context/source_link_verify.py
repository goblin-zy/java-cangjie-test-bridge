"""Independent R03.1 verifier. Does not import source_link, prove or the builder.

Full verification replays isolated javac jobs. A hash-only check cannot certify a
caller-environment comparison stream. The canonical transport codec and frozen
build_job source/encoding adapter are explicit shared trust boundaries.
"""
import argparse,copy,json,os,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jtcc as core
from agent_context.evidence_view import EvidenceView
from agent_context.contract_verify import verify_contract
from agent_context.expression_facts import hashfile
from agent_context.environment_proof import canonical


def expected_match(view,t,caller_id):
    base={'status':'UNTRUSTED','reason':'SOURCE_ORIGIN_REQUIRED','symbolId':None,'declarationEnvironmentId':None,
        'declarationElementKey':None,'signatureEvidence':[],'sourceAnchor':None}
    caller=view.environments.get(caller_id);decl=t.get('origin',{}).get('declaration',{})
    if t.get('origin',{}).get('kind')!='SOURCE' or not caller or t.get('kind') not in ['METHOD','CONSTRUCTOR']:return base
    candidates=[]
    for s in view.symbols.values():
        d=s['detail'];f=view.files[s['file_id']]
        if s['kind']!=('method' if t['kind']=='METHOD' else 'constructor'):continue
        if (f['path'],f['source_hash'],d['start'],d['end'],d.get('owner'))==(decl.get('file'),decl.get('sourceHash'),decl.get('start'),decl.get('end'),t.get('owner')):candidates.append(s)
    if not candidates:return {**base,'status':'MISSING','reason':'SOURCE_DECLARATION_NOT_FOUND'}
    if len(candidates)!=1:return {**base,'status':'AMBIGUOUS','reason':'SOURCE_DECLARATION_AMBIGUOUS'}
    s=candidates[0];d=s['detail'];f=view.files[s['file_id']];callee=view.environments[s['environment_id']]
    base.update(symbolId=s['id'],declarationEnvironmentId=s['environment_id'])
    if caller['moduleId']!=callee['moduleId'] or not any(f['path'].startswith(r.rstrip('/')+'/') for r in caller['sourceRoots']) or caller['sourceSet']=='main' and callee['sourceSet']=='test':return {**base,'status':'NOT_VISIBLE','reason':'SOURCE_NOT_VISIBLE'}
    a,b=view.material.source(f)[0].byte_span(d['start'],d['end'])
    base['sourceAnchor']={'fileId':f['id'],'path':f['path'],'sourceHash':f['source_hash'],'span':{'start':d['start'],'end':d['end'],'unit':'utf16'},'byteSpan':{'start':a,'end':b}}
    if (decl.get('byteStart'),decl.get('byteEnd'))!=(a,b):return {**base,'reason':'SOURCE_BYTE_ANCHOR_CONFLICT'}
    evidence=[];primitives=dict(zip(['void','boolean','byte','char','short','int','long','float','double'],['V','Z','B','C','S','I','J','F','D']))
    def part(syntax,role):
        if syntax in primitives:return primitives[syntax]
        if set(syntax)&set('<>[]?') or '...' in syntax:return None
        hits=[]
        for r in view.db.execute("SELECT id,payload FROM type_edges WHERE file_id=? AND kind IN ('PARAM_TYPE','RETURN_TYPE')",(f['id'],)):
            v=json.loads(r['payload']);loc=v['location'];target=v.get('target') or {}
            if d['start']<=loc['start']<loc['end']<=(d.get('body_start') or d.get('signature_end') or d['end']) and v.get('semanticPath')==role and v['status']=='COMPILER_BOUND' and target.get('kind') in ['CLASS','INTERFACE','ENUM','ANNOTATION_TYPE']:
                hits.append((r['id'],target.get('binaryOwner')))
        if len(hits)!=1 or not hits[0][1]:return None
        evidence.append(hits[0][0]);return 'L'+hits[0][1].replace('.','/')+';'
    parameters=[part(p['type'],['parameter['+str(i)+']','type']) for i,p in enumerate(d.get('parameters',[]))]
    result='V' if s['kind']=='constructor' else part(d.get('return_type',''),['return'])
    key=None if None in parameters or result is None else d['owner']+'#'+('<init>' if s['kind']=='constructor' else d['name'])+'('+''.join(parameters)+')'+result
    base.update(declarationElementKey=key,signatureEvidence=evidence)
    if key is None:return {**base,'reason':'DECLARATION_DESCRIPTOR_UNPROVEN'}
    if key!=t.get('elementKey') or t.get('binaryOwner')!=d['owner']:return {**base,'reason':'DECLARATION_DESCRIPTOR_CONFLICT'}
    return {**base,'status':'EXACT','reason':'EXACT_ANCHOR_HASH_KIND_OWNER_AND_DECLARATION_DESCRIPTOR'}


def check_comparison(view,root,replay):
    from compiler_evidence import build_job
    m=core.read(root/'comparison-manifest.json')
    if set(m['jobs'])!={'main','test'} or m.get('authoritativeEnvironmentsUnchanged') is not True or m.get('summaryAuthority')!='ORIGINAL_DECLARATION_ENVIRONMENT':raise ValueError('LINK_COMPARISON_AUTHORITY')
    if (m['sourceSnapshotId'],m['compilerEvidenceRevision'],m['databaseSha256'])!=(view.manifest['snapshot'],view.material.overlay['evidenceRevision'],view.databaseHash):raise ValueError('LINK_COMPARISON_PARENT')
    values={};lib=core.BASE/'vendor/java-libs';sources=[core.BASE/'tools/SymbolFacts.java',*sorted((core.BASE/'tools/compiler').glob('*.java'))]
    if m['backendSources']!={p.name:hashfile(p) for p in sources}:raise ValueError('LINK_COMPILER_IMPLEMENTATION_CHANGED')
    for jar in core.read(lib/'manifest.json'):
        if hashfile(lib/jar['file'])!=jar['sha256']:raise ValueError('LINK_COMPILER_DEPENDENCY_CHANGED')
    compiler=Path(view.environments[m['jobs']['main']['environmentId']]['toolchainJdk'])
    java=compiler.with_name('java.exe' if os.name=='nt' else 'java')
    if replay:
        if not compiler.is_file() or not java.is_file():raise ValueError('FULL_VALIDATION_NOT_PERFORMED_FROZEN_JDK_UNAVAILABLE')
        version=subprocess.run([str(java),'-version'],capture_output=True,check=True).stderr.decode(errors='replace')
        if version!=view.manifest['hostJdk']:raise ValueError('FULL_VALIDATION_NOT_PERFORMED_JDK_VERSION_MISMATCH')
    with tempfile.TemporaryDirectory(prefix='jtcc-proof-replay-') as temp:
        temp=Path(temp)
        if replay:
            p=subprocess.run([str(compiler),'-encoding','UTF-8','--release','17','-cp',str(lib/'*'),'-d',str(temp),*[str(p) for p in sources]],capture_output=True,timeout=120)
            if p.returncode:raise ValueError('FULL_VALIDATION_NOT_PERFORMED_COMPILER_HELPER')
        for name,entry in m['jobs'].items():
            env=view.environments[entry['environmentId']]
            for field in ['job','stream']:
                if hashfile(core.safe(root,entry[field]))!=entry[field+'Sha256']:raise ValueError('LINK_COMPARISON_HASH')
            job=core.read(root/entry['job']);replay_env=copy.deepcopy(env)
            from artifact_paths import artifact_path_key
            artifact_hashes={}
            for artifact in replay_env.get('artifactVerification',{}).get('artifacts',[]):
                artifact_hashes[artifact_path_key(artifact['path'])]=artifact['sha256']
                mirror=view.root/'dependencies'/(artifact['sha256']+'.jar')
                if mirror.is_file():
                    old=artifact['path'];artifact['path']=str(mirror)
                    replay_env['classpath']=[str(mirror) if p==old else p for p in replay_env['classpath']]
                    artifact_hashes[artifact_path_key(str(mirror))]=artifact['sha256']
            expected=build_job(view.root,replay_env,view.manifest,view.material.index);expected['emitFiles']=m['watchedFiles']
            def job_identity(j):
                j=copy.deepcopy(j)
                # Absolute source paths are transport metadata; every relative path,
                # raw/decoded hash, encoding and BOM decision remains mandatory.
                for source in j['sources']:source.pop('file',None)
                return j
            recorded_expected=copy.deepcopy(expected);recorded_expected['classpath']=env['classpath']
            if job_identity(job)!=job_identity(recorded_expected):raise ValueError('LINK_JOB_NOT_FROZEN_ENVIRONMENT')
            data=[json.loads(l) for l in (root/entry['stream']).read_text(encoding='utf-8').splitlines()]
            if replay:
                jp=temp/(name+'.job.json');out=temp/(name+'.jsonl');core.write(jp,expected)
                p=subprocess.run([str(java),'-Xmx1536m','-Dfile.encoding=UTF-8','-cp',str(temp)+os.pathsep+str(lib/'*'),'JavacBackend',str(jp),str(out)],capture_output=True,timeout=300)
                if p.returncode:raise ValueError('FULL_VALIDATION_NOT_PERFORMED_COMPILER_REPLAY')
                fresh=[json.loads(l) for l in out.read_text(encoding='utf-8').splitlines()]
                def replay_identity(record):
                    record=copy.deepcopy(record)
                    def walk(v):
                        if isinstance(v,dict):
                            if v.get('kind')=='ARTIFACT':
                                uri=v.get('uri','')
                                if not uri.startswith('jar:') or '!/' not in uri:raise ValueError('LINK_REPLAY_ARTIFACT_ORIGIN')
                                path,entry=uri[4:].split('!/',1);h=artifact_hashes.get(artifact_path_key(path))
                                if not h:raise ValueError('LINK_REPLAY_UNRECORDED_ARTIFACT')
                                v['uri']='jar:sha256:'+h+'!/'+entry
                            for child in v.values():walk(child)
                        elif isinstance(v,list):
                            for child in v:walk(child)
                    walk(record);return json.dumps(record,sort_keys=True)
                if sorted(map(replay_identity,fresh))!=sorted(map(replay_identity,data)):raise ValueError('LINK_REPLAY_OBSERVATION_MISMATCH')
            summary=[r['payload'] for r in data if r['entity']=='summary']
            if len(summary)!=1:raise ValueError('LINK_SUMMARY_COVERAGE')
            values[name]={'summary':summary[0],'references':sorted(set(canonical(r['payload']) for r in data if r['entity']=='reference')),
                'types':sorted(set(canonical(r['payload']) for r in data if r['entity']=='type_edge')),
                'referenceCount':sum(r['entity']=='reference' for r in data),'typeCount':sum(r['entity']=='type_edge' for r in data),
                'unbound':sum(r['payload'].get('status')!='COMPILER_BOUND' for r in data if r['entity'] in ['reference','type_edge'])}
    original={'references':[],'types':[]}
    for name in m['watchedFiles']:
        f=next(f for f in view.files.values() if f['path']==name and f['environment_id']==m['jobs']['main']['environmentId'])
        for key,table in [('references','compiler_observations'),('types','type_edges')]:
            original[key] += [canonical(json.loads(r[0])) for r in view.db.execute('SELECT payload FROM '+table+' WHERE file_id=?',(f['id'],))]
    agreement=all(sorted(set(original[k]))==values['main'][k] for k in original)
    return m,values,agreement


def verify(index,contract,bundle,replay=True):
    root=Path(bundle);manifest=core.read(root/'manifest.json');doc=core.read(root/'source-links.json')
    if manifest.get('schemaVersion')!='jtcc-source-link-delivery-v1' or doc.get('schemaVersion')!='jtcc-source-links-v1':raise ValueError('LINK_SCHEMA_VERSION')
    if set(doc)!={'schemaVersion','sourceSnapshotId','compilerEvidenceRevision','parentD4ContentId','databaseSha256','matches','proofs','occurrences','newExecutionEvents','newAssertions','executionStatus','historicalD5Unchanged'}:raise ValueError('LINK_UNKNOWN_FIELDS')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('LINK_MANIFEST_ID')
    for name,h in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=h:raise ValueError('LINK_ARTIFACT_HASH')
    if {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}!=set(manifest['artifacts'])|{'manifest.json'}:raise ValueError('LINK_ARTIFACT_INVENTORY')
    verify_contract(index,contract);c=core.read(Path(contract)/'contract.json')
    with EvidenceView(index) as view:
        if doc['sourceSnapshotId']!=c['sourceSnapshotId'] or doc['compilerEvidenceRevision']!=c['compilerEvidenceRevision'] or doc['databaseSha256']!=view.databaseHash or doc['parentD4ContentId']!=core.read(Path(contract)/'manifest.json')['contentId']:raise ValueError('LINK_PARENT')
        cm,compared,agreement=check_comparison(view,root/'comparison',replay)
        expected={};match_ids=set();proof_ids=set()
        for eid,e in c['events'].items():
            sym=c['symbols'].get(e['symbolRef'],{});t=sym.get('target',{})
            if t.get('origin',{}).get('kind')!='SOURCE' or t.get('kind') not in ['METHOD','CONSTRUCTOR']:continue
            caller=sym['environmentId'];mid=core.digest([t,caller]);m=expected_match(view,t,caller);match_ids.add(mid)
            if doc['matches'].get(mid)!=m:raise ValueError('LINK_DECLARATION_IDENTITY_SIGNATURE_VISIBILITY')
            row=next((r for r in doc['occurrences'] if r['eventRef']==eid),None)
            if row is None:raise ValueError('LINK_OCCURRENCE_MISSING')
            p=doc['proofs'].get(row['proofId']);proof_ids.add(row['proofId'])
            if not p or p['proofId']!=core.digest({k:v for k,v in p.items() if k!='proofId'}):raise ValueError('LINK_PROOF_ID')
            callee=m['declarationEnvironmentId'];ce=view.environments[caller];de=view.environments.get(callee,{})
            platform=lambda env:{k:env.get(k) for k in ['moduleId','javaRelease','platformApiHash','toolchainJdk']}
            artifacts=lambda env:[{'path':path,'sha256':view.manifest.get('dependencyHashes',{}).get(path)} for path in env.get('classpath',[])]
            checks={'rulesVersion':'source-application-proof-v1','sourceSnapshotId':view.manifest['snapshot'],
                'compilerEvidenceRevision':view.material.overlay['evidenceRevision'],'inputDatabaseSha256':view.databaseHash,
                'callerEnvironmentId':caller,'declarationEnvironmentId':callee,'declarationElementKey':m['declarationElementKey'],'sourceAnchor':m['sourceAnchor'],
                'callerOrderedArtifacts':artifacts(ce),'declarationOrderedArtifacts':artifacts(de),'callerRoots':ce['sourceRoots'],'declarationRoots':de.get('sourceRoots',[]),
                'callerPlatform':platform(ce),'declarationPlatform':platform(de),'permitsRuntimeEquivalence':False,
                'applicationStatus':'NOT_ATTACHED_R03_1_CHECKPOINT',
                'unclosed':['DYNAMIC_DISPATCH','CLASS_INITIALIZATION','IMPLICIT_CONVERSIONS_NOT_SEPARATELY_EMITTED','EXCEPTIONS_AND_GLOBAL_EFFECTS','RUNTIME_CLASSLOADING']}
            a,b=compared['main'],compared['test'];scope=cm['jobs']['main']['environmentId']==callee and cm['jobs']['test']['environmentId']==caller and m['sourceAnchor'] and m['sourceAnchor']['path'] in cm['watchedFiles']
            verdict='UNPROVEN';reason='DECLARATION_NOT_EXACT';coverage=None;permit=False
            if m['status']=='EXACT':
                if platform(ce)!=platform(de):reason='ENV_PLATFORM_OR_MODULE_CONFLICT'
                elif caller==callee:verdict='SAME_ENV';reason='SAME_FROZEN_ENVIRONMENT';permit=True
                elif (ce['sourceSet'],de.get('sourceSet'))!=('test','main'):reason='CROSS_SOURCESET_DIRECTION_UNSUPPORTED'
                elif not scope:reason='COMPARISON_SCOPE_MISSING'
                else:
                    coverage={'watchedFiles':cm['watchedFiles'],'originalMainAgreement':agreement,'mainReferenceCount':a['referenceCount'],'callerReferenceCount':b['referenceCount'],
                        'mainTypeCount':a['typeCount'],'callerTypeCount':b['typeCount'],'mainStreamSha256':cm['jobs']['main']['streamSha256'],
                        'callerStreamSha256':cm['jobs']['test']['streamSha256'],'mainJobSha256':cm['jobs']['main']['jobSha256'],'callerJobSha256':cm['jobs']['test']['jobSha256'],
                        'scope':'ALL_CAPTURED_REFERENCE_AND_TYPE_TARGETS_FOR_WHOLE_DECLARATION_FILE; NOT_CONVERSION_OR_RUNTIME_EQUIVALENCE'}
                    if not agreement:reason='ORIGINAL_DECLARATION_BINDING_CONFLICT'
                    elif any(v['unbound'] or v['summary']['status']!='ATTRIBUTED' or v['summary']['errors'] for v in [a,b]):reason='ENV_ATTRIBUTION_INCOMPLETE'
                    elif a['references']!=b['references'] or a['types']!=b['types']:reason='ENV_BINDING_CONFLICT'
                    else:verdict='PROVEN_BOUNDED_COMPATIBILITY';reason='ISOLATED_REATTRIBUTION_ALL_CAPTURED_TARGETS_MATCH';permit=True
            checks.update(verdict=verdict,reason=reason,coverage=coverage,permitsConditionalDeclarationReference=permit)
            if {k:v for k,v in p.items() if k!='proofId'}!=checks:raise ValueError('LINK_ENVIRONMENT_PROOF_OR_VERDICT')
            test=next(t for t in c['tests'] if t['testId']==e['testId'])
            triggers=[{'assertionId':x['assertionId'],**l} for x in test['assertions'] for l in x['comparison'].get('deferredInvocationLinks',[]) if l['deferredRegionId']==e['regionId']]
            expected[eid]={'eventRef':eid,'sourceEventId':e['eventId'],'testId':e['testId'],'regionId':e['regionId'],'executionMode':e['executionMode'],
                'targetElementKey':t['elementKey'],'declarationMatchId':mid,'proofId':p['proofId'],'declarationStatus':m['status'],'proofStatus':verdict,
                'applicationStatus':'NOT_ATTACHED_R03_1_CHECKPOINT','summaryStatus':'NOT_RUN_R03_2_PENDING','deferredTriggers':triggers,
                'receiverValueId':e['receiverValueId'],'argumentValueIds':e['orderedArgumentValueIds']}
        if len(doc['occurrences'])!=len(expected) or {r['eventRef']:r for r in doc['occurrences']}!=expected:raise ValueError('LINK_OCCURRENCE_OR_DEFERRED_CONDITION')
        if set(doc['matches'])!=match_ids or set(doc['proofs'])!=proof_ids:raise ValueError('LINK_EXTRA_OR_MISSING_PROOF')
        if doc['newExecutionEvents'] or doc['newAssertions'] or doc['executionStatus']!='NOT_EXECUTED' or doc['historicalD5Unchanged'] is not True:raise ValueError('LINK_RUNTIME_OVERCLAIM')
        report={'status':'GENERATED_PENDING_INDEPENDENT_PROOF_REPLAY','occurrences':len(expected),
            'uniqueDeclarations':len({m['symbolId'] for m in doc['matches'].values() if m['status']=='EXACT'}),
            'exactOccurrences':sum(r['declarationStatus']=='EXACT' for r in expected.values()),
            'boundedCompatibleOccurrences':sum(r['proofStatus']=='PROVEN_BOUNDED_COMPATIBILITY' for r in expected.values()),
            'deferredOccurrences':sum(r['executionMode']=='DEFERRED' for r in expected.values()),'attachedApplications':0,'executionStatus':'NOT_EXECUTED'}
        if core.read(root/'report.json')!=report:raise ValueError('LINK_REPORT_MISMATCH')
        return {'status':'PASS_REPLAYED_BOUNDED_STATIC_PROOF' if replay else 'PASS_STRUCTURE_ONLY_NOT_COMPILER_REPLAYED','occurrences':len(expected),
            'exactOccurrences':sum(r['declarationStatus']=='EXACT' for r in expected.values()),'boundedCompatibleOccurrences':sum(r['proofStatus']=='PROVEN_BOUNDED_COMPATIBILITY' for r in expected.values()),
            'deferredOccurrences':sum(r['executionMode']=='DEFERRED' for r in expected.values()),'attachedApplications':0,'runtime':'NOT_EXECUTED'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['index','contract','bundle']:p.add_argument('--'+name,required=True)
    a=p.parse_args();print(json.dumps(verify(a.index,a.contract,a.bundle)))
