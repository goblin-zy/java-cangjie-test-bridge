"""No SDK: real frozen Java call evidence, independent task/use/source oracles."""
import copy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from cj_context import tool as t
from cj_context import tasks
from cj_context.java_tasks import task_data, external_identity
from orchestrator import slot_handoff

FIXTURE = Path(__file__).parent / 'fixtures/task-replay'
EMPTY = 'F9f0e269e253384f223a7'
NONEMPTY = 'Fc2d872b19c94031b866f'
GET = 'M8585b58b9126afa6bb51d470'
DIFF = 'M92a17526d64e719b963d823d'


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='jtcc-task-')
        self.root = Path(self.tmp.name)
        self.registry = self.root / 'reviewed-apis.json'
        shutil.copyfile(FIXTURE / 'reviewed-apis.json', self.registry)
        shutil.copytree(FIXTURE / 'registry-evidence', self.root / 'registry-evidence')

    def tearDown(self):
        self.tmp.cleanup()

    def select(self, task=NONEMPTY, name='bundle'):
        path = self.root / name
        result = tasks.select(FIXTURE / 'java', task, FIXTURE / 'index', self.registry,
                              FIXTURE / 'extraction', path)
        return path, result

    def expected(self, bundle):
        plan = t.load(bundle / 'lookup/task-plan.json')
        # Requirements transcribed from the original Java contract and source.
        requirements = {
            'a738b2b94033ee0e9453999e27bc408a': {'targetMember': DIFF, 'services': [
                {'assertionId': '51605aedce4192f940281efe1b3b142b', 'kind': 'NOT_NULL', 'observation': 'NONE'},
                {'assertionId': '25e793a71ef875e19b3967ed9602ce1e', 'kind': 'PRIMITIVE_EQUALS', 'observation': 'NONE'},
                {'assertionId': '6783f9a4d8b9629c5147747ad36a72f7', 'kind': 'OBJECT_EQUALS', 'observation': 'EXACT_RUNTIME_CLASS'}]},
            'f0f496b77bc1ae280da8d8307c0a9652': {'targetMember': GET, 'services': [
                {'assertionId': '25e793a71ef875e19b3967ed9602ce1e', 'kind': 'PRIMITIVE_EQUALS', 'observation': 'NONE'}]},
            '2b852f7148feb153ee123e31bf5a4afe': {'targetMember': GET, 'services': [
                {'assertionId': '6783f9a4d8b9629c5147747ad36a72f7', 'kind': 'OBJECT_EQUALS', 'observation': 'EXACT_RUNTIME_CLASS'}]}}
        raw = (FIXTURE / 'index/source/src/patch.cj').read_bytes()
        literal = ('public func getDeltas(): ArrayList<Delta<T>> {\r\n'
                   '        sort(deltas, by: DeltaComparator<T>.deltaComparator, descending: false)\r\n'
                   '        return deltas\r\n    }').encode()
        start = raw.index(literal)
        p = self.root / 'expected.json'
        t.save(p, dict(task=NONEMPTY, javaSnapshot=plan['javaSnapshot'], cangjieSnapshot=plan['cangjieSnapshot'],
                      requiredCalls=requirements, requiredRanges={DIFF: [708, 899], GET: [start, start + len(literal)]},
                      requiredTypeMembers=[t.load(self.registry)['types'][0]['targetMember']]))
        return p

    def test_reusable_registry_drives_two_tasks(self):
        first, a = self.select(EMPTY, 'first')
        second, b = self.select(NONEMPTY, 'second')
        self.assertEqual((a['calls'], a['uniqueTargets']), (2, 2))
        self.assertEqual((b['calls'], b['uniqueTargets']), (3, 2))
        self.assertTrue(a['autoDispatch'] and b['autoDispatch'])
        for rule in t.load(self.registry)['apis']:
            self.assertNotIn('javaTask', rule)
            self.assertNotIn('javaBindingId', rule)
        ids1 = {c['bindingId'] for c in t.load(first / 'lookup/task-plan.json')['calls']}
        ids2 = {c['bindingId'] for c in t.load(second / 'lookup/task-plan.json')['calls']}
        self.assertFalse(ids1 & ids2)

    def test_two_uses_one_source_and_independent_expected(self):
        bundle, _ = self.select()
        left = tasks.read(bundle, NONEMPTY, 'f0f496b77bc1ae280da8d8307c0a9652')
        right = tasks.read(bundle, NONEMPTY, '2b852f7148feb153ee123e31bf5a4afe')
        self.assertEqual(left['source']['content'], right['source']['content'])
        self.assertNotEqual(left['call']['services'], right['call']['services'])
        text = (bundle / 'primary/fragment.md').read_bytes().decode()
        self.assertEqual(text.count(left['source']['content']), 1)
        self.assertEqual(tasks.verify(bundle, FIXTURE / 'java', FIXTURE / 'index/source', self.expected(bundle))['status'], 'PASS_TASK_MATERIAL')

    def test_purpose_mismatch_blocks_dispatch(self):
        registry = t.load(self.registry)
        registry['apis'][1]['assertionKinds'] = ['NOT_NULL']
        t.save(self.registry, registry)
        bundle, result = self.select()
        self.assertFalse(result['autoDispatch'])
        self.assertIn('MAPPING_PURPOSE_MISMATCH', [g['code'] for g in t.load(bundle / 'lookup/task-plan.json')['gaps']])

    def test_missing_api_blocks_dispatch(self):
        registry = t.load(self.registry); registry['apis'].pop(); t.save(self.registry, registry)
        _, result = self.select()
        self.assertFalse(result['autoDispatch'])

    def test_stale_registry_and_ambiguous_mapping_rejected(self):
        registry = t.load(self.registry); registry['cangjieSnapshot'] = 'old'; t.save(self.registry, registry)
        with self.assertRaisesRegex(ValueError, 'STALE_REGISTRY'): self.select()
        registry = t.load(FIXTURE / 'reviewed-apis.json'); registry['apis'].append(copy.deepcopy(registry['apis'][0])); t.save(self.registry, registry)
        with self.assertRaisesRegex(ValueError, 'AMBIGUOUS_REVIEWED'): self.select()

    def test_wrong_declaration_hash_rejected(self):
        registry = t.load(self.registry); registry['apis'][0]['javaDeclarationHash'] = 'old'; t.save(self.registry, registry)
        with self.assertRaisesRegex(ValueError, 'STALE_JAVA_API'): self.select()

    def test_missing_library_observation_adapter_blocks_dispatch(self):
        registry = t.load(self.registry)
        registry['operations'] = [r for r in registry['operations'] if r['operation'] != 'count']
        t.save(self.registry, registry)
        bundle, result = self.select()
        self.assertFalse(result['autoDispatch'])
        self.assertIn('REQUIRED_VALUE_ADAPTATION_UNKNOWN', [g['code'] for g in t.load(bundle / 'lookup/task-plan.json')['gaps']])

    def test_receiver_mode_is_not_silently_reinterpreted(self):
        registry = t.load(self.registry); registry['apis'][1]['callMode'] = 'static'; t.save(self.registry, registry)
        with self.assertRaisesRegex(ValueError, 'REVIEWED_RECEIVER_MODE'): self.select()

    def test_cross_task_call_and_size_guard(self):
        bundle, _ = self.select()
        with self.assertRaisesRegex(ValueError, 'OUT_OF_SCOPE_TASK'): tasks.read(bundle, EMPTY)
        with self.assertRaisesRegex(ValueError, 'OUT_OF_SCOPE_CALL'): tasks.read(bundle, NONEMPTY, '148abb6c3d1946add2f3a94c9ff79bd9')
        args = [sys.executable, '-m', 'cj_context.tasks', 'read', '--bundle', str(bundle), '--task', NONEMPTY]
        a = subprocess.run(args, capture_output=True); n = len(a.stdout); self.assertEqual(a.returncode, 0)
        for size, code in [(n, 0), (n - 1, 2)]:
            p = subprocess.run(args + ['--max-bytes', str(size)], capture_output=True)
            self.assertEqual(p.returncode, code)

    def test_deleted_call_use_after_rehash_rejected(self):
        bundle, _ = self.select(); expected = self.expected(bundle)
        p = bundle / 'lookup/task-plan.json'; plan = t.load(p); plan['calls'][1]['services'] = []; t.save(p, plan)
        tasks.seal(bundle)
        with self.assertRaisesRegex(ValueError, 'EXPECTED_CALL_USE|CALL_USE_EVIDENCE_RELATION'): tasks.verify(bundle, FIXTURE / 'java', FIXTURE / 'index/source', expected)

    def test_rehashed_mapping_instance_cannot_point_to_a_different_declaration(self):
        bundle, _ = self.select()
        p = bundle / 'lookup/task-plan.json'; plan = t.load(p); plan['calls'][1]['mapping']['cangjieMember'] = DIFF; t.save(p, plan)
        tasks.seal(bundle)
        with self.assertRaisesRegex(ValueError, 'CALL_INSTANCE_IDENTITY'): tasks.validate_inputs(bundle, FIXTURE / 'java')

    def test_rehashed_false_cangjie_trust_rejected(self):
        bundle, _ = self.select(); p = bundle / 'lookup/index/index.json'; doc = t.load(p)
        doc['members'][GET]['binding'] = 'COMPILER_BOUND'
        import json
        doc['factsHash'] = t.sha(json.dumps([doc['members'], doc['gaps']], sort_keys=True).encode()); t.save(p, doc)
        with self.assertRaisesRegex(ValueError, 'FALSE_CANGJIE_BINDING'): tasks.validate_inputs(bundle, FIXTURE / 'java')

    def test_external_identity_uses_range_not_body_guess(self):
        data = task_data(FIXTURE / 'java', NONEMPTY)
        external = self.root / 'external'; shutil.copytree(FIXTURE / 'extraction', external)
        catalog = t.load(external / 'members.json')
        member = external_identity(data, external)
        row = next(m for m in catalog['members'] if m['id'] == member['id'])
        row['body_source_location']['start_offset_utf16'] += 1
        t.save(external / 'members.json', catalog)
        with self.assertRaisesRegex(ValueError, 'EXTERNAL_MEMBER_RANGE'): external_identity(data, external)

    def test_slot_boundaries_and_renamed_target_are_rejected(self):
        member = external_identity(task_data(FIXTURE / 'java', NONEMPTY), FIXTURE / 'extraction')
        row = dict(source_member_id=member['id'], target_class='Trial', target_member='translate',
                   target_signature='func translate(): Unit', status='mapped', fill_slot='body', slot_id='S')
        mapping = self.root / 'slot.json'; target = self.root / 'target.cj'; t.save(mapping, [row])
        good = 'class Trial { func translate(): Unit { /* FRAGMENT_BEGIN:S */ throw Exception("pending") /* FRAGMENT_END:S */ } }'
        target.write_text(good); slot_handoff.validate(member, mapping, target)
        bad = [good.replace('func translate', 'func other'), good.replace('class Trial', 'class Different'),
               good.replace('FRAGMENT_BEGIN:S', 'TMP').replace('FRAGMENT_END:S', 'FRAGMENT_BEGIN:S').replace('TMP', 'FRAGMENT_END:S'),
               good + ' /* FRAGMENT_BEGIN:S */', '/* FRAGMENT_BEGIN:S */ throw Exception() /* FRAGMENT_END:S */ class Trial { func translate(): Unit {} }']
        for text in bad:
            target.write_text(text)
            with self.assertRaises(ValueError): slot_handoff.validate(member, mapping, target)
