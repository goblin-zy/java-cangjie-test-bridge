"""Independent declaration/role coverage verifier. Does not call build_context()."""
import json
import hashlib
from pathlib import Path
import sqlite3
import jtcc as core
from source_text import SourceText
from framework_identity import FrameworkLibraries
from agent_context.assertion_verify import verify_assertions


def verify_context(index, bundle, doc, markdown, links):
    index, bundle = Path(index), Path(bundle)
    project = core.read(index / 'project.json')
    revision = core.read(index / 'compiler-evidence.json')['evidenceRevision']
    d2 = bundle / 'expanded/parents/business/contract/origins/assertions'
    verified = verify_assertions(index, d2)
    discovery = core.read(d2 / 'test-discovery.json')
    facts = core.read(d2 / 'assertion-facts.json')
    with sqlite3.connect((index / 'index/semantic.db').as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        candidates = db.execute('SELECT * FROM files WHERE path=?', (doc['sourcePath'],)).fetchall()
        if len(candidates) != 1:
            raise ValueError('SKELETON_SOURCE_NOT_UNIQUE')
        file = candidates[0]
        raw_file = json.loads(file['payload'])
        raw_source = (index / 'source' / file['path']).read_bytes()
        if hashlib.sha256(raw_source).hexdigest() != file['source_hash']:
            raise ValueError('SKELETON_SOURCE_HASH')
        text = SourceText.decode(raw_source, override=raw_file.get('encodingDecision', {}).get('encoding'))
        rows = {r['id']: r for r in db.execute('SELECT * FROM symbols WHERE file_id=? AND external=0', (file['id'],))
                if r['kind'] in {'type', 'method', 'constructor', 'field', 'initializer'}}
        environments = {r['id']: json.loads(r['payload']) for r in db.execute('SELECT * FROM environments')}
        libs = FrameworkLibraries(environments, index)
        observed_libs = {}
        def library(target):
            identity = libs.identity(target or {}, file['environment_id'])
            if identity:
                observed_libs[(identity['coordinate'], identity['sha256'])] = identity
            return identity
        for t in discovery['tests']:
            identity = t['library']
            observed_libs[(identity['coordinate'], identity['sha256'])] = identity
        for a in facts['assertions']:
            library((a['binding'].get('merged') or {}).get('compilerTarget'))
        edges = {r['id']: json.loads(r['payload']) for r in db.execute('SELECT id,payload FROM type_edges WHERE file_id=?', (file['id'],))}
        declarations = doc.get('declarations', [])
        if len(declarations) != len(rows) or {d['jtccMemberId'] for d in declarations} != set(rows):
            raise ValueError('SKELETON_DECLARATION_COVERAGE')
        by_native = {l['jtccMemberId']: l for l in links['links'] if l['sourcePath'] == file['path']}
        if set(by_native) - set(rows):
            raise ValueError('SKELETON_LINK_UNKNOWN_MEMBER')
        for d in declarations:
            row = rows[d['jtccMemberId']]
            raw = json.loads(row['payload'])
            if row['kind'] == 'field':
                start = raw.get('read_start', raw.get('start'))
                end = raw.get('initializer_start')
                if end is None:
                    end = raw.get('read_end', raw['end'])
            elif row['kind'] == 'type':
                start, end = raw.get('start'), raw.get('header_end', raw.get('signature_end'))
            else:
                start = raw.get('start')
                end = raw.get('body_start') if raw.get('body_start') is not None else raw.get('end')
            expected_edges = {eid: e for eid, e in edges.items() if start <= e['location']['start'] and e['location']['end'] <= end}
            if (len(d['typeBindings']) != len(expected_edges)
                    or {t['edgeId'] for t in d['typeBindings']} != set(expected_edges)):
                raise ValueError('SKELETON_TYPE_EDGE_COVERAGE')
            lifecycle = row['id'] in {f['symbolId'] for t in discovery['tests'] for f in t['fixtures']}
            for binding in d['typeBindings']:
                edge = expected_edges[binding['edgeId']]
                expected = {'edgeId': binding['edgeId'], 'edgeKind': edge['edgeKind'], 'status': edge['status'],
                            'typeRepresentation': edge.get('typeRepresentation'), 'target': edge.get('target'), 'location': edge['location']}
                if binding != expected:
                    raise ValueError('SKELETON_TYPE_IDENTITY_MISMATCH')
                trusted = library(edge.get('target'))
                owner = (edge.get('target') or {}).get('owner')
                if trusted and edge['status'] == 'COMPILER_BOUND' and owner in {
                    'org.junit.Before', 'org.junit.After', 'org.junit.BeforeClass', 'org.junit.AfterClass',
                    'org.junit.jupiter.api.BeforeEach', 'org.junit.jupiter.api.AfterEach',
                    'org.junit.jupiter.api.BeforeAll', 'org.junit.jupiter.api.AfterAll'}:
                    lifecycle = True
            confirmed = row['id'] in {t['symbolId'] for t in discovery['tests']}
            role = ('TEST_DECLARATION_CONFIRMED' if confirmed else 'LIFECYCLE_DECLARATION_CONFIRMED' if lifecycle else
                    {'type': 'TYPE', 'field': 'FIELD', 'constructor': 'CONSTRUCTOR'}.get(row['kind'], 'HELPER_OR_UNCONFIRMED'))
            link = by_native.get(row['id'])
            external_role = link['externalRole'] if link else None
            conflict = bool(external_role and (external_role.startswith('test') and not confirmed
                            or external_role.startswith('lifecycle') and role != 'LIFECYCLE_DECLARATION_CONFIRMED'
                            or confirmed and not external_role.startswith('test')))
            syntax = {k: raw[k] for k in ('name', 'kind', 'owner', 'modifiers', 'field_type', 'parameters',
                      'return_type', 'throws', 'type_parameters', 'extends_types', 'implements', 'type_kind') if k in raw}
            fallback = text.slice_text(start, end) if not expected_edges or any(e['status'] != 'COMPILER_BOUND' for e in expected_edges.values()) else None
            expected_decl = {'jtccMemberId': row['id'], 'externalMemberId': link['externalMemberId'] if link else None,
                'externalRole': external_role, 'role': role, 'roleConflict': conflict,
                'sourceSpan': {'start': start, 'end': end, 'unit': 'utf16'}, 'signatureSyntax': syntax,
                'typeBindings': d['typeBindings'], 'declarationFallback': fallback,
                'initializerFragmentId': link['fragmentIds'][0] if link and row['kind'] == 'field' and link['fragmentIds'] else None,
                'runtimeStatus': 'UNKNOWN_NOT_EXECUTED', 'referenceNullability': 'NOT_ESTABLISHED'}
            if d != expected_decl:
                raise ValueError('SKELETON_ROLE_ANCHOR_OR_FALLBACK_MISMATCH')
        expected_header = {'schemaVersion': 'jtcc-skeleton-context-v1', 'fileId': file['id'], 'sourcePath': file['path'],
            'sourceHash': file['source_hash'], 'sourceSnapshotId': project['snapshot'], 'compilerEvidenceRevision': revision,
            'externalCatalogSha256': links['externalCatalogSha256'], 'memberLinksContentId': links['contentId'],
            'd2ContentId': core.read(d2 / 'manifest.json')['contentId'],
            'libraries': [observed_libs[k] for k in sorted(observed_libs)], 'discoveryBoundaries': discovery['boundaries'],
            'discoveryGaps': {k: discovery[k] for k in ('unsupported', 'unresolved') if k in discovery},
            'executionStatus': 'NOT_EXECUTED', 'authority': 'EXTERNAL_EXTRACTOR_SKELETON_JTCC_ASSISTANCE_ONLY'}
        if {k: v for k, v in doc.items() if k != 'declarations'} != expected_header:
            raise ValueError('SKELETON_IDENTITY_FRAMEWORK_OR_BOUNDARY_MISMATCH')
    # Shared presentation only: semantic coverage above is derived independently from SQL/D2.
    from skeleton_context import render
    if markdown != render(doc):
        raise ValueError('SKELETON_MARKDOWN_MISMATCH')
    return {'status': 'PASS_INDEPENDENT_DECLARATION_AND_ROLE_CHECK', 'members': len(declarations),
            'confirmedTests': verified['tests'], 'executionStatus': 'NOT_EXECUTED'}
