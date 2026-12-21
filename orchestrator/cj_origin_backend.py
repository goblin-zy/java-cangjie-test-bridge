"""SDK AST transport and replay, including unexpanded standard assert arguments."""
import dataclasses
from pathlib import Path
import subprocess
import tempfile
from cj_context import tool as t
from cj_context.decoder import decode_dump, DumpNode, token_value, spelling

BRIDGE = Path(__file__).with_name('cj_origin_bridge.cj')


def tree(value):
    return DumpNode(value['kind'], value['field_name'], value['attributes'], [tree(c) for c in value['children']])


def decode(raw, dump, sdk='1.2.0'):
    dump = dump.replace('\r\n', '\n')
    program, records = dump.split('CJA_FUNCTIONS\n', 1)
    root = decode_dump(program.split('CJA_PROGRAM\n', 1)[1])
    macros = [line.split('|')[1] for line in records.splitlines() if line.startswith('CJA_DECL_MACRO|')]
    functions = []
    for block in records.split('CJA_FUNCTION|')[1:]:
        header, body = block.split('\n', 1)
        owner, name = header.split('|')
        rows = []
        for record in body.split('CJA_NODE|')[1:]:
            header, content = record.split('\n', 1)
            ordinal, kind = header.split('|', 1)
            tokens, ast = content.split('CJA_AST\n', 1)
            ast = ast.split('CJA_END_NODE', 1)[0]
            positions = []
            lexemes = []
            for row in tokens.splitlines():
                if not row.startswith('CJA_TOKEN|'):
                    raise ValueError('BAD_ORIGIN_TOKEN_RECORD')
                _, line, column, tk, value = row.split('|', 4)
                literal = bytes(int(b) for b in value.split(',') if b)
                if int(line) and literal.strip():
                    position = t.offset(raw, int(line), int(column))
                    lexemes.append((position, tk, literal.decode('utf-8')))
                    positions.append((position, literal))
            span = None
            if positions:
                a, b = min(positions), max(positions)
                if raw[a[0]:].startswith(a[1]) and raw[b[0]:].startswith(b[1]):
                    span = {'start': a[0], 'end': b[0] + len(b[1])}
            node = decode_dump(ast).children[0]
            # Replay checks raw source tokens, not just the cache's sourceHash.
            # Synthetic outer assertion-call tokens are excluded deliberately.
            original = sorted(lexemes)
            for position, tk, value in original:
                literal = value.encode()
                valid = raw[position:].startswith(literal)
                if tk == 'STRING_LITERAL':
                    valid = raw[position:].startswith(b'"' + literal + b'"')
                    if '\\' in value:
                        valid = True  # unsupported escapes remain UNKNOWN downstream
                if not valid:
                    raise ValueError('AST_TOKEN_SOURCE_MISMATCH')
            semantic_nodes = [a.first('expr') for a in node.children_named('arguments')] if kind.startswith('MACRO:') else [node]
            available = iter((tk, value) for _, tk, value in original)
            for subtree in semantic_nodes:
                for token in subtree.tokens():
                    wanted = (token.attributes.get('kind'), token_value(token))
                    if not any(item == wanted for item in available):
                        raise ValueError('AST_SEMANTIC_TOKEN_ORDER_MISMATCH')
            rows.append(dict(ordinal=int(ordinal), kind=kind, span=span, ast=dataclasses.asdict(node)))
        functions.append(dict(owner=owner.strip('.'), name=name, nodes=rows))
    imports = []
    for node in root.children_named('importLists'):
        imports.append('.'.join(token_value(c) for c in node.children_named('prefixPath')) + '.' + token_value(node.first('identifier')))
    return dict(schema='cj-origin-ast-v1', sdk=sdk, sourceHash=t.sha(raw), bridgeHash=t.sha(BRIDGE.read_bytes()),
                package=spelling(root.first('packageHeader')).removeprefix('package ').strip(),
                imports=imports, declarationMacros=macros, functions=functions, rawDump=dump)


def extract(source, cjc, ast=None):
    raw = Path(source).read_bytes()
    if ast:
        envelope = t.load(ast)
        if (envelope.get('schema') != 'cj-origin-ast-v1' or envelope['sourceHash'] != t.sha(raw)
                or envelope['bridgeHash'] != t.sha(BRIDGE.read_bytes()) or '1.2.0' not in envelope['sdk']):
            raise ValueError('STALE_OR_UNSUPPORTED_ORIGIN_AST')
        # Ignore precomputed node tables; decode canonical raw SDK evidence again.
        return decode(raw, envelope['rawDump'], envelope['sdk'])
    if not cjc:
        raise ValueError('CANGJIE_COMPILER_OR_REPLAY_AST_REQUIRED')
    version = t.run([cjc, '--version']).decode()
    if '1.2.0' not in version:
        raise ValueError('UNVERIFIED_ORIGIN_SDK')
    with tempfile.TemporaryDirectory(prefix='cjorigin-') as work:
        work = Path(work)
        if not str(work).isascii():
            raise ValueError('ASCII_TEMP_REQUIRED')
        path = work / 'input.cj'
        path.write_bytes(raw)
        bridge = work / 'bridge.cj'
        bridge.write_bytes(BRIDGE.read_bytes())
        exe = work / 'bridge.exe'
        t.run([cjc, bridge, '-o', exe])
        dump = t.run([exe, path]).decode('utf-8')
    return decode(raw, dump, version)
