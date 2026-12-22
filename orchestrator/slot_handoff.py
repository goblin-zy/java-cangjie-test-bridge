"""Reuse the existing skeleton checker's declaration and slot-boundary checks."""
import importlib.util
import sys
from pathlib import Path
from cj_context import tool as t


def checker():
    name = '_jtcc_existing_skeleton_checker'
    if name not in sys.modules:
        path = Path(__file__).resolve().parents[1] / 'tools/skeleton-checker/check_skeleton.py'
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def validate(member, mapping, target):
    rows = t.load(mapping)
    if len(rows) != 1 or rows[0].get('source_member_id') != member['id']:
        raise ValueError('SLOT_MEMBER_MISMATCH')
    row = rows[0]
    if row.get('source_location') is not None and row['source_location']!=member['source_location']:
        raise ValueError('SLOT_SOURCE_RANGE_MISMATCH')
    if row.get('source_location') is not None and any(type(row['source_location'].get(k)) is not type(v) for k,v in member['source_location'].items()):raise ValueError('SLOT_SOURCE_RANGE_TYPE')
    if row.get('source_members_file') is not None and row['source_members_file']!='members.json':
        raise ValueError('SLOT_SOURCE_CATALOG_MISMATCH')
    if row.get('fill_slot') != 'body' or row.get('status') != 'mapped':
        raise ValueError('BODY_SLOT_REQUIRED')
    source = checker().TargetSource(Path(target))
    _, end = source.declaration(row)
    source.slot(row, end)
    return row


def fill(member, mapping, skeleton, fragment, output):
    row = validate(member, mapping, skeleton)
    code = Path(skeleton).read_bytes().decode('utf-8')
    start, end = checker().region(code, row['slot_id'])
    begin, stop = checker().markers(row['slot_id'])
    body = Path(fragment).read_bytes().decode('utf-8')
    code = code[:start + len(begin)] + '\n' + body + '\n' + code[end - len(stop):]
    output = Path(output)
    if output.exists():
        raise ValueError('NEW_FILLED_SOURCE_REQUIRED')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(code.encode('utf-8'))
    return {'targetClass': row.get('target_class'), 'targetMember': row['target_member'],
            'slot': row['slot_id'], 'sourceHash': t.sha(output.read_bytes())}
