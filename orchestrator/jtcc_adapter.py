"""Fixed-environment JTCC provider. Source skeleton authority stays with the team extractor."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
import time
import uuid
from common import RunLayout, read_json, write_json

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / 'tools/jtcc/prototypes/jtcc/scripts'


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe(root, rel):
    if (not isinstance(rel, str) or not rel or '\\' in rel or PureWindowsPath(rel).drive
            or PurePosixPath(rel).is_absolute() or '..' in PurePosixPath(rel).parts or PurePosixPath(rel).as_posix() != rel):
        raise ValueError('JTCC_INVALID_PATH:' + str(rel))
    result = (Path(root) / rel).resolve()
    if not result.is_relative_to(Path(root).resolve()):
        raise ValueError('JTCC_PATH_ESCAPE')
    return result


def tree_hash(root):
    root = Path(root)
    excluded = {'.git', '__pycache__', '.deps', 'target', 'build', '.gradle', '.tool_cache'}
    return digest({p.relative_to(root).as_posix(): file_hash(p) for p in sorted(root.rglob('*'))
                   if p.is_file() and not excluded.intersection(p.relative_to(root).parts)})


def repository_hash(root):
    root = Path(root)
    if not root.is_dir():
        raise ValueError('JTCC_FIXED_MAVEN_REPOSITORY_MISSING')
    return digest({p.relative_to(root).as_posix(): file_hash(p) for p in sorted(root.rglob('*')) if p.is_file()})


def provider(task):
    return task.get('context', {}).get('provider', 'legacy') == 'jtcc'


def local_env(profile):
    env = dict(os.environ, JAVA_HOME=profile['java_home'], PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    env['PATH'] = str(Path(profile['java_home']) / 'bin') + os.pathsep + env.get('PATH', '')
    if profile.get('maven_repository'):
        repository = str(Path(profile['maven_repository']).resolve())
        if any(c in repository for c in ('"', '\r', '\n')):
            raise ValueError('JTCC_FIXED_MAVEN_REPOSITORY_PATH')
        env['MAVEN_OPTS'] = env.get('MAVEN_OPTS', '') + ' "-Dmaven.repo.local=' + repository + '"'
    return env


def invoke(run_dir, label, argv, profile, timeout=1800):
    layout = RunLayout(run_dir)
    logs = layout.logs / 'jtcc'
    logs.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    code, error = None, None
    with (logs / (label + '.stdout.log')).open('wb') as stdout, (logs / (label + '.stderr.log')).open('wb') as stderr:
        try:
            proc = subprocess.run(list(map(str, argv)), env=local_env(profile), cwd=REPO,
                                  stdout=stdout, stderr=stderr, timeout=timeout)
            code = proc.returncode
        except (subprocess.TimeoutExpired, OSError) as exc:
            error = str(exc)
    record = {'command': list(map(str, argv)), 'exitCode': code, 'error': error,
              'seconds': round(time.perf_counter() - started, 3)}
    write_json(logs / (label + '.json'), record)
    if code != 0:
        raise RuntimeError('JTCC_SUBPROCESS_FAILED:' + label)
    return logs / (label + '.stdout.log')


def environment_probe(task, profile, run_dir):
    home = Path(profile['java_home'])
    versions = []
    for name in ('java', 'javac'):
        exe = home / 'bin' / (name + ('.exe' if os.name == 'nt' else ''))
        if not exe.is_file():
            raise ValueError('JTCC_FIXED_JDK_MISSING:' + name)
        invoke(run_dir, name + '-version', [exe, '-version'], profile, 30)
        logs = RunLayout(run_dir).logs / 'jtcc'
        content = (logs / (name + '-version.stdout.log')).read_text('utf-8', errors='replace') + (logs / (name + '-version.stderr.log')).read_text('utf-8', errors='replace')
        match = re.search(r'(\d+\.\d+(?:\.\d+)?)', content)
        if not match:
            raise ValueError('JTCC_JDK_VERSION_UNPARSEABLE')
        versions.append(match.group(1))
    if versions[0] != versions[1] or task.get('context', {}).get('jdk_version', versions[0]) != versions[0]:
        raise ValueError('JTCC_FIXED_JDK_VERSION_CONFLICT')
    release = task.get('scope', {}).get('java_release')
    if not isinstance(release, int) or release < 7 or release > int(versions[0].split('.')[0]):
        raise ValueError('JTCC_EXPLICIT_RELEASE_REQUIRED_OR_UNSUPPORTED')
    platform = home / 'lib/ct.sym'
    return {'javaHome': str(home.resolve()), 'version': versions[0], 'javaRelease': release,
            'platformSha256': file_hash(platform), 'python': file_hash(Path(profile['python_bin']))}


def lock_static_inputs(task, profile, run_dir):
    """Changed inputs require a new run, so old responses/results cannot silently resume."""
    run_dir = Path(run_dir).resolve()
    source = Path(task['paths']['java_project']).resolve()
    roots = [source, Path(task['paths']['cangjie_business']).resolve(),
             *[Path(p).resolve() for p in task['paths'].get('cangjie_extra_deps', [])],
             *[Path(task['paths'][k]).resolve() for k in ('jtcc_index', 'jtcc_source_links', 'jtcc_release') if task['paths'].get(k)]]
    if any(ord(c) > 127 or c.isspace() for c in str(run_dir)) or any(run_dir.is_relative_to(p) or p.is_relative_to(run_dir) for p in roots):
        raise ValueError('JTCC_RUN_DIR_NOT_ASCII_DISJOINT')
    selected_env = environment_probe(task, profile, run_dir)
    preflight = invoke(run_dir, 'dependency-preflight', [profile['python_bin'], SCRIPTS / 'jtcc.py', 'delta-preflight'], profile, 60)
    selected_env['pythonDependencies'] = read_json(preflight)
    dependencies = task['paths'].get('java_extra_jars', [])
    context = task.get('context', {})
    if context.get('export_evidence'):
        raise ValueError('JTCC_INTEGRATION_EVIDENCE_EXPORT_DISABLED')
    signature = {'project': str(source), 'sourceTree': tree_hash(source), 'scope': task['scope'],
                 'context': context, 'environment': selected_env,
                 'dependencies': [(str(p), file_hash(p)) for p in dependencies],
                 'toolTree': tree_hash(REPO / 'tools/jtcc'),
                 'extractor': file_hash(profile['java_skeleton_extractor_java']),
                 'targetBusiness': tree_hash(task['paths']['cangjie_business']),
                 'targetDependencies': [(str(p), tree_hash(p)) for p in task['paths'].get('cangjie_extra_deps', [])],
                 'astDump': file_hash(profile['cj_ast_dump']), 'astDecoder': file_hash(profile['cj_ast_py']),
                 'rules': file_hash(profile['rules_file']), 'rulesPath': profile['rules_file'],
                 'orchestrator': {p.name: file_hash(p) for p in sorted((REPO / 'orchestrator').glob('*.py'))},
                 'prompts': tree_hash(REPO / 'orchestrator/prompts')}
    for key in ('jtcc_index', 'jtcc_source_links', 'jtcc_release'):
        if task['paths'].get(key):
            signature[key] = tree_hash(task['paths'][key])
            signature[key + 'Path'] = str(Path(task['paths'][key]).resolve())
    if context.get('mode') == 'BUILD_MODEL' and not task['paths'].get('jtcc_index'):
        if not profile.get('maven_bin') or not profile.get('maven_repository'):
            raise ValueError('JTCC_FIXED_MAVEN_AND_REPOSITORY_REQUIRED')
        signature['mavenExecutableSha256'] = file_hash(profile['maven_bin'])
        signature['mavenRepository'] = str(Path(profile['maven_repository']).resolve())
        signature['mavenEnvironmentHashes'] = {k: digest(os.environ.get(k)) for k in
            ('MAVEN_OPTS', 'MAVEN_ARGS', 'MAVEN_USER_HOME', 'M2_HOME', 'JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS')}
        configuration_files = [Path.home() / '.m2/settings.xml', Path.home() / '.m2/toolchains.xml',
                               Path(profile['maven_bin']).resolve().parents[1] / 'conf/settings.xml']
        signature['mavenConfigurationHashes'] = {str(p): file_hash(p) if p.is_file() else None for p in configuration_files}
    identity = digest(signature)
    path = RunLayout(run_dir).context_dir / 'jtcc/input-lock.json'
    if path.is_file():
        previous = read_json(path)
        if previous.get('identity') != identity or digest(previous.get('inputs')) != identity:
            raise ValueError('JTCC_STATIC_INPUT_CHANGED_USE_NEW_RUN_DIR')
    write_json(path, {'identity': identity, 'inputs': signature})
    return identity


def prepare_context(task, profile, selected, run_dir):
    layout = RunLayout(run_dir)
    root = layout.context_dir / 'jtcc'
    expected = {'schemaVersion': 'jtcc-expected-scope-v1', 'sourceSnapshotId': None, 'files': []}
    for role, key in [('test', 'selected_test_files'), ('support', 'test_support_files')]:
        for rel in selected[key]:
            expected['files'].append({'path': rel, 'role': role, 'sourceHash': file_hash(safe(task['paths']['java_project'], rel))})
    if not expected['files'] or len({r['path'] for r in expected['files']}) != len(expected['files']):
        raise ValueError('JTCC_EXPECTED_SCOPE_EMPTY_OR_DUPLICATE')
    write_json(root / 'expected-scope.json', expected)
    state_file = root / 'provider-state.json'
    state = read_json(state_file) if state_file.is_file() else None
    catalog = layout.java_skeleton_dir / 'members.json'
    input_identity = read_json(root / 'input-lock.json')['identity']
    if state:
        if state['inputIdentity'] != input_identity or state['externalCatalogSha256'] != file_hash(catalog):
            raise ValueError('JTCC_CACHE_IDENTITY_CHANGED_USE_NEW_RUN_DIR')
        release = release_path(layout, state)
        integration = safe(layout.root, state['integration'])
        configured = task['paths'].get('jtcc_index')
        index = Path(configured).resolve() if configured else safe(layout.root, state['index'])
        if state['index'] != (str(index) if configured else index.relative_to(layout.root).as_posix()):
            raise ValueError('JTCC_CACHE_CONFIGURED_INDEX_MISMATCH')
        if state.get('mavenRepositoryHash') and repository_hash(profile['maven_repository']) != state['mavenRepositoryHash']:
            raise ValueError('JTCC_MAVEN_MODEL_INPUTS_CHANGED_USE_NEW_RUN_DIR')
        for p, h in state.get('liveDependencies', {}).items():
            if file_hash(p) != h:
                raise ValueError('JTCC_DEPENDENCY_CHANGED_USE_NEW_RUN_DIR')
        if tree_hash(index) != state['indexTreeHash']:
            raise ValueError('JTCC_FROZEN_INDEX_CHANGED_USE_NEW_RUN_DIR')
        if tree_hash(release) != state['releaseTreeHash']:
            raise ValueError('JTCC_RELEASE_CACHE_CHANGED_USE_NEW_RUN_DIR')
        argv = [profile['python_bin'], SCRIPTS / 'publish_agent_context.py', '--verify-release', release,
                '--expected-scope', root / 'expected-scope.json']
        invoke(run_dir, 'resume-verify', argv, profile)
        if tree_hash(integration) != state['integrationTreeHash']:
            raise ValueError('JTCC_INTEGRATION_CACHE_CHANGED_USE_NEW_RUN_DIR')
        return {**state, 'cache': 'REUSED_VERIFIED_IMMUTABLE_INDEX'}
    supplied_release = task['paths'].get('jtcc_release')
    release = Path(supplied_release).resolve() if supplied_release else root / ('release-' + uuid.uuid4().hex[:12])
    context = task.get('context', {})
    mode = context.get('mode', 'STATIC_ONLY')
    if mode not in {'STATIC_ONLY', 'BUILD_MODEL'}:
        raise ValueError('JTCC_ANALYSIS_MODE_UNSUPPORTED')
    frozen = task['paths'].get('jtcc_index')
    if supplied_release and (not frozen or task['paths'].get('jtcc_source_links')):
        raise ValueError('JTCC_PREBUILT_REQUIRES_INDEX_AND_ITS_OWN_CAPTURED_PROOF')
    argv = [profile['python_bin'], SCRIPTS / 'publish_agent_context.py',
            '--verify-release' if supplied_release else '--output', release,
            '--expected-scope', root / 'expected-scope.json']
    if supplied_release:
        pass  # Transport precheck; the integration verifier performs full independent index/proof replay.
    elif frozen:
        argv += ['--index', frozen]
    else:
        argv += ['--project', task['paths']['java_project'], '--mode', mode]
        if mode == 'STATIC_ONLY':
            argv += ['--release', task['scope']['java_release']]
        if context.get('source_encoding'):
            argv += ['--source-encoding', context['source_encoding']]
        if mode == 'BUILD_MODEL':
            if not profile.get('maven_bin'):
                raise ValueError('JTCC_FIXED_MAVEN_REQUIRED')
            invoke(run_dir, 'maven-version', [profile['maven_bin'], '--version'], profile, 30)
            text = (layout.logs / 'jtcc/maven-version.stdout.log').read_text('utf-8', errors='replace')
            if 'Java version: ' not in text or read_json(root / 'input-lock.json')['inputs']['environment']['version'] not in text:
                raise ValueError('JTCC_MAVEN_JDK_CONFLICT')
            argv += ['--maven', profile['maven_bin']]
        for jar in task['paths'].get('java_extra_jars', []):
            argv += ['--classpath', jar]
    if not supplied_release:
        for record in expected['files']:
            argv += ['--select-test', record['path']]
    if task['paths'].get('jtcc_source_links') and not supplied_release:
        argv += ['--source-links', task['paths']['jtcc_source_links']]
    invoke(run_dir, 'publish', argv, profile)
    index = Path(frozen) if frozen else release / 'input/compiler'
    project = read_json(index / 'project.json')
    if tree_hash(index / 'source') != tree_hash(task['paths']['java_project']):
        raise ValueError('JTCC_FROZEN_INDEX_PROJECT_SOURCE_OR_BUILD_FILES_MISMATCH')
    if any(e['javaRelease'] != task['scope']['java_release'] for e in project['environments']):
        raise ValueError('JTCC_BUILD_MODEL_RELEASE_CONFLICT')
    # Maven resolution is not repeated by a cache hit. Disable that ambiguity explicitly.
    if mode == 'BUILD_MODEL' and not frozen:
        cache_policy = 'FROZEN_MODEL_AND_EXPLICIT_REPOSITORY_IDENTITIES'
    else:
        cache_policy = 'VERIFIED_INDEX_AND_COMPLETE_INPUT_FINGERPRINT'
    integration = root / ('integration-' + uuid.uuid4().hex[:12])
    invoke(run_dir, 'integration-context', [profile['python_bin'], SCRIPTS / 'prepare_integration_context.py',
        '--release', release, '--index', index, '--external-members', catalog, '--source', task['paths']['java_project'],
        '--expected-scope', root / 'expected-scope.json', '--output', integration], profile)
    # Capture original dependency identities, not just the mirrored JARs.
    live_deps = {p: file_hash(p) for p in project.get('dependencyHashes', {})}
    if live_deps != project.get('dependencyHashes', {}):
        raise ValueError('JTCC_FROZEN_INDEX_LIVE_DEPENDENCY_MISMATCH')
    if mode == 'BUILD_MODEL' and not frozen:
        repository = Path(profile['maven_repository']).resolve()
        if any(not Path(p).resolve().is_relative_to(repository) for p in live_deps):
            raise ValueError('JTCC_RESOLVED_DEPENDENCY_OUTSIDE_FIXED_MAVEN_REPOSITORY')
    state = {'schemaVersion': 'jtcc-provider-state-v1', 'inputIdentity': input_identity,
        'release': str(release) if supplied_release else release.relative_to(layout.root).as_posix(),
        'index': index.relative_to(layout.root).as_posix() if index.is_relative_to(layout.root) else str(index),
        'integration': integration.relative_to(layout.root).as_posix(), 'externalCatalogSha256': file_hash(catalog),
        'indexTreeHash': tree_hash(index), 'integrationTreeHash': tree_hash(integration), 'releaseTreeHash': tree_hash(release),
        'runtimeProfile': {'python_bin': profile['python_bin'], 'java_home': profile['java_home']},
        'liveDependencies': live_deps, 'cachePolicy': cache_policy,
        'cache': 'IMPORTED_INDEPENDENTLY_VERIFIED_RELEASE' if supplied_release else 'BUILT', 'status': 'READY_STATIC_CONTEXT'}
    state.update(deliverySha256=file_hash(release / 'delivery-index.json'),
        scopeSha256=file_hash(root / 'expected-scope.json'), acceptanceSha256=file_hash(release / 'acceptance.json'),
        selectedSha256=file_hash(layout.preflight_dir / 'selected_tests.json'),
        c03Sha256=file_hash(layout.preflight_dir / 'cangjie_symbols.json'),
        nativeCatalogHashes={f['bundlePath']: {name: file_hash(safe(release, f['bundlePath'] + '/' + name))
             for name in ('manifest.json', 'read-plan-v2.json', 'expanded/projection-map.json')}
             for f in read_json(release / 'delivery-index.json')['files']})
    state['indexCoreHashes'] = {rel: file_hash(index / rel) for rel in
                               ('project.json', 'compiler-evidence.json', 'environments.json', 'index/semantic.db')}
    if mode == 'BUILD_MODEL' and not frozen:
        state['mavenRepositoryHash'] = repository_hash(profile['maven_repository'])
    # An external immutable index has an absolute configured path; loader below handles only that explicit case.
    write_json(state_file, state)
    return state


def release_path(layout, state):
    path = Path(state['release'])
    if path.is_absolute():
        locked = read_json(layout.context_dir / 'jtcc/input-lock.json')['inputs']
        if str(path.resolve()) != locked.get('jtcc_releasePath'):
            raise ValueError('JTCC_UNCONFIGURED_EXTERNAL_RELEASE')
        return path.resolve()
    return safe(layout.root, state['release'])


def context_paths(run_dir):
    layout = RunLayout(run_dir)
    root = layout.context_dir / 'jtcc'
    state = read_json(root / 'provider-state.json')
    if state['status'] != 'READY_STATIC_CONTEXT':
        raise ValueError('JTCC_PROVIDER_NOT_READY')
    locked = read_json(root / 'input-lock.json')['inputs']
    if tree_hash(locked['project']) != locked['sourceTree'] or tree_hash(REPO / 'tools/jtcc') != locked['toolTree']:
        raise ValueError('JTCC_SOURCE_OR_TOOL_CHANGED_USE_NEW_RUN_DIR')
    index = Path(state['index']) if Path(state['index']).is_absolute() else safe(layout.root, state['index'])
    for rel, h in state['indexCoreHashes'].items():
        if file_hash(index / rel) != h:
            raise ValueError('JTCC_FROZEN_INDEX_CORE_CHANGED')
    if (file_hash(layout.preflight_dir / 'selected_tests.json') != state['selectedSha256']
            or file_hash(layout.preflight_dir / 'cangjie_symbols.json') != state['c03Sha256']):
        raise ValueError('JTCC_PREFLIGHT_ARTIFACT_CHANGED')
    for p, h in state.get('liveDependencies', {}).items():
        if file_hash(p) != h:
            raise ValueError('JTCC_DEPENDENCY_CHANGED_USE_NEW_RUN_DIR')
    integration = safe(layout.root, state['integration'])
    release = release_path(layout, state)
    if (file_hash(release / 'delivery-index.json') != state['deliverySha256']
            or file_hash(release / 'acceptance.json') != state['acceptanceSha256']
            or file_hash(root / 'expected-scope.json') != state['scopeSha256']):
        raise ValueError('JTCC_RELEASE_SCOPE_OR_STATUS_CHANGED')
    for bundle, hashes in state['nativeCatalogHashes'].items():
        for rel, h in hashes.items():
            if file_hash(safe(release, bundle + '/' + rel)) != h:
                raise ValueError('JTCC_NATIVE_PLAN_OR_IDENTITY_CHANGED')
    if tree_hash(integration) != state['integrationTreeHash']:
        raise ValueError('JTCC_CONTEXT_ARTIFACT_CHANGED')
    # Every native required file must match the verified native manifest on every read.
    delivery = read_json(release / 'delivery-index.json')
    expectation = read_json(root / 'expected-scope.json')
    expected_paths = {r['path'] for r in expectation['files']}
    if len(delivery['files']) != len(expected_paths) or {r['sourcePath'] for r in delivery['files']} != expected_paths:
        raise ValueError('JTCC_DISPATCH_SCOPE_MISMATCH')
    return layout, state, release, integration


def material(root, rel, expected_hash=None):
    path = safe(root, rel)
    raw = path.read_bytes()
    raw.decode('utf-8')
    h = hashlib.sha256(raw).hexdigest()
    if expected_hash and h != expected_hash:
        raise ValueError('JTCC_REQUIRED_HASH_MISMATCH:' + rel)
    return {'path': rel, 'sha256': h, 'bytes': len(raw), 'content': raw.decode('utf-8')}


def skeleton_assistance(run_dir, source_path):
    layout, state, release, integration = context_paths(run_dir)
    catalog_path = layout.java_skeleton_dir / 'members.json'
    if file_hash(catalog_path) != state['externalCatalogSha256']:
        raise ValueError('JTCC_EXTERNAL_CATALOG_CHANGED')
    catalog = read_json(catalog_path)
    f = next(f for f in catalog['files'] if f['source_file'] == source_path)
    if file_hash(safe(layout.java_skeleton_dir, f['skeleton_file'])) != f['skeleton_sha256']:
        raise ValueError('JTCC_EXTERNAL_SKELETON_CHANGED')
    view = read_json(integration / 'integration-index.json')
    task = next(f['skeletonContextTask'] for f in view['files'] if f['sourcePath'] == source_path)
    return [material(integration, p) for p in task['required']]


def seal_target_skeleton(run_dir, origin='SKELETON_RESPONSE'):
    layout, state, release, integration = context_paths(run_dir)
    mappings = read_json(layout.cangjie_skeleton_dir / 'member_mapping.json')
    files = {p.relative_to(layout.cangjie_skeleton_dir).as_posix() for p in layout.cangjie_skeleton_dir.rglob('*.cj')}
    identity = {'schemaVersion': 'jtcc-target-skeleton-v1', 'origin': origin,
        'externalCatalogSha256': state['externalCatalogSha256'],
        'mappingSha256': file_hash(layout.cangjie_skeleton_dir / 'member_mapping.json'),
        'skeletonFiles': {p: file_hash(safe(layout.cangjie_skeleton_dir, p)) for p in sorted(files)}}
    write_json(layout.cangjie_skeleton_dir / 'target-skeleton-identity.json', identity)


def bind_target_slots(run_dir):
    layout, state, release, integration = context_paths(run_dir)
    identity = read_json(layout.cangjie_skeleton_dir / 'target-skeleton-identity.json')
    catalog = read_json(layout.java_skeleton_dir / 'members.json')
    if file_hash(layout.java_skeleton_dir / 'members.json') != state['externalCatalogSha256'] or identity['externalCatalogSha256'] != state['externalCatalogSha256']:
        raise ValueError('JTCC_TARGET_EXTERNAL_IDENTITY_MISMATCH')
    mapping_path = layout.cangjie_skeleton_dir / 'member_mapping.json'
    if file_hash(mapping_path) != identity['mappingSha256']:
        raise ValueError('JTCC_MAPPING_CHANGED_OR_STALE')
    actual_files = {p.relative_to(layout.cangjie_skeleton_dir).as_posix() for p in layout.cangjie_skeleton_dir.rglob('*.cj')}
    if actual_files != set(identity['skeletonFiles']):
        raise ValueError('JTCC_TARGET_SKELETON_FILE_SET_CHANGED')
    for rel, h in identity['skeletonFiles'].items():
        if file_hash(safe(layout.cangjie_skeleton_dir, rel)) != h:
            raise ValueError('JTCC_TARGET_SKELETON_CHANGED_OR_STALE')
    # Use the existing checker/tokenizer for real signature and slot structure validation.
    path = REPO / 'tools/skeleton-checker/check_skeleton.py'
    spec = importlib.util.spec_from_file_location('jtcc_existing_skeleton_checker', path)
    checker = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = checker
    spec.loader.exec_module(checker)
    all_ids = [m['id'] for m in catalog['members']]
    if not all_ids:
        if read_json(mapping_path):
            raise ValueError('JTCC_EMPTY_CATALOG_WITH_SPURIOUS_MAPPING')
        for rel in actual_files:
            source = checker.TargetSource(safe(layout.cangjie_skeleton_dir, rel))
            if checker.MARKER.search(source.code):
                raise ValueError('JTCC_EMPTY_CATALOG_HAS_UNMAPPED_TARGET_SLOT')
        report = {'errors': []}
    else:
        report = checker.verify(layout.work, required=all_ids)
    if report['errors']:
        raise ValueError('JTCC_TARGET_STRUCTURE:' + json.dumps(report['errors'], ensure_ascii=False))
    links = read_json(integration / 'member-link-map.json')
    by_id = {l['externalMemberId']: l for l in links['links']}
    rows = read_json(mapping_path)
    if len(rows) != len(all_ids) or {r.get('source_member_id') for r in rows} != set(all_ids):
        raise ValueError('JTCC_TARGET_MEMBER_COVERAGE')
    slots = []
    for row in rows:
        link = by_id[row['source_member_id']]
        if row['status'] == 'blocked':
            if not row.get('adaptation'):
                raise ValueError('JTCC_BLOCKED_REASON_REQUIRED')
            continue
        if link['fragmentIds'] and (row['status'] != 'mapped' or not row.get('slot_id') or row['fill_slot'] not in {'body', 'initializer'}):
            raise ValueError('JTCC_SOURCE_FRAGMENT_WITHOUT_TARGET_SLOT')
        if not link['fragmentIds'] and row.get('slot_id'):
            raise ValueError('JTCC_DECLARATION_HAS_SPURIOUS_SLOT')
        if row.get('slot_id'):
            slots.append({**row, 'fragmentIds': link['fragmentIds'], 'fileId': link['fileId'],
                'sourcePath': link['sourcePath'], 'skeletonHash': identity['skeletonFiles'][row['target_file']]})
    result = {'schemaVersion': 'jtcc-target-slot-map-v1', 'sourceMemberLinksContentId': links['contentId'],
              'mappingSha256': identity['mappingSha256'], 'origin': identity['origin'], 'slots': slots,
              'blocked': [r for r in rows if r['status'] == 'blocked']}
    result['contentId'] = digest(result)
    write_json(layout.context_dir / 'jtcc/target-slot-map.json', result)
    return result
