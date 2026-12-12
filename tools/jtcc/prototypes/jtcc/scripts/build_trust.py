"""PR-01 artifact verification, frozen scope and source-stable paired evidence."""
from pathlib import Path
import fnmatch
import hashlib
import json
import sqlite3
import zipfile
from collections import defaultdict


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True).encode()).hexdigest()


def ordered_unique(items):
    return list(dict.fromkeys(items))


def verify_artifacts(paths):
    artifacts=[];issues=[];classes=defaultdict(list);versions=defaultdict(set)
    for priority,name in enumerate(paths):
        path=Path(name);record={'path':str(path),'priority':priority,'status':'INVALID'}
        try:
            raw=path.read_bytes();record.update(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
            with zipfile.ZipFile(path) as jar:
                bad=jar.testzip()
                if bad:raise ValueError('CRC failure: '+bad)
                for entry in jar.namelist():
                    if entry.endswith('.class') and not entry.startswith('META-INF/') and not entry.endswith('module-info.class'):
                        classes[entry].append(str(path))
                    if entry.startswith('META-INF/maven/') and entry.endswith('/pom.properties'):
                        props=dict(line.split('=',1) for line in jar.read(entry).decode('iso-8859-1').splitlines() if '=' in line and not line.startswith('#'))
                        if all(k in props for k in ['groupId','artifactId','version']):
                            coordinate=props['groupId']+':'+props['artifactId'];versions[coordinate].add(props['version'])
                            record.setdefault('coordinates',[]).append({k:props[k] for k in ['groupId','artifactId','version']})
            record['status']='VERIFIED'
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc:
            record['reason']=str(exc);issues.append({'kind':'ARTIFACT_INVALID','path':str(path),'reason':str(exc)})
        artifacts.append(record)
    for name,owners in sorted(classes.items()):
        if len(owners)>1:issues.append({'kind':'DUPLICATE_CLASS','class':name,'orderedArtifacts':owners})
    for coordinate,values in sorted(versions.items()):
        if len(values)>1:issues.append({'kind':'CONFLICTING_VERSIONS','coordinate':coordinate,'versions':sorted(values)})
    return {'status':'VERIFIED' if not issues else 'INCOMPLETE','artifacts':artifacts,'issues':issues}


def freeze_scope(manifest,selectors=()):
    files=sorted({p for e in manifest['environments'] for p in e['files']})
    tests=sorted({p for e in manifest['environments'] if e['sourceSet']=='test' for p in e['files']})
    selectors=list(selectors) or ['**'];selected=[];unmatched=[]
    for selector in selectors:
        matches=[p for p in tests if fnmatch.fnmatchcase(p,selector)]
        if not matches:unmatched.append(selector)
        selected.extend(matches)
    lock={'schemaVersion':'scope-lock-v1','analysisFiles':files,'analysisRoots':ordered_unique(p for e in manifest['environments'] for p in e['sourceRoots']),
          'translationSelectors':selectors,'translationFiles':sorted(set(selected)),'unmatchedSelectors':unmatched,
          'sourceHashes':{p:manifest['sourceHashes'][p] for p in files},'policy':'FILE_GLOB_CASE_SENSITIVE; KEEP_BLOCKED_AND_UNMATCHED; NEVER_AUTO_FILTER'}
    lock['scopeHash']=digest(lock)
    return lock


def reference_rows(root):
    db=sqlite3.connect(Path(root)/'index/semantic.db');db.row_factory=sqlite3.Row
    groups=defaultdict(list)
    try:
        for row in db.execute('SELECT r.*,f.path,f.source_hash,e.module_id,e.source_set FROM refs r JOIN files f ON r.file_id=f.id JOIN environments e ON f.environment_id=e.id'):
            raw=json.loads(row['payload']);loc=raw.get('location',{})
            anchor=raw.get('sourceAnchor') or digest([row['source_hash'],row['path'],loc.get('start'),loc.get('end'),row['kind'],raw.get('nodeId')])
            key=(row['module_id'],row['source_set'],anchor)
            groups[key].append({'anchor':anchor,'file':row['path'],'sourceHash':row['source_hash'],'kind':row['kind'],'start':loc.get('start'),'end':loc.get('end'),
                                'resolution':row['resolution'],'evidence':row['evidence'],'reason':row['unresolved_reason'],'targetSignature':raw.get('target_signature')})
    finally:db.close()
    return groups


def compare_references(before,after):
    a=reference_rows(before);b=reference_rows(after);rows=[];counts=defaultdict(int)
    for key in sorted(a.keys()|b.keys()):
        left=a.get(key,[]);right=b.get(key,[])
        status='AMBIGUOUS' if len(left)>1 or len(right)>1 else 'ADDED' if not left else 'REMOVED' if not right else 'UNCHANGED' if left==right else 'CHANGED'
        counts[status]+=1;rows.append({'module':key[0],'sourceSet':key[1],'anchor':key[2],'status':status,'before':left,'after':right})
    ma=json.loads((Path(before)/'project.json').read_text(encoding='utf-8'));mb=json.loads((Path(after)/'project.json').read_text(encoding='utf-8'))
    # Environment IDs intentionally do not participate in source anchors.
    source_same=ma['sourceHashes']==mb['sourceHashes']
    scope_same=ma.get('scopeLock',{}).get('scopeHash')==mb.get('scopeLock',{}).get('scopeHash')
    controlled=['sourceEncoding','encodingOverrides','javaRelease','javaSource','javaTarget','activeProfiles','sourceRoots','files','platformApiHash']
    settings=lambda m:{(e['moduleId'],e['sourceSet']):{k:e.get(k) for k in controlled} for e in m['environments']}
    configuration_same=settings(ma)==settings(mb) and ma['analyzerHash']==mb['analyzerHash']
    return {'schemaVersion':'reference-pair-v1','sourceHashesEqual':source_same,'scopeEqual':scope_same,'nonDependencyConfigurationEqual':configuration_same,
            'dependencyOnlyPair':source_same and scope_same and configuration_same,'counts':dict(counts),'rows':rows}


def compare_reference_evidence(before,after,allowed_changes=('BINDING_BACKEND','REFERENCE_ROLE','TYPE_EDGES')):
    """PR-02 overlay comparison: semantic evidence may change, frozen inputs may not."""
    allowed=set(allowed_changes)
    if not allowed<={'BINDING_BACKEND','REFERENCE_ROLE','TYPE_EDGES'}:raise ValueError('UNSUPPORTED_EXPERIMENT_CHANGE')
    roots=[Path(before),Path(after)];manifests=[json.loads((p/'project.json').read_text(encoding='utf-8')) for p in roots]
    frozen=['sourceHashes','scopeLock','environments','analyzerLibraries','hostJdk']
    equal={key:manifests[0].get(key)==manifests[1].get(key) for key in frozen}
    a=reference_rows(before);b=reference_rows(after)
    added=b.keys()-a.keys();removed=a.keys()-b.keys();ambiguous=[k for k in a.keys()&b.keys() if len(a[k])!=1 or len(b[k])!=1]
    raw_same=a==b
    return {'allowedChanges':sorted(allowed),'frozenConditions':equal,'originalObservationsEqual':raw_same,
            'matched':len(a.keys()&b.keys())-len(ambiguous),'added':len(added),'removed':len(removed),'ambiguous':len(ambiguous),
            'validControlledComparison':all(equal.values()) and raw_same and not added and not removed and not ambiguous}
