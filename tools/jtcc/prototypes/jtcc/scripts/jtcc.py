"""JTCC V0.2 executable prototype. Never executes input project code."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from functools import lru_cache
from contextlib import contextmanager

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME / '.deps'))
BASE = HOME.parent / 'java-test-context-v2'
sys.path.insert(0, str(BASE))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n'
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_bytes(text.encode('utf-8', errors='backslashreplace'))
    os.replace(temp, path)


def md(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value.encode('utf-8', errors='backslashreplace'))


def safe(root, relative):
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError('Path escapes output root')
    return path


def validate(value, schema):
    import jsonschema
    jsonschema.Draft202012Validator(read(HOME / 'schemas' / schema)).validate(value)


@lru_cache(maxsize=1)
def tokenizer():
    import tiktoken
    from tiktoken.load import load_tiktoken_bpe
    ranks = load_tiktoken_bpe(str(HOME / 'vendor/tokenizer/cl100k_base.tiktoken'), expected_hash='223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7')
    return tiktoken.Encoding(name='cl100k_base', pat_str=r"'(?i:[sdmt]|ll|ve|re)|[^\r\n\p{L}\p{N}]?+\p{L}++|\p{N}{1,3}+| ?[^\s\p{L}\p{N}]++[\r\n]*+|\s++$|\s*[\r\n]|\s+(?!\S)|\s", mergeable_ranks=ranks, special_tokens={'<|endoftext|>':100257,'<|fim_prefix|>':100258,'<|fim_middle|>':100259,'<|fim_suffix|>':100260,'<|endofprompt|>':100276})


def tokens(text):
    return len(tokenizer().encode(text, disallowed_special=()))


def load_project(project, classpath=()):
    root = Path(project).resolve()
    files = sorted(p for p in root.rglob('*') if p.is_file() and not any(x in {'target', 'build', '.git', '.gradle'} for x in p.relative_to(root).parts))
    poms = [p for p in files if p.name == 'pom.xml']
    modules = sorted({p.parent.relative_to(root).as_posix() for p in poms}) or ['.']
    diagnostics = []
    if poms:
        diagnostics.append({'kind': 'EFFECTIVE_BUILD_MODEL_NOT_RESOLVED', 'reason': 'Static read-only discovery; Maven profiles, generated sources and resolved dependencies need an explicit manifest.', 'file': 'pom.xml', 'position': None})
    if len(modules) > 1:
        diagnostics.append({'kind': 'MODULE_SOLVER_ISOLATION_UNSUPPORTED', 'reason': 'Existing backend combines source roots. Multi-module input is blocked in this prototype.', 'file': '.', 'position': None})
    for p in files:
        if p.suffix == '.gradle' or p.name.endswith('.gradle.kts'):
            diagnostics.append({'kind': 'GRADLE_MODEL_UNSUPPORTED', 'file': p.relative_to(root).as_posix(), 'position': None, 'reason': 'No build execution in read-only mode.'})
    jars = [{'path': str(Path(p).resolve()), 'sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in classpath]
    manifest = {'schema_version': 'jtcc-project-0.2', 'project': str(root), 'modules': modules, 'java_release': 17,
                'classpath': jars, 'source_hashes': {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                'diagnostics': diagnostics, 'build_resolution': 'STATIC_PARTIAL'}
    return manifest


@contextmanager
def staging_directory(parent):
    folder = Path(tempfile.mkdtemp(prefix='.jtcc-', dir=parent))
    try:
        yield folder
    except Exception as exc:
        write(folder / 'FAILED.json', {'status': 'FAILED', 'type': type(exc).__name__, 'reason': str(exc)})
        raise ValueError(str(exc) + '; failure evidence retained at ' + str(folder)) from exc
    else:
        folder.rmdir()  # published child was moved atomically, directory is now empty


def analyze(project, output, classpath=()):
    from indexer import build
    output = Path(output).resolve()
    source = Path(project).resolve()
    if output.exists() or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError('Output must be a new directory disjoint from project')
    manifest = load_project(source, classpath)
    if len(manifest['modules']) > 1:
        write(output.with_name(output.name + '-blocked.json'), manifest)
        raise ValueError('MODULE_SOLVER_ISOLATION_UNSUPPORTED; see adjacent blocked report')
    java = subprocess.run(['java', '-version'], capture_output=True, check=True).stderr.decode(errors='replace')
    manifest['java_runtime'] = java
    manifest['jtcc_hashes'] = {p.relative_to(HOME).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for directory in ['scripts', 'schemas'] for p in sorted((HOME / directory).rglob('*')) if p.is_file() and p.suffix in {'.py', '.json'}}
    manifest['analyzer_hashes'] = {p.relative_to(BASE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(BASE.rglob('*')) if p.suffix in {'.py', '.java', '.jar'} and '__pycache__' not in p.parts}
    manifest['snapshot'] = digest(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    with staging_directory(output.parent) as temporary:
        stage = Path(temporary) / 'published'
        build(str(source), str(stage / 'index' / 'legacy'), classpath=classpath)
        data = read(stage / 'index/legacy/project_schema.json')
        # Verify the Java analysis saw the same source content as the project manifest.
        for name, row in data['files'].items():
            if manifest['source_hashes'].get(name) != row['source_sha256']:
                raise ValueError('Source changed during analysis: ' + name)
        write(stage / 'project.json', manifest)
        diagnostics = list(manifest['diagnostics'])
        diagnostics += [{'kind': r['kind'], 'file': r['file'], 'position': [r['start'], r['end']], 'reason': 'AST parent has the same range as its child; parent relationship is UNKNOWN.'} for r in data['internal_analysis'].get('structure_issues', [])]
        diagnostics += [{'kind': 'JAVA_PARSE', 'file': p.get('file'), 'position': None, 'reason': p} for p in data['problems']]
        for key, ref in data['references'].items():
            if ref['resolution'] in {'unresolved', 'ambiguous', 'project_declaration_unmapped'}:
                diagnostics.append({'kind': 'REFERENCE_NOT_RESOLVED', 'file': ref['file'], 'position': [ref['start'], ref['end']], 'reason': ref.get('reason', ref['resolution']), 'ref': key})
        md(stage / 'diagnostics.jsonl', ''.join(json.dumps(d, ensure_ascii=False, sort_keys=True) + '\n' for d in diagnostics))
        db = sqlite3.connect(stage / 'index/semantic.db')
        db.executescript('CREATE TABLE symbols(id TEXT PRIMARY KEY, legacy_id TEXT UNIQUE, payload TEXT); CREATE TABLE refs(id TEXT PRIMARY KEY, payload TEXT); CREATE TABLE facts(id TEXT PRIMARY KEY, payload TEXT); CREATE TABLE tests(id TEXT PRIMARY KEY, payload TEXT);')
        identities = {}
        anonymous = {}
        for file in data['files']:
            positions = sorted({int(n) for row in [*data['types'].values(), *data['members'].values()] if row['file'] == file for n in re.findall(r'<anonymous@(\d+)>', row['id'])})
            anonymous[file] = {str(position): str(i) for i, position in enumerate(positions)}
        for key, row in sorted({**data['types'], **data['members']}.items()):
            name = row.get('resolved_signature') or row['id']
            if '<anonymous@' in row['id']:
                # Solver may collapse enum constant bodies onto their base enum.
                name = re.sub(r'<anonymous@(\d+)>', lambda m: '<anonymous:' + anonymous[row['file']][m.group(1)] + '>', row['id'])
            identity = manifest['modules'][0] + ':' + ('test' if row['source_role'] == 'test_source' else 'main' if row['source_role'] == 'business_source' else 'support') + ':' + name
            # Initializer declarations have no signature; identify by lexical ordinal.
            if row['kind'] == 'initializer':
                siblings = sorted((m for m in data['members'].values() if m['file'] == row['file'] and m['owner'] == row['owner'] and m['kind'] == 'initializer'), key=lambda m: m['start'])
                identity = identity.split('#initializer@')[0] + '#initializer:' + str([m['start'] for m in siblings].index(row['start']))
            if identity in identities.values():
                raise ValueError('Ambiguous source identity: ' + identity)
            identities[key] = identity
            db.execute('INSERT INTO symbols VALUES(?,?,?)', (identity, key, json.dumps(row, ensure_ascii=True)))
            if row.get('roles'):
                db.execute('INSERT INTO tests VALUES(?,?)', (identity, json.dumps(row['roles'])))
        for key, row in sorted(data['references'].items()):
            db.execute('INSERT INTO refs VALUES(?,?)', (key, json.dumps(row, ensure_ascii=True)))
        for key, row in sorted(data['internal_analysis']['checks'].items()):
            db.execute('INSERT INTO facts VALUES(?,?)', (key, json.dumps({'value': row, 'evidence': 'RESOLVED' if row['recognition'] == 'CONFIRMED_STATIC' else 'UNKNOWN', 'unknowns': ['runtime causality not established']}, ensure_ascii=True)))
        db.commit()
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('SQLite integrity failure')
        db.close()
        write(stage / 'index/identities.json', identities)
        write(stage / 'translation-state/symbol-mapping.json', {'version': 0, 'snapshot': manifest['snapshot'], 'mappings': []})
        md(stage / 'project.ctx.md', '# ProjectContext\n' + json.dumps(manifest, ensure_ascii=False, indent=2))
        # The snapshot contains a frozen legacy source tree. Publish all files together.
        os.replace(stage, output)
    return {'snapshot': manifest['snapshot'], 'output': str(output), 'symbols': len(identities), 'diagnostics': len(diagnostics)}


def project_at(root):
    from project import Project
    return Project(Path(root) / 'index/legacy/project_schema.json')


def contexts(root):
    from assemble import assemble_class, assemble
    root = Path(root)
    p = project_at(root)
    ids = read(root / 'index/identities.json')
    manifest = read(root / 'project.json')
    all_fragments = []
    for file, info in sorted(p.data['files'].items()):
        if file not in p.data['selected_test_files']:
            continue
        fileid = digest([manifest['modules'][0], file])[:20]
        folder = root / 'modules' / digest(manifest['modules'][0])[:12] / 'tests' / fileid
        rows = [(k, m) for k, m in p.members.items() if m['file'] == file]
        candidates = []
        for key, m in rows:
            start, end = m.get('body_start'), m.get('body_end')
            if m['kind'] == 'field':
                start, end = m.get('initializer_start'), m.get('initializer_end')
            if start is not None:
                candidates.append((start, end, key, m))
        # Keep nested/anonymous members inside their enclosing complete fragment.
        outer = []
        for item in sorted(candidates, key=lambda r: (r[0], -r[1])):
            if any(a <= item[0] and item[1] <= b for a, b, *_ in outer):
                continue
            if outer and item[0] < outer[-1][1]:
                raise ValueError('Overlapping fragment spans: ' + file)
            outer.append(item)
        raw = (p.input.project / file).read_bytes()
        encoded = raw.decode('utf-8').encode('utf-16-le')
        edits = []
        for start, end, key, m in outer:
            fid = 'F' + digest([ids[key], m['kind']])[:20]
            refs = {k: r for k, r in p.references.items() if r['file'] == file and start <= r['start'] and r['end'] <= end}
            kind = 'FIELD_INITIALIZER' if m['kind'] == 'field' else 'INITIALIZER_BLOCK' if m['kind'] == 'initializer' else 'CONSTRUCTOR_BODY' if m['kind'] == 'constructor' else 'TEST_METHOD_BODY' if set(m['roles']) & {'test', 'parameterized_test', 'repeated_test', 'dynamic_test', 'template_test', 'test_junit3'} else 'METHOD_BODY'
            descriptor = {'id': fid, 'symbolId': ids[key], 'legacyKey': key, 'kind': kind, 'fileId': fileid, 'file': file,
                          'span': {'start': start, 'end': end, 'unit': 'utf16'}, 'sourceHash': hashlib.sha256(raw).hexdigest(),
                          'snapshot': manifest['snapshot'], 'refs': sorted(refs), 'contextRef': 'fragments/' + fid + '.ctx.md'}
            validate(descriptor, 'fragment.schema.json')
            body = encoded[start*2:end*2].decode('utf-16-le')
            md(folder / ('fragments/' + fid + '.java'), body)
            write(folder / ('fragments/' + fid + '.json'), descriptor)
            placeholder = '__JTCC_' + fid + '__' if kind == 'FIELD_INITIALIZER' else '{ /* FRAGMENT_' + fid + ' */ }'
            edits.append((start, end, placeholder, body))
            all_fragments.append({**descriptor, 'descriptor': (folder / ('fragments/' + fid + '.json')).relative_to(root).as_posix()})
        skeleton = encoded
        for start, end, placeholder, _ in reversed(edits):
            skeleton = skeleton[:start*2] + placeholder.encode('utf-16-le') + skeleton[end*2:]
        restored = skeleton.decode('utf-16-le')
        for _, _, placeholder, body in edits:
            if restored.count(placeholder) != 1:
                raise ValueError('Placeholder collision')
            restored = restored.replace(placeholder, body)
        if restored.encode('utf-8') != raw:
            raise ValueError('Byte roundtrip failed: ' + file)
        md(folder / 'skeleton.java', skeleton.decode('utf-16-le'))
        shared, skel = [], []
        for key, t in sorted(p.types.items()):
            if t['file'] == file and t.get('structure_boundary') is None:
                try:
                    shared.append(assemble_class(p, key, max_chars=10**8))
                    skel.append(assemble(p, key, profile='skeleton', max_chars=10**8))
                except ValueError as exc:
                    shared.append({'status': 'UNKNOWN', 'reason': str(exc)})
        write(folder / 'file.ctx.json', shared)
        md(folder / 'file.ctx.md', '# FileContext\n' + json.dumps(shared, ensure_ascii=False, indent=2))
        md(folder / 'skeleton.ctx.md', '# SkeletonContext\n' + json.dumps(skel, ensure_ascii=False, indent=2))
    write(root / 'index/fragments.json', all_fragments)
    return {'files': len({f['fileId'] for f in all_fragments}), 'fragments': len(all_fragments), 'roundtrip': 'PASS'}


def mapping(root, version=None):
    from state_store import StateStore
    store = StateStore(root, read(Path(root) / 'project.json')['snapshot'])
    try:
        registry = store.registry()
    finally:
        store.close()
    if registry['snapshot'] != read(Path(root) / 'project.json')['snapshot']:
        raise ValueError('Mapping snapshot mismatch')
    if version is not None and registry['version'] != version:
        raise ValueError('Mapping version mismatch')
    return registry


def handoff(root, fid, output, budget=8000, version=None):
    from assemble import assemble
    root = Path(root)
    folder = Path(output).resolve()
    if folder.exists():
        raise ValueError('Handoff output must be new')
    p = project_at(root)
    fragment = next(f for f in read(root / 'index/fragments.json') if f['id'] == fid)
    reg = mapping(root, version)
    from state_store import StateStore
    store = StateStore(root, fragment['snapshot'])
    try:
        skeleton = store.skeleton(fragment['fileId'])
    finally:
        store.close()
    if skeleton['snapshot'] != fragment['snapshot']:
        raise ValueError('Skeleton snapshot mismatch')
    slot = next(s for s in skeleton['slots'] if s['fragmentId'] == fid)
    # Existing assembler handles resolved closure and records unknown boundaries.
    try:
        ctx = assemble(p, fragment['legacyKey'], profile='fragment', max_chars=10**8)
    except ValueError:
        owner = p.members[fragment['legacyKey']]['owner_type_key']
        ctx = assemble(p, owner, profile='skeleton', max_chars=10**8)
    source = p.span(fragment['file'], fragment['span']['start'], fragment['span']['end'])
    ctx['structure_issues'] = p.data['internal_analysis'].get('structure_issues', [])
    required_symbols = {fragment['symbolId']}
    ids = read(root / 'index/identities.json')
    for ref in fragment['refs']:
        for key in p.references[ref]['target_keys']:
            required_symbols.add(ids[key])
        r = p.references[ref]
        if not r['target_keys'] and r.get('target_signature'):
            required_symbols.add('external:' + r['target_signature'])
    for row in ctx['records']:
        if row['id'] in ids:
            required_symbols.add(ids[row['id']])
    mappings = [m for m in reg['mappings'] if m['sourceSymbolId'] in required_symbols]
    gaps = [{'kind': 'MAPPING_UNKNOWN', 'symbolId': s} for s in sorted(required_symbols) if not any(m['sourceSymbolId'] == s and m['status'] == 'CONFIRMED' for m in mappings)]
    ctx['records'] = [r for r in ctx['records'] if not (r['source']['file'] == fragment['file'] and fragment['span']['start'] <= r['source']['start_offset_utf16'] and r['source']['end_offset_utf16_exclusive'] <= fragment['span']['end'])]
    packet = '# Fragment Context Format\n\nTASK\n' + json.dumps({'fragment': fragment, 'slot': slot}, ensure_ascii=False) + '\n\nSOURCE\n```java\n' + source + '\n```\n\nSKELETON\n' + skeleton['targetCode'] + '\n\nRESOLVED SYMBOLS / FACTS\n' + json.dumps(ctx, ensure_ascii=False, sort_keys=True) + '\n\nTARGET MAPPINGS / GAPS\n' + json.dumps({'mappings': mappings, 'gaps': gaps}, ensure_ascii=False, sort_keys=True) + '\n\nCONSTRAINTS\nPreserve inputs, all assertions and exception expectations. Modify current slot only. Unconfirmed mappings require need_context.\n'
    count = tokens(packet)
    status = 'BUDGET_OVERFLOW' if count > budget else 'READY_WITH_GAPS' if gaps or ctx['unresolved'] else 'READY'
    task = {'fragmentId': fid, 'fileId': fragment['fileId'], 'snapshot': fragment['snapshot'], 'mappingVersion': reg['version'], 'targetRevision': reg['revision'], 'mappingGaps': gaps, 'budget': budget, 'tokens': count, 'tokenizer': 'cl100k_base', 'status': status, 'packetHash': hashlib.sha256(packet.encode()).hexdigest()}
    write(folder / 'task.json', task)
    md(folder / 'fragment.ctx.md', packet)
    md(folder / 'omissions.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in ctx['required_not_included'] + gaps))
    write(folder / 'output.schema.json', read(HOME / 'schemas/result.schema.json'))
    store = StateStore(root, fragment['snapshot'])
    try: store.issue(task)
    finally: store.close()
    return task


def skeleton_handoff(root, fileid, output):
    root = Path(root)
    fragments = [f for f in read(root / 'index/fragments.json') if f['fileId'] == fileid]
    if not fragments:
        raise ValueError('Unknown fileId')
    folder = Path(output)
    if folder.exists():
        raise ValueError('Output exists')
    source = root / Path(fragments[0]['descriptor']).parent.parent
    md(folder / 'source.skeleton.java', (source / 'skeleton.java').read_bytes().decode('utf-8'))
    md(folder / 'context.md', (source / 'skeleton.ctx.md').read_bytes().decode('utf-8'))
    reg = mapping(root)
    write(folder / 'task.json', {'snapshot': read(root / 'project.json')['snapshot'], 'fileId': fileid, 'fragmentIds': [f['id'] for f in fragments], 'mappingVersion':reg['version'], 'expectedRevision':reg['revision'], 'target': 'Cangjie 1.2.0'})
    write(folder / 'output.schema.json', read(HOME / 'schemas/skeleton.schema.json'))
    return {'fragments': len(fragments), 'output': str(folder)}


def accept(root, taskpath, resultpath, expected_revision=None):
    from state_store import StateStore
    root = Path(root)
    task, result = read(taskpath), read(resultpath)
    store = StateStore(root, read(root/'project.json')['snapshot'])
    try:
        return store.accept_skeleton(task, result, task.get('expectedRevision',0) if expected_revision is None else expected_revision)
    finally:
        store.close()


def query(root, symbol, level):
    p = project_at(root)
    ids = read(Path(root) / 'index/identities.json')
    keys = [k for k, value in ids.items() if symbol in {k, value}]
    if len(keys) != 1:
        raise ValueError('Symbol is missing or ambiguous')
    key = keys[0]
    if level == 'slice':
        raise ValueError('PROGRAM_SLICE_UNSUPPORTED; request signature, facts or full')
    if level == 'facts':
        return {'symbolId': ids[key], 'facts': [r for r in p.data['internal_analysis']['checks'].values() if r['member_key'] == key], 'completeness': 'NOT_ESTABLISHED'}
    return p.read(key, 'signature' if level == 'signature' else 'full', max_chars=10**8)


def main():
    legacy='--legacy' in sys.argv
    if legacy:sys.argv.remove('--legacy')
    if not legacy and len(sys.argv)>1:
        command=sys.argv[1]
        native=command in {'analyze','compare','compiler-evidence','evidence','export-context','verify-context','project-context','verify-projection','assertion-facts','verify-assertions','trace-origins','verify-origins','export-origin-evidence','verify-origin-evidence','delta-preflight','build-delta','verify-delta','export-delta-evidence','verify-delta-evidence','build-reading','verify-reading','export-reading-evidence','verify-reading-evidence','build-business','verify-business','export-business-evidence','verify-business-evidence','build-contract','verify-contract','export-contract-evidence','verify-contract-evidence','generate','accept-skeleton','accept-fragment','validate','export-state'}
        if '--index' in sys.argv:
            position=sys.argv.index('--index')
            if position+1<len(sys.argv):
                manifest=Path(sys.argv[position+1])/'project.json'
                native=native or manifest.exists() and read(manifest).get('schemaVersion')=='0.3'
        if native and command!='accept':
            from jtcc_v03 import main as native_main
            if command=='contexts':sys.argv[1]='generate'
            return native_main()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ['load', 'analyze', 'contexts', 'skeleton', 'accept', 'handoff', 'query']:
        p = sub.add_parser(command)
        if command in {'load', 'analyze'}:
            p.add_argument('--project', required=True)
            p.add_argument('--output', required=True)
            p.add_argument('--classpath', action='append', default=[])
        else:
            p.add_argument('--index', required=True, help='JTCC snapshot directory')
        if command == 'skeleton':
            p.add_argument('--file-id', required=True)
            p.add_argument('--output', required=True)
        if command == 'accept':
            p.add_argument('--task', required=True)
            p.add_argument('--result', required=True)
            p.add_argument('--expected-revision',type=int)
        if command == 'handoff':
            p.add_argument('--fragment', required=True)
            p.add_argument('--output', required=True)
            p.add_argument('--budget', type=int, default=8000)
            p.add_argument('--mapping-version', type=int)
        if command == 'query':
            p.add_argument('--symbol', required=True)
            p.add_argument('--level', choices=['signature', 'facts', 'slice', 'full'], default='signature')
    a = parser.parse_args()
    try:
        if a.command == 'load':
            result = load_project(a.project, a.classpath); write(a.output, result)
        elif a.command == 'analyze': result = analyze(a.project, a.output, a.classpath)
        elif a.command == 'contexts': result = contexts(a.index)
        elif a.command == 'skeleton': result = skeleton_handoff(a.index, a.file_id, a.output)
        elif a.command == 'accept': result = accept(a.index, a.task, a.result,a.expected_revision)
        elif a.command == 'handoff': result = handoff(a.index, a.fragment, a.output, a.budget, a.mapping_version)
        else: result = query(a.index, a.symbol, a.level)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result.get('status') == 'BUDGET_OVERFLOW' else 0
    except Exception as exc:
        print(json.dumps({'status': 'FAILED', 'type': type(exc).__name__, 'reason': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    raise SystemExit(main())
