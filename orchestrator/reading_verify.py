"""Independent reading-view coverage gate. Does not import the producer/policy renderer."""
import json


def verify_skeleton_view(original, view, coverage):
    import hashlib
    raw = original.encode('utf-8')
    if (set(coverage) != {'schemaVersion', 'originalSha256', 'shared', 'segments'}
            or coverage['schemaVersion'] != 'jtcc-skeleton-reading-v1'
            or hashlib.sha256(raw).hexdigest() != coverage['originalSha256']):
        raise ValueError('JTCC_SKELETON_READING_IDENTITY')
    shared, pos, refs, body = coverage['shared'], 0, [], []
    for s in coverage['segments']:
        start, end = s['span']
        if type(start) is not int or type(end) is not int or start != pos or not start < end <= len(raw):
            raise ValueError('JTCC_SKELETON_READING_COVERAGE')
        part = raw[start:end].decode('utf-8')
        if s['kind'] == 'COPY' and set(s) == {'span', 'kind'}:
            body.append(part)
        elif s['kind'] == 'SHARE' and set(s) == {'span', 'kind', 'ref'} and shared[s['ref']] == part:
            refs.append(s['ref']); body.append('[' + s['ref'] + ']')
        else:
            raise ValueError('JTCC_SKELETON_READING_SOURCE_MISMATCH')
        pos = end
    if pos != len(raw) or set(refs) != set(shared) or any(refs.count(k) < 2 for k in shared):
        raise ValueError('JTCC_SKELETON_READING_SHARING')
    header = ('共享事实说明：正文中的 [JTCC-…-S编号] 引用本节同名原文；按出现顺序展开即为完整辅助材料。成员、源锚点和 edge ID 仍逐项保留。\n'
              + ''.join('[' + k + '] = ' + v + '\n' for k, v in shared.items()) + '\n' if shared else '')
    if view != header + ''.join(body):
        raise ValueError('JTCC_SKELETON_READING_TEXT')
    return {'status': 'PASS_INDEPENDENT_LOSSLESS_SKELETON_READING', 'originalBytes': len(raw),
            'viewBytes': len(view.encode('utf-8')), 'sharedFacts': len(shared)}


def verify_material(block, original, bundle, fragment_ids, reading):
    raw = block['content'].encode('utf-8')
    records = [p for p in reading.get('policyProjections', []) if p.get('blockId') == block['blockId']]
    if not records:
        if raw != original:
            raise ValueError('JTCC_READING_UNCOVERED_BYTES')
        return {'blockId': block['blockId'], 'originalBytes': len(original), 'retainedSpans': [[0, len(original)]], 'omitted': []}
    if len(records) != 1 or reading.get('profile') != 'task' or block['type'] != 'semantic-delta':
        raise ValueError('JTCC_READING_POLICY_SCOPE')
    record = records[0]
    if set(record) != {'blockId', 'fragmentIds', 'rule'} or record['rule'] != 'THROWS_ONLY_IRRELEVANT_INTEGER_NULL':
        raise ValueError('JTCC_READING_POLICY_SCHEMA')
    if record['fragmentIds'] != sorted(set(fragment_ids)):
        raise ValueError('JTCC_READING_POLICY_FRAGMENT_COVERAGE')
    coverage = json.loads((bundle / 'coverage-map.json').read_bytes())
    contract = json.loads((bundle / 'expanded/parents/business/contract/contract.json').read_bytes())
    tests_by_id = {t['testId']: t for t in contract['tests']}
    for fid in fragment_ids:
        test_ids = coverage['tasks'][fid]['testIds']
        if not test_ids:
            raise ValueError('JTCC_READING_POLICY_WITHOUT_TEST')
        for tid in test_ids:
            test = tests_by_id[tid]
            if not test['assertions'] or any('ASSERT' in str(g.get('code', '')) for g in test['coverageGaps']):
                raise ValueError('JTCC_READING_POLICY_UNCLOSED_ASSERTION')
            for assertion in test['assertions']:
                comparison = assertion['comparison']
                if (assertion['kind'] != 'ASSERTJ_THROWS' or comparison['kind'] != 'ASSERTJ_THROWS'
                        or not comparison['expectedExceptionType'] or comparison['matching'] != 'INSTANCE_OF_INCLUDING_SUBTYPES'
                        or not comparison['deferredInvocationLinks'] or any(
                            link['trigger'] != 'IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE'
                            or link['executionStatus'] != 'NOT_EXECUTED' for link in comparison['deferredInvocationLinks'])):
                    raise ValueError('JTCC_READING_POLICY_FACT_MISMATCH')
    # Independently specified allowlist. No arbitrary deletion or producer-provided replacement.
    omitted = (b'Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. '
               b'isNull requires null. ')
    if original.count(omitted) != 1:
        raise ValueError('JTCC_READING_POLICY_ORIGINAL')
    start = original.index(omitted); end = start + len(omitted)
    if raw != original[:start] + original[end:]:
        raise ValueError('JTCC_READING_POLICY_NONALLOWLIST_CHANGE')
    return {'blockId': block['blockId'], 'originalBytes': len(original),
            'retainedSpans': [[0, start], [end, len(original)]],
            'omitted': [{'span': [start, end], 'reason': 'D4_ALL_ASSERTIONS_ARE_ASSERTJ_THROWS', 'testIds': sorted({
                tid for fid in fragment_ids for tid in coverage['tasks'][fid]['testIds']})}]}
