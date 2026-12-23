"""Independent source expectations; no D2-D5, solver, target SDK or model required."""
import codecs,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from jtcc_detail.core import load,save,sha
from source_context.tool import prepare,query,checked,source_text,candidates
from orchestrator.review_task import run


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name);p=cls.base/'project';p.mkdir();cls.project=p
        data={
          'biz/p/A.java':'package p; public class A { int value=1; static { int x=2; } { value=2; } public A(){} public int f(int x){return x+value;} public int f(String x){return x.length();} public int f(int x,int y){return x+y;} class Inner{} }',
          'other/p/A.java':'package p; public class A { public int f(int x){return x;} }',
          'tests/p/T.java':'package p; import org.junit.Test; import org.junit.Before; public class T extends Base { int n=1; @Before public void setup(){n=2;} void helper(){other();} void other(){helper();} @Test public void good(){helper(); new A().f(1); org.junit.Assert.assertEquals(2,n);} public void publicHelper(){} @CustomTest public void unsure(){} }',
          'tests/p/Base.java':'package p; class Base { int inherited=1; void setUp(){} }',
          'tests/p/Bad.java':'package p; import org.junit.Test; class Bad { @Test public void broken( { }',
          'tests/p/J3.java':'package p; import junit.framework.*; class J3 extends TestCase { public void testOld(){} public void helper(){} }',
          'tests/p/J5.java':'package p; import org.junit.jupiter.api.*; import org.junit.jupiter.params.ParameterizedTest; class J5 { @Test void modern(){} @ParameterizedTest void parameter(int n){} @TestFactory Object dynamic(){return null;} @Nested class NestedCase { @Test void nested(){} } }',
          'biz/p/Abstract.java':'package p; interface Abstract { int operation(int x); }',
        }
        for f,text in data.items():q=p/f;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(text.encode())
        for f,enc,bom in [('中文/Bom.java','utf-8',codecs.BOM_UTF8),('中文/Utf.java','utf-16-le',codecs.BOM_UTF16_LE),('中文/Legacy.java','gbk',b'')]:
            name=Path(f).stem;text='package p; class '+name+' { String value="中文😀"; int f(){return 1;} }\r\n'
            if enc=='gbk':text=text.replace('😀','')
            q=p/f;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(bom+text.encode(enc))
        cls.request=dict(project=str(p),mode='tests',strategy='light',sourceRoots=[dict(path='biz',module='one',set='main'),dict(path='other',module='two',set='main'),dict(path='tests',module='one',set='test'),dict(path='中文',module='one',set='main')],analysis=dict(javaHome=os.environ.get('JAVA_HOME','C:/Program Files/Java/jdk-17'),release=8),encodingOverrides={'中文/Legacy.java':'gbk'})
        save(cls.base/'request.json',cls.request);cls.output=cls.base/'out';cls.result=prepare(cls.base/'request.json',cls.output);cls.index=checked(cls.output)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def member(self,name,owner='p.T'):return next(x for x in self.index['members'].values() if x['owner']==owner and x['name']==name)
    def task(self,name):return next(x for x in self.index['tasks'] if x['name']==name)

    def test_business_no_tests_and_all_declaration_kinds(self):
        kinds={x['kind'] for x in self.index['members'].values() if x['file']=='biz/p/A.java'}
        self.assertTrue({'CLASS','FIELD','INITIALIZER','CONSTRUCTOR','METHOD'}<=kinds)
        self.assertEqual(query(self.output,'f(int)',owner='p.A',module='one')['source'],'public int f(int x){return x+value;}')

    def test_overload_and_module_ambiguity_are_not_first_match(self):
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):query(self.output,'f')
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):query(self.output,'f(int)',owner='p.A')
        self.assertIn('return x;',query(self.output,'f(int)',owner='p.A',module='two')['source'])

    def test_bad_file_and_missing_dependencies_are_isolated(self):
        self.assertEqual(self.task('broken')['status'],'BLOCKED');self.assertEqual(self.task('good')['status'],'LIGHT')
        self.assertEqual(self.index['files']['tests/p/T.java']['status'],'SOURCE')
        self.assertIn('tests/p/Bad.java',self.result['failedFiles'])

    def test_discovery_does_not_promote_public_helpers_or_fixtures(self):
        names={x['name'] for x in self.index['tasks']}
        self.assertNotIn('publicHelper',names);self.assertNotIn('setup',names);self.assertNotIn('helper',names)
        self.assertEqual(self.task('unsure')['status'],'BLOCKED');self.assertEqual(self.task('dynamic')['status'],'BLOCKED')

    def test_common_junit_versions_and_nested_candidates(self):
        for name in ('testOld','modern','parameter','nested'):self.assertEqual(self.task(name)['status'],'LIGHT')
        self.assertIsNone(query(self.output,task=self.task('parameter')['id'])['assertionCount'])

    def test_support_cycles_fields_fixtures_inheritance_and_arity(self):
        role=self.task('good');rows=[self.index['members'][x['id']] for x in role['support']]
        self.assertTrue({'n','setup','helper','other','inherited','setUp'}<={x['name'] for x in rows})
        self.assertIn('f(int)',{x['signature'] for x in rows});self.assertIn('f(String)',{x['signature'] for x in rows});self.assertNotIn('f(int,int)',{x['signature'] for x in rows})
        self.assertEqual(len({x['id'] for x in role['support']}),len(role['support']))

    def test_context_budget_defers_without_truncating_current_source(self):
        row=self.member('good');support,deferred=candidates(row,self.index,dict(depth=0,nodes=0,bytes=0))
        self.assertEqual(support,[]);self.assertTrue(deferred)
        primary=(self.output/self.task('good')['primary']).read_text(encoding='utf-8')
        self.assertIn('@Test public void good(){helper(); new A().f(1); org.junit.Assert.assertEquals(2,n);}',primary)
        self.assertEqual(primary.count(source_text(self.output,row)),1)

    def test_raw_bytes_bom_encoding_crlf_and_surrogates(self):
        for f in ['中文/Bom.java','中文/Utf.java','中文/Legacy.java']:
            self.assertEqual((self.output/'lookup/source'/f).read_bytes(),(self.project/f).read_bytes())
            row=next(x for x in self.index['members'].values() if x['file']==f and x['kind']=='FIELD')
            self.assertIn('中文',source_text(self.output,row));self.assertIn('\r\n',query(self.output,file=f)['source'])

    def test_abstract_interface_declaration_query(self):
        self.assertEqual(query(self.output,'operation(int)',owner='p.Abstract')['source'],'int operation(int x);')

    def test_source_only_runs_parse_and_never_attribution(self):
        log=load(self.output/'parse-log.json');self.assertFalse(log['attributionRun']);self.assertFalse(log['classPathUsed'])
        java=Path(__file__).with_name('ParseCatalog.java').read_text(encoding='utf-8')
        self.assertIn('task.parse()',java);self.assertNotIn('task.analyze(',java);self.assertNotIn('SymbolFacts',str(log))

    def test_complete_query_contract_and_semantics_unavailable(self):
        doc=query(self.output,task=self.task('good')['id']);self.assertEqual(doc['semantics'],'UNAVAILABLE_PARSE_ONLY')
        self.assertIn('org.junit.Assert.assertEquals',doc['declarations'][0]['source'])
        self.assertFalse(self.index['detailExport']['available'])

    def test_skeleton_reuses_original_structure_and_assembly_interface(self):
        req=self.base/'assembly.json';save(req,dict(mode='java_before',java=str(self.output),task=self.task('good')['id']))
        dest=self.base/'assembled';result=run(req,dest);text=(dest/result['entry']).read_text(encoding='utf-8')
        self.assertIn('extends Base',text);self.assertIn('int n=1;',text);self.assertIn('public void good()',text)
        self.assertNotIn('org.junit.Assert.assertEquals(2,n)',text);self.assertFalse(result['fragmentReady']);self.assertFalse(result['detailReady'])

    def test_forged_or_old_slot_id_cannot_dispatch(self):
        req=self.base/'bad-slot-request.json';slot=self.base/'bad-slot.json';target=self.base/'target.cj'
        save(slot,[dict(source_member_id='OLD',source_location={'file':'wrong'},fill_slot='body',status='mapped')]);target.write_text('class T {}',encoding='utf-8')
        save(req,dict(mode='java_before',java=str(self.output),task=self.task('good')['id'],slotMap=str(slot),skeleton=str(target)))
        with self.assertRaisesRegex(ValueError,'SLOT_SOURCE_RANGE'):run(req,self.base/'bad-slot-out')
        self.assertFalse((self.base/'bad-slot-out').exists());self.assertTrue(checked(self.output))

    def test_actual_target_slot_assembly_preserves_complete_test(self):
        row=self.member('good');target=self.base/'valid-target.cj';target.write_text('package sample\nclass Target { func translated(): Unit { /* FRAGMENT_BEGIN:SLOT */ @Fail("PENDING") /* FRAGMENT_END:SLOT */ } }',encoding='utf-8')
        location=dict(file=row['file'],start_offset_utf16=row['start'],end_offset_utf16=row['end'],byte_start=row['byteStart'],byte_end=row['byteEnd'])
        mapping=dict(source_member_id=row['id'],source_location=location,source_members_file='members.json',target_class='Target',target_member='translated',target_signature='func translated(): Unit',fill_slot='body',status='mapped',slot_id='SLOT')
        save(self.base/'valid-slot.json',[mapping]);save(self.base/'valid-request.json',dict(mode='java_before',java=str(self.output),task=row['id'],slotMap='valid-slot.json',skeleton='valid-target.cj'))
        result=run(self.base/'valid-request.json',self.base/'valid-out');text=(self.base/'valid-out'/result['entry']).read_text(encoding='utf-8')
        self.assertTrue(result['fragmentReady']);self.assertIn('org.junit.Assert.assertEquals(2,n);',text)
        self.assertEqual(text.count(source_text(self.output,row)),1);self.assertFalse(result['detailReady'])

    def test_source_change_invalidates_previous_handoff(self):
        project=self.base/'changed-project';shutil.copytree(self.project,project);p=project/'tests/p/T.java';p.write_bytes(p.read_bytes().replace(b'assertEquals(2,n)',b'assertEquals(3,n)'))
        r=dict(self.request,project=str(project));save(self.base/'changed-request.json',r);out=self.base/'changed';prepare(self.base/'changed-request.json',out)
        new=next(t for t in checked(out)['tasks'] if t['name']=='good');self.assertNotEqual(new['id'],self.task('good')['id'])
        save(self.base/'stale-request.json',dict(mode='java_before',java=str(out),task=self.task('good')['id']))
        with self.assertRaisesRegex(ValueError,'UNIQUE_READY'):run(self.base/'stale-request.json',self.base/'stale-out')

    def test_source_strategy_has_no_support_or_trusted_semantics(self):
        save(self.base/'source-only.json',dict(self.request,strategy='source',files=['tests/p/T.java']))
        out=self.base/'source-only';r=prepare(self.base/'source-only.json',out);task=next(t for t in r['tasks'] if t['name']=='good')
        self.assertEqual(task['status'],'SOURCE');self.assertEqual(task['support'],[]);self.assertFalse(task['detailReady'])

    def test_query_size_limit_is_explicit(self):
        p=subprocess.run([sys.executable,'-m','source_context','query','--root',str(self.output),'--member',self.member('good')['id'],'--max-bytes','1'],capture_output=True)
        self.assertEqual(p.returncode,2);self.assertIn(b'QUERY_TOO_LARGE',p.stdout)

    def test_snapshot_corruption_is_detected(self):
        dest=self.base/'corrupted';shutil.copytree(self.output,dest)
        (dest/'lookup/source/tests/p/T.java').write_bytes(b'class T {}')
        with self.assertRaisesRegex(ValueError,'SOURCE_MANIFEST_HASH'):query(dest,'good')

    def test_encoding_conflict_blocks_one_file(self):
        r=dict(self.request,files=['tests/p/T.java'],analysis=dict(self.request['analysis'],encoding='UTF-8'));save(self.base/'conflict.json',r)
        out=self.base/'conflict';result=prepare(self.base/'conflict.json',out)
        self.assertTrue(any(x['name']=='good' and x['status']=='LIGHT' for x in result['tasks']))
        self.assertTrue(load(out/'context-index.json')['files']['中文/Utf.java']['reasonCodes'][0].startswith('BOM_ENCODING_CONFLICT'))

    def test_external_task_denominator_includes_missing_selector(self):
        r=dict(self.request,tests=[dict(owner='p.T',signature='good()'),dict(owner='p.T',signature='missing()')]);save(self.base/'external.json',r)
        result=prepare(self.base/'external.json',self.base/'external')
        self.assertEqual(len(result['tasks']),2);self.assertEqual(sorted(t['status'] for t in result['tasks']),['BLOCKED','LIGHT'])

    def test_empty_scope_is_not_success(self):
        r=dict(self.request,files=['absent.java']);save(self.base/'empty.json',r)
        self.assertEqual(prepare(self.base/'empty.json',self.base/'empty')['status'],'BLOCKED')

    def test_legacy_input_validation_is_unchanged(self):
        from orchestrator.prepare_java import prepare as old
        save(self.base/'old.json',dict(project=str(self.project),files=[]))
        with self.assertRaisesRegex(ValueError,'EXPLICIT_UNIQUE_FILES'):old(self.base/'old.json',self.base/'old')

    def test_real_full_child_timeout_keeps_readable_source_and_logs(self):
        r=dict(self.request,strategy='auto',files=['tests/p/T.java'],enhancementBudgetSeconds=0.001,totalBudgetSeconds=30)
        save(self.base/'auto.json',r);out=self.base/'auto';result=prepare(self.base/'auto.json',out)
        self.assertEqual(result['fullEnhancement'],'TIMED_OUT');self.assertTrue(load(out/'enhancement-log.json')['argv'])
        lifecycle=load(out/'enhancement-log.json');self.assertTrue(lifecycle['process']['treeStopped']);self.assertEqual(lifecycle['cleanup']['status'],'REMOVED')
        self.assertFalse(list(self.base.glob('.enhance-*')));self.assertFalse(list(out.rglob('*.db')));self.assertFalse(list(out.glob('.prepare-*')))
        self.assertTrue(any(t['name']=='good' and t['skeletonReady'] for t in result['tasks']));self.assertFalse(checked(out)['detailExport']['available'])

    def test_package_rename_root_relocation_and_order_metamorphism(self):
        project=self.base/'metamorphic';shutil.copytree(self.project,project)
        for p in project.rglob('*.java'):p.write_bytes(p.read_bytes().replace(b'package p;',b'package moved;'))
        r=dict(self.request,project=str(project),sourceRoots=list(reversed(self.request['sourceRoots'])))
        save(self.base/'metamorphic.json',r);out=self.base/'metamorphic-output';prepare(self.base/'metamorphic.json',out);idx=checked(out)
        old={(m['file'],m['kind'],m['signature']) for m in self.index['members'].values()}
        new={(m['file'],m['kind'],m['signature']) for m in idx['members'].values()};self.assertEqual(old,new)
        self.assertIn('return x+value;',query(out,'f(int)',owner='moved.A',module='one')['source'])
        self.assertNotEqual(idx['snapshot'],self.index['snapshot'])

    def test_crlf_primary_is_not_normalized_before_handoff(self):
        from source_context.assembly import run as assemble
        project=self.base/'crlf-project';shutil.copytree(self.project,project)
        p=project/'tests/p/T.java';p.write_bytes(p.read_bytes().replace(b'good(){',b'good(){\r\n'))
        save(self.base/'crlf-request.json',dict(self.request,project=str(project)));dest=self.base/'crlf-bundle';prepare(self.base/'crlf-request.json',dest)
        row=next(m for m in checked(dest)['members'].values() if m['owner']=='p.T' and m['name']=='good')
        target=self.base/'crlf-target.cj';target.write_bytes(b'class Target { func translated(): Unit { /* FRAGMENT_BEGIN:CRLF */ 0 /* FRAGMENT_END:CRLF */ } }')
        location=dict(file=row['file'],start_offset_utf16=row['start'],end_offset_utf16=row['end'],byte_start=row['byteStart'],byte_end=row['byteEnd'])
        save(self.base/'crlf-slot.json',[dict(source_member_id=row['id'],source_location=location,target_class='Target',target_member='translated',target_signature='func translated(): Unit',fill_slot='body',status='mapped',slot_id='CRLF')])
        result=assemble(dict(java=str(dest),task=row['id'],slotMap='crlf-slot.json',skeleton='crlf-target.cj'),self.base,self.base/'crlf-run')
        self.assertTrue(result['fragmentReady']);self.assertIn(source_text(dest,row).encode(),(self.base/'crlf-run/inputs/fragment-agent-input.md').read_bytes())


if __name__=='__main__':unittest.main()
