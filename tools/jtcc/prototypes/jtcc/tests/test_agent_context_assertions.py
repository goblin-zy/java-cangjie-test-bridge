"""D2 independent relation/golden/mutation tests over actual pinned JUnit JARs."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
from jtcc_v03 import analyze
from compiler_evidence import analyze_snapshot
from semantic_index import SemanticIndex
from static_test_discovery import discover_junit3
from framework_identity import FrameworkLibraries
from agent_context.evidence_view import EvidenceView
from agent_context.expression_facts import read_expressions,hashfile
from agent_context.assertion_pipeline import build_assertions
from agent_context.assertion_verify import verify_assertions


class AssertionFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d2-');cls.root=Path(cls.temp.name)
        cls.project=cls.root/'project';src=cls.project/'src/test/java/probe';src.mkdir(parents=True)
        for path in (Path(__file__).parent/'fixtures/d2').glob('*.java'):shutil.copyfile(path,src/path.name)
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs';cls.classpath=[]
        for item in core.read(vendor/'manifest.json'):
            if hashfile(vendor/item['file'])!=item['sha256']:raise ValueError('TEST_LIBRARY_HASH_MISMATCH')
            cls.classpath.append(str(vendor/item['file']))
        cls.analysis=cls.root/'analysis';analyze(cls.project,cls.analysis,release=17,classpath=cls.classpath,selectors=['src/test/java/probe/SimpleCase.java'])
        cls.compiler=cls.root/'compiler';analyze_snapshot(cls.analysis,cls.compiler)
        cls.before=hashfile(cls.compiler/'index/semantic.db');cls.bundle=cls.root/'simple'
        cls.report=build_assertions(cls.compiler,cls.bundle,['src/test/java/probe/SimpleCase.java'])
        cls.complex_bundle=cls.root/'complex';build_assertions(cls.compiler,cls.complex_bundle,['src/test/java/probe/ConcreteCase.java'])
        cls.complex=core.read(cls.complex_bundle/'assertion-facts.json');cls.discovery=core.read(cls.complex_bundle/'test-discovery.json')
        cls.golden=cls.root/'golden.json'
        def row(source,signature,roles,comparison):return {'source':source,'signature':'junit.framework.TestCase.'+signature,'roles':roles,'comparison':comparison,'observation':'NONE'}
        core.write(cls.golden,{'sourceHashes':{'src/test/java/probe/SimpleCase.java':hashfile(src/'SimpleCase.java')},'tests':[
            {'className':'probe.SimpleCase','name':'testOne','assertions':[
                row('assertEquals(1, 2)','assertEquals(int,int)',{'expected':'1','actual':'2'},'PRIMITIVE_EQUALS'),
                row('assertNotNull(null)','assertNotNull(java.lang.Object)',{'actual':'null'},'NOT_NULL')]},
            {'className':'probe.SimpleCase','name':'testTwo','assertions':[
                row('assertEquals((Object) "a", (Object) "b")','assertEquals(java.lang.Object,java.lang.Object)',{'expected':'(Object) "a"','actual':'(Object) "b"'},'OBJECT_EQUALS')]}]})

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def mutated(self,name):
        out=self.root/name;shutil.copytree(self.bundle,out);return out

    def rehash(self,root):
        manifest=core.read(root/'manifest.json')
        for name in manifest['artifacts']:manifest['artifacts'][name]=hashfile(root/name)
        manifest['contentId']=core.digest({k:v for k,v in manifest.items() if k!='contentId'});core.write(root/'manifest.json',manifest)

    def preview(self,root):
        discovery=core.read(root/'test-discovery.json');facts=core.read(root/'assertion-facts.json')
        lines=['# D2 assertion preview','','Static bound calls; Java tests were not executed. No input/value propagation.','']
        for t in discovery['tests']:
            lines.extend(['## '+t['className']+'#'+t['name'],''])
            for a in sorted((a for a in facts['assertions'] if a['testId']==t['testId']),key=lambda a:a['anchor']['span']['start']):lines.append('- `'+a['source']+'` — '+a['comparison']['kind']+('; '+a['observation'] if a['observation']!='NONE' else ''))
            lines.append('')
        core.md(root/'assertions.preview.md','\n'.join(lines)+'\n')

    def change(self,name,mutator,error):
        root=self.mutated(name);facts=core.read(root/'assertion-facts.json');mutator(facts)
        core.write(root/'assertion-facts.json',facts);self.rehash(root)
        with self.assertRaisesRegex(ValueError,error):verify_assertions(self.compiler,root,self.golden)

    def test_static_pipeline_and_independent_golden(self):
        self.assertEqual((2,3),(self.report['tests'],self.report['assertions']))
        with patch('subprocess.run',side_effect=AssertionError('verification must be static')):
            result=verify_assertions(self.compiler,self.bundle,self.golden)
        self.assertEqual('PASS',result['status']);self.assertEqual(self.before,hashfile(self.compiler/'index/semantic.db'))

    def test_existing_enrichment_discovers_junit3_without_annotation_gap(self):
        db=SemanticIndex(self.compiler,read_only=True)
        try:
            rows=db.db.execute('SELECT t.framework,c.payload FROM tests t JOIN test_semantic_contracts c ON c.symbol_id=t.symbol_id').fetchall()
            self.assertEqual(2,len(rows))
            for row in rows:
                self.assertEqual('JUnit3',row['framework'])
                self.assertNotIn('TEST_ANNOTATION_UNCONFIRMED',{g['kind'] for g in json.loads(row['payload'])['gaps']})
        finally:db.close()

    def test_inherited_test_override_fixture_and_suite_boundary(self):
        tests={t['name']:t for t in self.discovery['tests']}
        self.assertEqual(8,len(tests));self.assertTrue(tests['testInherited']['inherited'])
        self.assertFalse(tests['testOverride']['inherited']);self.assertTrue(tests['testRoles']['fixtures'])
        self.assertIn('CUSTOM_SUITE_NOT_EXECUTED',{b['code'] for b in self.discovery['boundaries']})
        self.assertTrue(any(a['source']=='assertFalse(false)' for a in self.complex['assertions']))
        self.assertFalse(any(a['source']=='assertTrue(true)' for a in self.complex['assertions']))

    def test_ordinary_test_prefix_and_ineligible_signatures_are_excluded(self):
        with EvidenceView(self.compiler) as view:
            d=discover_junit3(view.material.index,files=['src/test/java/probe/Ordinary.java'])
        self.assertEqual([],d['tests']);self.assertTrue(d['rejected'])
        names={r['name'] for r in self.discovery['rejected']}
        self.assertTrue({'testWrongReturn','testWithArgument','testProtected','testStatic'}<=names)

    def test_custom_same_name_and_float_delta_remain_uninterpreted(self):
        rejected={c['testId']:c for c in self.complex['uninterpretedCandidates']}
        self.assertEqual(2,len(rejected));self.assertEqual({'NOT_RECOGNIZED_FRAMEWORK','UNSUPPORTED_SIGNATURE'},{c['status'] for c in rejected.values()})
        self.assertFalse(any('CustomAssertions.assertEquals' in a['source'] for a in self.complex['assertions']))

    def test_all_supported_owner_forms_and_message_parameter_roles(self):
        owners={a['binding']['merged']['compilerTarget']['owner'] for a in self.complex['assertions']}
        self.assertTrue({'junit.framework.TestCase','junit.framework.Assert','org.junit.Assert'}<=owners)
        msg=next(a for a in self.complex['assertions'] if a['source']=='assertEquals("message", 3, 4)')
        self.assertEqual({'message':'"message"','expected':'3','actual':'4'},{k:v['source'] for k,v in msg['roles'].items()})

    def test_reference_identity_boolean_and_exact_class_are_distinct(self):
        kinds={a['comparison']['kind'] for a in self.complex['assertions']}
        self.assertTrue({'REFERENCE_SAME','BOOLEAN_EQUALS','OBJECT_EQUALS','PRIMITIVE_EQUALS','NOT_NULL','IS_NULL'}<=kinds)
        exact=next(a for a in self.complex['assertions'] if a['testName']=='testExactClass')
        self.assertEqual('EXACT_RUNTIME_CLASS',exact['observation'])

    def test_deferred_assertion_has_separate_region_and_no_runtime_claim(self):
        calls=[a for a in self.complex['assertions'] if a['testName']=='testDeferred']
        self.assertEqual(2,len(calls));self.assertEqual(2,len({a['regionId'] for a in calls}))
        self.assertEqual({'DEFERRED','REGION_LOCAL'},{a['executionMode'] for a in calls})
        self.assertEqual({'NOT_EXECUTED'},{a['executionStatus'] for a in calls})

    def test_nested_type_and_fully_qualified_framework_call(self):
        out=self.root/'nested';build_assertions(self.compiler,out,['src/test/java/probe/Outer.java'])
        discovery=core.read(out/'test-discovery.json');facts=core.read(out/'assertion-facts.json')
        self.assertEqual(1,len(discovery['tests']));self.assertEqual('probe.Outer.Nested',discovery['tests'][0]['className'])
        self.assertEqual(1,len(facts['assertions']))

    def test_object_qualified_static_call_preserves_receiver_evaluation(self):
        data=read_expressions(self.compiler,['src/test/java/probe/ConcreteCase.java'])
        call=next(e for e in data['expressions'].values() if e['source']=='receiver.assertEquals(1, 2)')
        receiver=next(e for e in data['expressions'].values() if e['nodeId']==call['links']['receiverId'])
        self.assertNotEqual('TYPE_QUALIFIER_NO_EVALUATION',receiver.get('evaluationClassification'))
        self.assertIn(receiver['exprId'],{e['exprId'] for e in data['events'].values()})
        qualifier=next(e for e in data['expressions'].values() if e['source']=='org.junit.Assert')
        self.assertEqual('TYPE_QUALIFIER_NO_EVALUATION',qualifier.get('evaluationClassification'))

    def test_deleted_assertion_is_rejected_after_rehash(self):
        self.change('deleted',lambda f:f['assertions'].pop(),'ASSERTION_OCCURRENCE_COVERAGE_FAILED')

    def test_duplicated_assertion_is_rejected_after_rehash(self):
        self.change('duplicated',lambda f:f['assertions'].append(copy.deepcopy(f['assertions'][0])),'ASSERTION_OCCURRENCE_DUPLICATED')

    def test_expected_actual_swap_is_rejected_after_rehash(self):
        def mutate(f):
            a=next(a for a in f['assertions'] if 'expected' in a['roles']);a['roles']['expected'],a['roles']['actual']=a['roles']['actual'],a['roles']['expected']
        self.change('roles',mutate,'ASSERTION_ARGUMENT_ROLE_MISMATCH')

    def test_comparison_change_is_rejected_after_rehash(self):
        self.change('comparison',lambda f:f['assertions'][0]['comparison'].update(kind='REFERENCE_SAME'),'ASSERTION_COMPARISON_MISMATCH')

    def test_event_order_change_is_rejected_after_rehash(self):
        self.change('order',lambda f:f['assertions'][0].update(orderWithinRegion=999),'ASSERTION_EVENT_RELATION_MISMATCH')

    def test_fake_trust_or_library_identity_is_rejected_after_rehash(self):
        self.change('trust',lambda f:f['assertions'][0]['binding']['merged'].update(trusted=False),'ASSERTION_EVIDENCE_MISMATCH')
        self.change('library',lambda f:f['assertions'][0]['library'].update(sha256='0'*64),'ASSERTION_EVIDENCE_MISMATCH')

    def test_deleted_test_is_rejected_by_independent_golden(self):
        root=self.mutated('missing-test');discovery=core.read(root/'test-discovery.json');removed=discovery['tests'].pop()
        facts=core.read(root/'assertion-facts.json');facts['assertions']=[a for a in facts['assertions'] if a['testId']!=removed['testId']]
        core.write(root/'test-discovery.json',discovery);core.write(root/'assertion-facts.json',facts);self.preview(root);self.rehash(root)
        with self.assertRaisesRegex(ValueError,'GOLDEN_TEST_DISCOVERY_MISMATCH'):verify_assertions(self.compiler,root,self.golden)

    def test_golden_expected_value_change_is_detected_independently(self):
        root=self.root/'changed-golden.json';gold=core.read(self.golden);gold['tests'][0]['assertions'][0]['roles']['expected']='99';core.write(root,gold)
        with self.assertRaisesRegex(ValueError,'GOLDEN_ASSERTION_RELATION_MISMATCH'):verify_assertions(self.compiler,self.bundle,root)

    def test_wrong_index_snapshot_and_source_hash_are_rejected(self):
        root=self.mutated('wrong-revision');manifest=core.read(root/'manifest.json');manifest['compilerEvidenceRevision']='wrong';core.write(root/'manifest.json',manifest);self.rehash(root)
        with self.assertRaisesRegex(ValueError,'COMPILER_REVISION_MISMATCH'):verify_assertions(self.compiler,root,self.golden)
        copied=self.root/'wrong-source';shutil.copytree(self.compiler,copied)
        (copied/'source/src/test/java/probe/SimpleCase.java').write_text('class Wrong {}',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH_MISMATCH'):build_assertions(copied,self.root/'wrong-source-out',['src/test/java/probe/SimpleCase.java'])

    def test_deterministic_repeat_move_and_no_overwrite(self):
        repeat=self.root/'repeat';build_assertions(self.compiler,repeat,['src/test/java/probe/SimpleCase.java'])
        self.assertEqual(core.read(self.bundle/'manifest.json')['contentId'],core.read(repeat/'manifest.json')['contentId'])
        moved=self.root/'moved';shutil.copytree(self.bundle,moved);self.assertEqual('PASS',verify_assertions(self.compiler,moved,self.golden)['status'])
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):build_assertions(self.compiler,self.bundle)
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):build_assertions(self.compiler,self.compiler/'nested')

    def test_library_hash_identity_does_not_accept_source_lookalike(self):
        with EvidenceView(self.compiler) as view:
            target={'owner':'junit.framework.TestCase','origin':{'kind':'SOURCE','declaration':{'file':'fake.java'}}}
            self.assertIsNone(view.libraries.identity(target,next(iter(view.environments))))

    def test_uninterpreted_call_cannot_be_silently_deleted(self):
        root=self.root/'missing-candidate';shutil.copytree(self.complex_bundle,root)
        facts=core.read(root/'assertion-facts.json');facts['uninterpretedCandidates'].pop();core.write(root/'assertion-facts.json',facts);self.rehash(root)
        with self.assertRaisesRegex(ValueError,'UNINTERPRETED_CANDIDATE_COVERAGE_FAILED'):verify_assertions(self.compiler,root)

    def test_preview_and_rule_provenance_cannot_be_forged_after_rehash(self):
        root=self.mutated('preview');core.md(root/'assertions.preview.md','FORGED');self.rehash(root)
        with self.assertRaisesRegex(ValueError,'ASSERTION_PREVIEW_MISMATCH'):verify_assertions(self.compiler,root,self.golden)
        self.change('rule',lambda f:f['assertions'][0]['rule'].update(ruleId='invented-rule'),'ASSERTION_RULE_PROVENANCE_MISMATCH')


class DependencyNegatives(unittest.TestCase):
    def test_missing_dependency_and_spoofed_testcase_are_not_confirmed(self):
        with tempfile.TemporaryDirectory(prefix='jtcc-d2-missing-') as temp:
            root=Path(temp);project=root/'project';src=project/'src/test/java/p/Case.java';src.parent.mkdir(parents=True)
            src.write_text('package p; class Case extends junit.framework.TestCase { public void testOne(){assertNotNull(null);} }',encoding='utf-8')
            analysis=root/'analysis';analyze(project,analysis,release=17);compiler=root/'compiler';analyze_snapshot(analysis,compiler)
            build_assertions(compiler,root/'missing',['src/test/java/p/Case.java'])
            self.assertEqual([],core.read(root/'missing/test-discovery.json')['tests'])
            self.assertEqual([],core.read(root/'missing/assertion-facts.json')['assertions'])
            spoof=project/'src/test/java/junit/framework/TestCase.java';spoof.parent.mkdir(parents=True)
            spoof.write_text('package junit.framework; public class TestCase {public static void assertNotNull(Object v){}}',encoding='utf-8')
            analysis2=root/'analysis2';analyze(project,analysis2,release=17);compiler2=root/'compiler2';analyze_snapshot(analysis2,compiler2)
            build_assertions(compiler2,root/'spoof',['src/test/java/p/Case.java'])
            self.assertEqual([],core.read(root/'spoof/test-discovery.json')['tests'])
            self.assertEqual([],core.read(root/'spoof/assertion-facts.json')['assertions'])


if __name__=='__main__':unittest.main()
