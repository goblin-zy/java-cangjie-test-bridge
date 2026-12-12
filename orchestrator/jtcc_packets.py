"""JTCC branch of the actual Batch slicer: complete inline closures with explicit byte limits."""
import json
import hashlib
from pathlib import Path
import uuid
from common import RunLayout, read_json, write_json, write_text
from jtcc_adapter import bind_target_slots, context_paths, digest, file_hash, material, safe, invoke, SCRIPTS

BEGIN = '<!-- JTCC_ENVELOPE_BEGIN -->\n```json\n'
END = '\n```\n<!-- JTCC_ENVELOPE_END -->'


def decode_packet(text):
    from reading_view import decode
    return decode(text)


def pack(run_dir, task, c03, rules_file, state, prompt_file, signatures, rules, extra=None):
    layout, provider_state, release, integration = context_paths(run_dir)
    binding = bind_target_slots(run_dir)
    config = task.get('batching', {})
    maximum, max_lines = int(config.get('max_methods', 12)), int(config.get('max_lines', 250))
    limit = int(config.get('max_packet_bytes', 10000))
    policy = config.get('oversize_policy', 'allow_complete')
    profile = config.get('agent_material_profile', 'r04')
    from reading_view import render, PROFILES, POLICY, throws_only
    if profile not in PROFILES:
        raise ValueError('JTCC_READING_PROFILE')
    if min(maximum, max_lines, limit) <= 0 or policy not in {'allow_complete', 'block'}:
        raise ValueError('JTCC_BATCH_CONFIG')
    prompt = Path(prompt_file).read_text('utf-8').strip()
    native = {f['fileId']: f for f in read_json(release / 'delivery-index.json')['files']}
    members = {m['id']: m for m in read_json(layout.java_skeleton_dir / 'members.json')['members']}
    catalogs = {}
    for f in native.values():
        bundle = safe(release, f['bundlePath'])
        manifest = read_json(bundle / 'manifest.json')
        if manifest['contentId'] != digest({k: v for k, v in manifest.items() if k != 'contentId'}):
            raise ValueError('JTCC_NATIVE_MANIFEST_ID')
        catalogs[f['fileId']] = (f, bundle, manifest)

    by_target = {}
    finished = []
    for row in binding['slots']:
        status = state.data['slots'].get(row['slot_id'], {}).get('status')
        if status in {'translated', 'pass_verified'}:
            result = read_json(layout.fragment_dir / ('results/' + row['slot_id'] + '.json'))
            context = result.get('jtcc_context', {})
            if context.get('bindingContentId') != binding['contentId']:
                raise ValueError('JTCC_TRANSLATED_SLOT_CACHE_NOT_BOUND')
            old_packet = safe(layout.fragment_dir, context['packetRelativePath'])
            if file_hash(old_packet) != context['packetSha256']:
                raise ValueError('JTCC_TRANSLATED_PACKET_CACHE_CORRUPT')
            if (result.get('code') is None or result.get('slot_id') != row['slot_id']
                    or result.get('source_member_id') != row['source_member_id'] or result.get('target_file') != row['target_file']):
                raise ValueError('JTCC_TRANSLATED_RESULT_INVALID')
            if context.get('resultCodeSha256') != digest(result['code']):
                raise ValueError('JTCC_TRANSLATED_RESULT_CORRUPT')
            if not str(members[row['source_member_id']]['role']).startswith('test'):
                finished.append({'source_member_id': row['source_member_id'], 'target_file': row['target_file'],
                                 'target_signature': row['target_signature'], 'code': result['code']})
            continue
        if status in {'deferred', 'blocked', 'target_behavior_diff'}:
            raise ValueError('JTCC_PRIOR_SLOT_STATE_REQUIRES_EXPLICIT_RESOLUTION:' + row['slot_id'])
        by_target.setdefault(row['target_file'], []).append(row)

    def assemble_payload(target_file, rows, bid, kind):
        blocks, key_to_block, slot_rows = [], {}, []
        original_bytes, duplicates = 0, 0
        all_java = []
        for row in rows:
            for query in (extra or {}).get(row['slot_id'], []):
                if query.get('id') != 'QUERY_UNSUPPORTED' or set(query) != {'id', 'query', 'detail'}:
                    raise ValueError('JTCC_SUPPLEMENTARY_QUERY_NOT_VERIFIED')
            f, bundle, manifest = catalogs[row['fileId']]
            refs = []
            for fid in row['fragmentIds']:
                for rel in f['fragmentTasks'][fid]['required']:
                    item = material(bundle, rel, manifest['artifacts'][rel])
                    typ = ('source-fragment' if rel == 'expanded/fragments/' + fid + '/source.java' else
                           'business-source-fallback' if rel.endswith('.java') else
                           'required-detail' if rel.endswith('.required.md') else 'semantic-delta')
                    original_bytes += item['bytes']
                    key = (manifest['contentId'], typ, item['sha256'], item['content'])
                    if key not in key_to_block:
                        block_id = 'M' + str(len(blocks) + 1)
                        key_to_block[key] = block_id
                        blocks.append({'blockId': block_id, 'type': typ, 'nativeContentId': manifest['contentId'],
                                       'sha256': item['sha256'], 'bytes': item['bytes'], 'content': item['content']})
                    else:
                        duplicates += 1
                    refs.append({'fragmentId': fid, 'path': rel, 'sha256': item['sha256'], 'blockId': key_to_block[key]})
                    if typ == 'source-fragment':
                        field = 'original_body' if row['fill_slot'] == 'body' else 'initializer'
                        if members[row['source_member_id']].get(field) != item['content']:
                            raise ValueError('JTCC_EXTERNAL_SOURCE_NOT_EQUIVALENT')
                        all_java.append(item['content'])
            slot_rows.append({'slot_id': row['slot_id'], 'source_member_id': row['source_member_id'],
                'target_file': row['target_file'], 'target_signature': row['target_signature'],
                'fill_slot': row['fill_slot'], 'fileId': row['fileId'], 'skeletonHash': row['skeletonHash'],
                'required': refs, 'extraContext': (extra or {}).get(row['slot_id'], [])})
        java = '\n\n'.join(all_java)
        skeleton = safe(layout.cangjie_skeleton_dir, target_file).read_bytes().decode('utf-8')
        payload = {'schemaVersion': 'jtcc-inline-batch-v1', 'batch_id': bid, 'kind': kind,
            'bindingContentId': binding['contentId'], 'target_file': target_file,
            'targetSkeleton': skeleton, 'targetSkeletonSha256': file_hash(safe(layout.cangjie_skeleton_dir, target_file)),
            'c03Signatures': signatures(java, c03), 'c03ContentId': digest(c03),
            'rules': rules(java, rules_file), 'rulesSha256': file_hash(rules_file),
            'fixedHelpers': [r for r in finished if r['target_file'] == target_file], 'slots': slot_rows, 'materials': blocks,
            'executionStatus': 'NOT_EXECUTED', 'mappingOrigin': binding['origin']}
        if profile == 'task':
            projections = []
            for block in blocks:
                owners = [(catalogs[s['fileId']][1], r['fragmentId']) for s in slot_rows for r in s['required'] if r['blockId'] == block['blockId']]
                if (block['type'] == 'semantic-delta' and block['content'].count(POLICY) == 1
                        and all(throws_only(b, fid) for b, fid in owners)):
                    block['content'] = block['content'].replace(POLICY, '')
                    projections.append({'blockId': block['blockId'], 'fragmentIds': sorted({fid for _, fid in owners}),
                                        'rule': 'THROWS_ONLY_IRRELEVANT_INTEGER_NULL'})
            payload['_policyProjections'] = projections
        text = render(payload, profile, '# Batch Translation Packet: ' + bid + '\n\n' + prompt + '\n\n')
        return text, {'rawRequiredBytes': original_bytes, 'uniqueRequiredBytes': sum(b['bytes'] for b in blocks),
                      'duplicateBlocks': duplicates, 'uniqueBlocks': len(blocks), 'slots': slot_rows}

    planned = []
    def split(target_file, rows, kind):
        bid = 'B' + str(len(planned) + 1).zfill(3)
        text, accounting = assemble_payload(target_file, rows, bid, kind)
        if len(text.encode('utf-8')) > limit and len(rows) > 1:
            middle = len(rows) // 2
            split(target_file, rows[:middle], kind)
            split(target_file, rows[middle:], kind)
        else:
            planned.append((target_file, rows, bid, kind, text, accounting))
    for target_file, rows in sorted(by_target.items()):
        infra = [r for r in rows if not str(members[r['source_member_id']]['role']).startswith('test')]
        tests = [r for r in rows if str(members[r['source_member_id']]['role']).startswith('test')]
        for kind, group in [('infra', infra), ('test', tests)]:
            chunk, lines = [], 0
            for row in group:
                sm = members[row['source_member_id']]
                count = max(1, len((sm.get('original_body') or sm.get('initializer') or '').splitlines()))
                if chunk and (len(chunk) >= maximum or lines + count > max_lines):
                    split(target_file, chunk, kind)
                    chunk, lines = [], 0
                if count > max_lines:
                    raise ValueError('JTCC_SINGLE_MEMBER_EXCEEDS_LINE_LIMIT:' + row['slot_id'])
                chunk.append(row)
                lines += count
            if chunk:
                split(target_file, chunk, kind)
    oversize = [{'batch_id': bid, 'slot_ids': [r['slot_id'] for r in rows], 'packet_bytes': len(text.encode('utf-8'))}
                for _, rows, bid, _, text, _ in planned if len(text.encode('utf-8')) > limit]
    if oversize and policy == 'block':
        write_json(layout.fragment_dir / 'batch_manifest.json', [])
        write_json(layout.fragment_dir / 'packet-preparation-report.json', {'status': 'BLOCKED_BUDGET', 'limitBytes': limit, 'oversize': oversize})
        raise ValueError('JTCC_BLOCKED_BUDGET')
    generation = 'batches/jtcc-' + uuid.uuid4().hex[:12]
    manifest, infra_ids = [], {}
    for target, rows, bid, kind, text, accounting in planned:
        packet = layout.fragment_dir / generation / (bid + '_packet.md')
        response = layout.fragment_dir / 'responses' / (bid + '_' + digest(text)[:12] + '_response.json')
        write_text(packet, text)
        dependencies = list(infra_ids.get(target, []))
        if kind == 'infra':
            infra_ids.setdefault(target, []).append(bid)
        record = {'batch_id': bid, 'kind': kind, 'target_file': target, 'slot_ids': [r['slot_id'] for r in rows],
            'packet': str(packet), 'packet_bytes': len(text.encode('utf-8')), 'packet_sha256': file_hash(packet),
            'response': str(response), 'depends_on': dependencies, 'bindingContentId': binding['contentId'],
            'budgetStatus': 'OVERSIZE_REQUIRED' if len(text.encode('utf-8')) > limit else 'MET',
            'limitBytes': limit, 'packetRelativePath': packet.relative_to(layout.fragment_dir).as_posix(), **accounting}
        record['agentMaterialProfile'] = profile
        manifest.append(record)
    if manifest:
        costs_path = layout.fragment_dir / generation / 'local-costs.json'
        runtime = provider_state['runtimeProfile']
        argv = [runtime['python_bin'], SCRIPTS / 'measure_packet_cost.py', '--output', costs_path]
        for batch in manifest:
            argv += ['--packet', batch['packet']]
        invoke(run_dir, 'packet-cost-' + uuid.uuid4().hex[:8], argv, runtime, 60)
        costs = read_json(costs_path)
        by_path = {r['path']: r for r in costs['packets']}
        for batch in manifest:
            batch.update(localTokens=by_path[batch['packet']]['localTokens'], tokenizer=costs['tokenizer'])
    coverage = verify_packets(run_dir, manifest)
    write_json(layout.fragment_dir / 'reading-coverage.json', coverage)
    write_json(layout.fragment_dir / 'batch_manifest.json', manifest)
    write_json(layout.fragment_dir / 'packet-material-map.json', {'schemaVersion': 'jtcc-packet-material-map-v1', 'batches': manifest})
    write_json(layout.fragment_dir / 'packet-preparation-report.json', {'status': 'PASS_COMPLETE_REQUIRED_CLOSURES',
        'limitBytes': limit, 'oversizePolicy': policy, 'oversize': oversize, 'batches': len(manifest), 'modelUsage': None})
    return manifest


def verify_packets(run_dir, manifest):
    """Rebuild required closures independently from the native delivery/read plan."""
    layout, _, release, integration = context_paths(run_dir)
    binding = bind_target_slots(run_dir)
    bound = {r['slot_id']: r for r in binding['slots']}
    native = {f['fileId']: f for f in read_json(release / 'delivery-index.json')['files']}
    from batch_slicer import relevant_c03_signatures, select_tagged_rules
    c03 = read_json(layout.preflight_dir / 'cangjie_symbols.json')
    rules_path = Path(read_json(layout.context_dir / 'jtcc/input-lock.json')['inputs']['rulesPath'])
    state = read_json(layout.state_file)
    completed = {sid for sid, info in state['slots'].items() if info.get('status') in {'translated', 'pass_verified'}}
    if completed - set(bound):
        raise ValueError('JTCC_PACKET_STALE_COMPLETED_SLOT')
    external_members = {m['id']: m for m in read_json(layout.java_skeleton_dir / 'members.json')['members']}
    expected_helpers = []
    for row in binding['slots']:
        if row['slot_id'] not in completed:
            continue
        result = read_json(layout.fragment_dir / ('results/' + row['slot_id'] + '.json'))
        provenance = result.get('jtcc_context', {})
        if (provenance.get('bindingContentId') != binding['contentId']
                or result.get('source_member_id') != row['source_member_id'] or result.get('target_file') != row['target_file']
                or provenance.get('resultCodeSha256') != digest(result.get('code'))):
            raise ValueError('JTCC_PACKET_UNVERIFIED_HELPER_CACHE')
        old = safe(layout.fragment_dir, provenance['packetRelativePath'])
        if file_hash(old) != provenance['packetSha256']:
            raise ValueError('JTCC_PACKET_CORRUPT_HELPER_PACKET')
        prior = decode_packet(old.read_bytes().decode('utf-8'))
        if (prior['bindingContentId'] != binding['contentId'] or not any(
                s['slot_id'] == row['slot_id'] and s['source_member_id'] == row['source_member_id'] for s in prior['slots'])):
            raise ValueError('JTCC_PACKET_HELPER_SOURCE_BINDING')
        if not str(external_members[row['source_member_id']]['role']).startswith('test'):
            expected_helpers.append({'source_member_id': row['source_member_id'], 'target_file': row['target_file'],
                                     'target_signature': row['target_signature'], 'code': result['code']})
    expected_slots = set(bound) - completed
    seen, batch_ids, coverage = set(), set(), []
    for batch in manifest:
        packet = Path(batch['packet'])
        if not packet.resolve().is_relative_to(layout.fragment_dir.resolve()) or file_hash(packet) != batch['packet_sha256']:
            raise ValueError('JTCC_PACKET_IDENTITY')
        raw = packet.read_bytes()
        if len(raw) != batch['packet_bytes'] or batch['batch_id'] in batch_ids or any(d not in batch_ids for d in batch['depends_on']):
            raise ValueError('JTCC_PACKET_COUNT_OR_DAG')
        batch_ids.add(batch['batch_id'])
        payload = decode_packet(raw.decode('utf-8'))
        reading = payload.pop('_readingView', {})
        projected = reading.get('policyProjections', [])
        if (len({p.get('blockId') for p in projected}) != len(projected)
                or any(p.get('blockId') not in {b['blockId'] for b in payload['materials']} for p in projected)):
            raise ValueError('JTCC_READING_POLICY_EXTRA_OR_DUPLICATE')
        if (set(payload) != {'schemaVersion', 'batch_id', 'kind', 'bindingContentId', 'target_file', 'targetSkeleton',
                'targetSkeletonSha256', 'c03Signatures', 'c03ContentId', 'rules', 'rulesSha256', 'fixedHelpers',
                'slots', 'materials', 'executionStatus', 'mappingOrigin'}
                or payload['schemaVersion'] != 'jtcc-inline-batch-v1' or payload['executionStatus'] != 'NOT_EXECUTED'
                or payload['batch_id'] != batch['batch_id'] or payload['kind'] != batch['kind']
                or payload['mappingOrigin'] != binding['origin']):
            raise ValueError('JTCC_PACKET_SCHEMA_OR_EXECUTION_CLAIM')
        if payload['bindingContentId'] != binding['contentId'] or payload['target_file'] != batch['target_file']:
            raise ValueError('JTCC_PACKET_BINDING')
        if payload['fixedHelpers'] != [r for r in expected_helpers if r['target_file'] == batch['target_file']]:
            raise ValueError('JTCC_PACKET_FIXED_HELPER_COVERAGE')
        skeleton = safe(layout.cangjie_skeleton_dir, payload['target_file'])
        if payload['targetSkeleton'] != skeleton.read_bytes().decode('utf-8') or payload['targetSkeletonSha256'] != file_hash(skeleton):
            raise ValueError('JTCC_PACKET_TARGET_SKELETON')
        blocks = {b['blockId']: b for b in payload['materials']}
        if len(blocks) != len(payload['materials']):
            raise ValueError('JTCC_PACKET_DUPLICATE_BLOCK_ID')
        used = set()
        original_java = []
        if batch['slot_ids'] != [s['slot_id'] for s in payload['slots']]:
            raise ValueError('JTCC_PACKET_SLOT_SET')
        for slot in payload['slots']:
            if set(slot) != {'slot_id', 'source_member_id', 'target_file', 'target_signature', 'fill_slot',
                             'fileId', 'skeletonHash', 'required', 'extraContext'}:
                raise ValueError('JTCC_PACKET_SLOT_SCHEMA')
            if any(q.get('id') != 'QUERY_UNSUPPORTED' or set(q) != {'id', 'query', 'detail'} for q in slot['extraContext']):
                raise ValueError('JTCC_PACKET_UNVERIFIED_QUERY')
            sid = slot['slot_id']
            if sid in seen or sid not in bound:
                raise ValueError('JTCC_PACKET_SLOT_DUPLICATE_OR_UNKNOWN')
            seen.add(sid)
            row = bound[sid]
            if any(slot[k] != row[k] for k in ('source_member_id', 'target_file', 'target_signature', 'fill_slot', 'fileId', 'skeletonHash')):
                raise ValueError('JTCC_PACKET_SLOT_IDENTITY')
            f = native[row['fileId']]
            bundle = safe(release, f['bundlePath'])
            native_manifest = read_json(bundle / 'manifest.json')
            expected = [(fid, p) for fid in row['fragmentIds'] for p in f['fragmentTasks'][fid]['required']]
            if expected != [(r['fragmentId'], r['path']) for r in slot['required']]:
                raise ValueError('JTCC_PACKET_REQUIRED_COVERAGE')
            for reference in slot['required']:
                rel = reference['path']
                block = blocks[reference['blockId']]
                expected_type = ('source-fragment' if rel == 'expanded/fragments/' + reference['fragmentId'] + '/source.java'
                    else 'business-source-fallback' if rel.endswith('.java') else 'required-detail' if rel.endswith('.required.md') else 'semantic-delta')
                if (block.get('type') != expected_type or set(block) != {'blockId', 'type', 'nativeContentId', 'sha256', 'bytes', 'content'}):
                    raise ValueError('JTCC_PACKET_MATERIAL_TYPE_OR_SCHEMA')
                raw_content = safe(bundle, rel).read_bytes()
                h = hashlib.sha256(raw_content).hexdigest()
                from reading_verify import verify_material
                fragment_ids = [r['fragmentId'] for s in payload['slots'] for r in s['required'] if r['blockId'] == reference['blockId']]
                row_coverage = verify_material(block, raw_content, bundle, fragment_ids, reading)
                coverage.append({'batch_id': batch['batch_id'], 'slot_id': sid, 'fragmentId': reference['fragmentId'],
                                 'path': rel, 'type': expected_type, 'sha256': h, **row_coverage})
                if (block['sha256'] != h
                        or reference['sha256'] != h or native_manifest['artifacts'][rel] != h
                        or block['nativeContentId'] != native_manifest['contentId'] or block['bytes'] != len(raw_content)):
                    raise ValueError('JTCC_PACKET_REQUIRED_CONTENT')
                used.add(reference['blockId'])
                if rel == 'expanded/fragments/' + reference['fragmentId'] + '/source.java':
                    original_java.append(raw_content.decode('utf-8'))
        if used != set(blocks):
            raise ValueError('JTCC_PACKET_UNUSED_OR_MISSING_MATERIAL')
        java = '\n\n'.join(original_java)
        if (payload['c03ContentId'] != digest(c03) or payload['c03Signatures'] != relevant_c03_signatures(java, c03)
                or payload['rulesSha256'] != file_hash(rules_path) or payload['rules'] != select_tagged_rules(java, rules_path)):
            raise ValueError('JTCC_PACKET_C03_OR_RULES')
    if seen != expected_slots:
        raise ValueError('JTCC_PACKET_BATCH_SCOPE_MISSING_OR_EXTRA')
    return {'status': 'PASS_INDEPENDENT_REQUIRED_CLOSURE' if seen else 'NO_PENDING_FRAGMENT_SLOTS',
            'batches': len(manifest), 'slots': len(seen), 'blockedMembers': len(binding['blocked']), 'coverage': coverage}
