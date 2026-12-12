"""Compiler-backed R02 direct-chain positives and adversarial semantic tampering."""
import copy,json,os,shutil,sys,tempfile,unittest
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'scripts'))
import jtcc as core
from jtcc_v03 import analyze
from compiler_evidence import analyze_snapshot
from agent_context.assertion_pipeline import build_assertions
from agent_context.assertion_verify import verify_assertions
from agent_context.expression_facts import hashfile


class FluentR02(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        project=cls.root/'project';source=project/'src/test/java';source.mkdir(parents=True)
        (source/'Cases.java').write_text('''import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.*;
class Cases {
 @Test void integer() { assertThat(Integer.valueOf(3)).isEqualTo(3); }
 @Test void nullValue() { assertThat((Integer)null).isEqualTo(0); }
 @Test void nullCheck() { assertThat((Integer)null).isNull(); }
 @Test void throwsCase() { assertThatIllegalArgumentException().isThrownBy(() -> { throw new IllegalArgumentException(); }); }
 @Test void configured() { assertThat(Integer.valueOf(3)).usingComparator((a,b) -> 0).isEqualTo(4); }
 @Test void unsupported() { assertThat((Integer)null).isNotNull(); }
 @Test void unknownCallable() { org.assertj.core.api.ThrowableAssert.ThrowingCallable c=() -> {}; assertThatIllegalArgumentException().isThrownBy(c); }
 void helper() { assertThat(Integer.valueOf(2)).isEqualTo(2); }
}
''',encoding='utf-8')
        (source/'Impostor.java').write_text('class Impostor { @interface Test {} @Test void fake() {} }',encoding='utf-8')
        jars=[str(p) for p in (HOME/'vendor/r02-libs').glob('*.jar')]
        analyze(project,cls.root/'analysis',release=8,classpath=jars,selectors=['src/test/java/Cases.java','src/test/java/Impostor.java'])
        analyze_snapshot(cls.root/'analysis',cls.root/'compiler')
        cls.index=cls.root/'compiler';cls.bundle=cls.root/'d2'
        build_assertions(cls.index,cls.bundle,['src/test/java/Cases.java','src/test/java/Impostor.java'])
        cls.facts=core.read(cls.bundle/'assertion-facts.json');cls.discovery=core.read(cls.bundle/'test-discovery.json')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_verified_direct_declarations_and_custom_annotation(self):
        self.assertEqual(len(self.discovery['tests']),7)
        self.assertEqual(len(self.discovery['coverageLedger']['unsupportedCandidates']),1)
        self.assertEqual(verify_assertions(self.index,self.bundle)['status'],'PASS_STRUCTURAL_ONLY')

    def test_four_interpreted_three_explicit_unsupported(self):
        self.assertEqual(len(self.facts['assertions']),4)
        self.assertEqual(len(self.facts['uninterpretedCandidates']),3)
        self.assertEqual(len(self.facts['terminalCoverage']),7)

    def test_producer_role_and_boxed_null_not_zero(self):
        a=next(a for a in self.facts['assertions'] if a['testName']=='nullValue')
        self.assertEqual(a['roles']['actual']['source'],'(Integer)null')
        self.assertEqual(a['comparison']['actualNullPolicy'],'FAIL_NOT_ZERO')
        self.assertNotEqual(a['rule']['roleSources']['actual']['originEventId'],a['eventId'])

    def test_deferred_callback_is_not_pure(self):
        a=next(a for a in self.facts['assertions'] if a['testName']=='throwsCase')
        self.assertEqual(a['rule']['effectPolicy'],'MAY_WRITE')
        self.assertEqual(a['comparison']['matching'],'INSTANCE_OF_INCLUDING_SUBTYPES')
        self.assertEqual(len(a['comparison']['deferredInvocationLinks']),1)

    def test_semantic_tampering_rejected_after_rehash(self):
        mutations=[('role',lambda f:f['assertions'][0]['roles'].clear()),
            ('coverage',lambda f:f['terminalCoverage'].pop()),
            ('effect',lambda f:next(a for a in f['assertions'] if a['testName']=='throwsCase')['rule'].update(effectPolicy='KNOWN_BOUNDED')),
            ('trigger',lambda f:next(a for a in f['assertions'] if a['testName']=='throwsCase')['comparison']['deferredInvocationLinks'][0].update(deferredRegionId='forged'))]
        for name,mutate in mutations:
            with self.subTest(name=name):
                out=self.root/('bad-'+name);shutil.copytree(self.bundle,out)
                f=copy.deepcopy(self.facts);mutate(f);core.write(out/'assertion-facts.json',f)
                m=core.read(out/'manifest.json');m['artifacts']['assertion-facts.json']=hashfile(out/'assertion-facts.json');m['contentId']=core.digest({k:v for k,v in m.items() if k!='contentId'});core.write(out/'manifest.json',m)
                with self.assertRaises(ValueError):verify_assertions(self.index,out)


if __name__=='__main__':unittest.main()
