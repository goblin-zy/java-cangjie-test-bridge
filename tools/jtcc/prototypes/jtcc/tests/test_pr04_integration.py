import codecs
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
import jtcc_v03 as native
from compiler_evidence import analyze_snapshot
from static_delivery import export_context,hashfile
from context_projection import build_projection_bundle
from projection_verify import verify_projection_bundle
from projection_render import compact,render_projection


class ProjectionIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-pr04-');cls.root=Path(cls.temp.name);project=cls.root/'project';project.mkdir()
        def put(relative,text,encoding='utf-8',bom=b''):
            path=project/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(bom+text.encode(encoding))
        put('src/main/java/p/API.java','package p; public class API { public static <T> T identity(T value){return value;} public static int over(int x){return x;} public static String over(String x){return x;} }')
        for annotation in ['Test','BeforeEach']:put('src/test/java/org/junit/jupiter/api/'+annotation+'.java','package org.junit.jupiter.api; public @interface '+annotation+' {}')
        put('src/test/java/org/junit/jupiter/api/Assertions.java','package org.junit.jupiter.api; public class Assertions { public static void assertEquals(int a,int b){} public static void assertThrows(Class<?> c,Runnable r){} }')
        put('src/test/java/p/ParentTest.java','package p; import org.junit.jupiter.api.BeforeEach; class ParentTest { protected int value; @BeforeEach void setup(){value=1;} }')
        put('src/test/java/p/HelperA.java','package p; class HelperA {static int walk(int n){return n==0?0:HelperB.walk(n-1);} }')
        put('src/test/java/p/HelperB.java','package p; class HelperB {static int walk(int n){return n==0?0:HelperA.walk(n-1);} }')
        put('src/test/java/p/ChildTest.java','''package p; import org.junit.jupiter.api.Test; import static org.junit.jupiter.api.Assertions.*;
class ChildTest extends ParentTest {
 @Test void run(){ assertEquals(1,API.over(1)); HelperA.walk(2); String a=API.identity("x"); Integer b=API.identity(1); }
 @Test void failure(){assertThrows(IllegalArgumentException.class,()->{throw new IllegalArgumentException();});}
}''')
        put('src/test/java/p/NoBodyTest.java','package p; interface NoBodyTest { void declaration(); }')
        encoded='src/test/java/p/EncodedTest.java'
        put(encoded,r'package p; import org.junit.jupiter.api.Test; cl\u0061ss EncodedTest { @Test void run() \u007b String s="😀"; assert s.length()==2; \u007d }'+'\r\n','utf-16-le',codecs.BOM_UTF16_LE)
        cls.analysis=cls.root/'analysis';native.analyze(project,cls.analysis,selectors=['src/test/java/p/*Test.java'],encoding_overrides={encoded:'UTF-16LE'})
        cls.compiler=cls.root/'compiler';analyze_snapshot(cls.analysis,cls.compiler)
        cls.delivery=cls.root/'delivery';export_context(cls.compiler,cls.delivery)
        cls.before=hashfile(cls.compiler/'index/semantic.db');cls.bundle=cls.root/'projection'
        cls.result=build_projection_bundle(cls.delivery,cls.bundle,index=cls.compiler)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def negative(self,name):
        target=self.root/name;shutil.copytree(self.bundle,target);return target

    def refresh(self,root):
        index=core.read(root/'project/semantic-facts.json')
        for item in index['shards']:item['sha256']=hashfile(root/item['path'])
        core.write(root/'project/semantic-facts.json',index)
        manifest=core.read(root/'projection-manifest.json')
        for item in manifest['artifacts']:
            path=root/item['path'];item.update(sha256=hashfile(path),bytes=path.stat().st_size)
        manifest['projectionId']=core.digest({k:v for k,v in manifest.items() if k!='projectionId'});core.write(root/'projection-manifest.json',manifest)

    def change_model(self,root,path,model):
        core.md(path,compact(model)+'\n');core.md(path.with_suffix('.md'),render_projection(model));self.refresh(root)

    def test_full_static_chain_and_input_are_independent_of_translation_state(self):
        with patch('subprocess.run',side_effect=AssertionError('No subprocess in verification')),patch('state_store.StateStore.__init__',side_effect=AssertionError('No StateStore')):
            result=verify_projection_bundle(self.bundle)
        self.assertEqual('PASS',result['status']);self.assertEqual(4,result['files']);self.assertEqual(self.before,hashfile(self.compiler/'index/semantic.db'))
        self.assertFalse((self.bundle/'translation-state').exists())

    def test_t04_t05_inherited_fixture_and_cross_file_helper_are_recovered(self):
        index=core.read(self.bundle/'project/semantic-facts.json');facts={}
        for shard in index['shards']:facts.update(core.read(self.bundle/shard['path']))
        child=next(e for e in core.read(self.bundle/'stages/skeleton.json')['files'] if e['file'].endswith('ChildTest.java'))
        models=[core.read(self.bundle/e['fragmentRead']) for e in core.read(self.bundle/'stages/fragments.json')['units'] if e['fileId']==child['fileId'] and e.get('fragmentRead')]
        names={facts[k]['value'].get('name') for model in models for k in list(model['facts'])+model['sharedFactIds'] if k in facts and facts[k]['kind']=='SYMBOL'}
        self.assertIn('setup',names);self.assertIn('walk',names)
        self.assertTrue(core.read(self.bundle/'project/dependencies.json')['cycles'])

    def test_t12_deleting_assertion_occurrence_is_rejected_after_rehash(self):
        root=self.negative('missing-assertion');path=next((root/'fragments').glob('*/fragment.read.json'));model=core.read(path)
        key=next(k for k,v in model['facts'].items() if v['kind']=='REFERENCE')
        del model['facts'][key];model['requiredFactIds'].remove(key);self.change_model(root,path,model)
        with self.assertRaisesRegex(ValueError,'COVERAGE_FAILED'):verify_projection_bundle(root)

    def test_t13_modified_normalized_fact_is_rejected_after_rehash(self):
        root=self.negative('changed-fact');index=core.read(root/'project/semantic-facts.json');path=root/index['shards'][0]['path'];facts=core.read(path)
        key=next(k for k in facts if facts[k]['kind']=='SYMBOL');facts[key]['value']['declaredSignature']='p.INVENTED';core.write(path,facts);self.refresh(root)
        with self.assertRaisesRegex(ValueError,'NORMALIZED_FACT_CONTENT'):verify_projection_bundle(root)

    def test_deleting_dependency_edge_is_independently_rejected(self):
        root=self.negative('changed-graph');path=root/'project/dependencies.json';graph=core.read(path);graph['edges'].pop();core.write(path,graph);self.refresh(root)
        with self.assertRaisesRegex(ValueError,'DEPENDENCY_GRAPH_CONTENT'):verify_projection_bundle(root)

    def test_dropping_unknown_boundary_is_rejected_after_rehash(self):
        root=self.negative('missing-unknown');path=next((root/'files').glob('*/file.read.json'));model=core.read(path);model['boundaries']=[];self.change_model(root,path,model)
        with self.assertRaisesRegex(ValueError,'UNKNOWN_BOUNDARIES'):verify_projection_bundle(root)

    def test_markdown_must_match_semantics_even_after_rehash(self):
        root=self.negative('changed-markdown');path=next((root/'fragments').glob('*/fragment.read.md'));path.write_bytes(b'MISSING ASSERTIONS');self.refresh(root)
        with self.assertRaisesRegex(ValueError,'MARKDOWN_CONTENT'):verify_projection_bundle(root)

    def test_budget_is_remeasured_instead_of_trusting_report(self):
        root=self.negative('changed-budget');path=root/'projection-report.json';report=core.read(path);report['budgets'][0]['actualTokens']['markdown']=0;core.write(path,report);self.refresh(root)
        with self.assertRaisesRegex(ValueError,'BUDGET_MEASUREMENT'):verify_projection_bundle(root)

    def test_t14_t16_moving_and_repeating_keep_verifiability_and_identity(self):
        moved=self.root/'moved';shutil.copytree(self.bundle,moved);self.assertEqual('PASS',verify_projection_bundle(moved)['status'])
        repeat=build_projection_bundle(self.delivery,self.root/'repeated',index=self.compiler)
        self.assertEqual(self.result['projectionId'],repeat['projectionId'])

    def test_t15_file_only_reuses_shared_context(self):
        entries=core.read(self.bundle/'stages/fragments.json')['units'];file_only=[e for e in entries if e['contextMode']=='FILE_ONLY']
        self.assertEqual(1,len(file_only));self.assertIsNone(file_only[0]['fragmentRead'])

    def test_t18_original_bom_crlf_unicode_source_stays_intact(self):
        path=self.bundle/'archive/materials/original/src/test/java/p/EncodedTest.java'
        self.assertTrue(path.read_bytes().startswith(codecs.BOM_UTF16_LE));self.assertIn('\r\n',path.read_bytes()[2:].decode('utf-16-le'));verify_projection_bundle(self.bundle)

    def test_incomplete_index_scope_and_budget_overflow_are_explicit(self):
        root=self.root/'without-index';result=build_projection_bundle(self.delivery,root,file_budget=0,fragment_budget=0)
        self.assertIn('MANDATORY_OVER_BUDGET',result['budgetStatuses']);report=core.read(root/'projection-report.json')
        units=core.read(root/'stages/fragments.json')['units'];self.assertTrue(any(e.get('missingDependencies') for e in units));verify_projection_bundle(root)

    def test_no_overwrite_or_escaped_output(self):
        for out in [self.delivery,self.delivery/'nested',self.bundle]:
            with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):build_projection_bundle(self.delivery,out)


if __name__=='__main__':unittest.main()
