"""Release scope checks. An independently supplied expectation is required for dispatch."""
import fnmatch
import hashlib
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import jtcc as core


def relative(value):
    if (not isinstance(value, str) or not value or '\\' in value
            or PureWindowsPath(value).drive or PurePosixPath(value).is_absolute()
            or '..' in PurePosixPath(value).parts or value != PurePosixPath(value).as_posix()):
        raise ValueError('SCOPE_INVALID_RELATIVE_PATH:' + str(value))
    return value


def inside(root, value):
    p = (Path(root) / relative(value)).resolve()
    if not p.is_relative_to(Path(root).resolve()):
        raise ValueError('SCOPE_PATH_ESCAPE:' + value)
    return p


def expected_records(doc):
    if doc.get('schemaVersion') not in {'jtcc-expected-scope-v1', 'jtcc-release-scope-v1'}:
        raise ValueError('SCOPE_SCHEMA')
    rows = doc.get('files', [])
    if not rows:
        raise ValueError('SCOPE_EMPTY')
    paths = []
    for row in rows:
        p = relative(row['path'])
        if row.get('role') not in {'test', 'support'} or not re.fullmatch('[0-9a-f]{64}', row.get('sourceHash', '')):
            raise ValueError('SCOPE_ROLE_OR_SOURCE_HASH:' + p)
        paths.append(p)
    if len(paths) != len(set(paths)) or len(paths) != len({p.casefold() for p in paths}):
        raise ValueError('SCOPE_DUPLICATE_PATH')
    return {row['path']: row for row in rows}


def resolve_scope(index, selectors, external=None):
    root = Path(index)
    project = core.read(root / 'project.json')
    paths = {p for env in project['environments'] if env['sourceSet'] == 'test' for p in env['files']}
    chosen = set()
    if not selectors:
        raise ValueError('EXPLICIT_TEST_SELECTION_REQUIRED')
    for selector in selectors:
        relative(selector)
        matches = {p for p in paths if fnmatch.fnmatchcase(p, selector)}
        if not matches:
            raise ValueError('UNMATCHED_TEST_SELECTOR:' + selector)
        chosen.update(matches)
    ext = expected_records(external) if external else {}
    if external and set(ext) != chosen:
        raise ValueError('SCOPE_EXPECTED_SELECTION_MISMATCH')
    if external and external.get('sourceSnapshotId') not in {None, project['snapshot']}:
        raise ValueError('SCOPE_SNAPSHOT_MISMATCH')
    rows = []
    for path in sorted(chosen):
        h = hashlib.sha256(inside(root / 'source', path).read_bytes()).hexdigest()
        if project['sourceHashes'].get(path) != h or external and ext[path]['sourceHash'] != h:
            raise ValueError('SCOPE_SOURCE_HASH_MISMATCH:' + path)
        rows.append({'path': path, 'sourceHash': h, 'role': ext[path]['role'] if external else 'test'})
    doc = {'schemaVersion': 'jtcc-release-scope-v1', 'sourceSnapshotId': project['snapshot'],
           'requestedSelectors': list(selectors), 'files': rows}
    doc['contentId'] = core.digest(doc)
    return doc


def validate_scope(root, delivery, external=None, index=None):
    root = Path(root)
    if delivery.get('status') not in {'READY_SUPPORTED', 'READY_WITH_GAPS'} or delivery.get('error'):
        raise ValueError('SCOPE_RELEASE_NOT_READY')
    files = delivery.get('files', [])
    if not files:
        raise ValueError('SCOPE_EMPTY_RELEASE')
    for key in ('sourcePath', 'fileId', 'bundlePath', 'contentId'):
        values = [f.get(key) for f in files]
        if any(not isinstance(v, str) or not v for v in values) or len(values) != len(set(values)):
            raise ValueError('SCOPE_DUPLICATE_OR_MISSING_' + key)
    for f in files:
        relative(f['sourcePath'])
        relative(f['bundlePath'])
        if f.get('error') or f.get('status') not in {'READY_SUPPORTED', 'READY_WITH_GAPS'} or f.get('verificationStatus') != 'PASS_STRUCTURAL_ONLY':
            raise ValueError('SCOPE_FILE_NOT_READY')
    bundles = [inside(root, f['bundlePath']) for f in files]
    if len(set(bundles)) != len(bundles):
        raise ValueError('SCOPE_DUPLICATE_PHYSICAL_BUNDLE')
    if len({f['sourcePath'].casefold() for f in files}) != len(files):
        raise ValueError('SCOPE_DUPLICATE_PATH_ALIAS')
    acceptance = core.read(root / 'acceptance.json')
    if (acceptance.get('status') != delivery['status'] or acceptance.get('files') != len(files)
            or acceptance.get('failed') != 0 or acceptance.get('consumerProtocol') != 'PASS'):
        raise ValueError('SCOPE_ACCEPTANCE_MISMATCH')
    expected_status = 'READY_WITH_GAPS' if any(f['status'] == 'READY_WITH_GAPS' for f in files) else 'READY_SUPPORTED'
    if delivery['status'] != expected_status:
        raise ValueError('SCOPE_AGGREGATE_STATUS_MISMATCH')
    actual = {}
    for f, bundle in zip(files, bundles):
        model = core.read(inside(bundle, 'expanded/projection-map.json'))
        actual[f['sourcePath']] = {'path': f['sourcePath'], 'sourceHash': model['sourceHash'], 'role': f.get('scopeRole', 'test')}
        if model['sourceSnapshotId'] != delivery['sourceSnapshotId']:
            raise ValueError('SCOPE_BUNDLE_SNAPSHOT_MISMATCH')
    lock_path = root / 'scope-lock.json'
    if lock_path.is_file():
        lock = core.read(lock_path)
        if lock.get('contentId') != core.digest({k: v for k, v in lock.items() if k != 'contentId'}):
            raise ValueError('SCOPE_LOCK_CONTENT_ID')
        if (expected_records(lock) != actual or lock['sourceSnapshotId'] != delivery['sourceSnapshotId']
                or lock['requestedSelectors'] != delivery['requestedSelectors']
                or delivery.get('scopeContentId') != lock['contentId']):
            raise ValueError('SCOPE_LOCK_MISMATCH')
    if index:
        reconstructed = resolve_scope(index, delivery['requestedSelectors'], external)
        if expected_records(reconstructed) != actual or reconstructed['sourceSnapshotId'] != delivery['sourceSnapshotId']:
            raise ValueError('SCOPE_INDEX_MISMATCH')
    if external:
        if expected_records(external) != actual or external.get('sourceSnapshotId') not in {None, delivery['sourceSnapshotId']}:
            raise ValueError('SCOPE_EXTERNAL_MISMATCH')
    return {'status': 'PASS_INDEPENDENT_EXPECTATION' if external else 'INTERNAL_CONSISTENCY_ONLY',
            'dispatchEligible': bool(external), 'files': len(files), 'compatibleIndexChecked': bool(index)}
