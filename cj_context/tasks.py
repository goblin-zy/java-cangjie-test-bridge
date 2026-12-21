"""Task-driven multi-entry materials. Reviewed declaration rules are reusable;
call-site evidence, task scopes and assertion uses are instantiated per task.
"""
import argparse
import json
import shutil
from pathlib import Path
from . import tool as t
from .java_tasks import task_data, JavaOrigins, external_identity, walk_value


def registry_data(path, doc):
    registry = t.load(path)
    if registry.get('schema') != 'jtcc-reviewed-apis-v1':
        raise ValueError('REGISTRY_SCHEMA')
    if registry['cangjieSnapshot'] != doc['snapshot']:
        raise ValueError('STALE_REGISTRY_TARGET_SNAPSHOT')
    if any(m.get('binding') != 'SYNTAX_ONLY' for m in doc['members'].values()):
        raise ValueError('FALSE_CANGJIE_BINDING_STATUS')
    keys = set()
    for rule in [*registry['apis'], *registry.get('types', [])]:
        identity = rule.get('javaElementKey') or ('type:' + rule['javaSyntax'])
        if identity in keys:
            raise ValueError('AMBIGUOUS_REVIEWED_MAPPING')
        keys.add(identity)
        if rule.get('review', {}).get('status') != 'MANUAL_REVIEWED' or not rule['review'].get('basis'):
            raise ValueError('REVIEW_BASIS_REQUIRED')
        target = t.member(doc, rule['targetMember'])
        if (target['owner'], target['signature']) != (rule['targetOwner'], rule['targetSignature']):
            raise ValueError('REVIEWED_TARGET_DECLARATION_IDENTITY')
        if 'javaElementKey' in rule:
            if target['kind'] != 'FuncDecl' or not rule.get('parameterAdaptation') or not rule.get('returnAdaptation'):
                raise ValueError('CALL_ADAPTATION_REQUIRED')
            if sorted(rule['argumentOrder']) != list(range(len(target['parameters']))):
                raise ValueError('UNSUPPORTED_PARAMETER_ADAPTATION')
            if rule['returnAdaptation']['syntax'] != target['returnType']:
                raise ValueError('REVIEWED_RETURN_TYPE_CHANGED')
            if rule['callMode'] != ('static' if 'static' in target['modifiers'] else 'instance'):
                raise ValueError('REVIEWED_RECEIVER_MODE_CHANGED')
        else:
            if target['kind'] not in ('ClassDecl', 'StructDecl', 'EnumDecl', 'InterfaceDecl'):
                raise ValueError('TYPE_MAPPING_REQUIRES_TYPE_DECLARATION')
            if rule['strength'] not in ('PARTIAL_TYPE_COMPARISON', 'TYPE_ADAPTED'):
                raise ValueError('UNSUPPORTED_TYPE_PROOF_STRENGTH')
            evidence = rule['javaDeclaration']
            if t.sha(t.safe(Path(path).parent, evidence['path']).read_bytes()) != evidence['sourceHash']:
                raise ValueError('TYPE_REVIEW_SOURCE_HASH')
    for rule in registry.get('operations', []):
        if rule.get('review', {}).get('status') != 'MANUAL_REVIEWED':
            raise ValueError('OPERATION_REVIEW_REQUIRED')
    return registry


def collect(doc, entries):
    defaults = set(entries)
    for mid in entries:
        for ref in doc['members'][mid]['references']:
            defaults.update(ref['candidates'])
    allowed = set(defaults)
    todo = list(allowed)
    while todo:
        for ref in doc['members'][todo.pop()]['references']:
            for mid in ref['candidates']:
                if mid not in allowed:
                    allowed.add(mid)
                    todo.append(mid)
    return defaults, allowed


def seal(bundle):
    paths = ['context-index.json', 'primary/fragment.md', 'primary/skeleton.md',
             'lookup/task-plan.json', 'lookup/reviewed-apis.json', 'lookup/java-evidence.json']
    registry = t.load(bundle / 'lookup/reviewed-apis.json')
    paths += ['lookup/' + r['javaDeclaration']['path'] for r in registry.get('types', [])]
    t.save(bundle / 'material-manifest.json', {p: t.sha(t.safe(bundle, p).read_bytes()) for p in paths})


def guard(bundle):
    bundle = Path(bundle)
    manifest = t.load(bundle / 'material-manifest.json')
    required = {'context-index.json', 'primary/fragment.md', 'primary/skeleton.md',
                'lookup/task-plan.json', 'lookup/reviewed-apis.json', 'lookup/java-evidence.json'}
    if not required <= set(manifest):
        raise ValueError('TASK_MATERIAL_MISSING')
    for rel, expected in manifest.items():
        if t.sha(t.safe(bundle, rel).read_bytes()) != expected:
            raise ValueError('TASK_MATERIAL_HASH')
    ctx = t.load(bundle / 'context-index.json')
    plan = t.load(bundle / 'lookup/task-plan.json')
    if ctx['task'] != plan['task'] or ctx['snapshot'] != plan['cangjieSnapshot']:
        raise ValueError('TASK_PLAN_SCOPE_MISMATCH')
    return ctx, plan


def render(bundle, doc, ctx, plan):
    from .presentation import member_priority
    root = bundle / 'lookup/index'
    def source(mid):
        m = doc['members'][mid]
        if m['span'] is None:
            return ('WITH_GAPS; complete file, not a precise member: ' + m['file'] + '\n```cangjie\n'
                    + t.safe(root / 'source', m['file']).read_bytes().decode() + '\n```')
        return '```cangjie\n' + t.source(root, doc, mid) + '\n```'
    entries = list(dict.fromkeys(c['targetMember'] for c in plan['calls']))
    types = list(dict.fromkeys(x['targetMember'] for x in plan['types']))
    lines = ['# Task business context', '## Source']
    ordinals = {a['assertionId']: i + 1 for i, a in enumerate(plan['assertions'])}
    for mid in entries:
        m = doc['members'][mid]
        uses = [c for c in plan['calls'] if c['targetMember'] == mid]
        reasons = [f"call {i + 1}: " + ', '.join('assertion ' + str(ordinals[s['assertionId']]) + ' (' + s['kind'] + ')' for s in c['services'])
                   for i, c in enumerate(uses)]
        lines += ['### ' + m['owner'] + '.' + m['signature'],
                  f'{len(uses)} current Java call site(s); reviewed declaration correspondence, not runtime equivalence.\n'
                  + '\n'.join(reasons), source(mid)]
    lines += ['## Required source context',
              'Direct syntax candidates remain unbound; each member is displayed once. More distant members are queryable.']
    for mid in sorted(ctx['defaultMembers'], key=lambda key: member_priority(doc, key, [doc['members'][x] for x in entries])):
        if mid in entries or mid in types:
            continue
        m = doc['members'][mid]
        lines += ['### ' + m['owner'] + '.' + m['signature'], source(mid)]
    skeleton = ['# Required target declarations']
    for mid in [*entries, *types]:
        m = doc['members'][mid]
        declaration = m.get('originalHeader') or (m['owner'] + '.' + m['signature'])
        if mid in types:
            lines += ['### Required type', 'TYPE_ADAPTED / reviewed type evidence, not a Java compiler call binding.',
                      '```cangjie\n' + declaration + '\n```']
        skeleton += [m['owner'], '```cangjie\n' + declaration + '\n```']
    lines += ['## Additional semantics',
              'Current Java assertions: ' + str(len(plan['assertions'])) + '. Mapping rules are reused by full declaration identity.',
              *[c['parameterAdaptation'] + '\nReturn declaration: ' + c['returnAdaptation']['syntax']
                + '; ' + c['returnAdaptation']['shape'] + '. Static type adaptation, not a runtime effects proof.'
                for i, c in enumerate(plan['calls']) if c['targetMember'] not in {x['targetMember'] for x in plan['calls'][:i]}],
              '## Gaps and lookup', 'Binding: SYNTAX_ONLY. Initialization, effects, and runtime results are not proved.',
              'Dispatch: ' + ('READY_WITH_GAPS' if plan['autoDispatch'] else 'BLOCKED_REQUIRED_REVIEW'),
              *[g['code'] + ': ' + g.get('detail', '') for g in plan['gaps']],
              'Commands below run from this material root; task-details and each call remain separately queryable.']
    for i, call in enumerate(plan['calls']):
        lines += ['Call-site ' + str(i + 1) + ':', '```sh\npython -m cj_context.tasks read --bundle . --task '
                  + plan['task'] + ' --call ' + call['bindingId'] + '\n```']
    return {'primary/fragment.md': ('\n\n'.join(lines) + '\n').encode(),
            'primary/skeleton.md': ('\n\n'.join(skeleton) + '\n').encode()}


def select(java, task, index, registry_path, extraction, output):
    java, index, output = Path(java), Path(index), Path(output)
    if output.exists():
        raise ValueError('NEW_TASK_OUTPUT_REQUIRED')
    if output.resolve().is_relative_to(index.resolve()):
        raise ValueError('TASK_OUTPUT_MUST_BE_OUTSIDE_INDEX')
    doc = t.load(index / 'index.json')
    t.check_sources(index, doc)
    registry = registry_data(registry_path, doc)
    data = task_data(java, task)
    member = external_identity(data, extraction)
    graph = JavaOrigins(data, registry)
    rules = {r['javaElementKey']: r for r in registry['apis']}
    calls, gaps, proofs = [], [], []
    for bid, binding in sorted(data['bindings'].items(), key=lambda item: item[1]['byteSpan']['start']):
        target = binding.get('target') or {}
        if binding.get('role') in ('METHOD_CALL', 'CONSTRUCTOR_CALL') and not binding.get('trusted'):
            gaps.append({'code': 'JAVA_CALL_UNTRUSTED_REVIEW_REQUIRED', 'detail': bid})
            continue
        if binding.get('role') not in ('METHOD_CALL', 'CONSTRUCTOR_CALL') or target.get('origin', {}).get('kind') != 'SOURCE':
            continue
        key = target.get('elementKey')
        rule = rules.get(key)
        if rule is None:
            gaps.append({'code': 'REQUIRED_BUSINESS_MAPPING_MISSING', 'detail': str(key), 'bindingId': bid})
            continue
        t.validate_call(binding)
        if rule['javaDeclarationHash'] != target['origin']['declaration']['sourceHash']:
            raise ValueError('STALE_JAVA_API_DECLARATION_REVIEW')
        if rule['javaDeclaredSignature'] != target['declaredSignature']:
            raise ValueError('JAVA_DECLARATION_SIGNATURE_CHANGED')
        if len(rule['argumentOrder']) != len(target['parameters']):
            raise ValueError('ARGUMENT_ADAPTATION_ARITY')
        if rule['callMode'] != ('static' if 'static' in target['modifiers'] else 'instance'):
            raise ValueError('JAVA_TARGET_RECEIVER_ADAPTATION_UNSUPPORTED')
        value_id, value = graph.call_value(bid)
        if value is None:
            gaps.append({'code': 'CALL_VALUE_RELATION_UNKNOWN', 'detail': bid})
            continue
        services = graph.services(value_id)
        kinds = {s['kind'] for s in services} or {'UNOBSERVED'}
        if not kinds <= set(rule['assertionKinds']):
            gaps.append({'code': 'MAPPING_PURPOSE_MISMATCH', 'detail': key, 'bindingId': bid})
            continue
        mapping = dict(javaTask=task, javaSnapshot=data['index']['snapshot'], javaBindingId=bid,
                       javaElementKey=key, cangjieSnapshot=doc['snapshot'], cangjieMember=rule['targetMember'],
                       confirmation='MANUAL_REVIEWED', parameterAdaptation=rule['parameterAdaptation'])
        proof = t.validate_mapping(mapping, java, task)
        proofs.append(proof)
        calls.append(dict(bindingId=bid, valueId=value_id, javaElementKey=key,
                          targetMember=rule['targetMember'], span=binding['byteSpan'], services=services,
                          arguments=value['inputs']['arguments'], receiver=value['inputs']['receiver'],
                          parameterAdaptation=rule['parameterAdaptation'], returnAdaptation=rule['returnAdaptation'],
                          evidenceIndex=len(proofs) - 1, mapping=mapping))
    types = []
    for assertion in data['assertions']:
        for role in ('actualValueId', 'expectedValueId'):
            if assertion.get(role) and any(v.get('op') == 'unknown' for v in walk_value(graph.value(assertion[role]))):
                gaps.append({'code': 'REQUIRED_VALUE_ADAPTATION_UNKNOWN', 'detail': assertion['assertionId'] + ':' + role})
        expected = graph.value(assertion['expectedValueId']) if assertion.get('expectedValueId') else {}
        if expected.get('op') != 'javaType':
            continue
        matches = [r for r in registry.get('types', []) if r['javaSyntax'] == expected.get('syntax')
                   and data['fragment']['sourceHash'] in r['applicableJavaSourceHashes']]
        if len(matches) != 1:
            gaps.append({'code': 'TYPE_MAPPING_REVIEW_REQUIRED', 'detail': str(expected.get('syntax'))})
            continue
        rule = matches[0]
        types.append(dict(targetMember=rule['targetMember'], assertionId=assertion['assertionId'],
                          javaSyntax=expected['syntax'], evidence='MANUAL_TYPE_REVIEW_NOT_CALL_BINDING',
                          strength=rule['strength'], review=rule['review']))
    plan = dict(schema='jtcc-task-plan-v1', task=task, javaSnapshot=data['index']['snapshot'],
                cangjieSnapshot=doc['snapshot'], registryHash=t.sha(Path(registry_path).read_bytes()),
                sourceMember=member, calls=calls, types=types, assertions=data['assertions'],
                gaps=gaps, autoDispatch=bool(calls) and not gaps, provenance='STATIC_NOT_EXECUTED')
    entries = list(dict.fromkeys(c['targetMember'] for c in calls))
    defaults, allowed = collect(doc, entries)
    defaults.update(x['targetMember'] for x in types)
    allowed.update(defaults)
    # Reuse the existing single-entry generator and query protocol, then extend
    # its scope once. No per-call copies of source or full facts are generated.
    if calls:
        t.context(index, output, task, entries[0], calls[0]['mapping'], java)
    else:
        output.mkdir(parents=True)
        (output / 'primary').mkdir()
        shutil.copytree(index, output / 'lookup/index')
    ctx = dict(task=task, snapshot=doc['snapshot'], entry=entries[0] if entries else None,
               entries=entries, mode='task-mapped', allowedMembers=sorted(allowed), defaultMembers=sorted(defaults),
               gaps=['SYNTAX_BINDING_ONLY', 'RUNTIME_EFFECTS_NOT_PROVED', *[g['code'] for g in gaps]])
    t.save(output / 'context-index.json', ctx)
    t.save(output / 'lookup/task-plan.json', plan)
    (output / 'lookup/reviewed-apis.json').write_bytes(Path(registry_path).read_bytes())
    for rule in registry.get('types', []):
        rel = rule['javaDeclaration']['path']
        dest = t.safe(output / 'lookup', rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(t.safe(Path(registry_path).parent, rel), dest)
    t.save(output / 'lookup/java-evidence.json', dict(proofs=proofs, types=types))
    (output / 'lookup/business-mapping-evidence.json').unlink(missing_ok=True)
    for rel, raw in render(output, doc, ctx, plan).items():
        t.safe(output, rel).write_bytes(raw)
    seal(output)
    return dict(status='READY_WITH_GAPS' if plan['autoDispatch'] else 'BLOCKED_REQUIRED_REVIEW',
                task=task, calls=len(calls), uniqueTargets=len(entries), autoDispatch=plan['autoDispatch'])


def validate_inputs(bundle, java):
    """Construction consistency, distinct from the independent expected oracle."""
    bundle = Path(bundle)
    ctx, plan = guard(bundle)
    doc = t.load(bundle / 'lookup/index/index.json')
    registry = registry_data(bundle / 'lookup/reviewed-apis.json', doc)
    if t.sha((bundle / 'lookup/reviewed-apis.json').read_bytes()) != plan['registryHash']:
        raise ValueError('TASK_REGISTRY_IDENTITY')
    data = task_data(java, plan['task'])
    if plan['assertions'] != data['assertions'] or data['index']['snapshot'] != plan['javaSnapshot']:
        raise ValueError('SOURCE_ASSERTION_CONTRACT_CHANGED')
    if plan['autoDispatch']:
        source_calls = {bid for bid, b in data['bindings'].items()
                        if b.get('role') in ('METHOD_CALL', 'CONSTRUCTOR_CALL')
                        and b.get('target', {}).get('origin', {}).get('kind') == 'SOURCE'}
        if source_calls != {c['bindingId'] for c in plan['calls']} or len(source_calls) != len(plan['calls']):
            raise ValueError('REQUIRED_CALL_SET_CHANGED')
    rules = {r['javaElementKey']: r for r in registry['apis']}
    if doc['snapshot'] != ctx['snapshot']:
        raise ValueError('TASK_INDEX_SNAPSHOT_MISMATCH')
    required_members = {c['targetMember'] for c in plan['calls']} | {x['targetMember'] for x in plan['types']}
    if not required_members <= set(ctx['allowedMembers']) & set(ctx['defaultMembers']):
        raise ValueError('REQUIRED_TASK_MEMBER_SCOPE')
    for c in plan['calls']:
        rule = rules[c['javaElementKey']]
        if (c['targetMember'] != rule['targetMember'] or c['parameterAdaptation'] != rule['parameterAdaptation']
                or c['returnAdaptation'] != rule['returnAdaptation']
                or not {s['kind'] for s in c['services']} <= set(rule['assertionKinds'])):
            raise ValueError('TASK_MAPPING_RULE_OR_PURPOSE')
        mapping = c['mapping']
        if mapping['parameterAdaptation'] != rule['parameterAdaptation'] or mapping['confirmation'] != 'MANUAL_REVIEWED':
            raise ValueError('CALL_INSTANCE_REVIEW_ADAPTATION')
        identity = (mapping['javaTask'], mapping['javaSnapshot'], mapping['javaBindingId'],
                    mapping['javaElementKey'], mapping['cangjieSnapshot'], mapping['cangjieMember'])
        if identity != (plan['task'], plan['javaSnapshot'], c['bindingId'], c['javaElementKey'], ctx['snapshot'], c['targetMember']):
            raise ValueError('CALL_INSTANCE_IDENTITY')
        value = data['values'].get(c['valueId'], {})
        binding = data['bindings'].get(c['bindingId'], {})
        if (c['bindingId'] not in value.get('referenceEvidenceIds', []) or c['span'] != binding.get('byteSpan')
                or c['arguments'] != value.get('inputs', {}).get('arguments')
                or c['receiver'] != value.get('inputs', {}).get('receiver')):
            raise ValueError('CALL_VALUE_EVIDENCE_RELATION')
        uses = [dict(assertionId=a['assertionId'], kind=a['kind'], observation=a.get('observation'))
                for a in data['assertions'] if c['valueId'] in a.get('actualOriginClosureIds', [])]
        if uses != c['services']:
            raise ValueError('CALL_USE_EVIDENCE_RELATION')
        t.validate_mapping(c['mapping'], java, plan['task'])
    graph = JavaOrigins(data, registry)
    type_assertions = {a['assertionId']: graph.value(a['expectedValueId']) for a in data['assertions']
                       if a.get('expectedValueId') and graph.value(a['expectedValueId']).get('op') == 'javaType'}
    if plan['autoDispatch'] and set(type_assertions) != {x['assertionId'] for x in plan['types']}:
        raise ValueError('REQUIRED_TYPE_USE_SET')
    for item in plan['types']:
        expected = type_assertions.get(item['assertionId'], {})
        rules_for_type = [r for r in registry.get('types', []) if r['javaSyntax'] == expected.get('syntax')
                          and data['fragment']['sourceHash'] in r['applicableJavaSourceHashes']]
        if (len(rules_for_type) != 1 or item['targetMember'] != rules_for_type[0]['targetMember']
                or item['strength'] != rules_for_type[0]['strength']
                or item['evidence'] != 'MANUAL_TYPE_REVIEW_NOT_CALL_BINDING'):
            raise ValueError('TYPE_USE_REVIEW_EVIDENCE')
    return ctx, plan


def read(bundle, task, call=None, max_bytes=2000000, _wire=False):
    bundle = Path(bundle)
    _, plan = guard(bundle)
    if task != plan['task']:
        raise ValueError('OUT_OF_SCOPE_TASK')
    if call is None:
        result = {'task': task, 'snapshot': plan['cangjieSnapshot'], 'calls': plan['calls'],
                  'assertions': plan['assertions'], 'gaps': plan['gaps'], 'autoDispatch': plan['autoDispatch']}
    else:
        rows = [c for c in plan['calls'] if c['bindingId'] == call]
        if len(rows) != 1:
            raise ValueError('OUT_OF_SCOPE_CALL')
        row = rows[0]
        m = t.load(bundle / 'lookup/index/index.json')['members'][row['targetMember']]
        value = t.read(bundle, task, mid=m['id'] if m['span'] else None, file=None if m['span'] else m['file'],
                       snapshot=plan['cangjieSnapshot'])
        result = {'task': task, 'call': row, 'source': value}
    wire = t.encode_response(result)
    if len(wire) > max_bytes:
        raise ValueError('QUERY_TOO_LARGE')
    return wire if _wire else result


def verify(bundle, java, independent, expected):
    bundle = Path(bundle)
    e = t.load(expected)
    ctx, plan = guard(bundle)
    doc = t.load(bundle / 'lookup/index/index.json')
    t.check_sources(bundle / 'lookup/index', doc, independent)
    if (e['task'], e['javaSnapshot'], e['cangjieSnapshot']) != (plan['task'], plan['javaSnapshot'], doc['snapshot']):
        raise ValueError('TASK_EXPECTED_IDENTITY')
    manifest = t.load(bundle / 'material-manifest.json')
    mandatory = {'context-index.json', 'primary/fragment.md', 'primary/skeleton.md',
                 'lookup/task-plan.json', 'lookup/reviewed-apis.json', 'lookup/java-evidence.json'}
    if not mandatory <= set(manifest):
        raise ValueError('TASK_MATERIAL_MISSING')
    for rel in mandatory:
        if t.sha(t.safe(bundle, rel).read_bytes()) != manifest[rel]:
            raise ValueError('TASK_MATERIAL_HASH')
    data = task_data(java, plan['task'])
    validate_inputs(bundle, java)
    if data['assertions'] != plan['assertions']:
        raise ValueError('SOURCE_ASSERTION_CONTRACT_CHANGED')
    proof = t.load(bundle / 'lookup/java-evidence.json')['proofs']
    if len(proof) != len(plan['calls']):
        raise ValueError('TASK_CALL_PROOF_COUNT')
    for c in plan['calls']:
        if t.validate_mapping(c['mapping'], java, plan['task']) != proof[c['evidenceIndex']]:
            raise ValueError('TASK_CALL_PROOF')
        read(bundle, plan['task'], c['bindingId'])
    # Hand-reviewed requirements, not a replay of select().
    required = e['requiredCalls']
    actual = {c['bindingId']: c for c in plan['calls']}
    if len(actual) != len(plan['calls']) or set(actual) != set(required):
        raise ValueError('EXPECTED_CALL_SET')
    for bid, requirement in required.items():
        if bid not in actual or any(actual[bid].get(k) != v for k, v in requirement.items()):
            raise ValueError('MISSING_OR_WRONG_EXPECTED_CALL_USE')
    text = (bundle / 'primary/fragment.md').read_bytes().decode()
    for mid, span in e['requiredRanges'].items():
        m = doc['members'][mid]
        raw = t.safe(independent, m['file']).read_bytes()
        literal = raw[span[0]:span[1]].decode()
        if t.source(bundle / 'lookup/index', doc, mid) != literal or text.count(literal) != 1:
            raise ValueError('EXPECTED_SOURCE_DEDUP_OR_RANGE')
    if set(e.get('requiredTypeMembers', [])) != {x['targetMember'] for x in plan['types']}:
        raise ValueError('REQUIRED_TYPE_EVIDENCE')
    if e.get('dispatchRequired', True) and not plan['autoDispatch']:
        raise ValueError('REQUIRED_TASK_MAPPING_UNAVAILABLE')
    for rel, raw in render(bundle, doc, ctx, plan).items():
        if t.safe(bundle, rel).read_bytes() != raw:
            raise ValueError('TASK_PRIMARY_PRESENTATION')
    return dict(status='PASS_TASK_MATERIAL', task=plan['task'], calls=len(actual))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('select')
    for name in ('java', 'task', 'index', 'registry', 'extraction', 'output'):
        a.add_argument('--' + name, required=True)
    a = sub.add_parser('read')
    for name in ('bundle', 'task'):
        a.add_argument('--' + name, required=True)
    a.add_argument('--call')
    a.add_argument('--max-bytes', type=int, default=2000000)
    a = sub.add_parser('verify')
    for name in ('bundle', 'java', 'source', 'expected'):
        a.add_argument('--' + name, required=True)
    a = p.parse_args()
    try:
        if a.command == 'select':
            result = select(a.java, a.task, a.index, a.registry, a.extraction, a.output)
        elif a.command == 'read':
            wire = read(a.bundle, a.task, a.call, a.max_bytes, True)
            __import__('sys').stdout.buffer.write(wire)
            return 0
        else:
            result = verify(a.bundle, a.java, a.source, a.expected)
        wire = t.encode_response(result)
        if a.command == 'read' and len(wire) > a.max_bytes:
            raise ValueError('QUERY_TOO_LARGE')
        __import__('sys').stdout.buffer.write(wire)
        return 0 if result.get('autoDispatch', True) else 2
    except Exception as exc:
        print(json.dumps(dict(status='BLOCKED', error=str(exc))))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
