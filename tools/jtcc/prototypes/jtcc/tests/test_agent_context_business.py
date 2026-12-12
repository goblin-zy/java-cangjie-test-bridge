"""Fresh static D5 fixture, independent verification and semantic tampering."""
import copy
from pathlib import Path
import shutil,sys,tempfile,unittest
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
from agent_context.business_verify import verify_business
from agent_context.business_evidence import export_business_evidence,verify_business_evidence


class Business(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d5-');cls.root=Path(cls.temp.name)
        fixture=Path(__file__).parent/'fixtures/d5';project=cls.root/'project'
        for f in fixture.glob('*.java'):
            dest=project/('src/test/java/probe' if f.name=='BusinessCase.java' else 'src/main/java/probe')/f.name
            dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest)
        vendor=Path(__file__).resolve().parents[1]/'vendor/test-libs'
        cp=[str(vendor/r['file']) for r in core.read(vendor/'manifest.json')]
        analyze(project,cls.root/'analysis',release=17,classpath=cp,selectors=['src/test/java/probe/BusinessCase.java'])
        cls.index=cls.root/'compiler';analyze_snapshot(cls.root/'analysis',cls.index)
        build_assertions(cls.index,cls.root/'d2');build_origins(cls.index,cls.root/'d2',cls.root/'d3')
        cls.parent=cls.root/'d4';publish_contract(cls.index,cls.root/'d3',cls.parent)
        cls.bundle=cls.root/'business';publish_business(cls.index,cls.parent,cls.bundle)
        cls.doc=core.read(cls.bundle/'business-semantics.json');cls.dbhash=hashfile(cls.index/'index/semantic.db')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def summary(self,name):return next(s for s in self.doc['summaries'].values() if s['signature'].split('#')[1].startswith(name+'('))

    def rehash(self,out):
        m=core.read(out/'manifest.json')
        for name in m['artifacts']:m['artifacts'][name]=hashfile(out/name)
        m['contentId']=core.digest({k:v for k,v in m.items() if k!='contentId'});core.write(out/'manifest.json',m)

    def mutate(self,name,change,reason,file='business-semantics.json'):
        out=self.root/name;shutil.copytree(self.bundle,out);doc=core.read(out/file);change(doc);core.write(out/file,doc);self.rehash(out)
        with self.assertRaisesRegex(ValueError,reason):verify_business(self.index,out)

    def test_independent_verifier_no_producer_or_runtime(self):
        with patch('agent_context.business_pipeline.assemble',side_effect=AssertionError('builder')),patch('agent_context.method_summarizer.summarize',side_effect=AssertionError('summarizer')),patch('subprocess.run',side_effect=AssertionError('runtime')):
            self.assertEqual('PASS_STRUCTURAL_ONLY',verify_business(self.index,self.bundle)['status'])

    def test_getter_is_declared_field_with_dispatch_boundary(self):
        s=self.summary('getLines');self.assertEqual('RETURN_FIELD',s['ruleId']);self.assertIn('OVERRIDE',s['preconditions'][0])

    def test_extra_write_not_pure_getter(self):
        s=self.summary('changedGetter');self.assertEqual('GUARDED_SYMBOLIC_BODY',s['ruleId']);self.assertEqual(['probe.Model#position:I'],s['mayWritePaths'])

    def test_foreign_receiver_not_this_field(self):self.assertEqual('GUARDED_SYMBOLIC_BODY',self.summary('foreignGetter')['ruleId'])

    def test_shadowed_fields_use_bound_declaration(self):
        target=next(s for s in self.doc['summaries'].values() if s['signature']=='probe.Derived#getPosition()')
        self.assertEqual('probe.Derived#position:I',target['returnRelation']['field'])

    def test_polymorphic_calls_keep_declared_target_condition(self):
        getter=self.summary('getLines');apps=[a for a in self.doc['applications'] if a['methodSymbol']==getter['methodSymbol']]
        self.assertGreaterEqual(len(apps),2);self.assertTrue(all(a['dispatchStatus']=='DECLARED_TARGET_ONLY; OVERRIDES_NOT_EXCLUDED' for a in apps))

    def test_constructor_same_parameter_without_copy(self):
        s=next(s for s in self.doc['summaries'].values() if s['signature'].startswith('probe.Model#<init>('));self.assertEqual('ASSIGN_PARAMETERS_TO_FIELDS',s['ruleId']);self.assertEqual(2,len(s['aliasRelations']))

    def test_equals_implicit_application_not_explicit_event(self):
        apps=[a for a in self.doc['applications'] if a['kind']=='EXPECTED_EQUALS'];self.assertEqual(1,len(apps));self.assertIsNone(apps[0]['eventRef']);self.assertEqual([],self.doc['newExecutionEvents'])

    def test_nested_guards_and_field_receiver_preserved(self):
        s=self.summary('equals');body=s['body']['statements'];self.assertEqual('IfStmt',body[4]['op']);self.assertIsNotNone(body[4]['otherwise'])
        self.assertEqual('other',body[5]['condition']['right']['receiver']['name'])

    def test_loop_is_partial_and_keeps_unknown(self):self.assertEqual('PARTIAL',self.summary('partial')['status']);self.assertTrue(self.summary('partial')['unresolved'])

    def test_sort_copy_keeps_write_without_internal_alias_claim(self):
        s=self.summary('sortedCopy');self.assertEqual('GUARDED_SYMBOLIC_BODY',s['ruleId']);self.assertIn('probe.Model#lines:Ljava/util/List;',s['mayWritePaths']);self.assertEqual([],s['aliasRelations'])

    def test_original_d4_and_db_unmodified(self):
        self.assertEqual(self.dbhash,hashfile(self.index/'index/semantic.db'))
        for f in self.parent.rglob('*'):
            if f.is_file():self.assertEqual(f.read_bytes(),(self.bundle/'contract'/f.relative_to(self.parent)).read_bytes())

    def test_forged_guard_rejected(self):
        def change(d):next(s for s in d['summaries'].values() if '#equals(' in s['signature'])['body']['statements'][0]['condition']['operator']='!='
        self.mutate('guard',change,'BUSINESS_BODY_ROLE_OR_BINDING_MISMATCH')

    def test_removed_effect_rejected(self):self.mutate('effect',lambda d:next(s for s in d['summaries'].values() if s['mayWritePaths'])['mayWritePaths'].clear(),'BUSINESS_EFFECT_OR_RELATION_MISMATCH')

    def test_application_merge_rejected(self):self.mutate('app',lambda d:d['applications'].pop(),'BUSINESS_APPLICATION_COVERAGE_OR_DISPATCH')

    def test_field_binding_rejected(self):
        def change(d):next(s for s in d['summaries'].values() if '#getLines(' in s['signature'])['body']['statements'][0]['value']['binding']['target']['elementKey']='forged.Owner#field:I'
        self.mutate('field',change,'BUSINESS_BODY_ROLE_OR_BINDING_MISMATCH')

    def test_unknown_promotion_rejected(self):self.mutate('unknown',lambda d:next(s for s in d['summaries'].values() if s['status']=='PARTIAL').update(status='BOUNDED_STRUCTURAL_RELATIONS'),'BUSINESS_UNKNOWN_PROMOTION')

    def test_cache_environment_reuse_rejected(self):self.mutate('cache',lambda d:next(iter(d['summaries'].values())).update(environmentId='different-env'),'BUSINESS_CACHE_OR_SOURCE_IDENTITY_MISMATCH')

    def test_omitted_summary_rejected(self):self.mutate('omitted',lambda d:d['summaries'].pop(next(iter(d['summaries']))),'BUSINESS_EVIDENCE_MISMATCH|BUSINESS_APPLICATION_COVERAGE_OR_DISPATCH|BUSINESS_REACHABLE_SUMMARY_OMITTED')

    def test_source_anchor_rejected(self):self.mutate('anchor',lambda d:next(iter(d.values()))['span'].update(start=1),'BUSINESS_EVIDENCE_MISMATCH','business-evidence-map.json')

    def test_report_and_preview_rejected(self):
        self.mutate('report',lambda d:d.update(executionStatus='EXECUTED'),'BUSINESS_REPORT_MISMATCH','report.json')
        out=self.root/'preview';shutil.copytree(self.bundle,out);core.md(out/'business.preview.md','no side effects');self.rehash(out)
        with self.assertRaisesRegex(ValueError,'BUSINESS_PREVIEW_MISMATCH'):verify_business(self.index,out)

    def test_repeat_and_no_overwrite(self):
        out=self.root/'repeat';publish_business(self.index,self.parent,out)
        self.assertEqual(core.read(out/'manifest.json')['contentId'],core.read(self.bundle/'manifest.json')['contentId'])
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):publish_business(self.index,self.parent,self.bundle)

    def test_portable_frozen_proof(self):
        out=self.root/'proof';export_business_evidence(self.index,self.bundle,out)
        with patch('subprocess.run',side_effect=AssertionError('runtime')):self.assertEqual('PASS_STRUCTURAL_ONLY',verify_business_evidence(out)['status'])
