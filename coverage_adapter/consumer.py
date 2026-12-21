"""Read reports and publish an isolated evidence bundle; never modify static files."""
from pathlib import Path
import xml.etree.ElementTree as ET
from .common import load, save, sha, checked, safe, require, EvidenceError, object_
from .static import catalog
from .run_manifest import validate, execution_identity
from . import jacoco, cjcov


def ingest(run, static_root, output):
    run, output = Path(run), Path(output)
    require(not output.exists(), 'NEW_EVIDENCE_OUTPUT_REQUIRED')
    m = object_(load(run), 'RUN_MANIFEST')
    require(m.get('language') in ('JAVA','CANGJIE') and bool(m.get('runId')), 'RUN_IDENTITY_REQUIRED')
    doc = dict(schema='jtcc-coverage-evidence-v1', language=m['language'], provenance=m.get('provenance','ARCHIVE'),
               runId=m['runId'], status='UNAVAILABLE', scope='UNKNOWN', snapshot=m.get('snapshot'),
               buildId=m.get('build',{}).get('id'), testId=None, testSha256=None, executed=None,
               outcome='UNKNOWN', reports=[], members=[], gaps=[], releaseGate=False)
    details = dict(taskId=m.get('taskId'), normalized=None, native=[], unlinked=[])
    copied = []
    try:
        if m['provenance']=='LIVE':
            execution_identity(run.parent,m['execution'])
            e=m['execution']
            doc.update(executed=e['executed'],outcome='NOT_RUN' if not e['executed'] else 'FAILED' if e['failed'] or e['exitCode'] else 'PASSED')
        static = catalog(static_root, m['language'], m['taskId'])
        scope, source_map, reports, gaps = validate(m, run.parent, static)
        doc.update(scope=scope, executed=m['execution']['executed'], outcome='FAILED' if m['execution']['failed'] else 'PASSED')
        if scope == 'SINGLE_TEST':doc.update(testId=m['test']['id'], testSha256=m['test']['source']['sha256'])
        expected = 'jacoco' if m['language'] == 'JAVA' else 'cjcov'
        primary = [(r,raw) for r,raw in reports if r['tool'] == expected]
        require(len(primary) == 1, 'UNIQUE_PRIMARY_REPORT_REQUIRED', 'MISMATCH')
        normalized = (jacoco if expected == 'jacoco' else cjcov).parse(primary[0][1], source_map)
        require(any(v['file'] in normalized['files'] or (v.get('jvm') in normalized['methods']
                and normalized['methods'][v['jvm']]['file']==v['file']) for v in static['members']),
                'NO_LINKABLE_REPORT_RECORDS')
        verified_classes=jacoco.class_ids(reports) if expected=='jacoco' and m['provenance']=='LIVE' else None
        if verified_classes is not None:
            for identity,method in normalized['methods'].items():
                if method['hit']=='HIT':require(identity.split('#')[0] in verified_classes,'COVERED_CLASS_WITHOUT_EXEC_ID','MISMATCH')
        native = []
        for r,raw in reports:
            if r['tool'] == 'llvm-gcov':
                native.extend(cjcov.gcov(raw, source_map, r['unit'], r.get('sourceFile')))
        details.update(normalized=normalized, native=native)
        gaps += normalized['unresolved']
        for member in static['members']:
            file = member['file']
            if file not in m['businessSources']:
                gaps.append('STATIC_MEMBER_NOT_IN_BUILD:'+member['memberId']);continue
            row = {k:v for k,v in member.items() if k != 'jvm'}
            hitlines = normalized['files'].get(file, {})
            row.update(hitLines=sorted(int(n) for n,v in hitlines.items() if member['firstLine'] <= int(n) <= member['lastLine']
                                      and (m['language'] != 'JAVA' or v['ci'] > 0)),
                       methodHit='UNKNOWN', methodBasis='UNKNOWN', nativeCalled=None, countBasis='UNAVAILABLE')
            if m['language'] == 'JAVA':
                found = normalized['methods'].get(member['jvm'])
                if (found and found['file'] == file and found['hit'] != 'UNKNOWN'
                        and (verified_classes is None or member['jvm'].split('#')[0] in verified_classes)):
                    row.update(methodHit=found['hit'], methodBasis='JVM_DESCRIPTOR')
            else:
                candidates = [v for v in native if v['file'] == file and v['firstLine'] == member['firstLine']]
                peers = [p for p in static['members'] if p['file'] == file and p['firstLine'] == member['firstLine']]
                if len(candidates) == len(peers) == 1:
                    row.update(nativeCalled=candidates[0]['called'], countBasis='GCOV_START_LINE_CANDIDATE')
                if len(candidates) > 1 or len(peers) > 1:gaps.append('AMBIGUOUS_NATIVE_START_LINE:' + row['memberId'])
            doc['members'].append(row)
        known = {v['jvm'] for v in static['members'] if v.get('jvm')}
        details['unlinked'] = sorted(set(normalized['methods']) - known)
        if m['language'] == 'CANGJIE':gaps.append('NATIVE_BINDING_NOT_PROVED')
        require(bool(doc['members']), 'NO_LINKABLE_STATIC_MEMBERS')
        doc.update(status='AVAILABLE' if m['provenance'] == 'LIVE' else 'PARTIAL', gaps=sorted(set(gaps)))
        for i,(r,raw) in enumerate(reports):
            rel = 'lookup/reports/' + str(i) + Path(r['path']).suffix
            copied.append((rel,raw)); doc['reports'].append(dict(tool=r['tool'], version=r.get('version'), path=rel, sha256=sha(raw)))
    except (EvidenceError, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ET.ParseError) as exc:
        doc.update(status=getattr(exc,'status','UNAVAILABLE'), members=[], gaps=[str(exc)])
        details.update(normalized=None, native=[], unlinked=[])
    output.mkdir(parents=True)
    for rel,raw in copied:safe(output,rel).parent.mkdir(parents=True,exist_ok=True);safe(output,rel).write_bytes(raw)
    save(output/'evidence.json',doc);save(output/'lookup/details.json',details)
    save(output/'lookup/run-manifest.json',m)
    # Capture the independent execution and identity inputs, not only report hashes.
    for field in [m.get('execution',{}).get('log'), m.get('test',{}).get('source'),
                  *m.get('execution',{}).get('identityReports',[])]:
        if field:
            try:
                raw = checked(run.parent, field); target='lookup/inputs/'+sha(raw)
                safe(output,target).parent.mkdir(parents=True,exist_ok=True);safe(output,target).write_bytes(raw)
            except (OSError,ValueError,KeyError):pass
    files={p.relative_to(output).as_posix():sha(p.read_bytes()) for p in output.rglob('*') if p.is_file()}
    save(output/'manifest.json',dict(schema='jtcc-evidence-bundle-v1',runId=m['runId'],files=files))
    return doc
