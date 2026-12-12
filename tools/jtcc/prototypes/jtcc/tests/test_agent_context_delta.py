"""Fresh D7 source/fallback/relevance semantics and rehashed adversarial artifacts."""
from pathlib import Path
import copy,shutil,sys,tempfile,unittest,json,subprocess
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
from agent_context.delta_pipeline import publish_delta
from agent_context.delta_verify import verify_delta
from agent_context.delta_evidence import export_delta_evidence,verify_delta_evidence
from agent_context.delta_preflight import preflight


class Delta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d7-');cls.root=Path(cls.temp.name);project=cls.root/'project';fixture=Path(__file__).parent/'fixtures/d7'
        for f in fixture.glob('*.java'):
            out=project/('src/test/java/probe' if f.name=='DeltaCase.java' else 'src/main/java/probe')/f.name
            out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(f.read_text(encoding='utf-8').replace('\n','\r\n').encode('utf-8'))
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs';cp=[str(vendor/r['file']) for r in core.read(vendor/'manifest.json')]
        analyze(project,cls.root/'analysis',release=17,classpath=cp,selectors=['src/test/java/probe/DeltaCase.java']);cls.index=cls.root/'compiler';analyze_snapshot(cls.root/'analysis',cls.index)
        build_assertions(cls.index,cls.root/'d2');build_origins(cls.index,cls.root/'d2',cls.root/'d3');publish_contract(cls.index,cls.root/'d3',cls.root/'d4')
        publish_business(cls.index,cls.root/'d4',cls.root/'d5');cls.parent=cls.root/'d6';publish_reading(cls.index,cls.root/'d5',cls.parent,'src/test/java/probe/DeltaCase.java')
        cls.bundle=cls.root/'delta';publish_delta(cls.index,cls.parent,cls.bundle);cls.doc=core.read(cls.bundle/'coverage-map.json');cls.old=core.read(cls.parent/'projection-map.json');cls.before=hashfile(cls.index/'index/semantic.db')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def task(self,name):return self.doc['tasks'][next(t['fragmentId'] for t in self.old['tests'] if t['name']==name)]

    def rehash(self,root):
        m=core.read(root/'manifest.json')
        for name in m['artifacts']:m['artifacts'][name]=hashfile(root/name)
        m['contentId']=core.digest({k:v for k,v in m.items() if k!='contentId'});core.write(root/'manifest.json',m)

    def mutate(self,name,change,reason,file='coverage-map.json'):
        out=self.root/name;shutil.copytree(self.bundle,out);d=core.read(out/file);change(d);core.write(out/file,d);self.rehash(out)
        with self.assertRaisesRegex(ValueError,reason):verify_delta(self.index,out)

    def test_independent_checker_without_production_selector(self):
        with patch('agent_context.delta_model.make_tasks',side_effect=AssertionError('selector')),patch('agent_context.delta_summary.encode',side_effect=AssertionError('encoder')),patch('agent_context.delta_budget.make_plan',side_effect=AssertionError('planner')),patch('subprocess.run',side_effect=AssertionError('runtime')):
            self.assertEqual('PASS_STRUCTURAL_ONLY',verify_delta(self.index,self.bundle)['status'])

    def test_source_visible_has_required_range_hash_and_syntax_only_claim(self):
        task=self.task('testStraight');rows=[r for r in task['coverage'] if r['channel']=='SOURCE_VISIBLE'];self.assertTrue(rows)
        self.assertTrue(all(r['sourceProof']['requiredSource']==task['source']['path'] and 'SYNTAX_OCCURRENCE_ONLY' in r['sourceProof']['claim'] for r in rows))

    def test_no_unrelated_summary_is_required_by_task(self):
        self.assertEqual(1,len(self.task('testStraight')['summaries']));self.assertFalse(self.task('testStraight')['fallbackRequired'])

    def test_named_factory_does_not_trigger_trusted_jdk_legend(self):
        task=self.task('testNamedFactory');self.assertEqual([],task['collectionRules']);text=(self.bundle/task['deltaPath']).read_text(encoding='utf-8')
        self.assertNotIn('fixed-size array view',text);self.assertNotIn('immutable empty list',text)

    def test_repeated_calls_keep_separate_source_coverage(self):
        task=self.task('testRepeated');rows=[r for r in task['coverage'] if r['category']=='operation'];self.assertGreaterEqual(len(rows),5);self.assertEqual(len(rows),len({r['id'] for r in rows}))

    def test_reassignment_partial_deferred_helper_have_required_fallback(self):
        for name in ['testTailReassignment','testPartial','testDeferred','testHelperOnly']:
            task=self.task(name);self.assertTrue(task['fallbackRequired']);self.assertTrue(all((self.bundle/p).is_file() for p in task['fallbackRequired']))

    def test_partial_business_requires_its_original_method_body(self):
        task=self.task('testPartialBusiness');self.assertTrue(task['bodySources']);body=task['bodySources'][0]
        self.assertIn('while', (self.bundle/body['path']).read_text(encoding='utf-8'));self.assertIn(body['path'],task['fallbackRequired'])

    def test_fallback_is_task_scoped_not_other_fragment_inputs(self):
        t=self.task('testPartial');text=(self.bundle/t['fallbackRequired'][0]).read_text(encoding='utf-8');self.assertNotIn('#testStraight',text)
        plan=core.read(self.bundle/'read-plan-v2.json')['delta'][t['taskId']]['required'];self.assertNotIn('expanded/agent-context.md',plan)

    def test_tail_unknown_effect_remains_mapped(self):
        t=self.task('testTailUnknown');self.assertTrue(any(r['category']=='effect' and r['channel']=='GROUPED_POLICY' for r in t['coverage']))

    def test_parent_expanded_and_db_byte_identity(self):
        self.assertEqual(self.before,hashfile(self.index/'index/semantic.db'))
        for p in self.parent.rglob('*'):
            if p.is_file():self.assertEqual(p.read_bytes(),(self.bundle/'expanded'/p.relative_to(self.parent)).read_bytes())

    def test_crlf_required_source_preserved(self):self.assertIn(b'\r\n',(self.bundle/'expanded/source.java').read_bytes());verify_delta(self.index,self.bundle)

    def test_hidden_summary_cannot_be_reclassified_as_source(self):
        self.mutate('hide',lambda d:next(r for r in d['tasks']['file']['coverage'] if r['category']=='summary').update(channel='SOURCE_VISIBLE'),'DELTA_SOURCE_OR_HIDDEN_SEMANTIC_CLASSIFICATION')

    def test_hidden_comparison_semantics_cannot_be_source_only(self):
        self.mutate('compare',lambda d:next(r for r in d['tasks']['file']['coverage'] if r['category']=='assertionSemantics').update(channel='SOURCE_VISIBLE'),'DELTA_SOURCE_OR_HIDDEN_SEMANTIC_CLASSIFICATION')

    def test_required_source_removal_rejected(self):self.mutate('source',lambda d:d['delta']['file']['required'].pop(0),'DELTA_REQUIRED_CLOSURE_OR_FALLBACK','read-plan-v2.json')

    def test_source_proof_anchor_or_scope_forgery_rejected(self):
        self.mutate('anchor',lambda d:next(r for r in d['tasks']['file']['coverage'] if r.get('sourceProof'))['sourceProof']['anchor']['span'].update(start=0),'DELTA_SOURCE_OR_HIDDEN_SEMANTIC_CLASSIFICATION')
        self.mutate('scope',lambda d:d['tasks']['file']['source']['span'].update(end=1),'DELTA_SOURCE_SCOPE_OR_HASH')

    def test_delete_repeated_occurrence_mapping_rejected(self):self.mutate('event',lambda d:d['tasks']['file']['coverage'].pop(),'DELTA_SOURCE_OR_HIDDEN_SEMANTIC_CLASSIFICATION')

    def test_reachable_summary_removal_rejected(self):self.mutate('summary',lambda d:d['tasks']['file']['summaries'].pop(),'DELTA_TASK_RELEVANCE_SEMANTICS_OR_POLICY')

    def test_wrong_scope_policy_rejected(self):self.mutate('policy',lambda d:d['tasks']['file']['policies'].clear(),'DELTA_TASK_RELEVANCE_SEMANTICS_OR_POLICY')

    def test_fallback_removed_from_model_or_plan_rejected(self):
        key=self.task('testPartial')['taskId'];self.mutate('fallback',lambda d:d['tasks'][key]['fallbackRequired'].clear(),'DELTA_REQUIRED_FALLBACK_REMOVED')
        self.mutate('fallbackPlan',lambda d:d['delta'][key]['required'].pop(),'DELTA_REQUIRED_CLOSURE_OR_FALLBACK','read-plan-v2.json')

    def test_edited_code_and_invented_known_result_rejected(self):
        self.mutate('code',lambda d:d['tasks']['file']['codes'].update({next(iter(d['tasks']['file']['codes'])):'return true;'}),'DELTA_TASK_RELEVANCE_SEMANTICS_OR_POLICY')
        self.mutate('invented',lambda d:d.update(newAssertions=['sorted']),'DELTA_SCOPE_OR_INVENTED_ASSERTIONS')

    def test_fake_token_budget_rejected(self):self.mutate('budget',lambda d:d['delta']['file'].update(totalTokens=1),'DELTA_ACTUAL_BUDGET_CLOSURE','budget-report.json')

    def test_rehashed_markdown_semantics_change_rejected(self):
        out=self.root/'markdown';shutil.copytree(self.bundle,out);core.md(out/'delta/file.delta.md','All objects are pure copies.');self.rehash(out)
        with self.assertRaisesRegex(ValueError,'DELTA_MARKDOWN_MISMATCH'):verify_delta(self.index,out)

    def test_missing_tokenizer_fails_full_verification_explicitly(self):
        import importlib.metadata
        actual=importlib.metadata.version
        def version(name):
            if name=='tiktoken':raise importlib.metadata.PackageNotFoundError(name)
            return actual(name)
        with patch('importlib.metadata.version',side_effect=version):
            with self.assertRaisesRegex(ValueError,'FULL_VALIDATION_NOT_PERFORMED'):preflight()

    def test_business_character_literal_is_not_rendered_as_string(self):
        from agent_context.delta_summary import encode
        from agent_context.delta_verify import body_code
        summary={'status':'BOUNDED_STRUCTURAL_RELATIONS','unresolved':[],
            'body':{'op':'ReturnStmt','value':{'op':'CharLiteralExpr','literalKind':'CHAR','literalValue':'x','representation':'DECODED_VALUE'}}}
        self.assertEqual('return CHAR("x");',encode(summary));self.assertEqual('return CHAR("x");',body_code(summary))
        summary['body']['value']['literalKind']='STRING';self.assertEqual('return "x";',encode(summary));self.assertEqual('return "x";',body_code(summary))

    def test_repeat_no_overwrite_invalid_budget(self):
        out=self.root/'repeat';publish_delta(self.index,self.parent,out)
        self.assertEqual(core.read(out/'manifest.json')['contentId'],core.read(self.bundle/'manifest.json')['contentId'])
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):publish_delta(self.index,self.parent,self.bundle)
        with self.assertRaisesRegex(ValueError,'POSITIVE_INTEGER'):publish_delta(self.index,self.parent,self.root/'bad',True)

    def test_all_five_cli_entries(self):
        cli=Path(__file__).resolve().parents[1]/'scripts/jtcc.py';out=self.root/'cli-delta';proof=self.root/'cli-proof'
        commands=[['delta-preflight'],['build-delta','--index',str(self.index),'--reading',str(self.parent),'--output',str(out)],['verify-delta','--index',str(self.index),'--bundle',str(out)],['export-delta-evidence','--index',str(self.index),'--bundle',str(out),'--output',str(proof)],['verify-delta-evidence','--bundle',str(proof)]]
        for args in commands:
            p=subprocess.run([sys.executable,str(cli),*args],capture_output=True,timeout=90);self.assertEqual(0,p.returncode,p.stderr.decode(errors='replace'));self.assertIn('status',json.loads(p.stdout))

    def test_portable_proof_does_not_execute_project(self):
        out=self.root/'proof';export_delta_evidence(self.index,self.bundle,out)
        with patch('subprocess.run',side_effect=AssertionError('runtime')):self.assertEqual('PASS_STRUCTURAL_ONLY',verify_delta_evidence(out)['status'])
