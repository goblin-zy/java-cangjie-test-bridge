from pathlib import Path
from .common import load, safe, sha, require, encode_response, object_


def read(bundle, run_id, test_id=None, member=None, test_sha=None, snapshot=None, max_bytes=200000, view='summary'):
    bundle=Path(bundle);manifest=object_(load(bundle/'manifest.json'),'BUNDLE_MANIFEST')
    object_(manifest.get('files'),'BUNDLE_FILES')
    require(manifest['runId'] == run_id, 'WRONG_RUN_ID', 'MISMATCH')
    for rel,digest in manifest['files'].items():
        require(sha(safe(bundle,rel).read_bytes()) == digest, 'EVIDENCE_BUNDLE_HASH', 'MISMATCH')
    doc=object_(load(bundle/'evidence.json'),'EVIDENCE')
    require(isinstance(doc.get('members'),list) and all(isinstance(m,dict) for m in doc['members']),'INVALID_MEMBERS')
    require(doc['runId'] == run_id, 'RUN_ID_CONFLICT', 'MISMATCH')
    if snapshot:require(snapshot == doc['snapshot'], 'STALE_QUERY_SNAPSHOT', 'MISMATCH')
    if test_id:
        require(doc['scope'] == 'SINGLE_TEST' and test_id == doc['testId'], 'NOT_THIS_SINGLE_TEST', 'MISMATCH')
    if test_sha:require(test_sha == doc['testSha256'], 'STALE_TEST_TRANSLATION', 'MISMATCH')
    if member:
        rows=[v for v in doc['members'] if v['memberId'] == member]
        require(len(rows)==1, 'MEMBER_NOT_AVAILABLE')
        doc=dict(doc,members=rows)
    require(view in ('summary','details'),'UNKNOWN_QUERY_VIEW')
    if view=='details':
        details=load(bundle/'lookup/details.json');normalized=details.get('normalized') or dict(files={},methods={})
        scoped=[]
        for row in doc['members']:
            jvm=row['memberId'].split('#')
            method_key=jvm[0].replace('.','/')+'#'+jvm[1] if len(jvm)==2 else None
            scoped.append(dict(memberId=row['memberId'],method=normalized['methods'].get(method_key),
                               lines={n:v for n,v in normalized['files'].get(row['file'],{}).items() if row['firstLine']<=int(n)<=row['lastLine']},
                               nativeCandidates=[n for n in details['native'] if n['file']==row['file'] and n['firstLine']==row['firstLine']]))
        doc=dict(evidence=doc,details=scoped)
    wire=encode_response(doc)
    require(max_bytes > 0 and len(wire) <= max_bytes, 'QUERY_TOO_LARGE')
    return doc,wire


def hint(bundle, run_id, task, snapshot, test_sha, members, expected_test_id=None):
    """No raw reports and no coverage-based translation verdict."""
    try:
        require(bool(expected_test_id),'EXPECTED_TEST_ID_REQUIRED')
        doc,_=read(bundle,run_id,test_id=expected_test_id,test_sha=test_sha,snapshot=snapshot)
        require(doc['provenance'] != 'SYNTHETIC','SYNTHETIC_NOT_FOR_AGENT')
        from .run_manifest import execution_identity
        run=object_(load(Path(bundle)/'lookup/run-manifest.json'),'RUN_MANIFEST')
        def identity_input(record):
            raw=safe(bundle,'lookup/inputs/'+record['sha256']).read_bytes()
            require(sha(raw)==record['sha256'],'IDENTITY_INPUT_HASH','MISMATCH')
            return raw
        execution_identity(bundle,run['execution'],identity_input)
        require(run['test']['id']==expected_test_id and run['execution']['actualTests']==[expected_test_id],
                'HISTORICAL_TARGET_TEST_MISMATCH','MISMATCH')
        meta=object_(load(Path(bundle)/'lookup/details.json'),'DETAILS')
        require(meta['taskId']==task, 'DYNAMIC_TASK_MISMATCH', 'MISMATCH')
        require(doc['scope']=='SINGLE_TEST', 'SINGLE_TEST_HINT_UNAVAILABLE')
        require(doc['status'] in ('AVAILABLE','PARTIAL'), 'DYNAMIC_EVIDENCE_UNAVAILABLE')
        selected=[m for m in doc['members'] if m['memberId'] in members]
        require(bool(selected), 'NO_RELEVANT_DYNAMIC_MEMBERS')
        parts=[]
        for m in selected:
            s=m['file']+' lines '+(','.join(map(str,m['hitLines'])) or 'no recorded hit lines')
            if m['methodBasis']=='JVM_DESCRIPTOR':s+='; method '+m['methodHit']+' (JVM descriptor)'
            if m['nativeCalled'] is not None:s+='; native called '+str(m['nativeCalled'])+' (start-line candidate only)'
            parts.append(s)
        quote=lambda value: "'"+str(value).replace("'","''")+"'"
        return ('Optional '+doc['language']+' dynamic evidence ['+doc['provenance']+', '+doc['outcome']+']: '
                +'; '.join(parts)+'. Within-run evidence includes initialization/framework activity; no assertion or call-site attribution. '
                +'Query (PowerShell): python -m coverage_adapter read --bundle '+quote(Path(bundle).resolve())+' --run-id '+quote(run_id)
                +' --test-id '+quote(doc['testId'])+' --test-sha256 '+test_sha)
    except Exception as exc:
        return 'Optional dynamic evidence unavailable: '+str(exc)+'. Static context remains valid.'
