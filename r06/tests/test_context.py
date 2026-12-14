"""Independent source oracles: expected dependencies are named here, not produced by selector."""
import copy,json,shutil,tempfile,unittest
from pathlib import Path
from r06.context import Project, generate, verify, query, hash_bytes, native

JAVA='''package demo;
import org.junit.Test;
import org.junit.Before;
import static org.junit.Assert.assertEquals;
class Base { protected int inherited() { return 4; } }
public class ExampleTest extends Base {
    private int base = 10;
    private int unused = 100;
    private int value;
    @Before public void setup() { prepare(); }
    private void prepare() { value = 5; }
    private int normalize(int x) { return Math.abs(x); }
    private int calculate(int x) { return normalize(x) + base; }
    private int calculate(String x) { return 900; }
    private int recursive(int x) { return x == 0 ? 0 : recursive(x-1); }
    private void unrelatedHelper() { unused++; }
    @Test public void testCalculate() { assertEquals(15, calculate(-5)); }
    @Test public void testValue() { assertEquals(5, value); }
    @Test public void testInherited() { assertEquals(4, inherited()); }
    @Test public void testRecursive() { assertEquals(0, recursive(2)); }
}
'''

class ContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-r06-');cls.root=Path(cls.tmp.name)
        source=cls.root/'project/src/test/java/demo/ExampleTest.java';source.parent.mkdir(parents=True);source.write_bytes(JAVA.encode())
        repo=Path(__file__).resolve().parents[2];libs=repo/'tools/jtcc/prototypes/jtcc/vendor/test-libs'
        index=cls.root/'analysis';native.analyze(cls.root/'project',index,release=8,classpath=[str(libs/'junit-4.11.jar'),str(libs/'hamcrest-core-1.3.jar')])
        from compiler_evidence import analyze_snapshot
        cls.index=cls.root/'compiler';analyze_snapshot(index,cls.index)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def setUp(self):self.p=Project(self.index);self.addCleanup(self.p.close)
    def tasks(self):return self.p.catalog(['src/test/java/demo/ExampleTest.java'])
    def task(self,name):return next(t for t in self.tasks() if self.p.symbols[t['ownerSymbolId']]['detail']['name']==name)
    def names(self,result):return {self.p.symbols[i['symbolId']]['detail']['name'] for i in result['items']}

    def test_native_source_matches_original(self):
        t=self.task('testCalculate');self.assertIn('calculate(-5)',self.p.fragment_text(t));self.assertEqual('method',t['kind'])

    def test_external_preserves_consumer_ids(self):
        tasks=self.tasks();external={'schemaVersion':'jtcc-source-fragments-v1','tasks':[{**t,'consumerFragmentId':'external-'+str(i)} for i,t in enumerate(tasks)]}
        got=self.p.catalog(['src/test/java/demo/ExampleTest.java'],external);self.assertEqual(len(tasks),len(got));self.assertTrue(all(t['consumerFragmentId'].startswith('external-') for t in got))

    def test_external_wrong_hash(self):
        tasks=self.tasks();tasks[0]['sourceHash']='wrong'
        with self.assertRaisesRegex(ValueError,'IDENTITY'):self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':tasks})

    def test_external_body_offset(self):
        tasks=self.tasks();tasks[0]['span']['start']+=1
        with self.assertRaisesRegex(ValueError,'RANGE'):self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':tasks})

    def test_external_byte_offset(self):
        tasks=self.tasks();tasks[0]['byteSpan']['end']-=1
        with self.assertRaisesRegex(ValueError,'RANGE'):self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':tasks})

    def test_external_missing_and_duplicate(self):
        tasks=self.tasks()
        for bad in [tasks[:-1],tasks+[copy.deepcopy(tasks[0])]]:
            with self.subTest(size=len(bad)),self.assertRaises(ValueError):self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':bad})

    def test_helpers_fields_and_unrelated_exclusion(self):
        r=self.p.collect(self.task('testCalculate'));names=self.names(r)
        self.assertTrue({'normalize','calculate','base','setup','prepare','value'}<=names,names)
        self.assertNotIn('unused',names);self.assertNotIn('unrelatedHelper',names)
        sources='\n'.join(i['source'] for i in r['items']);self.assertNotIn('return 900',sources)

    def test_fixture_source_does_not_establish_state(self):
        r=self.p.collect(self.task('testValue'));self.assertTrue({'setup','prepare','value'}<=self.names(r));self.assertIn('FIXTURE_EFFECT_NOT_ANALYZED',r['limitations'])

    def test_inherited_helper_source(self):
        self.assertIn('inherited',self.names(self.p.collect(self.task('testInherited'))))

    def test_cycles_terminate(self):
        r=self.p.collect(self.task('testRecursive'));self.assertEqual(1,len([i for i in r['items'] if self.p.symbols[i['symbolId']]['detail']['name']=='recursive']))

    def test_budget_reports_missing(self):
        r=self.p.collect(self.task('testCalculate'),max_nodes=1);self.assertTrue(any(g['code']=='CONTEXT_NODE_LIMIT' for g in r['gaps']))

    def test_deep_budget_reports_missing(self):
        r=self.p.collect(self.task('testCalculate'),max_depth=0);self.assertTrue(r['gaps'])

    def test_output_verify_query_and_tamper(self):
        out=self.root/'consumer'
        if out.exists():shutil.rmtree(out)
        generate(self.p,out,['src/test/java/demo/ExampleTest.java'])
        self.assertEqual('PASS',verify(self.p,out)['status'])
        catalog=json.loads((out/'context-index.json').read_bytes());rid=next(iter(catalog['resources']))
        self.assertTrue(query(out,rid)['content'])
        with self.assertRaises(ValueError):query(out,'../../etc')
        # Rehash after removing one required helper: verifier must reconstruct from source refs.
        row=next(t for t in catalog['fragments'] if t['ownerSymbolId']==self.task('testCalculate')['ownerSymbolId'])
        detail=json.loads((out/row['analysis']).read_bytes());helper=next(i for i in detail['items'] if self.p.symbols[i['symbolId']]['detail']['name']=='normalize')
        detail['items'].remove(helper);(out/row['analysis']).write_text(json.dumps(detail),encoding='utf-8')
        manifest=json.loads((out/'manifest.json').read_bytes());manifest['artifacts'][row['analysis']]=hash_bytes((out/row['analysis']).read_bytes());(out/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'CONTEXT_COVERAGE'):verify(self.p,out)

if __name__=='__main__':unittest.main()
