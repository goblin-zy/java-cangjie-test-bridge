"""Locate declarations from existing static evidence, never bind by short names."""
from pathlib import Path
from .common import load, checked, safe, sha, lines, require


def catalog(root, language, task):
    root = Path(root)
    if language == 'CANGJIE':
        if (root / 'context-index.json').exists():
            ctx = load(root / 'context-index.json')
            require(ctx.get('task') == task, 'STATIC_TASK_MISMATCH', 'MISMATCH')
            root = root / 'lookup/index'
        doc = load(root / 'index.json')
        sources = {}
        for rel, digest in doc['fingerprint']['sources'].items():
            raw = safe(root / 'source', rel).read_bytes()
            require(sha(raw) == digest, 'STATIC_SOURCE_HASH:' + rel, 'MISMATCH')
            sources[rel] = raw
        members = []
        for mid, m in doc['members'].items():
            if m['kind'] not in ('FuncDecl', 'PrimaryCtorDecl') or not m.get('span'):
                continue
            require(m['sourceHash'] == sha(sources[m['file']]), 'STATIC_MEMBER_HASH', 'MISMATCH')
            first, last = lines(sources[m['file']], m['span'])
            members.append(dict(memberId=mid, file=m['file'], sourceSha256=m['sourceHash'],
                                firstLine=first, lastLine=last, jvm=None))
        return dict(snapshot=doc['snapshot'], sources=sources, members=members)
    require(language == 'JAVA', 'LANGUAGE_UNSUPPORTED')
    doc = load(root / 'context-index.json')
    fragments = [f for f in doc['fragments'] if f['fragmentId'] == task]
    require(len(fragments) == 1, 'STATIC_JAVA_TASK_MISMATCH', 'MISMATCH')
    members = {}; sources = {}; expected_test = None
    for rid, resource in doc['resources'].items():
        if not rid.startswith('contract:'):
            continue
        raw = safe(root, resource['path']).read_bytes()
        require(sha(raw) == resource['fileHash'], 'STATIC_FACTS_HASH', 'MISMATCH')
        facts = __import__('json').loads(raw)
        if rid == 'contract:' + task and 'contract' in facts:
            tests=[t for t in facts['contract']['tests'] if t['testId'] in resource['testIds']]
            require(len(tests)==1,'STATIC_TEST_IDENTITY_AMBIGUOUS','MISMATCH')
            expected_test=tests[0]['className']+'#'+tests[0]['name']
        for binding in facts.get('bindings', {}).values():
            if not binding.get('trusted'):
                continue
            target = binding.get('target') or {}
            origin = target.get('origin', {})
            d = origin.get('declaration')
            if origin.get('kind') != 'SOURCE' or not d or target.get('kind') not in ('METHOD', 'CONSTRUCTOR'):
                continue
            file = d['file']; source = safe(root / 'lookup/source', file).read_bytes()
            require(sha(source) == d['sourceHash'], 'STATIC_JAVA_DECLARATION_HASH', 'MISMATCH')
            sources[file] = source
            first, last = lines(source, dict(start=d['byteStart'], end=d['byteEnd']))
            mid = target['elementKey']
            owner, signature = mid.split('#', 1)
            # JVM descriptors from javac distinguish overloads, nested classes and arrays.
            row = dict(memberId=mid, file=file, sourceSha256=sha(source), firstLine=first,
                       lastLine=last, jvm=owner.replace('.', '/') + '#' + signature)
            require(mid not in members or members[mid] == row, 'AMBIGUOUS_STATIC_DECLARATION', 'MISMATCH')
            members[mid] = row
    return dict(snapshot=doc['snapshot'], sources=sources, members=list(members.values()), test=fragments[0], expectedTestId=expected_test)
