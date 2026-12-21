"""No-SDK replay, independent outcome matrix, source/AST and pairing negatives."""
import copy
from pathlib import Path
import tempfile
import unittest
from cj_context import tool as t
from cj_context.tests.test_tasks import FIXTURE, EMPTY, NONEMPTY
from orchestrator.assertion_origins import audit

AST = Path(__file__).parent / 'fixtures/origin-replay'


class OriginTests(unittest.TestCase):
    def run_case(self, variant, group='nonempty', pairs=None, source=None, ast=None, member=None):
        folder = AST / group / variant
        fid = EMPTY if group == 'empty' else NONEMPTY
        name = 'TranslatedTask.testDiff_EmptyList' + ('' if group == 'empty' else 'WithNonEmpty')
        return audit(FIXTURE / 'java', fid, FIXTURE / 'index', FIXTURE / 'reviewed-apis.json',
                     source or folder / 'source.cj', member or name, pairs or AST / group / 'pairs.json',
                     ast=ast or folder / 'ast.json')[0]

    def test_required_matrix(self):
        expected = {'normal': 'PASS_ORIGIN_WITH_ADAPTATION', 'renamed': 'PASS_ORIGIN_WITH_ADAPTATION',
                    'intermediate': 'PASS_ORIGIN_WITH_ADAPTATION', 'swapped': 'REJECTED',
                    'constant': 'REJECTED', 'constant_alias': 'REJECTED', 'fake_text': 'REJECTED',
                    'unknown_helper': 'UNKNOWN', 'reassigned': 'UNKNOWN', 'control_flow': 'UNKNOWN',
                    'wrong_expected': 'REJECTED'}
        for variant, status in expected.items():
            with self.subTest(variant=variant):
                self.assertEqual(self.run_case(variant)['status'], status)
        old = self.run_case('normal', 'empty')
        self.assertEqual(old['status'], 'PASS_ORIGIN_WITH_ADAPTATION')
        self.assertEqual(len(old['assertions']), 2)

    def test_constant_quantity_lost_but_type_uses_result(self):
        report = self.run_case('constant')
        self.assertEqual(report['assertions'][1]['originStatus'], 'LOST_DEPENDENCY')
        self.assertEqual(report['assertions'][1]['expectedCheck'], 'MATCHED')
        self.assertEqual(report['assertions'][2]['originStatus'], 'PRESERVED')

    def test_renaming_is_not_identity_evidence(self):
        before, after = self.run_case('normal'), self.run_case('renamed')
        self.assertEqual([a['targetOrigin'] for a in before['assertions']], [a['targetOrigin'] for a in after['assertions']])
        self.assertNotEqual(before['assertions'][1]['sourceChain'], after['assertions'][1]['sourceChain'])

    def test_alias_collection_count_and_first_share_business_source(self):
        report = self.run_case('intermediate')
        self.assertEqual(report['status'], 'PASS_ORIGIN_WITH_ADAPTATION')
        self.assertEqual(report['assertions'][1]['targetOrigin']['op'], 'count')
        self.assertEqual(report['assertions'][2]['targetOrigin']['op'], 'first')
        self.assertEqual(report['assertions'][1]['targetOrigin']['receiver'], report['assertions'][2]['targetOrigin']['receiver'])
        self.assertEqual(len(report['targetCalls']), 2)  # result plus one reused collection read

    def test_swap_keeps_lineage_but_fails_argument_direction(self):
        report = self.run_case('swapped')
        self.assertTrue(all(a['originStatus'] == 'PRESERVED' for a in report['assertions']))
        self.assertTrue(all(a['parameterDirection'] == 'ARGUMENT_ORDER_MISMATCH' for a in report['assertions']))
        self.assertEqual(report['status'], 'REJECTED')

    def test_unknown_helper_is_not_constant_or_identity(self):
        report = self.run_case('unknown_helper')
        self.assertEqual(report['assertions'][1]['originStatus'], 'UNKNOWN')
        self.assertEqual(report['assertions'][2]['originStatus'], 'PRESERVED')
        self.assertIn('UNKNOWN_OR_AMBIGUOUS_CALL:opaque', report['assertions'][1]['gaps'])

    def test_comments_strings_and_constant_alias_do_not_supply_provenance(self):
        for variant in ('fake_text', 'constant_alias'):
            self.assertEqual(self.run_case(variant)['assertions'][1]['originStatus'], 'LOST_DEPENDENCY')

    def test_expected_side_constant_is_allowed_but_must_match(self):
        self.assertEqual(self.run_case('normal')['assertions'][1]['expectedCheck'], 'MATCHED')
        self.assertEqual(self.run_case('wrong_expected')['assertions'][1]['expectedCheck'], 'EXPECTED_VALUE_MISMATCH')

    def test_pairing_must_be_complete_and_unique(self):
        with tempfile.TemporaryDirectory() as directory:
            pairs = t.load(AST / 'nonempty/pairs.json')
            pairs['pairs'].pop()
            path = Path(directory) / 'pairs.json'; t.save(path, pairs)
            self.assertEqual(self.run_case('normal', pairs=path)['status'], 'REVIEW_REQUIRED')
            pairs = t.load(AST / 'nonempty/pairs.json'); pairs['pairs'][1]['targetAssertionIndex'] = 0; t.save(path, pairs)
            self.assertEqual(self.run_case('normal', pairs=path)['status'], 'REVIEW_REQUIRED')

    def test_stale_ast_cannot_prove_changed_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'changed.cj'
            source.write_bytes((AST / 'nonempty/normal/source.cj').read_bytes().replace(b'patch', b'renamed'))
            with self.assertRaisesRegex(ValueError, 'STALE_OR_UNSUPPORTED_ORIGIN_AST'):
                self.run_case('normal', source=source)

    def test_precomputed_ir_is_ignored_and_raw_ast_replayed(self):
        with tempfile.TemporaryDirectory() as directory:
            ast = t.load(AST / 'nonempty/constant/ast.json')
            ast['functions'] = t.load(AST / 'nonempty/normal/ast.json')['functions']
            path = Path(directory) / 'ast.json'; t.save(path, ast)
            self.assertEqual(self.run_case('constant', ast=path)['assertions'][1]['originStatus'], 'LOST_DEPENDENCY')

    def test_forged_semantic_tokens_rejected_even_with_matching_source_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            ast = t.load(AST / 'nonempty/constant/ast.json')
            before, rest = ast['rawDump'].split('CJA_NODE|2|', 1)
            lex, semantic = rest.split('CJA_AST\n', 1)
            self.assertIn('value: "1"', semantic)
            ast['rawDump'] = before + 'CJA_NODE|2|' + lex + 'CJA_AST\n' + semantic.replace('value: "1"', 'value: "9"', 1)
            path = Path(directory) / 'ast.json'; t.save(path, ast)
            with self.assertRaisesRegex(ValueError, 'AST_SEMANTIC_TOKEN_ORDER_MISMATCH'):
                self.run_case('constant', ast=path)

    def test_member_scope_and_type_strength_remain_explicit(self):
        with self.assertRaisesRegex(ValueError, 'UNIQUE_TARGET_TEST_REQUIRED'):
            self.run_case('normal', member='Different.check')
        report = self.run_case('normal')
        self.assertEqual(report['assertions'][0]['assertionStrength'], 'TYPE_ADAPTED')
        self.assertEqual(report['assertions'][2]['assertionStrength'], 'PARTIAL_TYPE_COMPARISON')
        self.assertTrue(all(a['targetLocation']['span'] for a in report['assertions']))

    def test_unreviewed_namespace_and_imports_are_not_bound_by_name(self):
        from orchestrator.cj_origin_backend import extract
        from orchestrator.assertion_origins import TargetOrigins
        envelope = extract(AST / 'nonempty/normal/source.cj', None, AST / 'nonempty/normal/ast.json')
        registry, doc = t.load(FIXTURE / 'reviewed-apis.json'), t.load(FIXTURE / 'index/index.json')
        envelope['package'] = 'differentPackage'
        envelope['imports'].append('foreign.DiffUtils')
        engine = TargetOrigins(registry, doc).run(envelope, 'TranslatedTask.testDiff_EmptyListWithNonEmpty')
        self.assertTrue({'TARGET_NAMESPACE_NOT_REVIEWED', 'ADDITIONAL_IMPORT_BINDING_UNKNOWN'} <= {d['code'] for d in engine.diagnostics})
