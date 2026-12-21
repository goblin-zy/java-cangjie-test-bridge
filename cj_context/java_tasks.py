"""Read existing Java facts; never rebuild or weaken the frozen Java analyzer."""
from pathlib import Path
from . import tool as t


def task_data(root, task):
    root = Path(root)
    index = t.load(root / 'context-index.json')
    matches = [f for f in index['fragments'] if f['fragmentId'] == task]
    if len(matches) != 1:
        raise ValueError('UNIQUE_JAVA_TASK_REQUIRED')
    fragment = matches[0]
    resource = index['resources']['contract:' + task]
    raw = t.safe(root, resource['path']).read_bytes()
    if t.sha(raw) != resource['fileHash']:
        raise ValueError('JAVA_FACTS_HASH')
    import json
    facts = json.loads(raw)
    source = t.safe(root / 'lookup/source', fragment['sourcePath']).read_bytes()
    if t.sha(source) != fragment['sourceHash']:
        raise ValueError('JAVA_SOURCE_HASH')
    tests = [x for x in facts['contract']['tests'] if x['testId'] in resource['testIds']]
    if len(tests) != 1:
        raise ValueError('ONE_COMPLETE_TEST_REQUIRED')
    test = tests[0]
    values = {k: v for k, v in facts['origins']['values'].items() if v.get('testId') == test['testId']}
    assertions = sorted(test['assertions'], key=lambda a: facts['evidenceMap']['entries'][a['sourceAnchorRef']]['anchor']['span']['start'])
    bindings = {}
    a, b = fragment['byteSpan']['start'], fragment['byteSpan']['end']
    for bid, binding in facts['bindings'].items():
        span = binding.get('byteSpan', {})
        if (binding['sourceSymbolId'] == fragment['ownerSymbolId']
                and a <= span.get('start', -1) < span.get('end', -1) <= b):
            bindings[bid] = binding
    return dict(index=index, fragment=fragment, facts=facts, test=test, values=values,
                assertions=assertions, bindings=bindings, source=source)


def external_identity(data, extraction):
    """Match source hash AND UTF-16 body range; equal body text is insufficient."""
    extraction = Path(extraction)
    catalog = t.load(extraction / 'members.json')
    matches = []
    raw = data['source']
    encoded = raw.decode('utf-8').encode('utf-16-le')
    for m in catalog['members']:
        loc = m.get('body_source_location')
        if not loc:
            continue
        original = t.safe(extraction, m['source_location']['file']).read_bytes()
        if t.sha(original) != data['fragment']['sourceHash']:
            continue
        try:
            start = len(encoded[:loc['start_offset_utf16'] * 2].decode('utf-16-le').encode('utf-8'))
            end = len(encoded[:loc['end_offset_utf16_exclusive'] * 2].decode('utf-16-le').encode('utf-8'))
        except UnicodeDecodeError:
            raise ValueError('INVALID_EXTERNAL_UTF16_BOUNDARY')
        if dict(start=start, end=end) == data['fragment']['byteSpan']:
            matches.append(m)
    if len(matches) != 1:
        raise ValueError('EXTERNAL_MEMBER_RANGE_IDENTITY')
    return matches[0]


def unknown(reason):
    return {'op': 'unknown', 'reason': reason}


def walk_value(value):
    if isinstance(value, dict):
        yield value
        for v in value.values():
            yield from walk_value(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk_value(v)


class JavaOrigins:
    def __init__(self, data, registry):
        self.data, self.registry, self.cache = data, registry, {}
        self.apis = {a['javaElementKey']: a for a in registry['apis']}
        self.operations = {a['javaElementKey']: a for a in registry.get('operations', [])}

    def value(self, key, seen=()):
        if key in seen:
            return unknown('CYCLIC_JAVA_VALUE')
        if key not in self.data['values']:
            return unknown('MISSING_JAVA_VALUE')
        v = self.data['values'][key]
        recurse = lambda k: self.value(k, (*seen, key)) if k else None
        kind = v['kind']
        if kind == 'LOCAL_VERSION':
            return recurse(v.get('definitionValueId')) or unknown('UNASSIGNED_JAVA_LOCAL')
        if kind == 'LITERAL':
            return {'op': 'literal', 'value': v.get('literalValue'), 'literalKind': v.get('literalKind')}
        if kind == 'CLASS_LITERAL':
            return {'op': 'javaType', 'syntax': v.get('typeSyntax'), 'evidence': 'LITERAL_SYNTAX_NOT_COMPILER_BINDING'}
        target = v.get('target') or {}
        api = target.get('elementKey')
        if kind in ('CALL_RESULT', 'CONSTRUCTOR_RESULT') and v.get('bindingStatus') != 'TRUSTED':
            return unknown('UNTRUSTED_JAVA_CALL_VALUE')
        args = [recurse(x) for x in v.get('inputs', {}).get('arguments', [])]
        receiver = recurse(v.get('inputs', {}).get('receiver'))
        collection = v.get('collection')
        rule = self.operations.get(api)
        if rule and rule['operation'] == 'collection' and collection and collection.get('elementsKnown'):
            return {'op': 'collection', 'elements': [recurse(k) for k in collection['elements']]}
        if api in self.apis and v.get('bindingStatus') == 'TRUSTED':
            return {'op': 'api', 'api': api, 'receiver': receiver, 'args': args}
        if rule:
            operation = rule['operation']
            if operation in ('count', 'first', 'runtimeType'):
                return {'op': operation, 'receiver': receiver, 'args': args}
        return unknown('UNSUPPORTED_JAVA_VALUE:' + kind + ':' + str(api))

    def services(self, value_id):
        return [{'assertionId': a['assertionId'], 'kind': a['kind'], 'observation': a.get('observation')}
                for a in self.data['assertions'] if value_id in a.get('actualOriginClosureIds', [])]

    def call_value(self, binding_id):
        rows = [(key, value) for key, value in self.data['values'].items()
                if binding_id in value.get('referenceEvidenceIds', [])]
        return rows[0] if len(rows) == 1 else (None, None)
