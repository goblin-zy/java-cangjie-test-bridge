"""Bounded AST-based assertion lineage. Does not prove runtime equivalence.

Supports single-assignment locals, aliases, reviewed calls, literal collections,
collection count, indexing, type predicates and scalar constants. Everything else
is explicit UNKNOWN. Pairing is reviewed separately from automatic lineage.
"""
import argparse
import json
from pathlib import Path
from cj_context import tool as t
from cj_context.tasks import registry_data
from cj_context.java_tasks import task_data, JavaOrigins, unknown, walk_value
from cj_context.decoder import token_value, spelling
from .cj_origin_backend import extract, tree


def val(semantic, type_=None, element=None, trace=()):
    return dict(semantic=semantic, type=type_, element=element, trace=list(trace))


def integer(text):
    text = text.replace('_', '')
    try:
        return str(int(text, 0))
    except ValueError:
        return str(int(text, 10))


def has_unknown(semantic):
    return any(v.get('op') == 'unknown' for v in walk_value(semantic))


def roots(semantic):
    if not isinstance(semantic, dict):
        return []
    if semantic.get('op') == 'api' and semantic.get('receiver') is None:
        return [semantic]
    result = []
    for value in semantic.values():
        if isinstance(value, dict):
            result += roots(value)
        elif isinstance(value, list):
            for item in value:
                result += roots(item)
    return result


def path_shape(semantic):
    if isinstance(semantic, dict):
        return {k: ('ROOT_ARGUMENTS' if k == 'args' and semantic.get('op') == 'api'
                     and semantic.get('receiver') is None else path_shape(v)) for k, v in semantic.items()}
    if isinstance(semantic, list):
        return [path_shape(v) for v in semantic]
    return semantic


class TargetOrigins:
    def __init__(self, registry, doc):
        self.registry, self.doc = registry, doc
        self.env, self.assignments, self.assertions = {}, {}, []
        self.diagnostics, self.calls, self.current = [], [], None
        self.counter = 0

    def node_value(self, node, path=()):
        location = dict(statement=self.current['ordinal'], nodePath=list(path), span=self.current['span'])
        self.counter += 1
        if node is None:
            return val(unknown('MISSING_EXPRESSION'), trace=[location])
        kind = node.kind
        child = lambda name: self.node_value(node.first(name), (*path, name))
        if kind == 'RefExpr':
            name = token_value(node.first('identifier'))
            if name in self.env:
                result = dict(self.env[name]); result['trace'] = [*result['trace'], dict(location, local=name)]
                return result
            return val(unknown('UNASSIGNED_OR_NONLOCAL:' + name), trace=[location])
        if kind == 'LitConstExpr':
            token = node.first('literal')
            value, tk = token_value(token), token.attributes.get('kind')
            if tk == 'INTEGER_LITERAL':
                return val(dict(op='literal', literalKind='INTEGER', value=integer(value)), trace=[location])
            if tk == 'STRING_LITERAL' and '\\' not in value:
                return val(dict(op='literal', literalKind='STRING', value=value), trace=[location])
            if tk in ('TRUE', 'FALSE', 'BOOL_LITERAL'):
                return val(dict(op='literal', literalKind='BOOLEAN', value=value == 'true'), trace=[location])
            return val(unknown('UNSUPPORTED_LITERAL:' + str(tk)), trace=[location])
        if kind == 'TypeConvExpr':
            name = spelling(node.first('targetType'))
            result = child('expr')
            if name in self.registry['cangjieOperations']['numericCasts'] and result['semantic'].get('literalKind') == 'INTEGER':
                number = int(result['semantic']['value'])
                bits = {'Int32': 32, 'Int64': 64}.get(name)
                if bits and -(2 ** (bits - 1)) <= number < 2 ** (bits - 1):
                    return result
            return val(unknown('UNPROVED_NUMERIC_CONVERSION'), trace=[location, *result['trace']])
        if kind in ('ParenExpr',):
            return child('expr')
        if kind == 'ArrayLiteral':
            elements = [self.node_value(c, (*path, i)) for i, c in enumerate(node.children_named('elements'))]
            return val(dict(op='collection', elements=[v['semantic'] for v in elements]),
                       type_='std.collection.ArrayList', trace=[location, *[s for v in elements for s in v['trace']]])
        if kind == 'MemberAccess':
            base = child('baseExpr')
            field = token_value(node.first('field'))
            if base['type'] == 'std.collection.ArrayList' and field in self.registry['cangjieOperations']['countProperties']:
                return val(dict(op='count', receiver=base['semantic'], args=[]), trace=[*base['trace'], location])
            return val(unknown('UNSUPPORTED_MEMBER_ACCESS:' + field), trace=[*base['trace'], location])
        if kind == 'SubscriptExpr':
            base = child('baseExpr')
            indices = [self.node_value(c, (*path, 'index', i)) for i, c in enumerate(node.children_named('indexList'))]
            if base['type'] == 'std.collection.ArrayList' and len(indices) == 1:
                return val(dict(op='first', receiver=base['semantic'], args=[indices[0]['semantic']]),
                           type_=base['element'], trace=[*base['trace'], location])
            return val(unknown('UNSUPPORTED_INDEX_RECEIVER'), trace=[location, *base['trace']])
        if kind == 'IsExpr':
            base = child('expr')
            shifted = node.first('shiftType')
            name = token_value(shifted.first('identifier')) if shifted else ''
            return val(dict(op='typeTest', receiver=base['semantic'], typeName=name,
                            typeSyntax=spelling(shifted)), trace=[*base['trace'], location])
        if kind == 'CallExpr':
            callee = node.first('callFunc')
            arguments = node.children_named('arguments')
            if any(a.first('identifier') for a in arguments):
                return val(unknown('NAMED_ARGUMENTS_NOT_SUPPORTED'), trace=[location])
            args = [self.node_value(a.first('expr'), (*path, 'argument', i)) for i, a in enumerate(arguments)]
            name = token_value(callee.first('identifier') or callee.first('field')) if callee else ''
            if callee and callee.kind == 'RefExpr' and name not in self.env and name in self.registry['cangjieOperations']['collectionConstructors']:
                if not args:
                    return val(dict(op='collection', elements=[]), type_='std.collection.ArrayList', trace=[location])
                if len(args) == 1 and args[0]['semantic'].get('op') == 'collection':
                    return args[0]
                return val(unknown('NONLITERAL_COLLECTION_CONSTRUCTION'), trace=[location])
            receiver = None
            static_owner = None
            if callee and callee.kind == 'MemberAccess':
                base_node = callee.first('baseExpr')
                simple = token_value(base_node.first('identifier')) if base_node else ''
                if base_node and base_node.kind == 'RefExpr' and simple not in self.env:
                    static_owner = simple
                else:
                    receiver = self.node_value(base_node, (*path, 'receiver'))
            candidates = []
            for rule in self.registry['apis']:
                member = self.doc['members'][rule['targetMember']]
                if name != member['name'] or len(args) != len(rule['argumentOrder']):
                    continue
                if rule['callMode'] == 'static' and static_owner == member['owner'].split('.')[-1]:
                    candidates.append(rule)
                elif rule['callMode'] == 'instance' and receiver and receiver['type'] == member['owner']:
                    candidates.append(rule)
            if len(candidates) != 1:
                return val(unknown('UNKNOWN_OR_AMBIGUOUS_CALL:' + name), trace=[location, *[s for a in args for s in a['trace']]])
            rule = candidates[0]
            declaration = self.doc['members'][rule['targetMember']]
            overloads = [m for m in self.doc['members'].values() if m['kind'] == 'FuncDecl'
                         and m['owner'] == declaration['owner'] and m['name'] == declaration['name']
                         and len(m.get('parameters', [])) == len(args)]
            if len(overloads) != 1:
                return val(unknown('OVERLOAD_REQUIRES_TYPE_RESOLUTION'), trace=[location])
            ordered = [None] * len(args)
            for target_pos, source_pos in enumerate(rule['argumentOrder']):
                ordered[source_pos] = args[target_pos]['semantic']
            semantic = dict(op='api', api=rule['javaElementKey'], receiver=receiver['semantic'] if receiver else None, args=ordered)
            event = dict(instance='C' + str(len(self.calls)), api=rule['javaElementKey'], semantic=semantic, location=location,
                         evidence='REVIEWED_SYNTAX_RULE_MATCH_NOT_COMPILER_BINDING')
            self.calls.append(event)
            adaptation = rule['returnAdaptation']
            return val(semantic, type_=adaptation['type'], element=adaptation.get('elementType'),
                       trace=[*(receiver['trace'] if receiver else []), *[s for a in args for s in a['trace']], dict(location, call=event['instance'])])
        return val(unknown('UNSUPPORTED_AST:' + kind), trace=[location])

    def run(self, envelope, member):
        matches = [f for f in envelope['functions'] if f['owner'] + '.' + f['name'] == member]
        if len(matches) != 1:
            raise ValueError('UNIQUE_TARGET_TEST_REQUIRED')
        if not set(self.registry['cangjieOperations']['requiredImports']) <= set(envelope['imports']):
            self.diagnostics.append(dict(code='MACRO_OR_COLLECTION_IMPORT_NOT_REVIEWED'))
        allowed = set(self.registry['cangjieOperations'].get('allowedImports',
                      [*self.registry['cangjieOperations']['requiredImports'], 'std.unittest.*']))
        if set(envelope['imports']) - allowed:
            self.diagnostics.append(dict(code='ADDITIONAL_IMPORT_BINDING_UNKNOWN'))
        packages = {r['targetOwner'].rsplit('.', 1)[0] for r in self.registry['apis']}
        if envelope['package'] not in packages:
            self.diagnostics.append(dict(code='TARGET_NAMESPACE_NOT_REVIEWED'))
        if set(envelope['declarationMacros']) - {'Test', 'TestCase'}:
            self.diagnostics.append(dict(code='UNKNOWN_DECLARATION_MACRO'))
        for record in matches[0]['nodes']:
            self.current = record
            node = tree(record['ast'])
            if record['kind'].startswith('MACRO:'):
                macro = record['kind'].split(':', 1)[1]
                if macro not in self.registry['cangjieOperations']['assertMacros']:
                    self.diagnostics.append(dict(code='UNKNOWN_MACRO', ordinal=record['ordinal']))
                    continue
                args = [self.node_value(a.first('expr'), ('assertionArgument', i))
                        for i, a in enumerate(node.children_named('arguments'))]
                self.assertions.append(dict(index=len(self.assertions), location=dict(statement=record['ordinal'], span=record['span']),
                                            arguments=args, macro=macro))
            elif node.kind == 'VarDecl':
                name = token_value(node.first('identifier'))
                if not name or self.assignments.get(name, 0):
                    self.env[name] = val(unknown('REASSIGNED_LOCAL'))
                else:
                    self.env[name] = self.node_value(node.first('expr'))
                self.assignments[name] = self.assignments.get(name, 0) + (1 if node.first('expr') else 0)
            elif node.kind == 'AssignExpr' and node.first('leftExpr') and node.first('leftExpr').kind == 'RefExpr':
                name = token_value(node.first('leftExpr').first('identifier'))
                if token_value(node.first('assign')) != '=' or self.assignments.get(name, 0):
                    self.env[name] = val(unknown('REASSIGNED_LOCAL'))
                else:
                    self.env[name] = self.node_value(node.first('rightExpr'))
                self.assignments[name] = self.assignments.get(name, 0) + 1
            else:
                self.diagnostics.append(dict(code='UNSUPPORTED_STATEMENT', kind=node.kind, ordinal=record['ordinal']))
                self.env = {name: val(unknown('CONTROL_OR_EFFECT_BOUNDARY')) for name in self.env}
        return self


def compare_origin(expected, actual):
    if has_unknown(expected) or has_unknown(actual):
        return 'UNKNOWN', 'UNKNOWN'
    if expected.get('op') == 'api' or roots(expected):
        if actual.get('op') in ('literal', 'collection'):
            return 'LOST_DEPENDENCY', 'NOT_APPLICABLE'
    if path_shape(expected) != path_shape(actual):
        return 'OBSERVATION_PATH_MISMATCH', 'NOT_APPLICABLE'
    left, right = roots(expected), roots(actual)
    if len(left) != 1 or len(right) != 1:
        return 'UNKNOWN', 'UNKNOWN_BUSINESS_ROOT'
    if left[0]['api'] != right[0]['api']:
        return 'BUSINESS_SOURCE_MISMATCH', 'NOT_APPLICABLE'
    before, after = left[0]['args'], right[0]['args']
    if before == after:
        return 'PRESERVED', 'MATCHED_VALUES_IDENTITY_UNPROVED'
    encode = lambda v: json.dumps(v, sort_keys=True)
    if sorted(map(encode, before)) == sorted(map(encode, after)):
        return 'PRESERVED', 'ARGUMENT_ORDER_MISMATCH'
    return 'PRESERVED', 'ARGUMENT_VALUE_MISMATCH'


def audit(java, task, index, registry_path, source, target_member, pairs, cjc=None, ast=None):
    doc = t.load(Path(index) / 'index.json')
    t.check_sources(index, doc)
    registry = registry_data(registry_path, doc)
    data = task_data(java, task)
    graph = JavaOrigins(data, registry)
    envelope = extract(source, cjc, ast)
    target = TargetOrigins(registry, doc).run(envelope, target_member)
    pair_doc = t.load(pairs)
    if pair_doc.get('pairing') != 'MANUAL_REVIEWED' or pair_doc['task'] != task:
        raise ValueError('REVIEWED_ASSERTION_PAIRING_REQUIRED')
    pairs = pair_doc['pairs']
    java_asserts = {a['assertionId']: a for a in data['assertions']}
    if (len(pairs) != len(java_asserts) or {p['javaAssertionId'] for p in pairs} != set(java_asserts)
            or sorted(p['targetAssertionIndex'] for p in pairs) != list(range(len(target.assertions)))):
        return dict(status='REVIEW_REQUIRED', reason='ASSERTION_PAIRING_NOT_ONE_TO_ONE', sourceHash=envelope['sourceHash'],
                    javaCount=len(java_asserts), targetCount=len(target.assertions)), envelope
    results = []
    for pair in pairs:
        original = java_asserts[pair['javaAssertionId']]
        translated = target.assertions[pair['targetAssertionIndex']]
        args = translated['arguments']
        expected_source = graph.value(original['actualValueId'])
        expected_constant = graph.value(original['expectedValueId']) if original.get('expectedValueId') else None
        actual, actual_expected = None, None
        strength = 'SAME_OBSERVATION_FORM'
        if original['kind'] == 'NOT_NULL' and len(args) == 1 and args[0]['semantic'].get('op') == 'typeTest':
            condition = args[0]
            actual = dict(condition, semantic=condition['semantic']['receiver'])
            api = next((r for r in registry['apis'] if expected_source.get('api') == r['javaElementKey']), None)
            if (api and api['returnAdaptation'].get('nonOptional')
                    and condition['semantic']['typeName'] == api['returnAdaptation']['type'].split('.')[-1]):
                strength = 'TYPE_ADAPTED'
            else:
                strength = 'UNKNOWN_TYPE_ADAPTATION'
        elif original.get('observation') == 'EXACT_RUNTIME_CLASS' and len(args) == 1 and args[0]['semantic'].get('op') == 'typeTest':
            condition = args[0]
            actual = dict(condition, semantic=condition['semantic']['receiver'])
            expected_source = expected_source.get('receiver', unknown('MISSING_RUNTIME_TYPE_RECEIVER'))
            matches = [r for r in registry.get('types', []) if r['javaSyntax'] == expected_constant.get('syntax')
                       and data['fragment']['sourceHash'] in r['applicableJavaSourceHashes']]
            if len(matches) == 1:
                mapped = doc['members'][matches[0]['targetMember']]
                strength = 'PARTIAL_TYPE_COMPARISON' if condition['semantic']['typeName'] == mapped['name'] else 'TYPE_TARGET_MISMATCH'
            else:
                strength = 'UNKNOWN_TYPE_ADAPTATION'
        elif len(args) == 2:
            side = pair.get('actualArgument', 1)
            if side not in (0, 1):
                raise ValueError('ASSERTION_ROLE_INDEX')
            actual, actual_expected = args[side], args[1 - side]['semantic']
        else:
            actual = val(unknown('UNSUPPORTED_ASSERTION_FORM'))
        origin, direction = compare_origin(expected_source, actual['semantic'])
        if actual_expected is not None:
            if expected_constant is None or has_unknown(expected_constant) or has_unknown(actual_expected):
                expected_check = 'UNKNOWN'
            else:
                expected_check = 'MATCHED' if expected_constant == actual_expected else 'EXPECTED_VALUE_MISMATCH'
        else:
            expected_check = 'TYPE_OR_NULL_ADAPTATION'
        # Identical input data cannot establish which of multiple business result
        # instances a test used. Never use spelling/variable names to decide it.
        actual_roots = roots(actual['semantic'])
        source_roots = roots(expected_source)
        if len(source_roots) == 1 and len(actual_roots) == 1:
            key = json.dumps(actual_roots[0], sort_keys=True)
            matching = [c for c in target.calls if c['semantic'].get('receiver') is None
                        and json.dumps(c['semantic'], sort_keys=True) == key]
            if len(matching) != 1:
                origin = 'UNKNOWN'
                direction = 'AMBIGUOUS_BUSINESS_CALL_INSTANCE'
        result = dict(javaAssertionId=original['assertionId'], kind=original['kind'], observation=original.get('observation'),
                      targetAssertionIndex=translated['index'], targetLocation=translated['location'],
                      expectedValue=expected_constant, targetExpectedValue=actual_expected, expectedCheck=expected_check,
                      javaOrigin=expected_source, targetOrigin=actual['semantic'], targetArguments=args, sourceChain=actual['trace'],
                      javaCallPoints=[bid for bid, b in data['bindings'].items()
                                      if b.get('role') in ('METHOD_CALL', 'CONSTRUCTOR_CALL')
                                      and any(bid in data['values'][v].get('referenceEvidenceIds', [])
                                             for v in original.get('actualOriginClosureIds', []) if v in data['values'])],
                      originStatus=origin, parameterDirection=direction, assertionStrength=strength,
                      pairing='MANUAL_REVIEWED', evidence='SDK_AST_AND_FROZEN_JAVA_VALUE_GRAPH',
                      gaps=[v['reason'] for v in walk_value(actual['semantic']) if v.get('op') == 'unknown']
                           + (['GENERIC_ASSIGNABILITY_AND_EXACT_RUNTIME_TYPE_NOT_PROVED'] if strength in ('TYPE_ADAPTED', 'PARTIAL_TYPE_COMPARISON') else []))
        results.append(result)
    rejected = any(r['originStatus'] in ('LOST_DEPENDENCY', 'OBSERVATION_PATH_MISMATCH', 'BUSINESS_SOURCE_MISMATCH')
                   or r['parameterDirection'] in ('ARGUMENT_ORDER_MISMATCH', 'ARGUMENT_VALUE_MISMATCH')
                   or r['expectedCheck'] == 'EXPECTED_VALUE_MISMATCH' or r['assertionStrength'] == 'TYPE_TARGET_MISMATCH' for r in results)
    uncertain = bool(target.diagnostics) or any(r['originStatus'] == 'UNKNOWN' or r['expectedCheck'] == 'UNKNOWN'
                                               or r['assertionStrength'] == 'UNKNOWN_TYPE_ADAPTATION' for r in results)
    status = 'REJECTED' if rejected else 'UNKNOWN' if uncertain else 'PASS_ORIGIN_WITH_ADAPTATION'
    return dict(schema='jtcc-assertion-origins-v1', status=status, task=task, sourceHash=envelope['sourceHash'],
                targetMember=target_member, javaSnapshot=data['index']['snapshot'], cangjieSnapshot=doc['snapshot'],
                registryHash=t.sha(Path(registry_path).read_bytes()), assertions=results,
                targetCalls=target.calls, diagnostics=target.diagnostics,
                limits=['LINEAGE_ONLY_NOT_RUNTIME_EFFECTS_OR_EQUIVALENCE', 'TYPE_TEST_NOT_JAVA_EXACT_RUNTIME_CLASS_PROOF',
                        'COLLECTION_CONTENTS_ONLY_MUTABILITY_AND_ALIASING_NOT_PROVED',
                        'OBJECT_IDENTITY_AND_COMPLETE_BINDING_NOT_PROVED', 'PAIRING_REVIEWED_SEPARATELY']), envelope


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('java', 'task', 'index', 'registry', 'source', 'target-member', 'pairs', 'output'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--cjc')
    p.add_argument('--ast')
    a = p.parse_args()
    try:
        out = Path(a.output)
        if out.exists():
            raise ValueError('NEW_ORIGIN_REPORT_REQUIRED')
        result, envelope = audit(a.java, a.task, a.index, a.registry, a.source, a.target_member, a.pairs, a.cjc, a.ast)
        t.save(out, result)
        t.save(out.with_suffix('.ast.json'), envelope)
        __import__('sys').stdout.buffer.write(t.encode_response(result))
        return 0 if result['status'] == 'PASS_ORIGIN_WITH_ADAPTATION' else 1 if result['status'] == 'REJECTED' else 2
    except Exception as exc:
        result = dict(status='UNKNOWN', error=str(exc), targetMember=a.target_member)
        if not Path(a.output).exists():
            if Path(a.source).is_file():
                result['sourceHash'] = t.sha(Path(a.source).read_bytes())
            t.save(a.output, result)
        print(json.dumps(result)); return 2


if __name__ == '__main__':
    raise SystemExit(main())
