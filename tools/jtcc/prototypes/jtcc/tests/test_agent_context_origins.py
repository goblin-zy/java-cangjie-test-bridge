"""D3 relation oracles, conservative effects, mutations and offline rechecking."""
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
from agent_context.assertion_pipeline import build_assertions
from agent_context.origin_pipeline import build_origins
from agent_context.origin_verify import verify_origins,compact_origin
from agent_context.origin_evidence import export_origin_evidence,verify_origin_evidence
from agent_context.expression_facts import hashfile


class OriginFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d3-');cls.root=Path(cls.temp.name);project=cls.root/'project'
        for source in (Path(__file__).parent/'fixtures/d3').glob('*.java'):
            destination=project/('src/main/java/probe' if source.name=='Api.java' else 'src/test/java/probe')/source.name
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,destination)
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs'
        cls.cp=[str(vendor/r['file']) for r in core.read(vendor/'manifest.json')]
        for r in core.read(vendor/'manifest.json'):
            if hashfile(vendor/r['file'])!=r['sha256']:raise ValueError('TEST_LIBRARY_HASH_MISMATCH')
        analysis=cls.root/'analysis';analyze(project,analysis,release=17,classpath=cls.cp,selectors=['src/test/java/probe/*Case.java'])
        cls.index=cls.root/'compiler';analyze_snapshot(analysis,cls.index)
        cls.parent=cls.root/'assertions';build_assertions(cls.index,cls.parent)
        cls.bundle=cls.root/'origins';cls.before=hashfile(cls.index/'index/semantic.db');cls.report=build_origins(cls.index,cls.parent,cls.bundle)
        cls.data=core.read(cls.bundle/'value-origins.json');cls.facts=core.read(cls.parent/'assertion-facts.json');cls.discovery=core.read(cls.parent/'test-discovery.json')
        cls.slices=core.read(cls.bundle/'semantic-slices.json')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def record_for_test(self,name,cls='probe.OriginCase'):
        test=next(t for t in self.discovery['tests'] if t['name']==name and t['className']==cls)
        return next(t for t in self.data['tests'] if t['testId']==test['testId'])

    def nodes(self,name,source=None,cls='probe.OriginCase'):
        t=self.record_for_test(name,cls)
        return [self.data['values'][v] for v in t['valueIds'] if source is None or self.data['values'][v]['source']==source]

    def links(self,name,cls='probe.OriginCase'):
        return sorted(self.record_for_test(name,cls)['assertions'],key=lambda l:self.data['values'][next(iter(l['roles'].values()))]['anchor']['span']['start'])

    def changed(self,name,mutate,error,file='value-origins.json'):
        out=self.root/name;shutil.copytree(self.bundle,out);value=core.read(out/file);mutate(value);core.write(out/file,value)
        manifest=core.read(out/'manifest.json')
        for p in manifest['artifacts']:manifest['artifacts'][p]=hashfile(out/p)
        manifest['contentId']=core.digest({k:v for k,v in manifest.items() if k!='contentId'});core.write(out/'manifest.json',manifest)
        with self.assertRaisesRegex(ValueError,error):verify_origins(self.index,out)

    def test_independent_verifier_never_calls_producer_or_subprocess(self):
        with patch('subprocess.run',side_effect=AssertionError('no execution')),patch('agent_context.value_origin_tracer.trace_origins',side_effect=AssertionError('no generator')),patch('agent_context.semantic_slicer.build_slices',side_effect=AssertionError('no slicer')):
            result=verify_origins(self.index,self.bundle)
        self.assertEqual('PASS_STRUCTURAL_ONLY',result['status']);self.assertEqual(self.before,hashfile(self.index/'index/semantic.db'))

    def test_reassignment_uses_evaluation_time_definition(self):
        reads=self.nodes('testReassign','n');reads.sort(key=lambda v:v['anchor']['span']['start'])
        self.assertEqual([1,2],[v['version'] for v in reads])
        self.assertEqual([{'literal':'1','kind':'INTEGER'},{'literal':'2','kind':'INTEGER'}],[compact_origin(self.data['values'],v['valueId']) for v in reads])
        self.assertNotEqual(reads[0]['definitionValueId'],reads[1]['definitionValueId'])

    def test_same_spelling_in_disjoint_scopes_uses_declaration_identity(self):
        reads=self.nodes('testShadow','x')
        self.assertEqual(2,len({r['declarationNodeId'] for r in reads}));self.assertEqual({1},{r['version'] for r in reads})

    def test_alias_write_invalidates_contents_without_erasing_reference_origin(self):
        a=self.nodes('testAlias','a');b=self.nodes('testAlias','b')
        self.assertEqual(1,len({v['referenceIdentityId'] for v in a+b}))
        later=max(a,key=lambda v:v['anchor']['span']['start'])
        self.assertEqual('UNKNOWN',later['stateAtEvaluation']['contentStatus']);self.assertTrue(later['stateAtEvaluation']['barrierEventIds'])
        reference=self.data['references'][later['referenceIdentityId']]
        self.assertEqual('ARRAYLIST_EMPTY_CONSTRUCTOR',reference['initialCollection']['construction'])

    def test_unknown_helper_call_preserved_and_contents_invalidated(self):
        record=self.record_for_test('testUnknown');self.assertIn('HELPER_BODY_NOT_ANALYZED',{g['code'] for g in record['gaps']})
        later=max(self.nodes('testUnknown','a'),key=lambda v:v['anchor']['span']['start'])
        self.assertEqual('UNKNOWN',later['stateAtEvaluation']['contentStatus'])

    def test_role_observation_reflects_later_argument_side_effect(self):
        link=self.links('testArgumentOrder')[0];early=self.data['values'][link['roles']['expected']]
        self.assertEqual('KNOWN_INITIAL_ELEMENTS',early['stateAtEvaluation']['contentStatus'])
        self.assertEqual('UNKNOWN',link['observations']['expected']['state']['contentStatus'])

    def test_branch_and_loop_do_not_propagate_linear_constants(self):
        for name in ['testBranch','testLoop']:
            self.assertEqual({'UNKNOWN_REGION_CONTEXT'},{n['status'] for n in self.nodes(name)})
            self.assertTrue(any(g['code']=='REGION_ORDER_UNSUPPORTED' for g in self.record_for_test(name)['gaps']))

    def test_lambda_capture_not_evaluated_in_outer_environment(self):
        record=self.record_for_test('testDeferred')
        self.assertIn('DEFERRED_ENTRY_UNKNOWN',{g['code'] for g in record['gaps']})
        captured=self.nodes('testDeferred','a')[0]
        self.assertEqual('UNKNOWN_REGION_CONTEXT',captured['status']);self.assertIsNone(captured['referenceIdentityId'])

    def test_varargs_array_is_symbolic_not_flattened(self):
        factory=self.nodes('testVarargs','Arrays.asList(values)')[0]
        self.assertFalse(factory['collection']['elementsKnown']);self.assertIsNone(factory['collection']['elements'])

    def test_three_collection_constructions_remain_distinct(self):
        c=[v['collection'] for v in self.nodes('testThreeKinds') if v['collection']]
        self.assertEqual({'FIXED_SIZE_ARRAY_VIEW','IMMUTABLE_EMPTY','MUTABLE'},{v['mutability'] for v in c})
        refs=[v['referenceIdentityId'] for v in self.nodes('testThreeKinds') if v['collection']]
        self.assertEqual(3,len(set(refs)))

    def test_anonymous_arraylist_initializer_is_not_claimed_empty(self):
        ctor=next(v for v in self.nodes('testAnonymousCollection') if v['kind']=='CONSTRUCTOR_RESULT')
        self.assertIsNone(ctor['collection']);self.assertEqual('UNKNOWN',ctor['stateAtEvaluation']['contentStatus'])

    def test_helper_assertion_coverage_gap_does_not_invent_direct_assertions(self):
        record=self.record_for_test('testHelperOnly');self.assertEqual([],record['assertions'])
        self.assertIn('HELPER_BODY_NOT_ANALYZED',{g['code'] for g in record['gaps']})
        self.assertTrue(next(s for s in self.slices['tests'] if s['testId']==record['testId'])['eventIds'])

    def test_trailing_effect_is_kept_in_whole_member_slice(self):
        call=self.nodes('testTrailingEffect','a.add("after")')[0];record=self.record_for_test('testTrailingEffect')
        merged=next(s for s in self.slices['tests'] if s['testId']==record['testId'])
        self.assertIn(call['eventId'],merged['eventIds']);self.assertIn(call['eventId'],merged['barrierEventIds'])

    def test_field_write_creates_barrier_not_local_constant(self):
        write=self.nodes('testHeapWrite','holder = a')[0]
        self.assertEqual('HEAP_OR_NONLOCAL_WRITE',write['reason'])
        actual=self.data['values'][self.links('testHeapWrite')[0]['roles']['actual']]
        self.assertEqual('UNKNOWN',actual['stateAtEvaluation']['contentStatus'])

    def test_increment_does_not_reuse_stale_literal(self):
        actual=self.data['values'][self.links('testIncrement')[0]['roles']['actual']]
        definition=self.data['values'][actual['definitionValueId']]
        self.assertEqual(2,actual['version']);self.assertEqual('UPDATE_UNKNOWN',definition['operation'])
        self.assertEqual('UNKNOWN',definition['status'])

    def test_inherited_declaration_has_separate_test_context_state(self):
        a=self.record_for_test('testInheritedState','probe.FirstCase');b=self.record_for_test('testInheritedState','probe.SecondCase')
        self.assertNotEqual(a['testId'],b['testId']);self.assertFalse(set(a['valueIds'])&set(b['valueIds']))

    def test_fixture_effect_is_explicit_unknown(self):
        record=self.record_for_test('testFixture','probe.FixtureCase');self.assertIn('FIXTURE_EFFECT_NOT_ANALYZED',{g['code'] for g in record['gaps']})
        actual=self.data['values'][record['assertions'][0]['roles']['actual']]
        self.assertEqual('UNKNOWN',actual['status'])

    def test_independent_simple_golden(self):
        parent=self.root/'simple-parent';source='src/test/java/probe/SimpleOriginCase.java';build_assertions(self.index,parent,[source])
        out=self.root/'simple-origins';build_origins(self.index,parent,out)
        gold=self.root/'simple-golden.json'
        core.write(gold,{'sourceHashes':{source:hashfile(self.index/'source'/source)},'tests':[{
            'className':'probe.SimpleOriginCase','name':'testSimple','entryOwner':'probe.Api','entryName':'combine',
            'entryArguments':[{'initialOrigin':{'collection':'ARRAYS_AS_LIST','mutability':'FIXED_SIZE_ARRAY_VIEW','elements':[{'literal':'x','kind':'STRING'}]},'contentAtCall':'KNOWN_INITIAL_ELEMENTS'},
                              {'initialOrigin':{'collection':'COLLECTIONS_EMPTY_LIST','mutability':'IMMUTABLE_EMPTY','elements':[]},'contentAtCall':'KNOWN_INITIAL_ELEMENTS'}],
            'callCounts':[],'assertions':[{'comparison':'NOT_NULL','observation':'NONE','roles':{'actual':{'entry':True}}}]}]})
        self.assertEqual('PASS',verify_origins(self.index,out,gold)['status'])

    def test_missing_origin_rejected_after_rehash(self):
        self.changed('missing',lambda d:d['values'].pop(next(iter(d['values']))),'ORIGIN_VALUE_COVERAGE_FAILED')

    def test_swapped_call_arguments_rejected_after_rehash(self):
        def mutate(d):
            v=next(v for v in d['values'].values() if v['target'] and v['target'].get('owner')=='probe.Api');v['inputs']['arguments'].reverse()
        self.changed('swap',mutate,'ORIGIN_ARGUMENT_OR_RECEIVER_MISMATCH')

    def test_forged_reaching_definition_rejected_after_rehash(self):
        def mutate(d):
            v=next(v for v in d['values'].values() if v['operation']=='READ');v['definitionValueId']='invented'
        self.changed('definition',mutate,'ORIGIN_DERIVATION_MISMATCH')

    def test_deleted_effect_barrier_rejected_after_rehash(self):
        def mutate(d):next(t for t in d['tests'] if t['barriers'])['barriers'].pop()
        self.changed('barrier',mutate,'ORIGIN_EFFECT_BARRIER_COVERAGE_FAILED|ORIGIN_GAP_COVERAGE_FAILED')

    def test_stale_constant_contents_rejected_after_rehash(self):
        def mutate(d):
            v=next(v for v in d['values'].values() if v['stateAtEvaluation'] and v['stateAtEvaluation']['barrierEventIds']);v['stateAtEvaluation']['contentStatus']='KNOWN_INITIAL_ELEMENTS'
        self.changed('stale',mutate,'ORIGIN_STALE_OBJECT_STATE')

    def test_region_and_context_forgery_rejected_after_rehash(self):
        self.changed('region',lambda d:next(iter(d['values'].values())).update(regionId='wrong'),'ORIGIN_PROVENANCE_MISMATCH')
        self.changed('context',lambda d:next(iter(d['values'].values())).update(testId='wrong'),'ORIGIN_PROVENANCE_MISMATCH')

    def test_gap_cannot_be_silently_removed(self):
        def mutate(d):next(t for t in d['tests'] if t['gaps'])['gaps'].pop()
        self.changed('gap',mutate,'ORIGIN_GAP_COVERAGE_FAILED')

    def test_unknown_region_link_cannot_be_promoted(self):
        def mutate(d):
            test=next(t for t in d['tests'] if t['name']=='testBranch');test['assertions'][0]['status']='REGION_LOCAL_LINKS'
        self.changed('promoted',mutate,'ORIGIN_ASSERTION_STATUS_MISMATCH')

    def test_slice_may_write_event_cannot_be_deleted(self):
        def mutate(d):
            s=next(t for t in d['tests'] if t['barrierEventIds']);s['eventIds'].remove(s['barrierEventIds'][0])
        self.changed('slice',mutate,'SLICE_MEMBER_OR_EFFECT_COVERAGE_FAILED',file='semantic-slices.json')

    def test_determinism_move_and_no_overwrite(self):
        repeat=self.root/'repeat';build_origins(self.index,self.parent,repeat)
        self.assertEqual(core.read(self.bundle/'manifest.json')['contentId'],core.read(repeat/'manifest.json')['contentId'])
        moved=self.root/'moved';shutil.copytree(self.bundle,moved);verify_origins(self.index,moved)
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):build_origins(self.index,self.parent,self.bundle)
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):build_origins(self.index,self.parent,self.index/'child')

    def test_minimal_evidence_rechecks_without_original_jars_or_subprocess(self):
        out=self.root/'evidence';export_origin_evidence(self.index,self.bundle,out)
        moved=self.root/'moved-evidence';shutil.copytree(out,moved)
        blocked={Path(p).resolve() for p in self.cp};original=Path.read_bytes
        def read(path):
            if path.resolve() in blocked:raise AssertionError('original absolute classpath accessed')
            return original(path)
        with patch.object(Path,'read_bytes',read),patch('subprocess.run',side_effect=AssertionError('no JDK required')):
            result=verify_origin_evidence(moved)
        self.assertEqual('PASS_STRUCTURAL_ONLY',result['status'])

    def test_minimal_evidence_tampered_dependency_rejected(self):
        out=self.root/'tampered-evidence';export_origin_evidence(self.index,self.bundle,out)
        next((out/'index-snapshot/dependencies').glob('*.jar')).write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'EVIDENCE_ARTIFACT_HASH_MISMATCH'):verify_origin_evidence(out)


if __name__=='__main__':unittest.main()
