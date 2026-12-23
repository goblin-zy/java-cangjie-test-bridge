import os,sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
from jtcc.query import query
from jtcc_detail.core import load,save,sha
from source_context import test_source as source_fixture


class UnifiedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):source_fixture.SourceTests.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    member=source_fixture.SourceTests.member
    task=source_fixture.SourceTests.task
    def test_unified_catalog_and_source_match_legacy(self):
        from source_context.tool import query as old
        row=self.member('good');self.assertEqual(query(self.output,member=row['id'])['source'],old(self.output,member=row['id'])['source'])
        self.assertEqual(query(self.output,owner='p.A',module='two'),old(self.output,owner='p.A',module='two'))

    def test_run_scope_and_old_lookup_compatibility(self):
        from orchestrator.review_task import run
        from orchestrator.lookup import query as old
        row=self.member('good');save(self.base/'unified-run.json',dict(mode='java_before',java=str(self.output),task=row['id']));out=self.base/'unified-run';run(self.base/'unified-run.json',out)
        self.assertEqual(query(out)['task']['id'],row['id']);self.assertEqual(old(out,'JAVA',view='summary')['task']['id'],row['id'])
        with self.assertRaisesRegex(ValueError,'TASK_OUTSIDE_RUN'):query(out,task=self.task('modern')['id'])
        with self.assertRaisesRegex(ValueError,'OUTSIDE_TASK'):query(out,member=self.member('modern','p.J5')['id'])
        (out/'handoff-source.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'ASSEMBLY_FILE_HASH'):query(out)

    def test_unsupported_semantics_conflict_unknown_and_size_do_not_fallback(self):
        task=self.task('good')['id']
        for kwargs in [dict(task=task,assertion='A0'),dict(task=task,view='values'),dict(member=task,view='invented'),dict(member=task,file='tests/p/T.java'),dict(task='missing'),dict(language='CANGJIE'),dict(member=task,max_bytes=1)]:
            with self.assertRaises(ValueError):query(self.output,**kwargs)

    def test_one_cli_runs_from_independent_cwd(self):
        cmd=[sys.executable,str(Path(__file__).with_name('..').resolve()/'orchestrator/query_run.py'),'--run',str(self.output),'--language','JAVA','--member',self.member('good')['id']]
        p=subprocess.run(cmd,cwd=self.base,capture_output=True);self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        p=subprocess.run([sys.executable,'-m','jtcc','query','--root',str(self.output),'--task',self.task('good')['id'],'--view','calls'],capture_output=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr);self.assertEqual(__import__('json').loads(p.stdout)['binding'],'SYNTAX_ONLY')


@unittest.skipUnless(os.environ.get('JTCC_UNIFIED_SAMPLES'),'external material scope explicitly required')
class MaterialFormats(unittest.TestCase):
    def setUp(self):self.samples=load(Path(os.environ['JTCC_UNIFIED_SAMPLES']))
    def test_full_and_detail_java(self):
        root=Path(self.samples['full']);idx=load(root/'context-index.json');task=idx['fragments'][0]['fragmentId']
        result=query(root,task=task,view='assertions');self.assertTrue(result['assertions'])
        detail=Path(self.samples['detail']);task=load(detail/'index.json')['tasks'][0]['task']
        data=query(detail,task=task,view='assertions');aid=data['items'][0]['id'];self.assertEqual(query(detail,task=task,assertion=aid)['assertion']['id'],aid)
        with self.assertRaises(ValueError):query(detail,language='CANGJIE')
        with self.assertRaises(ValueError):query(detail,task=task,node='foreign',view='values')
    def test_cangjie_native_business_and_task_views(self):
        native=Path(self.samples['native']);idx=load(native/'context-index.json');task=idx['tests'][0]['id']
        self.assertTrue(query(native,task=task,view='assertions')['assertions'])
        with self.assertRaises(ValueError):query(native,task=task,member='missing')
        for key in ('business','mapped'):
            root=Path(self.samples[key]);self.assertTrue(query(root));self.assertTrue(query(root,view='contract'))
    def test_old_full_and_native_runs(self):
        for key in ('full_run','native_run'):self.assertTrue(query(self.samples[key]))
    def test_detail_cangjie(self):
        root=Path(self.samples['cj_detail']);self.assertTrue(query(root));tid=load(root/'index.json')['tasks'][0]['task'];self.assertTrue(query(root,task=tid,view='values'))


class RepositoryBoundary(unittest.TestCase):
    def test_runtime_and_model_modules_are_not_importable(self):
        import importlib.util
        for name in ('orchestrator.codex_runner','orchestrator.runtime_verifier','orchestrator.feedback_retranslator','orchestrator.orchestrator','orchestrator.batch_slicer'):
            self.assertIsNone(importlib.util.find_spec(name),name)
        from orchestrator.coverage_evidence import collect
        self.assertEqual(collect('absent','absent')['status'],'DISABLED')
        with self.assertRaisesRegex(ValueError,'EXTERNAL_RUNTIME_TOOL_MOVED'):collect('absent','absent',True)


if __name__=='__main__':unittest.main()
