"""Fresh three-framework project and verified skeleton/fragment deliveries."""
import copy,shutil,sys,tempfile,unittest
from pathlib import Path
HOME=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HOME/'scripts'))
import jtcc as core
from jtcc_v03 import analyze
from compiler_evidence import analyze_snapshot
from agent_context.assertion_pipeline import build_assertions
from agent_context.assertion_verify import verify_assertions
from agent_context.origin_pipeline import build_origins
from agent_context.contract_pipeline import publish_contract
from agent_context.business_pipeline import publish_business
from agent_context.compact_pipeline import publish_reading
from agent_context.delta_pipeline import publish_delta
from agent_context.delta_verify import verify_delta
from agent_context.expression_facts import hashfile


class StableFrameworks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);project=cls.root/'project';folder=project/'src/test/java';folder.mkdir(parents=True)
        texts={
          'Basic3.java':'public class Basic3 extends junit.framework.TestCase { public void testBasics(){assertEquals(1,1);assertNotNull("a");assertTrue(true);} }',
          'Basic4.java':'public class Basic4 { @org.junit.Before public void setup(){} @org.junit.Test public void basics(){ org.junit.Assert.assertEquals("message",1,1);org.junit.Assert.assertNotNull("a");org.junit.Assert.assertTrue(true);org.assertj.core.api.Assertions.assertThat(Integer.valueOf(1)).isEqualTo(1); } }',
          'Basic5.java':'public class Basic5 { @org.junit.jupiter.api.Test void basics(){org.junit.jupiter.api.Assertions.assertEquals(1,1,"message");org.junit.jupiter.api.Assertions.assertNotNull("a");org.junit.jupiter.api.Assertions.assertTrue(true);org.junit.jupiter.api.Assertions.assertEquals((Object)"a",(Object)"a");} }',
          'Advanced4.java':'public class Advanced4 { @org.junit.Ignore @org.junit.Test(expected=RuntimeException.class,timeout=1) public void ignored(){org.junit.Assert.assertTrue(true);} @org.junit.Test public void arrays(){org.junit.Assert.assertArrayEquals(new int[]{1},new int[]{1});} }',
          'Fake.java':'class Fake { @interface Test{} @Test public void looksLikeTest(){} }'}
        for name,text in texts.items():(folder/name).write_text(text,encoding='utf-8')
        jars=[str(p) for p in (HOME/'vendor/r02-libs').glob('*.jar')]+[str(p) for p in (HOME/'vendor/test-libs').glob('*.jar')]
        analyze(project,cls.root/'analysis',release=8,classpath=jars)
        analyze_snapshot(cls.root/'analysis',cls.root/'compiler');cls.index=cls.root/'compiler'
        for name in texts:build_assertions(cls.index,cls.root/name,['src/test/java/'+name])

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_all_three_have_real_declared_tests_and_basic_assertions(self):
        for file,style,count in [('Basic3.java','JUnit3',3),('Basic4.java','JUnit4',4),('Basic5.java','JUnit5',4)]:
            with self.subTest(file=file):
                d=core.read(self.root/file/'test-discovery.json');f=core.read(self.root/file/'assertion-facts.json')
                self.assertEqual([t['framework'] for t in d['tests']],[style]);self.assertEqual(len(f['assertions']),count)
                self.assertEqual(verify_assertions(self.index,self.root/file)['status'],'PASS_STRUCTURAL_ONLY')

    def test_message_directions_junit4_first_jupiter_last(self):
        a=next(a for a in core.read(self.root/'Basic4.java/assertion-facts.json')['assertions'] if a['comparison']['kind']=='PRIMITIVE_EQUALS')
        b=next(a for a in core.read(self.root/'Basic5.java/assertion-facts.json')['assertions'] if a['comparison']['kind']=='PRIMITIVE_EQUALS')
        self.assertEqual(a['rule']['parameterRoles'],{'message':0,'expected':1,'actual':2})
        self.assertEqual(b['rule']['parameterRoles'],{'expected':0,'actual':1,'message':2})

    def test_advanced_options_and_arrays_are_explicit_gaps(self):
        d=core.read(self.root/'Advanced4.java/test-discovery.json');f=core.read(self.root/'Advanced4.java/assertion-facts.json')
        self.assertTrue(any(b['code']=='UNSUPPORTED_FRAMEWORK_CONFIGURATION' for b in d['boundaries']))
        self.assertEqual(len(f['assertions']),1);self.assertEqual(len(f['uninterpretedCandidates']),1)
        verify_assertions(self.index,self.root/'Advanced4.java')

    def test_same_named_annotation_is_not_junit4_or_jupiter(self):
        self.assertEqual(core.read(self.root/'Fake.java/test-discovery.json')['tests'],[])
        verify_assertions(self.index,self.root/'Fake.java')

    def test_all_three_full_static_chain_and_required_sources(self):
        for file in ['Basic3.java','Basic4.java','Basic5.java']:
            with self.subTest(file=file):
                out=self.root/(file+'-chain');out.mkdir()
                build_origins(self.index,self.root/file,out/'d3');publish_contract(self.index,out/'d3',out/'d4')
                publish_business(self.index,out/'d4',out/'d5');publish_reading(self.index,out/'d5',out/'d6',file='src/test/java/'+file)
                publish_delta(self.index,out/'d6',out/'d7');verify_delta(self.index,out/'d7')
                plan=core.read(out/'d7/read-plan-v2.json')
                for task in [plan['skeleton'],*plan['delta'].values()]:
                    for name in task['required']:self.assertTrue((out/'d7'/name).is_file())

    def test_rehashed_role_or_declaration_deletion_rejected(self):
        for name in ['Basic4.java','Basic5.java']:
            out=self.root/(name+'-bad');shutil.copytree(self.root/name,out)
            f=core.read(out/'assertion-facts.json');f['assertions'][0]['roles'].clear();core.write(out/'assertion-facts.json',f)
            m=core.read(out/'manifest.json');m['artifacts']['assertion-facts.json']=hashfile(out/'assertion-facts.json');m['contentId']=core.digest({k:v for k,v in m.items() if k!='contentId'});core.write(out/'manifest.json',m)
            with self.assertRaises(ValueError):verify_assertions(self.index,out)

    def test_one_command_publication_and_root_identity_validation(self):
        import subprocess
        from publish_agent_context import verify_release
        out=self.root/'public-release'
        p=subprocess.run([sys.executable,str(HOME/'scripts/publish_agent_context.py'),'--index',str(self.index),
            '--select-test','src/test/java/Basic4.java','--output',str(out)],capture_output=True,timeout=120)
        self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
        self.assertEqual(verify_release(out)['status'],'PASS_CONSUMER_PROTOCOL_ONLY')
        again=self.root/'public-release-repeat'
        repeated=subprocess.run([sys.executable,str(HOME/'scripts/publish_agent_context.py'),'--index',str(self.index),
            '--select-test','src/test/java/Basic4.java','--output',str(again)],capture_output=True,timeout=120)
        self.assertEqual(repeated.returncode,0)
        self.assertEqual(core.read(out/'delivery-index.json')['files'][0]['contentId'],core.read(again/'delivery-index.json')['files'][0]['contentId'])
        d=core.read(out/'delivery-index.json');d['files'][0]['fileId']='wrong';core.write(out/'delivery-index.json',d)
        with self.assertRaisesRegex(ValueError,'IDENTITY'):verify_release(out)

    def test_unmatched_selector_publishes_blocked_diagnostic(self):
        import subprocess
        out=self.root/'blocked-release'
        p=subprocess.run([sys.executable,str(HOME/'scripts/publish_agent_context.py'),'--index',str(self.index),
            '--select-test','missing.java','--output',str(out)],capture_output=True,timeout=120)
        self.assertEqual(p.returncode,2)
        self.assertEqual(core.read(out/'acceptance.json')['status'],'BLOCKED')


if __name__=='__main__':unittest.main()
