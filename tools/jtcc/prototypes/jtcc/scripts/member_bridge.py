"""Bind the team's javac extractor catalog to JTCC source declarations, never target slots."""
from pathlib import Path
import hashlib
import json
import jtcc as core
from release_scope import inside, relative
from source_text import SourceText
from static_context_model import StaticMaterialView


def digest_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def span(location):
    a, b = location.get('start_offset_utf16'), location.get('end_offset_utf16_exclusive')
    if not isinstance(a, int) or not isinstance(b, int) or not 0 <= a <= b:
        raise ValueError('MEMBER_EXTERNAL_RANGE_MISSING')
    return a, b


def bind_members(release, index, external_path, source_root):
    release, external_path, source_root = Path(release), Path(external_path), Path(source_root)
    external = core.read(external_path)
    if external.get('offset_unit') != 'UTF-16 code units; end offsets exclusive; line/column 1-based':
        raise ValueError('MEMBER_COORDINATE_PROTOCOL_UNSUPPORTED')
    if external.get('summary', {}).get('errors') or any(f.get('status') != 'extracted' for f in external.get('files', [])):
        raise ValueError('MEMBER_EXTRACTOR_HAS_ERRORS')
    entries = core.read(release / 'delivery-index.json')['files']
    by_path = {e['sourcePath']: e for e in entries}
    records = external.get('files', [])
    if len({f['source_file'] for f in records}) != len(records) or set(by_path) != {f['source_file'] for f in records}:
        raise ValueError('MEMBER_CATALOG_SCOPE_MISMATCH')
    file_records = {r['original_file']: r for r in records}
    if len(file_records) != len(records):
        raise ValueError('MEMBER_DUPLICATE_ORIGINAL_FILE')
    ids = [m['id'] for m in external['members']]
    if len(ids) != len(set(ids)):
        raise ValueError('MEMBER_DUPLICATE_EXTERNAL_ID')
    links, files, covered = [], [], set()
    material = StaticMaterialView(index)
    try:
        native = {}
        for path, entry in sorted(by_path.items()):
            row = next(r for r in records if r['source_file'] == path)
            source = inside(source_root, path)
            expected_hash = row['source_sha256']
            if digest_file(source) != expected_hash or digest_file(inside(external_path.parent, row['original_file'])) != expected_hash:
                raise ValueError('MEMBER_SOURCE_MISMATCH:' + path)
            skeleton = inside(external_path.parent, row['skeleton_file'])
            if digest_file(skeleton) != row['skeleton_sha256']:
                raise ValueError('MEMBER_EXTERNAL_SKELETON_HASH:' + path)
            bundle = inside(release, entry['bundlePath'])
            model = core.read(bundle / 'expanded/projection-map.json')
            indexed = material.files[model['fileId']]
            text, metadata = material.source(indexed)
            if model['path'] != path or model['sourceHash'] != expected_hash or indexed['source_hash'] != expected_hash:
                raise ValueError('MEMBER_JTCC_SOURCE_MISMATCH:' + path)
            if not metadata.get('positionTrusted') or text.decision['bomBytes']:
                # The existing extractor parses UTF-8 with BOM retained; JTCC offsets exclude BOM.
                raise ValueError('MEMBER_POSITION_OR_BOM_UNSUPPORTED:' + path)
            if text.decision['encoding'] not in {'utf-8', 'ascii', 'iso8859-1'}:
                raise ValueError('MEMBER_EXTERNAL_ENCODING_UNSUPPORTED:' + path)
            external_text = inside(external_path.parent, row['original_file']).read_bytes().decode('utf-8')
            if external_text != text.text:
                raise ValueError('MEMBER_DECODED_SOURCE_MISMATCH:' + path)
            native[path] = (model, text, bundle)
            files.append({'path': path, 'fileId': model['fileId'], 'sourceHash': expected_hash,
                          'externalSkeletonPath': row['skeleton_file'], 'externalSkeletonSha256': row['skeleton_sha256']})
        for member in external['members']:
            location = member.get('source_location', {})
            if location.get('file') not in file_records:
                raise ValueError('MEMBER_UNKNOWN_SOURCE_LOCATION')
            path = file_records[location['file']]['source_file']
            model, text, bundle = native[path]
            a, b = span(location)
            text.slice_text(a, b)  # Reject surrogate splits and invalid bounds.
            def declaration_span(m):
                if m['kind'] == 'field':
                    raw = json.loads(material.db.execute('SELECT payload FROM symbols WHERE id=?', (m['id'],)).fetchone()[0])
                    return raw.get('read_start'), raw.get('read_end')
                return m['span']['start'], m['span']['end']
            matches = [m for m in model['members'] if m['kind'] == member['kind']
                       and m['owner'] == member['owner'] and declaration_span(m) == (a, b)
                       and (m['name'] == member['name'] or member['kind'] == 'constructor')]
            if len(matches) != 1:
                raise ValueError('MEMBER_UNRESOLVED_OR_AMBIGUOUS:' + member['id'])
            match = matches[0]
            if member['kind'] == 'field' and member.get('declaration') != text.slice_text(a, b):
                raise ValueError('MEMBER_FIELD_DECLARATION_CONFLICT:' + member['id'])
            if member['kind'] != 'constructor' and match['name'] != member['name']:
                raise ValueError('MEMBER_NAME_CONFLICT:' + member['id'])
            units = [u for u in model['partition']['units'] if u['ownerSymbolId'] == match['id']]
            if len(units) > 1:
                raise ValueError('MEMBER_PARTITION_AMBIGUOUS:' + member['id'])
            if units:
                unit = units[0]
                ustart, uend = unit['span']['start'], unit['span']['end']
                if not a <= ustart <= uend <= b:
                    raise ValueError('MEMBER_PARTITION_OUTSIDE_DECLARATION')
                expected_body = text.slice_text(ustart, uend)
                if member['kind'] == 'field':
                    external_body = member.get('initializer')
                else:
                    if span(member.get('body_source_location', {})) != (ustart, uend):
                        raise ValueError('MEMBER_BODY_RANGE_CONFLICT:' + member['id'])
                    external_body = member.get('original_body')
                if external_body != expected_body or (bundle / ('expanded/fragments/' + unit['id'] + '/source.java')).read_bytes().decode('utf-8') != expected_body:
                    raise ValueError('MEMBER_BODY_SOURCE_CONFLICT:' + member['id'])
                key = (model['fileId'], unit['id'])
                if key in covered:
                    raise ValueError('MEMBER_PARTITION_REUSED')
                covered.add(key)
                fragments = [unit['id']]
            else:
                if member.get('has_body') or member.get('initializer') is not None:
                    raise ValueError('MEMBER_PARTITION_MISSING:' + member['id'])
                fragments = []
            links.append({'externalMemberId': member['id'], 'sourcePath': path, 'fileId': model['fileId'],
                          'sourceHash': model['sourceHash'], 'jtccMemberId': match['id'], 'fragmentIds': fragments,
                          'externalRole': member['role'], 'matchStatus': 'EXACT' if fragments else 'DECLARATION_ONLY',
                          'sourceSpan': {'start': a, 'end': b, 'unit': 'utf16'}, 'targetSlotId': None})
        required = {(m['fileId'], u['id']) for m, _, _ in native.values() for u in m['partition']['units']}
        if covered != required:
            raise ValueError('MEMBER_PARTITION_COVERAGE_MISMATCH:' + str(sorted(required - covered)))
    finally:
        material.close()
    doc = {'schemaVersion': 'jtcc-member-link-v1', 'sourceSnapshotId': core.read(release / 'delivery-index.json')['sourceSnapshotId'],
           'externalCatalogSha256': digest_file(external_path), 'files': files, 'links': links,
           'status': 'PASS_EXACT_SOURCE_MEMBER_LINKS', 'targetMappingStatus': 'NOT_BOUND'}
    doc['contentId'] = core.digest(doc)
    return doc


def verify_links(doc, release, index, external, source):
    if doc != bind_members(release, index, external, source):
        raise ValueError('MEMBER_LINK_REPLAY_MISMATCH')
    return {'status': 'PASS_SOURCE_MEMBER_REPLAY', 'members': len(doc['links'])}
