"""Real CLI/extractor tests. Set JTCC_TEST_ENV_PROFILE to the fixed local environment JSON."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'orchestrator'))
from common import RunLayout, StateStore, read_json, write_json
from batch_slicer import apply_skeleton_responses, pack_and_slice_batches, process_batch_responses
from jtcc_adapter import bind_target_slots, context_paths, digest, file_hash, seal_target_skeleton, tree_hash, environment_probe, lock_static_inputs
from jtcc_packets import decode_packet, verify_packets, BEGIN, END


def protocol_responses(run_dir, tasks, destination):
    """Synthetic target syntax, with actual extractor source IDs; never a translation oracle."""
    layout = RunLayout(run_dir)
    catalog = read_json(layout.java_skeleton_dir / 'members.json')
    by_original = {f['original_file']: f['source_file'] for f in catalog['files']}
    destination.mkdir(parents=True, exist_ok=False)
    slot_number = 0
    for task in tasks:
        cls = 'Protocol_' + digest(task['source_file'])[:10]
        lines = ['package jtcc_fixture', '@Test', 'class ' + cls + ' {']
        mappings = []
        for i, member in enumerate(m for m in catalog['members'] if by_original[m['source_location']['file']] == task['source_file']):
            field = member['kind'] == 'field'
            body = member.get('initializer') if field else member.get('original_body')
            name = ('field_' if field else 'method_') + str(i)
            signature = ('var ' + name + ': Int64') if field else ('init()' if member['kind'] == 'constructor' else 'func ' + name + '(): Unit')
            slot_id = None
            if body is not None:
                slot_number += 1
                slot_id = 'PROTO_' + str(slot_number).zfill(4)
                placeholder = '/* FRAGMENT_BEGIN:' + slot_id + ' */ ' + ('0' if field else '@Fail("PROTOCOL_FIXTURE")') + ' /* FRAGMENT_END:' + slot_id + ' */'
                lines.append('    ' + signature + (' = ' + placeholder if field else ' { ' + placeholder + ' }'))
            else:
                lines.append('    ' + signature + (' = 0' if field else ' {}'))
            mappings.append({'source_member_id': member['id'], 'source_members_file': '02-java-skeleton/members.json',
                'status': 'mapped' if body is not None else 'reused', 'target_file': task['target_file'],
                'target_class': cls, 'target_member': 'init' if member['kind'] == 'constructor' else name,
                'target_signature': signature, 'fill_slot': ('initializer' if field else 'body') if body is not None else None,
                'slot_id': slot_id, 'adaptation': 'PROTOCOL_FIXTURE: structural test only; not translated semantics.'})
        lines.append('}')
        write_json(destination / Path(task['response']).name, {'target_file': task['target_file'],
            'cangjie_skeleton': '\n'.join(lines) + '\n', 'member_mapping': mappings})


@unittest.skipUnless(os.environ.get('JTCC_TEST_ENV_PROFILE'), 'Fixed environment profile explicitly required')
class StaticIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = os.environ.get('JTCC_TEST_ARTIFACTS')
        if parent:
            Path(parent).mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(prefix='jtcc-static-', dir=parent))
        cls.profile = read_json(Path(os.environ['JTCC_TEST_ENV_PROFILE']))
        project = cls.root / 'java'
        source = project / 'src/test/java'
        source.mkdir(parents=True)
        texts = {
            'Basic3.java': 'public class Basic3 extends junit.framework.TestCase { public void testBasics(){assertEquals(1,1);assertNotNull("a");assertTrue(true);} }',
            'Basic4.java': 'public class Basic4 { @org.junit.Before public void before(){} @org.junit.Test public void testBasic(){org.junit.Assert.assertEquals("msg",1,1);} }',
            'Basic5.java': 'public class Basic5 { @org.junit.jupiter.api.Test void basic(){org.junit.jupiter.api.Assertions.assertEquals(1,1,"msg");} }',
            'Advanced4.java': 'public class Advanced4 { @org.junit.Ignore @org.junit.Test(expected=RuntimeException.class,timeout=1) public void ignored(){org.junit.Assert.assertTrue(true);} }',
            'Fake.java': 'class Fake { @interface Test{} @Test public void fake(){} }',
            'Support.java': 'class Support { int uninitialized; String helper(){ /*\n```java\nsource fence\n```\n*/ return "support";} }',
            'BridgeFeatures.java': '''// non-BMP offset probe: \U0001f642
public class BridgeFeatures<T extends Number & Comparable<T>> extends Object implements java.io.Serializable {
 private static final Integer boxed = Integer.valueOf(1);
 private int primitive = 1;
 public BridgeFeatures() {}
 public String helper(int x) throws IllegalArgumentException { return String.valueOf(x); }
 public String helper(Integer x) { return String.valueOf(x); }
 int compute(int x){for(int i=0;i<2;i++){x+=i;}return x;}
 @org.junit.jupiter.api.BeforeEach void setup(){}
 @org.junit.jupiter.api.Test void first(){org.junit.jupiter.api.Assertions.assertEquals(1,compute(1));}
 @org.junit.jupiter.api.Test void second(){org.junit.jupiter.api.Assertions.assertEquals(1,compute(1));}
}'''}
        for name, text in texts.items():
            (source / name).write_bytes(text.replace('\n', '\r\n').encode('utf-8'))
        cj = cls.root / 'cangjie/src'
        cj.mkdir(parents=True)
        (cj / 'probe.cj').write_text('package jtcc_fixture\npublic func plus(a: Int64, b: Int64): Int64 { a + b }\n', encoding='utf-8')
        jars = [*sorted((REPO / 'tools/jtcc/prototypes/jtcc/vendor/test-libs').glob('*.jar')),
                *sorted((REPO / 'tools/jtcc/prototypes/jtcc/vendor/r02-libs').glob('*.jar'))]
        cls.good = cls.root / 'run'
        cls.task = {'project_id': 'jtcc-static-tests', 'env_profile': str(Path(os.environ['JTCC_TEST_ENV_PROFILE']).resolve()),
            'paths': {'java_project': str(project), 'cangjie_business': str(cj.parent), 'run_dir': str(cls.good),
                      'java_extra_jars': list(map(str, jars)), 'cangjie_extra_deps': []},
            'scope': {'test_files': ['src/test/java/' + n for n in texts if n not in {'Fake.java', 'Support.java'}],
                      'test_support_files': ['src/test/java/Fake.java', 'src/test/java/Support.java'], 'java_release': 8},
            'context': {'provider': 'jtcc', 'mode': 'STATIC_ONLY', 'source_encoding': 'UTF-8'},
            'policy': {'preflight_filter': False}, 'batching': {'max_methods': 12, 'max_lines': 250,
                      'max_packet_bytes': 10000, 'oversize_policy': 'allow_complete'}}
        write_json(cls.root / 'task.json', cls.task)
        cls.cli('prepare-static')
        cls.tasks = read_json(RunLayout(cls.good).context_dir / 'jtcc/skeleton-packet-tasks.json')
        responses = cls.root / 'protocol-responses'
        protocol_responses(cls.good, cls.tasks, responses)
        cls.cli('batch-static', '--responses', str(responses), '--response-origin', 'PROTOCOL_FIXTURE')

    @classmethod
    def cli(cls, command, *args):
        p = subprocess.run([cls.profile['python_bin'], str(REPO / 'orchestrator/orchestrator.py'), command,
                            '--config', str(cls.root / 'task.json'), *args], cwd=REPO, capture_output=True, timeout=600)
        (cls.root / (command + '.stdout.log')).write_bytes(p.stdout)
        (cls.root / (command + '.stderr.log')).write_bytes(p.stderr)
        if p.returncode:
            raise AssertionError(p.stdout.decode('utf-8', errors='replace') + p.stderr.decode('utf-8', errors='replace'))

    def setUp(self):
        self.run = self.root / self._testMethodName
        shutil.copytree(self.good, self.run)
        self.layout = RunLayout(self.run)
        self.state = StateStore(self.run, 'jtcc-static-tests')

    def batches(self):
        return pack_and_slice_batches(self.run, self.task,
            read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), Path(self.profile['rules_file']), self.state)

    def test_readable_profiles_keep_actual_required_closures(self):
        for profile in ('exact', 'task'):
            task = copy.deepcopy(self.task)
            task['batching']['agent_material_profile'] = profile
            batches = pack_and_slice_batches(self.run, task,
                read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), Path(self.profile['rules_file']), self.state)
            report = verify_packets(self.run, batches)
            self.assertEqual(len(bind_target_slots(self.run)['slots']), report['slots'])
            self.assertTrue(report['coverage'])
            for b in batches:
                self.assertEqual(profile, decode_packet(Path(b['packet']).read_bytes().decode('utf-8'))['_readingView']['profile'])

    def test_readable_rehashed_source_and_target_mutants_rejected(self):
        from reading_view import render
        task = copy.deepcopy(self.task); task['batching']['agent_material_profile'] = 'task'
        batches = pack_and_slice_batches(self.run, task,
            read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), Path(self.profile['rules_file']), self.state)
        b = batches[0]; path = Path(b['packet']); original = path.read_bytes()
        for field in ('source', 'signature'):
            payload = decode_packet(original.decode('utf-8')); payload.pop('_readingView')
            if field == 'source':
                next(m for m in payload['materials'] if m['type'] == 'source-fragment')['content'] += 'altered'
            else:
                payload['slots'][0]['target_signature'] += 'altered'
            path.write_bytes(render(payload, 'task', '').encode('utf-8'))
            b.update(packet_bytes=path.stat().st_size, packet_sha256=file_hash(path))
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_packets(self.run, batches)

    def test_actual_skeleton_auxiliary_factoring_preserves_external_skeleton(self):
        from batch_slicer import build_skeleton_packets
        selected = read_json(self.layout.preflight_dir / 'selected_tests.json')
        tasks = build_skeleton_packets(self.run, read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), selected,
            context_provider='jtcc', rules_file=Path(self.profile['rules_file']), agent_material_profile='exact')
        self.assertTrue(tasks)
        self.assertTrue(list(self.layout.cangjie_skeleton_dir.glob('packets/*_skeleton_coverage.json')))

    def test_actual_extractor_links_fields_support_overloads_and_nonbmp(self):
        _, _, _, integration = context_paths(self.run)
        links = read_json(integration / 'member-link-map.json')['links']
        self.assertTrue(any('#field:boxed' in l['externalMemberId'] and l['fragmentIds'] for l in links))
        self.assertTrue(any('#field:uninitialized' in l['externalMemberId'] and not l['fragmentIds'] for l in links))
        overloaded = [l for l in links if '#helper(' in l['externalMemberId'] and 'BridgeFeatures' in l['externalMemberId']]
        self.assertEqual(len(overloaded), 2)
        self.assertEqual(len({l['fragmentIds'][0] for l in overloaded}), 2)

    def test_auxiliary_context_contains_trusted_roles_and_single_external_skeleton(self):
        tasks = read_json(self.layout.context_dir / 'jtcc/skeleton-packet-tasks.json')
        self.assertEqual(len(tasks), 7)
        for task in tasks:
            content = Path(task['packet']).read_text('utf-8')
            self.assertEqual(content.count('## Java 测试骨架源码'), 1)
            self.assertNotIn('JTCC_FRAGMENT ', content)
            self.assertIn('JTCC 骨架翻译辅助上下文', content)
        _, _, _, integration = context_paths(self.run)
        contexts = [read_json(p) for p in integration.glob('files/*/skeleton-context.json')]
        self.assertTrue(any(d['role'] == 'LIFECYCLE_DECLARATION_CONFIRMED' for c in contexts for d in c['declarations']))
        fake = next(c for c in contexts if c['sourcePath'].endswith('Fake.java'))
        self.assertFalse(any(d['role'] == 'TEST_DECLARATION_CONFIRMED' for d in fake['declarations']))

    def test_batch0_dependencies_budget_and_full_inline_closures(self):
        config = copy.deepcopy(self.task)
        config['batching'].update(max_packet_bytes=1000, oversize_policy='allow_complete')
        batches = pack_and_slice_batches(self.run, config,
            read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), Path(self.profile['rules_file']), self.state)
        self.assertTrue(any(b['kind'] == 'infra' for b in batches))
        self.assertTrue(any(b['depends_on'] for b in batches))
        self.assertTrue(any(b['budgetStatus'] == 'OVERSIZE_REQUIRED' for b in batches))
        self.assertTrue(all(b['localTokens'] > 0 and b['tokenizer'] == 'cl100k_base' for b in batches))
        self.assertEqual(verify_packets(self.run, batches)['slots'], sum(len(b['slot_ids']) for b in batches))
        self.assertTrue(any('```java' in block['content'] for b in batches for block in decode_packet(Path(b['packet']).read_text('utf-8'))['materials']))

    def test_repeated_packets_identical_without_reanalysis(self):
        one, two = self.batches(), self.batches()
        self.assertEqual([b['packet_sha256'] for b in one], [b['packet_sha256'] for b in two])

    def test_hard_budget_blocks_and_clears_dispatch_manifest(self):
        config = copy.deepcopy(self.task)
        config['batching'].update(max_packet_bytes=1, oversize_policy='block')
        with self.assertRaisesRegex(ValueError, 'BLOCKED_BUDGET'):
            pack_and_slice_batches(self.run, config, read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), Path(self.profile['rules_file']), self.state)
        self.assertEqual(read_json(self.layout.fragment_dir / 'batch_manifest.json'), [])

    def test_stale_target_skeleton_rejected(self):
        slots = bind_target_slots(self.run)['slots']
        p = self.layout.cangjie_skeleton_dir / slots[0]['target_file']
        p.write_bytes(p.read_bytes() + b'\n// changed\n')
        with self.assertRaisesRegex(ValueError, 'SKELETON_CHANGED'):
            self.batches()

    def test_resealed_duplicate_target_slot_rejected(self):
        p = self.layout.cangjie_skeleton_dir / 'member_mapping.json'
        rows = read_json(p)
        filled = [r for r in rows if r['slot_id']]
        filled[1]['slot_id'] = filled[0]['slot_id']
        write_json(p, rows)
        seal_target_skeleton(self.run, 'PROTOCOL_FIXTURE')
        with self.assertRaises(ValueError):
            self.batches()

    def test_resealed_unknown_external_id_rejected(self):
        p = self.layout.cangjie_skeleton_dir / 'member_mapping.json'
        rows = read_json(p)
        rows[0]['source_member_id'] += '_unknown'
        write_json(p, rows)
        seal_target_skeleton(self.run, 'PROTOCOL_FIXTURE')
        with self.assertRaises(ValueError):
            self.batches()

    def test_changed_required_file_rejected(self):
        _, _, release, _ = context_paths(self.run)
        f = read_json(release / 'delivery-index.json')['files'][0]
        rel = next(p for task in f['fragmentTasks'].values() for p in task['required'] if p.endswith('.delta.md'))
        p = release / f['bundlePath'] / rel
        p.write_bytes(p.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'REQUIRED_HASH'):
            self.batches()

    def test_packet_rehash_cannot_hide_omitted_required(self):
        batches = self.batches()
        b = batches[0]
        p = Path(b['packet'])
        text = p.read_text('utf-8')
        payload = decode_packet(text)
        payload['slots'][0]['required'].pop()
        p.write_bytes((text.split(BEGIN)[0] + BEGIN + json.dumps(payload, ensure_ascii=False, indent=2) + END + '\n').encode('utf-8'))
        b.update(packet_sha256=file_hash(p), packet_bytes=p.stat().st_size)
        with self.assertRaisesRegex(ValueError, 'REQUIRED_COVERAGE'):
            verify_packets(self.run, batches)

    def test_rehashed_batch_deletion_rejected(self):
        batches = self.batches()
        batches.pop()
        with self.assertRaisesRegex(ValueError, 'BATCH_SCOPE'):
            verify_packets(self.run, batches)

    def test_changed_root_scope_rejected_before_dispatch(self):
        _, _, release, _ = context_paths(self.run)
        p = release / 'delivery-index.json'
        d = read_json(p)
        d['files'].pop()
        write_json(p, d)
        with self.assertRaisesRegex(ValueError, 'SCOPE_OR_STATUS_CHANGED'):
            self.batches()

    def test_changed_external_member_catalog_rejected(self):
        p = self.layout.java_skeleton_dir / 'members.json'
        d = read_json(p)
        d['members'][0]['id'] += '_changed'
        write_json(p, d)
        with self.assertRaises(ValueError):
            self.batches()

    def verify_component(self, mutation_label):
        _, state, release, integration = context_paths(self.run)
        index = self.run / state['index']
        argv = [self.profile['python_bin'], str(REPO / 'tools/jtcc/prototypes/jtcc/scripts/prepare_integration_context.py'),
            '--verify-only', '--release', str(release), '--index', str(index),
            '--external-members', str(self.layout.java_skeleton_dir / 'members.json'),
            '--source', self.task['paths']['java_project'], '--expected-scope', str(self.layout.context_dir / 'jtcc/expected-scope.json'),
            '--output', str(integration)]
        result = subprocess.run(argv, cwd=REPO, capture_output=True, timeout=600)
        (self.run / (mutation_label + '.stdout.log')).write_bytes(result.stdout)
        (self.run / (mutation_label + '.stderr.log')).write_bytes(result.stderr)
        return result

    def test_rehashed_context_type_role_externalid_and_coverage_mutants_rejected(self):
        _, state, _, integration = context_paths(self.run)
        context = next(p for p in integration.glob('files/*/skeleton-context.json')
                       if read_json(p)['sourcePath'].endswith('BridgeFeatures.java'))
        original = read_json(context)
        manifest_path = integration / 'manifest.json'
        original_manifest = read_json(manifest_path)
        provider_path = self.layout.context_dir / 'jtcc/provider-state.json'
        for mutation, reason in [('type', 'TYPE_IDENTITY'), ('role', 'ROLE_ANCHOR'), ('external-id', 'ROLE_ANCHOR'),
                                 ('missing-type', 'TYPE_EDGE_COVERAGE'), ('missing-library', 'FRAMEWORK_OR_BOUNDARY')]:
            with self.subTest(mutation=mutation):
                doc = copy.deepcopy(original)
                if mutation == 'type':
                    binding = next(t for d in doc['declarations'] for t in d['typeBindings'] if t.get('target'))
                    binding['typeRepresentation'] = 'invented.WrongType'
                elif mutation == 'role':
                    d = next(d for d in doc['declarations'] if d['role'] == 'TEST_DECLARATION_CONFIRMED')
                    d['role'] = 'HELPER_OR_UNCONFIRMED'
                elif mutation == 'external-id':
                    d = next(d for d in doc['declarations'] if d['externalMemberId'])
                    d['externalMemberId'] += '_unknown'
                elif mutation == 'missing-type':
                    next(d for d in doc['declarations'] if d['typeBindings'])['typeBindings'].pop()
                else:
                    doc['libraries'] = []
                write_json(context, doc)
                manifest = copy.deepcopy(original_manifest)
                manifest['artifacts'][context.relative_to(integration).as_posix()] = file_hash(context)
                manifest['contentId'] = digest({k: v for k, v in manifest.items() if k != 'contentId'})
                write_json(manifest_path, manifest)
                # Bypass only the transport fingerprint to exercise the independent semantic verifier.
                changed_state = copy.deepcopy(state)
                changed_state['integrationTreeHash'] = tree_hash(integration)
                write_json(provider_path, changed_state)
                result = self.verify_component(mutation)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr.decode('utf-8', errors='replace'))
                write_json(context, original)
                write_json(manifest_path, original_manifest)
                state['integrationTreeHash'] = tree_hash(integration)
                write_json(provider_path, state)

    def test_changed_member_body_range_cannot_replay_links(self):
        _, _, _, integration = context_paths(self.run)
        path = self.layout.java_skeleton_dir / 'members.json'
        doc = read_json(path)
        m = next(m for m in doc['members'] if m.get('body_source_location'))
        m['body_source_location']['start_offset_utf16'] += 1
        write_json(path, doc)
        # Invoke verification directly; a recomputed catalog hash must not make a bad range valid.
        state = read_json(self.layout.context_dir / 'jtcc/provider-state.json')
        state['externalCatalogSha256'] = file_hash(path)
        write_json(self.layout.context_dir / 'jtcc/provider-state.json', state)
        result = self.verify_component('body-range')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('MEMBER_BODY_RANGE_CONFLICT', result.stderr.decode('utf-8', errors='replace'))

    def test_completed_batch0_helper_cache_requires_bound_result(self):
        batches = self.batches()
        first = next(b for b in batches if b['kind'] == 'infra' and not b['depends_on'])
        mapping = {r['slot_id']: r for r in bind_target_slots(self.run)['slots']}
        write_json(Path(first['response']), {'items': [{'slot_id': sid, 'status': 'ok', 'imports': [],
            'code': '0' if mapping[sid]['fill_slot'] == 'initializer' else '@Fail("PROTOCOL_FIXTURE")',
            'note': 'PROTOCOL_FIXTURE_NO_MODEL_NO_EXECUTION'} for sid in first['slot_ids']]})
        result = process_batch_responses(self.run, [first], self.state)
        self.assertEqual(set(result['accepted']), set(first['slot_ids']))
        remaining = self.batches()
        self.assertFalse(set(first['slot_ids']).intersection(s for b in remaining for s in b['slot_ids']))
        for b in remaining:
            payload = decode_packet(Path(b['packet']).read_bytes().decode('utf-8'))
            if b['target_file'] == first['target_file']:
                self.assertTrue(payload['fixedHelpers'])
        p = self.layout.fragment_dir / ('results/' + first['slot_ids'][0] + '.json')
        doc = read_json(p)
        doc['code'] += ' changed'
        write_json(p, doc)
        with self.assertRaisesRegex(ValueError, 'RESULT_CORRUPT'):
            self.batches()

    def test_fixed_jdk_release_and_dependency_failures_block(self):
        wrong = copy.deepcopy(self.profile)
        wrong['java_home'] = str(self.root / 'missing-jdk')
        with self.assertRaisesRegex(ValueError, 'FIXED_JDK_MISSING'):
            environment_probe(self.task, wrong, self.run)
        task = copy.deepcopy(self.task)
        task['scope']['java_release'] = 99
        with self.assertRaisesRegex(ValueError, 'EXPLICIT_RELEASE_REQUIRED_OR_UNSUPPORTED'):
            environment_probe(task, self.profile, self.run)
        task = copy.deepcopy(self.task)
        task['paths']['java_extra_jars'].append(str(self.root / 'missing.jar'))
        with self.assertRaises(FileNotFoundError):
            lock_static_inputs(task, self.profile, self.run)

    def test_unknown_source_supplement_is_not_fabricated(self):
        first = bind_target_slots(self.run)['slots'][0]['slot_id']
        with self.assertRaisesRegex(ValueError, 'SUPPLEMENTARY_QUERY_NOT_VERIFIED'):
            pack_and_slice_batches(self.run, self.task, read_json(self.layout.preflight_dir / 'cangjie_symbols.json'),
                Path(self.profile['rules_file']), self.state, extra_context_by_slot={first: [{'id': 'invented', 'query': 'x', 'detail': 'fabricated'}]})

    def test_corrupted_frozen_index_is_not_reused(self):
        _, state, _, _ = context_paths(self.run)
        db = self.run / state['index'] / 'index/semantic.db'
        db.write_bytes(db.read_bytes() + b'corrupted-for-negative')
        with self.assertRaisesRegex(ValueError, 'FROZEN_INDEX_CORE_CHANGED'):
            self.batches()

    def test_explicit_prebuilt_release_is_independently_reverified(self):
        _, source_state, release, _ = context_paths(self.run)
        task = copy.deepcopy(self.task)
        task['paths'].update(run_dir=str(self.root / (self._testMethodName + '-import')),
                             jtcc_release=str(release), jtcc_index=str(self.run / source_state['index']))
        config = self.root / (self._testMethodName + '.json')
        write_json(config, task)
        result = subprocess.run([self.profile['python_bin'], str(REPO / 'orchestrator/orchestrator.py'),
            'prepare-static', '--config', str(config)], cwd=REPO, capture_output=True, timeout=600)
        (self.run / 'import.stdout.log').write_bytes(result.stdout)
        (self.run / 'import.stderr.log').write_bytes(result.stderr)
        self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8', errors='replace'))
        state = read_json(RunLayout(Path(task['paths']['run_dir'])).context_dir / 'jtcc/provider-state.json')
        self.assertEqual(state['cache'], 'IMPORTED_INDEPENDENTLY_VERIFIED_RELEASE')

    def test_cached_skeleton_must_revalidate_actual_target_before_reuse(self):
        import orchestrator as master
        self.state.data.pop('protocol_fixture', None)
        self.state.mark_stage('05_cangjie_skeleton', 'done')
        row = bind_target_slots(self.run)['slots'][0]
        path = self.layout.cangjie_skeleton_dir / row['target_file']
        path.write_bytes(path.read_bytes() + b'\n// stale skeleton\n')
        with patch.object(master, 'dispatch_codex_jobs', side_effect=AssertionError('MODEL_DISPATCH_FORBIDDEN')):
            with self.assertRaisesRegex(ValueError, 'SKELETON_CHANGED'):
                master.do_skeleton(self.task, self.profile, self.run, self.state)

    def test_explicit_source_only_selection_is_not_silently_removed(self):
        from preflight_c03 import preflight_select_tests
        config = copy.deepcopy(self.task)
        config['scope']['test_files'] = ['src/test/java/Support.java']
        config['scope']['test_support_files'] = []
        result = preflight_select_tests(Path(config['paths']['java_project']), config,
            read_json(self.layout.preflight_dir / 'cangjie_symbols.json'), self.run / 'selection-probe')
        self.assertEqual(result['selected_test_files'], ['src/test/java/Support.java'])

    def test_extra_target_file_invalidates_skeleton_identity(self):
        (self.layout.cangjie_skeleton_dir / 'unexpected.cj').write_text('package jtcc_fixture\nclass Unexpected {}\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'SKELETON_FILE_SET_CHANGED'):
            self.batches()

    def test_static_entry_did_not_invoke_models_or_business_tests(self):
        self.assertFalse(self.layout.java_baseline_report.exists())
        self.assertFalse(self.layout.agent_metrics.exists())
        self.assertFalse(self.layout.compile_report.exists())
        self.assertFalse(self.layout.cangjie_run_report.exists())

    def test_fixture_origin_blocks_dispatch_when_state_flag_is_lost(self):
        import orchestrator as master
        self.state.data.pop('protocol_fixture', None)
        self.state.save()
        with patch.object(master, 'dispatch_codex_jobs', side_effect=AssertionError('MODEL_DISPATCH_FORBIDDEN')):
            with self.assertRaisesRegex(ValueError, 'PROTOCOL_FIXTURE_IS_NOT_MODEL_TRANSLATION'):
                master.do_translate(self.task, self.profile, self.run, self.state)

    def test_static_resume_keeps_actual_fixture_origin(self):
        task = copy.deepcopy(self.task)
        task['paths']['run_dir'] = str(self.run)
        config = self.run / 'resume.local.json'
        write_json(config, task)
        result = subprocess.run([self.profile['python_bin'], str(REPO / 'orchestrator/orchestrator.py'),
            'batch-static', '--config', str(config)], cwd=REPO, capture_output=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8', errors='replace'))
        self.assertEqual(json.loads(result.stdout)['responseOrigin'], 'PROTOCOL_FIXTURE')


if __name__ == '__main__':
    unittest.main()
