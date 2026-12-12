"""Transport roundtrips, independent byte coverage, and semantic deletion mutants."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reading_view import render, decode, POLICY
from reading_verify import verify_material, verify_skeleton_view
from skeleton_reading import build


class ReadingView(unittest.TestCase):
    def payload(self):
        return {'targetSkeleton': 'class 例子 { /*🙂*/ }\r\n', 'rules': 'rules', 'slots': [
            {'source_member_id': 'owner1', 'required': [{'path': 'same.java', 'blockId': 'M1'}]},
            {'source_member_id': 'owner2', 'required': [{'path': 'same.java', 'blockId': 'M2'}]}],
            'materials': [{'blockId': 'M1', 'nativeContentId': 'n', 'type': 'source-fragment', 'content': 'same body'},
                          {'blockId': 'M2', 'nativeContentId': 'n', 'type': 'source-fragment', 'content': 'same body'}]}

    def test_all_profiles_exact_roundtrip_and_identity(self):
        for profile in ('r04', 'exact', 'task'):
            d = decode(render(self.payload(), profile, 'prompt\n'))
            d.pop('_readingView', None)
            self.assertEqual(self.payload(), d)

    def test_literal_markers_fences_crlf_unicode(self):
        p = self.payload()
        p['materials'][0]['content'] = '\r\n```java\n<!-- JTCC_TEXT_END -->\n<!-- JTCC_ENVELOPE_BEGIN -->\n```json\n🙂'
        self.assertEqual(p['materials'], decode(render(p, 'exact', ''))['materials'])

    def test_duplicate_paragraphs_share_within_type_and_scope(self):
        p = self.payload()
        text = 'Unclosed calls retain unknown effects and source fallbacks. ' * 4 + '\n\n'
        for b in p['materials']:
            b['content'] = text + b['blockId']; b['type'] = 'semantic-delta'
        encoded = render(p, 'exact', '')
        self.assertEqual(1, encoded.count(text))
        self.assertEqual(p['materials'], decode(encoded)['materials'])
        p['materials'][1]['nativeContentId'] = 'different'
        self.assertEqual(2, render(p, 'exact', '').count(text))

    def test_different_content_same_name_not_merged(self):
        p = self.payload(); p['materials'][1]['content'] = 'different'
        self.assertEqual(p['materials'], decode(render(p, 'exact', ''))['materials'])

    def test_bad_length_reference_and_trailing_text_rejected(self):
        wire = render(self.payload(), 'exact', '')
        for bad in (wire + 'extra', wire.replace('JTCC_TEXT T0', 'JTCC_TEXT T9', 1), wire.replace('same body', 'short', 1)):
            with self.assertRaises((ValueError, UnicodeError)):
                decode(bad)

    def test_reserved_field_cannot_enable_projection_in_v1(self):
        p = self.payload(); p['_readingView'] = {'profile': 'task'}
        with self.assertRaisesRegex(ValueError, 'RESERVED'):
            decode(render(p, 'r04', ''))

    def setup_contract(self, root, kind='ASSERTJ_THROWS'):
        c = {'kind': kind, 'expectedExceptionType': 'java.lang.IllegalArgumentException',
             'matching': 'INSTANCE_OF_INCLUDING_SUBTYPES', 'deferredInvocationLinks': [
                 {'trigger': 'IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE', 'executionStatus': 'NOT_EXECUTED'}]}
        docs = {'coverage-map.json': {'tasks': {'F': {'testIds': ['T']}}},
                'expanded/parents/business/contract/contract.json': {'tests': [
                    {'testId': 'T', 'assertions': [{'kind': kind, 'comparison': c}], 'coverageGaps': []}]}}
        for path, doc in docs.items():
            p = root/path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(doc), encoding='utf-8')

    def fixture(self, root):
        self.setup_contract(root)
        original = ('source assertion actual expected\nAssertJ: ' + POLICY + 'Exception matches INSTANCE_OF_INCLUDING_SUBTYPES; '
                    'DEFERRED IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE; UNKNOWN may-write.').encode()
        block = {'blockId': 'M', 'type': 'semantic-delta', 'content': original.decode().replace(POLICY, '')}
        reading = {'profile': 'task', 'policyProjections': [
            {'blockId': 'M', 'fragmentIds': ['F'], 'rule': 'THROWS_ONLY_IRRELEVANT_INTEGER_NULL'}]}
        return original, block, reading

    def test_policy_independent_of_producer(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw, block, reading = self.fixture(root)
            with patch('reading_view.throws_only', side_effect=AssertionError('producer')):
                result = verify_material(block, raw, root, ['F'], reading)
            self.assertEqual(1, len(result['omitted']))

    def test_actual_expected_exception_trigger_unknown_deletion_mutants(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw, block, reading = self.fixture(root)
            for token in ('actual', 'expected', 'INSTANCE_OF_INCLUDING_SUBTYPES', 'DEFERRED',
                          'IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE', 'UNKNOWN', 'may-write'):
                bad = dict(block, content=block['content'].replace(token, ''))
                with self.subTest(token=token), self.assertRaisesRegex(ValueError, 'NONALLOWLIST'):
                    verify_material(bad, raw, root, ['F'], reading)

    def test_projection_requires_parent_comparison_and_all_owners(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw, block, reading = self.fixture(root)
            with self.assertRaisesRegex(ValueError, 'FRAGMENT_COVERAGE'):
                verify_material(block, raw, root, ['F', 'other'], reading)
            self.setup_contract(root, 'ASSERTJ_INTEGER_EQUAL')
            with self.assertRaisesRegex(ValueError, 'FACT_MISMATCH'):
                verify_material(block, raw, root, ['F'], reading)

    def test_source_and_business_fallback_cannot_project(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); raw, block, reading = self.fixture(root)
            for typ in ('source-fragment', 'business-source-fallback', 'required-detail'):
                with self.assertRaisesRegex(ValueError, 'POLICY_SCOPE'):
                    verify_material(dict(block, type=typ), raw, root, ['F'], reading)

    def test_unlisted_deletion_and_source_truncation_rejected(self):
        with self.assertRaisesRegex(ValueError, 'UNCOVERED'):
            verify_material({'blockId': 'M', 'content': 'a'}, b'actual(); expected();', Path('.'), ['F'], {})

    def test_skeleton_independent_roundtrip_and_mutants(self):
        text = ''.join('member ' + str(i) + '; sourceHash=' + 'a'*64 + '\n' for i in range(12))
        view, coverage = build(text)
        with patch('skeleton_reading.build', side_effect=AssertionError('producer')):
            self.assertEqual('PASS_INDEPENDENT_LOSSLESS_SKELETON_READING', verify_skeleton_view(text, view, coverage)['status'])
        for what in ('view', 'span', 'shared'):
            bad = copy.deepcopy(coverage); new_view = view
            if what == 'view': new_view = view.replace('member 2', 'member 3')
            if what == 'span': bad['segments'].pop()
            if what == 'shared': bad['shared'][next(iter(bad['shared']))] = 'forged'
            with self.subTest(what=what), self.assertRaises(ValueError):
                verify_skeleton_view(text, new_view, bad)


if __name__ == '__main__':
    unittest.main()
