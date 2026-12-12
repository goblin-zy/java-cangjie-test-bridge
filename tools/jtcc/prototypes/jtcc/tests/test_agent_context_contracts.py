"""D4 semantic mapping, independence and hash-refreshed mutations."""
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
from agent_context.expression_facts import hashfile
from agent_context.assertion_pipeline import build_assertions
from agent_context.origin_pipeline import build_origins
from agent_context.contract_pipeline import publish_contract
from agent_context.contract_verify import verify_contract
from agent_context.contract_evidence import export_contract_evidence,verify_contract_evidence


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d4-');cls.root=Path(cls.temp.name);project=cls.root/'project'
        for p in (Path(__file__).parent/'fixtures/d3').glob('*.java'):
            target=project/('src/main/java/probe' if p.name=='Api.java' else 'src/test/java/probe')/p.name
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
        shutil.copy2(Path(__file__).parent/'fixtures/d4/MultipleCase.java',project/'src/test/java/probe/MultipleCase.java')
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs';cls.cp=[str(vendor/r['file']) for r in core.read(vendor/'manifest.json')]
        analysis=cls.root/'analysis';analyze(project,analysis,release=17,classpath=cls.cp,selectors=['src/test/java/probe/*Case.java'])
        cls.index=cls.root/'compiler';analyze_snapshot(analysis,cls.index)
        cls.d2=cls.root/'assertions';build_assertions(cls.index,cls.d2)
        cls.d3=cls.root/'origins';build_origins(cls.index,cls.d2,cls.d3)
        cls.bundle=cls.root/'contract';cls.report=publish_contract(cls.index,cls.d3,cls.bundle)
        cls.doc=core.read(cls.bundle/'contract.json');cls.before=hashfile(cls.index/'index/semantic.db')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def case_record(self,name):return next(t for t in self.doc['tests'] if t['name']==name)

    def rehash(self,root):
        manifest=core.read(root/'manifest.json')
        for name in manifest['artifacts']:manifest['artifacts'][name]=hashfile(root/name)
        manifest['contentId']=core.digest({k:v for k,v in manifest.items() if k!='contentId'});core.write(root/'manifest.json',manifest)

    def mutate(self,name,change,reason,file='contract.json'):
        root=self.root/name;shutil.copytree(self.bundle,root);data=core.read(root/file);change(data);core.write(root/file,data);self.rehash(root)
        with self.assertRaisesRegex(ValueError,reason):verify_contract(self.index,root)

    def test_independent_check_does_not_call_builder(self):
        with patch('agent_context.contract_builder.build_contracts',side_effect=AssertionError('no builder')),patch('subprocess.run',side_effect=AssertionError('no runtime')):
            result=verify_contract(self.index,self.bundle)
        self.assertEqual('PASS_STRUCTURAL_ONLY',result['status']);self.assertEqual(self.before,hashfile(self.index/'index/semantic.db'))

    def test_multiple_project_roots_are_not_forced_to_one_api(self):
        t=self.case_record('testTwoApis');roots=[c for c in t['projectCallCandidates'] if c['isDataflowRoot']]
        self.assertEqual(2,len(roots));self.assertEqual(4,len(t['setupInputs']))
        self.assertEqual({'expected','actual'},{role for c in roots for r in c['assertionReachability'] for role in r['roles']})

    def test_region_sequence_comes_from_order_evidence(self):
        for t in self.doc['tests']:
            for r in t['regions'].values():
                if r['eventSequence'] is not None:self.assertEqual(list(range(len(r['eventSequence']))),[self.doc['events'][e]['orderWithinRegion'] for e in r['eventSequence']])

    def test_partial_and_deferred_regions_keep_conditions(self):
        t=self.case_record('testBranch');self.assertTrue(all(r['eventSequence'] is None for r in t['regions'].values()))
        d=self.case_record('testDeferred');self.assertIn('DEFERRED_INVOCATION_NOT_ESTABLISHED',{r['entryCondition'] for r in d['regions'].values()})

    def test_literals_are_typed_without_evaluating_hex(self):
        t=self.case_record('testLiterals');literal=[v['literal'] for v in self.doc['values'].values() if v['testId']==t['testId'] and v['literal']]
        self.assertTrue(any(l['literalKind']=='INTEGER' and type(l['typedValue']) is int and l['typedValue']==1 for l in literal))
        self.assertTrue(any(l['literalKind']=='STRING' and l['typedValue']=='1' for l in literal))
        self.assertTrue(any(l['javaToken']=='0x10' and l['typedValue'] is None for l in literal))

    def test_preview_binds_once_and_numbers_are_not_strings(self):
        text=(self.bundle/'contract.preview.md').read_text(encoding='utf-8')
        self.assertIn('INTEGER 1',text);self.assertIn('STRING "1"',text);self.assertNotIn('local v1 -> local v1',text)
        self.assertNotIn('INTEGER "1"',text)

    def test_fixture_and_helper_boundaries_have_evidence(self):
        t=self.case_record('testFixture');self.assertTrue(t['fixtures'][0]['sourceAnchorRef'])
        self.assertIn('FIXTURE_EFFECT_NOT_ANALYZED',{g['code'] for g in t['coverageGaps']})
        helper=self.case_record('testHelperOnly');self.assertEqual([],helper['assertions']);self.assertIn('HELPER_BODY_NOT_ANALYZED',{g['code'] for g in helper['coverageGaps']})

    def test_inherited_source_event_is_contextualized(self):
        tests=[t for t in self.doc['tests'] if t['name']=='testInheritedState'];self.assertEqual(2,len(tests))
        self.assertFalse(set(tests[0]['retainedEventSet'])&set(tests[1]['retainedEventSet']))

    def test_trailing_effects_and_unknown_contents_retained(self):
        t=self.case_record('testTrailingEffect');self.assertTrue(t['effects']);self.assertTrue(set(e['eventRef'] for e in t['effects'])<=set(t['retainedEventSet']))
        alias=self.case_record('testAlias');self.assertEqual('UNKNOWN',alias['assertions'][0]['observationStates']['actual']['state']['contentStatus'])

    def test_missing_event_and_merged_result_are_rejected(self):
        self.mutate('event',lambda d:d['events'].pop(next(iter(d['events']))),'CONTRACT_EVENT_COVERAGE_OR_ORDER_MISMATCH')
        def change(d):
            records=list(d['events'].values());records[0]['sourceResultToken']=records[1]['sourceResultToken']
        self.mutate('merged',change,'CONTRACT_EVENT_COVERAGE_OR_ORDER_MISMATCH')

    def test_swapped_roles_and_faked_result_are_rejected(self):
        def roles(d):
            a=next(a for t in d['tests'] for a in t['assertions'] if a['expectedValueId']);a['actualValueId'],a['expectedValueId']=a['expectedValueId'],a['actualValueId']
        self.mutate('roles',roles,'CONTRACT_ASSERTION_ROLE_OR_STATE_MISMATCH')
        self.mutate('result',lambda d:next(iter(d['values'].values())).update(referenceToken='fake-runtime-object'),'CONTRACT_VALUE_DERIVATION_MISMATCH')

    def test_gap_and_effect_deletion_rejected(self):
        self.mutate('gap',lambda d:next(t for t in d['tests'] if t['coverageGaps'])['coverageGaps'].pop(),'CONTRACT_EFFECT_OR_GAP_COVERAGE_FAILED')
        self.mutate('effect',lambda d:next(t for t in d['tests'] if t['effects'])['effects'].pop(),'CONTRACT_EFFECT_OR_GAP_COVERAGE_FAILED')

    def test_unknown_region_cannot_be_promoted(self):
        def change(d):
            r=next(r for t in d['tests'] for r in t['regions'].values() if r['status']=='PARTIAL');r['entryCondition']='NORMAL_COMPLETION_ONLY'
        self.mutate('promote',change,'CONTRACT_REGION_SEQUENCE_MISMATCH')

    def test_integer_cannot_be_retyped_string_or_boolean(self):
        def change(d):next(v for v in d['values'].values() if v['literal'] and v['literal']['literalKind']=='INTEGER')['literal']['typedValue']='1'
        self.mutate('string',change,'CONTRACT_LITERAL_TYPE_MISMATCH')
        def boolean(d):next(v for v in d['values'].values() if v['literal'] and v['literal']['literalKind']=='INTEGER')['literal']['typedValue']=True
        self.mutate('boolean',boolean,'CONTRACT_LITERAL_TYPE_MISMATCH')

    def test_self_consistent_forged_event_order_is_rejected(self):
        def change(d):
            r=next(r for t in d['tests'] for r in t['regions'].values() if r['eventSequence'] and len(r['eventSequence'])>2);r['eventSequence'].reverse()
            for i,ref in enumerate(r['eventSequence']):d['events'][ref]['orderWithinRegion']=i;d['events'][ref]['predecessorRefs']=[r['eventSequence'][i-1]] if i else []
        self.mutate('order',change,'CONTRACT_EVENT_COVERAGE_OR_ORDER_MISMATCH')

    def test_evidence_anchor_cannot_be_forged(self):
        self.mutate('anchor',lambda d:next(iter(d['entries'].values()))['anchor']['span'].update(start=99999),'CONTRACT_EVIDENCE_MAP_MISMATCH','evidence-map.json')

    def test_input_state_and_unjustified_entry_selection_rejected(self):
        def state(d):next(t for t in d['tests'] if t['setupInputs'])['setupInputs'][0]['stateAtInvocation']['state']={'contentStatus':'RUNTIME_CONFIRMED'}
        self.mutate('state',state,'CONTRACT_PROJECT_INPUT_RELATION_MISMATCH')
        self.mutate('entry',lambda d:next(t for t in d['tests'] if t['projectCallCandidates'])['projectCallCandidates'].pop(),'CONTRACT_PROJECT_INPUT_RELATION_MISMATCH')

    def test_repeat_move_parent_and_no_overwrite(self):
        repeat=self.root/'repeat';publish_contract(self.index,self.d3,repeat)
        self.assertEqual(core.read(repeat/'manifest.json')['contentId'],core.read(self.bundle/'manifest.json')['contentId'])
        moved=self.root/'moved';shutil.copytree(self.bundle,moved);verify_contract(self.index,moved,origins=self.d3)
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):publish_contract(self.index,self.d3,self.bundle)

    def test_minimum_evidence_is_static_and_movable(self):
        out=self.root/'evidence';export_contract_evidence(self.index,self.bundle,out)
        with patch('subprocess.run',side_effect=AssertionError('no runtime')):result=verify_contract_evidence(out)
        self.assertEqual('PASS_STRUCTURAL_ONLY',result['status'])

    def test_business_implementation_claim_is_rejected_by_schema(self):
        from jsonschema.exceptions import ValidationError
        out=self.root/'business-claim';shutil.copytree(self.bundle,out);doc=core.read(out/'contract.json')
        doc['implementationSemantics']['notes']=['Chunk.equals compares fields'];core.write(out/'contract.json',doc);self.rehash(out)
        with self.assertRaises(ValidationError):verify_contract(self.index,out)

    def test_no_assertion_helper_cannot_receive_invented_assertion(self):
        def change(d):
            helper=next(t for t in d['tests'] if t['name']=='testHelperOnly');helper['assertions'].append(copy.deepcopy(next(t for t in d['tests'] if t['assertions'])['assertions'][0]))
        self.mutate('invented',change,'CONTRACT_ASSERTION_COVERAGE_FAILED')

    def test_report_and_preview_cannot_be_changed_after_rehash(self):
        self.mutate('report',lambda r:r.update(executionStatus='EXECUTED'),'CONTRACT_REPORT_MISMATCH','report.json')
        out=self.root/'preview';shutil.copytree(self.bundle,out);core.md(out/'contract.preview.md','FAKE');self.rehash(out)
        with self.assertRaisesRegex(ValueError,'CONTRACT_PREVIEW_MISMATCH'):verify_contract(self.index,out)


if __name__=='__main__':unittest.main()
