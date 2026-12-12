"""Fresh D6 multi-entry/alias/partial/deferred/fixture context and negative cases."""
from pathlib import Path
import copy,shutil,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
from jtcc_v03 import analyze
from compiler_evidence import analyze_snapshot
from agent_context.expression_facts import hashfile
from agent_context.assertion_pipeline import build_assertions
from agent_context.origin_pipeline import build_origins
from agent_context.contract_pipeline import publish_contract
from agent_context.business_pipeline import publish_business
from agent_context.compact_pipeline import publish_reading
from agent_context.compact_verify import verify_reading
from agent_context.compact_evidence import export_reading_evidence,verify_reading_evidence


class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d6-');cls.root=Path(cls.temp.name);project=cls.root/'project'
        for f,target in [(Path(__file__).parent/'fixtures/d3/Api.java','src/main/java/probe/Api.java'),(Path(__file__).parent/'fixtures/d6/CompactCase.java','src/test/java/probe/CompactCase.java')]:
            out=project/target;out.parent.mkdir(parents=True,exist_ok=True)
            # Exercise exact UTF-8/CRLF source preservation independently of host newline behavior.
            out.write_bytes(f.read_text(encoding='utf-8').replace('\n','\r\n').encode('utf-8'))
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs';cp=[str(vendor/r['file']) for r in core.read(vendor/'manifest.json')]
        analyze(project,cls.root/'analysis',release=17,classpath=cp,selectors=['src/test/java/probe/CompactCase.java'])
        cls.index=cls.root/'compiler';analyze_snapshot(cls.root/'analysis',cls.index)
        build_assertions(cls.index,cls.root/'d2');build_origins(cls.index,cls.root/'d2',cls.root/'d3');publish_contract(cls.index,cls.root/'d3',cls.root/'d4')
        cls.business=cls.root/'d5';publish_business(cls.index,cls.root/'d4',cls.business)
        cls.bundle=cls.root/'reading';publish_reading(cls.index,cls.business,cls.bundle,'src/test/java/probe/CompactCase.java')
        cls.model=core.read(cls.bundle/'projection-map.json');cls.contract=core.read(cls.business/'contract/contract.json');cls.database=hashfile(cls.index/'index/semantic.db')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def item(self,name):return next(t for t in self.model['tests'] if t['name']==name)

    def rehash(self,root):
        m=core.read(root/'manifest.json')
        for name in m['artifacts']:m['artifacts'][name]=hashfile(root/name)
        m['contentId']=core.digest({k:v for k,v in m.items() if k!='contentId'});core.write(root/'manifest.json',m)

    def mutate(self,name,change,reason,file='projection-map.json'):
        root=self.root/name;shutil.copytree(self.bundle,root);doc=core.read(root/file);change(doc);core.write(root/file,doc);self.rehash(root)
        with self.assertRaisesRegex(ValueError,reason):verify_reading(self.index,root)

    def test_independent_projection_checker_no_selector_or_project_execution(self):
        with patch('agent_context.compact_model.project',side_effect=AssertionError('producer')),patch('agent_context.read_plan.plan',side_effect=AssertionError('planner')),patch('subprocess.run',side_effect=AssertionError('runtime')):
            self.assertEqual('PASS_STRUCTURAL_ONLY',verify_reading(self.index,self.bundle)['status'])

    def test_multi_api_calls_and_tail_effects_kept(self):
        t=self.item('testMultiple');calls=[o for o in t['operations'].values() if o['symbolRef'] and self.contract['symbols'][o['symbolRef']]['target'].get('name')=='combine']
        self.assertEqual(2,len(calls));self.assertNotEqual(calls[0]['valueId'],calls[1]['valueId'])
        tail=self.item('testAliasTail');sequence=[tail['operations'][e] for r in tail['regions'] for e in r['operations']]
        self.assertEqual('add',self.contract['symbols'][sequence[-1]['symbolRef']]['target']['name'])

    def test_alias_reads_fold_to_same_occurrence(self):
        o=next(o for o in self.item('testAliasTail')['operations'].values() if o['kind']=='ASSERTION')
        self.assertEqual(o['roles']['expected'],o['roles']['actual'])

    def test_tail_local_assignment_is_not_folded_away(self):
        t=self.item('testTailLocalWrite');ops=[t['operations'][e] for r in t['regions'] for e in r['operations']]
        self.assertEqual('ASSIGN',ops[-1]['originOperation']);self.assertEqual(2,ops[-1]['definition']['typedValue'])

    def test_partial_and_deferred_not_promoted(self):
        self.assertTrue(all(not r['ordered'] for r in self.item('testPartial')['regions']))
        self.assertIn('DEFERRED_INVOCATION_NOT_ESTABLISHED',{r['condition'] for r in self.item('testDeferred')['regions']})

    def test_helper_fixture_and_skeleton_members_kept(self):
        helper=self.item('testHelperOnly');self.assertFalse(any(o['kind']=='ASSERTION' for o in helper['operations'].values()));self.assertTrue(helper['gaps'])
        text=(self.bundle/'skeleton.read.md').read_text(encoding='utf-8');self.assertIn('setUp',text);self.assertIn('helper',text);self.assertIn('fixture',text)

    def test_crlf_source_is_exact_text_not_universal_newline_rewrite(self):
        source=(self.bundle/'source.java').read_bytes();self.assertIn(b'\r\n',source);verify_reading(self.index,self.bundle)

    def test_integer_string_null_boolean_are_distinct(self):
        text=(self.bundle/'file.read.md').read_text(encoding='utf-8');self.assertIn('expected=1',text);self.assertIn('expected="1"',text);self.assertIn('true',text);self.assertIn('null',text)

    def test_read_closures_do_not_require_other_fragments_or_json(self):
        reading=core.read(self.bundle/'read-plan.json')
        self.assertEqual(['skeleton.read.md','source.skeleton.java'],reading['modes']['skeleton']['required'])
        for fid,mode in reading['modes']['fragments'].items():
            self.assertEqual(3,len(mode['required']));self.assertTrue(all('/'+fid+'/' in p or p=='agent-context.md' for p in mode['required']));self.assertFalse(any(p.endswith('.json') for p in mode['required']))

    def test_budget_includes_shared_and_source_once(self):
        b=core.read(self.bundle/'report.json')['budget'];self.assertEqual(b['file']['markdownTokens']+b['file']['sourceTokens'],b['file']['totalTokens'])
        self.assertLess(b['allFragmentsSharedOnce']['totalTokens'],b['allFragmentsReloadingSharedEachTimeTokens'])

    def test_source_parent_and_database_unchanged(self):
        self.assertEqual(self.database,hashfile(self.index/'index/semantic.db'))
        for p in self.business.rglob('*'):
            if p.is_file():self.assertEqual(p.read_bytes(),(self.bundle/'parents/business'/p.relative_to(self.business)).read_bytes())

    def test_deleted_assertion_or_call_rejected(self):
        def remove(d):
            t=next(t for t in d['tests'] if t['name']=='testMultiple');t['operations'].pop(next(iter(t['operations'])))
        self.mutate('operation',remove,'READING_OPERATION_OCCURRENCE_COVERAGE')

    def test_merged_call_result_rejected(self):
        def change(d):
            o=list(next(t for t in d['tests'] if t['name']=='testMultiple')['operations'].values());o[0]['valueId']=o[1]['valueId']
        self.mutate('merged',change,'READING_OPERATION_ROLE_LITERAL_STATE_OR_BINDING')

    def test_reverse_region_order_rejected(self):self.mutate('order',lambda d:next(r for t in d['tests'] for r in t['regions'] if r['ordered'])['operations'].reverse(),'READING_REGION_ORDER_OR_CONDITION')

    def test_swapped_expected_actual_rejected(self):
        def change(d):
            o=next(o for t in d['tests'] for o in t['operations'].values() if o['kind']=='ASSERTION' and 'expected' in o['roles']);o['roles']['expected'],o['roles']['actual']=o['roles']['actual'],o['roles']['expected']
            # Use a literal assertion with distinct roles if reference-same aliases coincide.
            o=next(o for t in d['tests'] for o in t['operations'].values() if o['kind']=='ASSERTION' and o['comparison']['kind']=='PRIMITIVE_EQUALS');o['roles']['expected']['typedValue']=777
        self.mutate('roles',change,'READING_OPERATION_ROLE_LITERAL_STATE_OR_BINDING')

    def test_invented_known_state_rejected(self):
        self.mutate('state',lambda d:next(o for t in d['tests'] for o in t['operations'].values())['invocationContent'].update(receiver='RUNTIME_KNOWN'),'READING_OPERATION_ROLE_LITERAL_STATE_OR_BINDING')

    def test_deleted_gap_and_effect_rejected(self):
        self.mutate('gap',lambda d:next(t for t in d['tests'] if t['gaps'])['gaps'].pop(),'READING_GAP_COVERAGE')
        self.mutate('effect',lambda d:next(t for t in d['tests'] if t['effectIds'])['effectIds'].pop(),'READING_EFFECT_COVERAGE')

    def test_invented_assertion_from_business_rejected(self):self.mutate('invented',lambda d:d.update(newAssertions=['sorted']),'READING_EXTRA_ROOT_FACTS')

    def test_omitted_skeleton_member_rejected(self):self.mutate('member',lambda d:d['members'].pop(),'READING_STRUCTURE_OR_MEMBER_COVERAGE')

    def test_omitted_shared_read_requirement_rejected(self):self.mutate('closure',lambda d:next(iter(d['modes']['fragments'].values()))['required'].remove('agent-context.md'),'READING_REQUIRED_CLOSURE_OR_SOURCE_POLICY','read-plan.json')

    def test_mapping_deletion_rejected(self):self.mutate('map',lambda d:d['factMap'].pop(),'READING_PROJECTION_MAP_COVERAGE')

    def test_forged_budget_rejected(self):self.mutate('budget',lambda d:d['budget']['file'].update(totalTokens=1),'READING_BUDGET_UNIQUE_CLOSURE_MISMATCH','report.json')

    def test_markdown_tamper_rehashed_still_rejected(self):
        out=self.root/'markdown';shutil.copytree(self.bundle,out);core.md(out/'agent-context.md','All methods are pure.');self.rehash(out)
        with self.assertRaisesRegex(ValueError,'READING_MARKDOWN_MISMATCH'):verify_reading(self.index,out)

    def test_repeat_no_overwrite_and_invalid_budget(self):
        out=self.root/'repeat';publish_reading(self.index,self.business,out,'src/test/java/probe/CompactCase.java')
        self.assertEqual(core.read(out/'manifest.json')['contentId'],core.read(self.bundle/'manifest.json')['contentId'])
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):publish_reading(self.index,self.business,self.bundle)
        with self.assertRaisesRegex(ValueError,'BUDGET_MUST_BE_POSITIVE'):publish_reading(self.index,self.business,self.root/'bad',soft_budget=0)

    def test_portable_static_evidence(self):
        out=self.root/'evidence';export_reading_evidence(self.index,self.bundle,out)
        with patch('subprocess.run',side_effect=AssertionError('runtime')):self.assertEqual('PASS_STRUCTURAL_ONLY',verify_reading_evidence(out)['status'])

    def test_all_four_public_cli_commands(self):
        import subprocess,json
        cli=Path(__file__).resolve().parents[1]/'scripts/jtcc.py';out=self.root/'cli-reading';proof=self.root/'cli-proof'
        commands=[['build-reading','--index',str(self.index),'--business',str(self.business),'--output',str(out)],
            ['verify-reading','--index',str(self.index),'--bundle',str(out)],
            ['export-reading-evidence','--index',str(self.index),'--bundle',str(out),'--output',str(proof)],
            ['verify-reading-evidence','--bundle',str(proof)]]
        for args in commands:
            result=subprocess.run([sys.executable,str(cli),*args],capture_output=True,timeout=60)
            self.assertEqual(0,result.returncode,result.stderr.decode(errors='replace'));self.assertIn('status',json.loads(result.stdout))
