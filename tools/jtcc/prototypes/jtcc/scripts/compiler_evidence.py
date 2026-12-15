"""Immutable compiler evidence overlay consuming PR-01 snapshots, never running Maven."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import jtcc as core
from semantic_index import SemanticIndex,encoded,uid,sql_text
from source_text import SourceText
from evidence_matcher import EvidenceMatcher
from binding_comparator import compare_bindings
from diagnostic_classifier import classify_reference

SCHEMA='''
CREATE TABLE compiler_runs(environment_id TEXT PRIMARY KEY REFERENCES environments(id),status TEXT,payload TEXT NOT NULL);
CREATE TABLE compiler_observations(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),file_id TEXT REFERENCES files(id),family TEXT,role TEXT,status TEXT,start INTEGER,end INTEGER,element_key TEXT,payload TEXT NOT NULL);
CREATE INDEX compiler_location ON compiler_observations(file_id,start,end,family);
CREATE TABLE compiler_diagnostics(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),file_id TEXT REFERENCES files(id),code TEXT,severity TEXT,payload TEXT NOT NULL);
CREATE TABLE reference_evidence(id TEXT PRIMARY KEY,reference_id TEXT REFERENCES refs(id),backend TEXT,stable_anchor TEXT,observation_id TEXT REFERENCES compiler_observations(id),status TEXT,payload TEXT NOT NULL);
CREATE INDEX evidence_reference ON reference_evidence(reference_id);
CREATE INDEX evidence_observation ON reference_evidence(observation_id);
CREATE TABLE merged_bindings(reference_id TEXT PRIMARY KEY REFERENCES refs(id),status TEXT,role TEXT,trusted INTEGER,element_key TEXT,cause TEXT,payload TEXT NOT NULL);
CREATE TABLE type_edges(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),file_id TEXT REFERENCES files(id),kind TEXT,status TEXT,target_key TEXT,payload TEXT NOT NULL);
CREATE TABLE compiler_members(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),element_key TEXT,implicit INTEGER,payload TEXT NOT NULL);
CREATE TABLE test_semantic_contracts(symbol_id TEXT PRIMARY KEY REFERENCES symbols(id),status TEXT,payload TEXT NOT NULL);
CREATE TABLE critical_references(test_symbol_id TEXT REFERENCES symbols(id),reference_id TEXT REFERENCES refs(id),category TEXT,relation TEXT,PRIMARY KEY(test_symbol_id,reference_id));
'''


def hashfile(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compiler_hash():
    # Hash the executed compiler dependency closure, not unrelated delivery/report tools.
    dependencies=['compiler_evidence.py','jtcc.py','semantic_index.py','source_text.py','build_trust.py','binding_comparator.py','evidence_matcher.py','diagnostic_classifier.py','test_semantics.py','trusted_test_semantics.py','framework_identity.py','static_test_discovery.py','artifact_paths.py']
    files=[core.BASE/'tools/SymbolFacts.java',*sorted((core.BASE/'tools/compiler').glob('*.java')),*[core.HOME/'scripts'/name for name in dependencies]]
    return core.digest({p.name:hashfile(p) for p in files})


def reference_digest(db):
    digest=hashlib.sha256()
    for row in db.execute('SELECT * FROM refs ORDER BY id'):digest.update(encoded(dict(row)).encode())
    return digest.hexdigest()


def table_digest(db,table,key):
    digest=hashlib.sha256()
    for row in db.execute('SELECT * FROM '+table+' ORDER BY '+key):digest.update(encoded(dict(row)).encode())
    return digest.hexdigest()


def build_job(root,env,manifest,index):
    compiler=Path(env['toolchainJdk']);platform=compiler.parent.parent/'lib/ct.sym'
    if env.get('platformApiHashKind')=='CT_SYM' and (not platform.exists() or hashfile(platform)!=env['platformApiHash']):raise ValueError('COMPILER_PLATFORM_HASH_MISMATCH')
    settings={p:e for e in manifest['environments'] for p in e['files']};sources=[];blocked=[]
    frozen={r['path']:json.loads(r['payload']).get('encodingDecision',{}) for r in index.db.execute('SELECT path,payload FROM files')}
    for source in env['sourceRoots']:
        if not (root/'source'/source).resolve().is_relative_to((root/'source').resolve()):raise ValueError('SOURCE_ROOT_OUTSIDE_SNAPSHOT')
    files=sorted({p.relative_to(root/'source').as_posix() for source in env['sourceRoots'] for p in (root/'source'/source).rglob('*.java')})
    for path in files:
        owner=settings.get(path,env);raw=(root/'source'/path).read_bytes()
        if hashfile(root/'source'/path)!=manifest['sourceHashes'][path]:raise ValueError('SOURCE_HASH_MISMATCH: '+path)
        try:view=SourceText.decode(raw,owner.get('sourceEncoding'),owner.get('encodingOverrides',{}).get(path))
        except (ValueError,LookupError) as exc:blocked.append({'file':path,'reason':str(exc)});continue
        if frozen.get(path,{}).get('decodedHash',view.manifest()['decodedHash'])!=view.manifest()['decodedHash']:raise ValueError('FROZEN_DECODED_HASH_MISMATCH: '+path)
        sources.append({'file':str((root/'source'/path).resolve()),'relativePath':path,'rawHash':manifest['sourceHashes'][path],
                        'decodedHash':view.manifest()['decodedHash'],'encoding':view.decision['javaEncoding'],'bomBytes':view.decision['bomBytes']})
    # Recheck just before attribution. No ambient or newly resolved dependencies.
    cp=[];invalid=[]
    for artifact in env.get('artifactVerification',{}).get('artifacts',[]):
        path=artifact['path']
        if artifact['status']!='VERIFIED':invalid.append(artifact);continue
        if not Path(path).is_file() or hashfile(path)!=artifact['sha256']:raise ValueError('DEPENDENCY_HASH_MISMATCH: '+path)
        cp.append(path)
    if cp!=[p for p in env['classpath'] if p not in {a['path'] for a in invalid}]:raise ValueError('CLASSPATH_ORDER_MISMATCH')
    return {'sources':sources,'sourceRoots':[str((root/'source'/p).resolve()) for p in env['sourceRoots']], 'emitFiles':env['files'],'release':env['javaRelease'],'classpath':cp,'blockedSources':blocked,'invalidArtifacts':invalid,
            'environmentId':env['environmentId'],'sourceSnapshotId':manifest['snapshot']}


def import_environment(index,env,stream):
    eid=env['environmentId'];rows=[];diagnostics=[];summary=None;seen=set();duplicates=0
    with Path(stream).open(encoding='utf-8') as source:
        for line in source:
            record=json.loads(line);value=record['payload'];entity=record['entity'];loc=value.get('location') or {};path=loc.get('file')
            fid=uid(eid,path) if path else None
            if entity=='reference':
                identifier=uid(eid,'javac',value)
                if identifier in seen:duplicates+=1;continue
                seen.add(identifier);value['id']=identifier
                origin=(value.get('target') or {}).get('origin',{})
                if origin.get('kind')=='PLATFORM':origin.update(release=env['javaRelease'],platformApiHash=env.get('platformApiHash'),uriPurpose='FILE_MANAGER_ORIGIN_HINT')
                key=(value.get('target') or {}).get('elementKey')
                index.db.execute('INSERT INTO compiler_observations VALUES(?,?,?,?,?,?,?,?,?,?)',(value['id'],eid,fid,value['family'],value['role'],value['status'],loc['start'],loc['end'],sql_text(key),encoded(value)));rows.append(value)
                if (value.get('target') or {}).get('implicit'):
                    target=value['target'];index.db.execute('INSERT OR IGNORE INTO compiler_members VALUES(?,?,?,?,?)',(uid(eid,target['elementKey']),eid,sql_text(target['elementKey']),1,encoded(target)))
            elif entity=='diagnostic':
                original=value['id'];value['id']=uid(eid,'diagnostic',original);value['localId']=original
                diagnostic_file=uid(eid,value['file']) if value.get('file') in env['files'] else None
                index.db.execute('INSERT INTO compiler_diagnostics VALUES(?,?,?,?,?,?)',(value['id'],eid,diagnostic_file,value['code'],value['severity'],encoded(value)));diagnostics.append(value)
            elif entity=='type_edge':
                key=(value.get('target') or {}).get('elementKey');identifier=uid(eid,'edge',value)
                index.db.execute('INSERT OR IGNORE INTO type_edges VALUES(?,?,?,?,?,?,?)',(identifier,eid,fid,value['edgeKind'],value['status'],sql_text(key),encoded(value)))
            elif entity=='implicit_member':
                index.db.execute('INSERT OR IGNORE INTO compiler_members VALUES(?,?,?,?,?)',(uid(eid,value['elementKey']),eid,sql_text(value['elementKey']),1,encoded(value)))
            elif entity=='summary':summary=value
    if summary is None:raise ValueError('COMPILER_SUMMARY_MISSING')
    summary['identicalTreeOccurrencesDeduplicated']=duplicates
    index.db.execute('INSERT INTO compiler_runs VALUES(?,?,?)',(eid,summary['status'],encoded(summary)))
    # Diagnostic IDs within a Java run are local. Keep stable SQL IDs alongside them.
    for diagnostic in diagnostics:diagnostic['id']=diagnostic['localId']
    return rows,diagnostics,summary


def merge_environment(index,env,rows,diagnostics):
    eid=env['environmentId'];matcher=EvidenceMatcher(rows);views={};matched=set()
    query='SELECT r.*,f.path FROM refs r JOIN files f ON r.file_id=f.id WHERE f.environment_id=? ORDER BY r.id'
    for reference in index.db.execute(query,(eid,)).fetchall():
        parser=json.loads(reference['payload']);path=reference['path']
        if path not in views:
            metadata=json.loads(index.db.execute('SELECT payload FROM files WHERE id=?',(reference['file_id'],)).fetchone()[0])
            views[path]=SourceText.decode((index.root/'source'/path).read_bytes(),override=metadata.get('encodingDecision',{}).get('encoding'))
        match=matcher.match(path,parser,views[path].slice_text)
        anchor=parser['sourceAnchor']
        index.db.execute('INSERT INTO reference_evidence VALUES(?,?,?,?,?,?,?)',(uid(reference['id'],'solver'),reference['id'],'JAVA_SYMBOL_SOLVER',anchor,None,reference['resolution'],encoded(dict(reference))))
        for candidate in match['candidates']:
            matched.add(candidate['id'])
            index.db.execute('INSERT INTO reference_evidence VALUES(?,?,?,?,?,?,?)',(uid(reference['id'],candidate['id']),reference['id'],'JAVAC',anchor,candidate['id'],candidate['status'],encoded(candidate)))
        merged=compare_bindings(reference,parser,match,diagnostics,env);classification=classify_reference(reference,merged,env)
        merged.update(classification);merged['referenceId']=reference['id'];merged['sourceAnchor']=anchor
        index.db.execute('INSERT INTO merged_bindings VALUES(?,?,?,?,?,?,?)',(reference['id'],merged['status'],merged.get('role','UNKNOWN'),int(merged['trusted']),sql_text(merged.get('elementKey')),classification['primaryCause'],encoded(merged)))
    return {'compilerRows':len(rows),'matchedCompilerRows':len(matched),'compilerOnlyRows':len(rows)-len(matched)}


def reports(index,parent,output):
    counts=dict(index.db.execute('SELECT status,count(*) FROM merged_bindings GROUP BY status'))
    transitions=[dict(r) for r in index.db.execute('SELECT r.evidence AS previous,m.status AS current,count(*) AS count FROM refs r JOIN merged_bindings m ON r.id=m.reference_id GROUP BY r.evidence,m.status')]
    query='SELECT r.id,r.kind,r.evidence,r.payload,f.path,f.source_hash,e.source_set,m.status,m.role,m.trusted,m.cause,m.payload AS merged FROM refs r JOIN files f ON r.file_id=f.id JOIN environments e ON f.environment_id=e.id JOIN merged_bindings m ON r.id=m.reference_id ORDER BY r.id'
    candidates=[];conflicts=[]
    with (output/'reference-diff.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['referenceId','sourceAnchor','file','kind','originalEvidence','mergedStatus','role','trusted','cause'])
        for row in index.db.execute(query):
            raw=json.loads(row['payload']);merged=json.loads(row['merged'])
            writer.writerow([row['id'],raw['sourceAnchor'],row['path'],row['kind'],row['evidence'],row['status'],row['role'],row['trusted'],row['cause']])
            if row['status']=='CONFLICT':conflicts.append({'referenceId':row['id'],'file':row['path'],'parser':raw,'merged':merged})
            if row['kind'] in {'identifier','member_select'} and (row['evidence']=='UNKNOWN' or (raw.get('name') or '')[:1].isupper()):
                decision='VERIFIED_TYPE' if row['trusted'] and row['role'] in {'TYPE_QUALIFIER','TYPE_REFERENCE','PACKAGE_QUALIFIER'} else 'REJECTED_VALUE' if row['trusted'] else 'UNCONFIRMED'
                candidates.append({'referenceId':row['id'],'sourceAnchor':raw['sourceAnchor'],'file':row['path'],'name':raw.get('name'),'decision':decision,'role':row['role'],'status':row['status']})
    core.write(output/'qualifier-candidates.json',{'counts':dict(Counter(r['decision'] for r in candidates)),'references':candidates})
    core.write(output/'binding-conflicts.json',conflicts)
    # The PR-01 review called out 70 same-evidence changes. Preserve every row
    # from its original controlled experiment, then attach the new adjudication.
    pair=parent.parent/'reference-pair.json';changes=[]
    if pair.exists():
        by_anchor={json.loads(r['payload'])['sourceAnchor']:json.loads(r['merged']) for r in index.db.execute(query)}
        for row in core.read(pair)['rows']:
            if row['status']=='CHANGED' and len(row['before'])==len(row['after'])==1 and row['before'][0]['evidence']==row['after'][0]['evidence']:
                changes.append({**row,'compilerComparison':by_anchor.get(row['anchor'])})
    core.write(output/'pr01-same-status-changes.json',changes)
    summary={'schemaVersion':'compiler-evidence-v1','sourceSnapshotId':core.read(output/'project.json')['snapshot'],
             'referenceCount':index.db.execute('SELECT count(*) FROM refs').fetchone()[0],'mergedStatuses':counts,'evidenceTransitions':transitions,
             'causes':dict(index.db.execute('SELECT cause,count(*) FROM merged_bindings GROUP BY cause')),
             'roles':dict(index.db.execute('SELECT role,count(*) FROM merged_bindings GROUP BY role')),
             'compilerRuns':[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM compiler_runs ORDER BY environment_id')],
             'compilerOnlyReferences':index.db.execute('SELECT count(*) FROM compiler_observations c WHERE NOT EXISTS(SELECT 1 FROM reference_evidence e WHERE e.observation_id=c.id)').fetchone()[0],
             'typeEdges':dict(index.db.execute('SELECT kind,count(*) FROM type_edges GROUP BY kind')),
             'implicitMembers':index.db.execute('SELECT count(*) FROM compiler_members').fetchone()[0],
             'pr01SameStatusChangesReviewed':len(changes),'qualifierCandidates':dict(Counter(r['decision'] for r in candidates))}
    core.write(output/'diagnostics-summary.json',summary)
    return summary


def analyze_snapshot(parent,output):
    parent=Path(parent).resolve();output=Path(output).resolve()
    if output.exists() or output.is_relative_to(parent) or parent.is_relative_to(output):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    manifest=core.read(parent/'project.json');started=time.monotonic()
    implementation_hash=compiler_hash()
    output.parent.mkdir(parents=True,exist_ok=True)
    with core.staging_directory(output.parent) as temporary:
        stage=Path(temporary)/'published';stage.mkdir()
        for name in ['source','modules','translation-state']:
            if (parent/name).exists():shutil.copytree(parent/name,stage/name)
        for name in ['project.json','environments.json','scope.lock.json']:
            if (parent/name).exists():shutil.copy2(parent/name,stage/name)
        (stage/'index').mkdir()
        for metadata in (parent/'index').iterdir():
            if metadata.is_file() and not metadata.name.startswith('semantic.db'):shutil.copy2(metadata,stage/'index'/metadata.name)
        original=SemanticIndex(parent)
        try:
            before=reference_digest(original.db)
            import sqlite3
            destination=sqlite3.connect(stage/'index/semantic.db')
            try:original.db.backup(destination)
            finally:destination.close()
        finally:original.close()
        index=SemanticIndex(stage)
        try:
            index.db.executescript(SCHEMA)
            library=core.BASE/'vendor/java-libs';classes=stage/'compiler-classes';classes.mkdir()
            for artifact in core.read(library/'manifest.json'):
                if hashfile(library/artifact['file'])!=artifact['sha256']:raise ValueError('ANALYZER_JAR_HASH_MISMATCH')
            java=[core.BASE/'tools/SymbolFacts.java',*sorted((core.BASE/'tools/compiler').glob('*.java'))]
            command=['javac','-encoding','UTF-8','--release','17','-cp',str(library/'*'),'-d',str(classes),*[str(p) for p in java]]
            process=subprocess.run(command,capture_output=True,timeout=120);(stage/'compiler-helper.stderr.log').write_bytes(process.stderr)
            if process.returncode:raise ValueError('COMPILER_HELPER_FAILED: '+process.stderr.decode(errors='replace'))
            coverage={}
            for env in manifest['environments']:
                folder=stage/'compiler'/env['environmentId'];folder.mkdir(parents=True)
                job=build_job(stage,env,manifest,index);core.write(folder/'job.json',job)
                java_tool=Path(env['toolchainJdk']).with_name('java.exe' if os.name=='nt' else 'java')
                version=subprocess.run([str(java_tool),'-version'],capture_output=True,check=True).stderr.decode(errors='replace')
                if version!=manifest['hostJdk']:raise ValueError('COMPILER_JDK_VERSION_CHANGED')
                command=[str(java_tool),'-Xmx1536m','-Dfile.encoding=UTF-8','-cp',str(classes)+os.pathsep+str(library/'*'),'JavacBackend',str(folder/'job.json'),str(folder/'evidence.jsonl')]
                process=subprocess.run(command,capture_output=True,timeout=300);(folder/'stderr.log').write_bytes(process.stderr)
                if process.returncode:raise ValueError('COMPILER_BACKEND_FAILED: '+process.stderr.decode(errors='replace')[-3000:])
                rows,diagnostics,summary=import_environment(index,env,folder/'evidence.jsonl')
                if summary['status']=='ATTRIBUTION_FAILED':index.diagnostic('COMPILER_ATTRIBUTION_FAILED',summary,env['environmentId'],severity='ERROR')
                coverage[env['environmentId']]=merge_environment(index,env,rows,diagnostics)
                index.db.commit()
            if before!=reference_digest(index.db):raise ValueError('ORIGINAL_REFERENCE_EVIDENCE_CHANGED')
            # Static test facts must not depend on generate(), which creates translation state.
            from test_semantics import enrich
            enrich(index)
            from trusted_test_semantics import build_contracts
            build_contracts(index,manifest,stage)
            summary=reports(index,parent,stage)
            data_hashes={table:table_digest(index.db,table,key) for table,key in [('compiler_observations','id'),('compiler_diagnostics','id'),('merged_bindings','reference_id'),('type_edges','id'),('compiler_members','id'),('test_semantic_contracts','symbol_id')]}
            overlay={'schemaVersion':'compiler-evidence-v1','sourceSnapshotId':manifest['snapshot'],'parent':str(parent),
                     'compilerImplementationHash':implementation_hash,'originalReferenceDigest':before,'coverage':coverage,
                     'dataHashes':data_hashes,'analysisSeconds':round(time.monotonic()-started,3),'processors':'DISABLED','generate':'NOT_INVOKED'}
            overlay['evidenceRevision']=core.digest({k:v for k,v in overlay.items() if k not in {'parent','analysisSeconds'}})
            core.write(stage/'compiler-evidence.json',overlay)
            index.check();index.db.commit()
            # The compiler must not have changed frozen inputs while attributing.
            for env in manifest['environments']:build_job(stage,env,manifest,index)
            if compiler_hash()!=implementation_hash:raise ValueError('COMPILER_IMPLEMENTATION_CHANGED_DURING_RUN')
        finally:index.close()
        os.replace(stage,output)
    return {'status':'COMPLETE','output':str(output),'overlay':overlay,'summary':summary}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--index',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    print(encoded(analyze_snapshot(args.index,args.output)))

if __name__=='__main__':main()
