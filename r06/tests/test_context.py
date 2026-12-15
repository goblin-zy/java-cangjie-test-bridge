"""Independent source oracles: expected dependencies are named here, not produced by selector."""
import copy,json,shutil,tempfile,unittest
from pathlib import Path
from r06.context import Project, generate, verify, query, hash_bytes, native, build_semantics, semantic_lines, main

JAVA='''package demo;
import org.junit.Test;
import org.junit.Before;
import static org.junit.Assert.assertEquals;
class Base {
    protected int parentValue;
    @Before public void parentSetup() { parentValue = 4; }
    protected int inherited() { return 4; }
}
public class ExampleTest extends Base {
    private String unicode = "😀";
    private int base = 10;
    private int unused = 100;
    private int changed = adjust();
    private int adjust() { base = 10; return 0; }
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
    @Test public void testResource() { ExampleTest.class.getResourceAsStream("fixture.txt"); }
    @Test public void testDynamicResource() { getClass().getResourceAsStream("dynamic.txt"); }
    @org.junit.jupiter.api.Test public void testDeferred() {
        org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> { mutate(); });
    }
    private void mutate() { value++; throw new IllegalArgumentException(); }
}
'''

class ContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-r06-');cls.root=Path(cls.tmp.name)
        source=cls.root/'project/src/test/java/demo/ExampleTest.java';source.parent.mkdir(parents=True)
        start=JAVA.index('class Base {');end=JAVA.index('public class ExampleTest')
        (source.parent/'Base.java').write_bytes(('package demo; import org.junit.Before;\n'+JAVA[start:end]).encode('utf-8'))
        body=JAVA[:start]+JAVA[end:];source.write_bytes(b'\xef\xbb\xbf'+body.replace('\n','\r\n').encode('utf-8'))
        (source.parent/'Empty.java').write_bytes(b'package demo; interface Empty {}')
        resource=cls.root/'project/src/test/resources/demo/fixture.txt';resource.parent.mkdir(parents=True);resource.write_bytes(b'expected fixture\n')
        repo=Path(__file__).resolve().parents[2];libs=repo/'tools/jtcc/prototypes/jtcc/vendor/test-libs'
        jars=[libs/'junit-4.11.jar',libs/'hamcrest-core-1.3.jar',*(libs.parent/'r02-libs').glob('*.jar')]
        index=cls.root/'analysis';native.analyze(cls.root/'project',index,release=8,classpath=list(map(str,jars)))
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
        self.assertIn('@Test public void testCalculate()',self.p.context_header(t))

    def test_external_preserves_consumer_ids(self):
        tasks=self.tasks();external={'schemaVersion':'jtcc-source-fragments-v1','tasks':[{**t,'consumerFragmentId':'external-'+str(i)} for i,t in enumerate(tasks)]}
        got=self.p.catalog(['src/test/java/demo/ExampleTest.java'],external);self.assertEqual(len(tasks),len(got));self.assertTrue(all(t['consumerFragmentId'].startswith('external-') for t in got))

    def test_external_without_internal_fragment_ids(self):
        tasks=self.tasks()
        for i,t in enumerate(tasks):t.pop('fragmentId');t['consumerFragmentId']='consumer'+str(i)
        self.assertEqual(len(tasks),len(self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':tasks})))

    def test_bom_crlf_non_bmp_byte_positions(self):
        t=next(t for t in self.tasks() if t['kind']=='field' and '😀' in self.p.fragment_text(t));raw=self.p.source(t['fileId']).raw
        self.assertEqual('"😀"',raw[t['byteSpan']['start']:t['byteSpan']['end']].decode('utf-8'))
        self.assertNotEqual(t['span']['end']-t['span']['start'],t['byteSpan']['end']-t['byteSpan']['start'])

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

    def test_potential_initialization_effect_cannot_be_silently_omitted(self):
        self.assertTrue({'changed','adjust'}<=self.names(self.p.collect(self.task('testCalculate'))))

    def test_fixture_source_does_not_establish_state(self):
        r=self.p.collect(self.task('testValue'));self.assertTrue({'setup','prepare','value'}<=self.names(r));self.assertIn('FIXTURE_EFFECT_NOT_ANALYZED',r['limitations'])

    def test_inherited_helper_source(self):
        r=self.p.collect(self.task('testInherited'));self.assertIn('inherited',self.names(r))
        self.assertTrue(any(i['sourcePath'].endswith('/Base.java') for i in r['items']))

    def test_rehashed_semantic_barrier_deletions_rejected(self):
        paths=['src/test/java/demo/ExampleTest.java'];sem=build_semantics(self.p,paths,self.root/'barrier-oracle')
        baseline=self.root/'barrier-baseline';generate(self.p,baseline,paths,semantics=sem)
        self.assertEqual('PASS',verify(self.p,baseline)['status'])
        index=json.loads((baseline/'context-index.json').read_bytes());row=next(t for t in index['fragments'] if t['ownerSymbolId']==self.task('testDeferred')['ownerSymbolId'])
        original=json.loads((baseline/row['analysis']).read_bytes());test=original['semantics']['tests'][0]
        self.assertTrue(test['assertions']);self.assertTrue(test['assertions'][0]['comparison']['deferredInvocationLinks']);self.assertTrue(test['effects'])
        for name in ['exception','deferred','effects']:
            with self.subTest(mutation=name):
                out=self.root/('barrier-'+name);shutil.copytree(baseline,out);d=copy.deepcopy(original)
                if name=='effects':d['semantics']['tests'][0]['effects']=[]
                elif name=='deferred':d['semantics']['tests'][0]['assertions'][0]['comparison']['deferredInvocationLinks']=[]
                else:d['semantics']['tests'][0]['assertions'][0]['comparison']={}
                (out/row['analysis']).write_bytes(json.dumps(d).encode())
                primary=(out/row['primary']).read_bytes().decode('utf-8')
                primary=primary.replace('\n'.join(semantic_lines(original['semantics']['tests'])),'\n'.join(semantic_lines(d['semantics']['tests'])))
                (out/row['primary']).write_bytes(primary.encode('utf-8'));row_hash=hash_bytes((out/row['primary']).read_bytes())
                changed_index=json.loads((out/'context-index.json').read_bytes())
                next(t for t in changed_index['fragments'] if t['fragmentId']==row['fragmentId'])['primaryHash']=row_hash
                (out/'context-index.json').write_bytes(json.dumps(changed_index).encode())
                m=json.loads((out/'manifest.json').read_bytes())
                for path in [row['analysis'],row['primary'],'context-index.json']:m['artifacts'][path]=hash_bytes((out/path).read_bytes())
                (out/'manifest.json').write_bytes(json.dumps(m).encode())
                with self.assertRaisesRegex(ValueError,'SEMANTIC_PARENT_COVERAGE'):verify(self.p,out)

    def test_rehashed_initializer_and_wrong_overload_rejected(self):
        baseline=self.root/'binding-baseline';generate(self.p,baseline,['src/test/java/demo/ExampleTest.java'])
        index=json.loads((baseline/'context-index.json').read_bytes());row=next(t for t in index['fragments'] if t['ownerSymbolId']==self.task('testCalculate')['ownerSymbolId'])
        original=json.loads((baseline/row['analysis']).read_bytes())
        for name in ['base','changed','calculate']:
            with self.subTest(mutation=name):
                out=self.root/('binding-'+name);shutil.copytree(baseline,out);d=copy.deepcopy(original)
                item=next(i for i in d['items'] if self.p.symbols[i['symbolId']]['detail']['name']==name);d['items'].remove(item)
                if name=='calculate':
                    wrong=next(s for s in self.p.symbols.values() if s['kind']=='method' and s['detail'].get('name')=='calculate' and '900' in self.p.symbol_source(s['id']))
                    d['items'].append({**item,'symbolId':wrong['id'],'source':self.p.symbol_source(wrong['id'])})
                (out/row['analysis']).write_bytes(json.dumps(d).encode())
                m=json.loads((out/'manifest.json').read_bytes());m['artifacts'][row['analysis']]=hash_bytes((out/row['analysis']).read_bytes());(out/'manifest.json').write_bytes(json.dumps(m).encode())
                with self.assertRaisesRegex(ValueError,'CONTEXT_COVERAGE'):verify(self.p,out)

    def test_inherited_fixture_source_preserved(self):
        self.assertTrue({'parentSetup','parentValue'}<=self.names(self.p.collect(self.task('testInherited'))))

    def test_cycles_terminate(self):
        r=self.p.collect(self.task('testRecursive'));self.assertEqual(1,len([i for i in r['items'] if self.p.symbols[i['symbolId']]['detail']['name']=='recursive']))

    def test_budget_reports_missing(self):
        r=self.p.collect(self.task('testCalculate'),max_nodes=1);self.assertTrue(any(g['code']=='CONTEXT_NODE_LIMIT' for g in r['gaps']))

    def test_deep_budget_reports_missing(self):
        r=self.p.collect(self.task('testCalculate'),max_depth=0);self.assertTrue(r['gaps'])

    def test_rehashed_required_query_removal_rejected(self):
        out=self.root/'budget-query';generate(self.p,out,['src/test/java/demo/ExampleTest.java'],max_nodes=1)
        self.assertEqual('PASS',verify(self.p,out)['status'])
        index=json.loads((out/'context-index.json').read_bytes());row=next(t for t in index['fragments'] if t['ownerSymbolId']==self.task('testCalculate')['ownerSymbolId'])
        self.assertTrue(row['reading']['requiredQueries']);row['reading']['requiredQueries']=[]
        (out/'context-index.json').write_bytes(json.dumps(index).encode())
        m=json.loads((out/'manifest.json').read_bytes());m['artifacts']['context-index.json']=hash_bytes((out/'context-index.json').read_bytes());(out/'manifest.json').write_bytes(json.dumps(m).encode())
        with self.assertRaisesRegex(ValueError,'REQUIRED_QUERY_COVERAGE'):verify(self.p,out)

    def test_resource_literal_contents(self):
        r=self.p.collect(self.task('testResource'));self.assertEqual('expected fixture\n',r['resources'][0]['display'])

    def test_dynamic_resource_explicit_gap(self):
        r=self.p.collect(self.task('testDynamicResource'));self.assertTrue(any(g['code']=='RESOURCE_PATH_DYNAMIC_OR_CLASS_ANCHOR_UNKNOWN' for g in r['gaps']))

    def test_no_body_declaration_whole_file_fallback(self):
        tasks=self.p.catalog(['src/test/java/demo/Empty.java']);self.assertEqual('whole_file',tasks[0]['kind'])
        out=self.root/'whole-file';generate(self.p,out,['src/test/java/demo/Empty.java']);self.assertEqual('PASS',verify(self.p,out)['status'])

    def test_same_name_different_owner_rejected(self):
        tasks=self.tasks();tasks[0]['ownerSymbolId']='other-owner'
        with self.assertRaisesRegex(ValueError,'IDENTITY'):self.p.catalog(['src/test/java/demo/ExampleTest.java'],{'tasks':tasks})

    def test_assertion_removal_after_rehash_rejected(self):
        paths=['src/test/java/demo/ExampleTest.java'];sem=build_semantics(self.p,paths,self.root/'semantic-oracle')
        out=self.root/'semantic-output';generate(self.p,out,paths,semantics=sem)
        self.assertEqual('PASS',verify(self.p,out)['status'])
        index=json.loads((out/'context-index.json').read_bytes());row=next(t for t in index['fragments'] if t['ownerSymbolId']==self.task('testCalculate')['ownerSymbolId'])
        d=json.loads((out/row['analysis']).read_bytes());self.assertTrue(d['semantics']['tests'][0]['assertions']);d['semantics']['tests'][0]['assertions']=[]
        (out/row['analysis']).write_bytes(json.dumps(d).encode())
        m=json.loads((out/'manifest.json').read_bytes());m['artifacts'][row['analysis']]=hash_bytes((out/row['analysis']).read_bytes());(out/'manifest.json').write_bytes(json.dumps(m).encode())
        with self.assertRaisesRegex(ValueError,'SEMANTIC_PARENT_COVERAGE'):verify(self.p,out)

    def test_config_relative_index_and_output_cli(self):
        cfg=self.root/'request.json';cfg.write_bytes(json.dumps({'index':'compiler','output':'configured-output','files':['src/test/java/demo/Empty.java']}).encode())
        import contextlib,io
        with contextlib.redirect_stdout(io.StringIO()):code=main(['generate','--config',str(cfg)])
        self.assertEqual(0,code);self.assertTrue((self.root/'configured-output/context-index.json').is_file())

    def test_unknown_resource_does_not_read_paths(self):
        out=self.root/'bad-query';generate(self.p,out,['src/test/java/demo/Empty.java'])
        for rid in ['../../README.md','unknown','C:/Windows/system.ini']:
            with self.subTest(rid=rid),self.assertRaisesRegex(ValueError,'UNKNOWN_RESOURCE'):query(out,rid)

    def test_deleted_fixture_unknown_rejected_after_rehash(self):
        out=self.root/'unknown-output';generate(self.p,out,['src/test/java/demo/ExampleTest.java'])
        index=json.loads((out/'context-index.json').read_bytes());row=next(t for t in index['fragments'] if t['ownerSymbolId']==self.task('testValue')['ownerSymbolId'])
        d=json.loads((out/row['analysis']).read_bytes());d['limitations'].remove('FIXTURE_EFFECT_NOT_ANALYZED');(out/row['analysis']).write_bytes(json.dumps(d).encode())
        m=json.loads((out/'manifest.json').read_bytes());m['artifacts'][row['analysis']]=hash_bytes((out/row['analysis']).read_bytes());(out/'manifest.json').write_bytes(json.dumps(m).encode())
        with self.assertRaisesRegex(ValueError,'SEMANTIC_LIMITATION'):verify(self.p,out)

    def test_query_rejects_other_content_same_name(self):
        out=self.root/'query-output';generate(self.p,out,['src/test/java/demo/ExampleTest.java'])
        index=json.loads((out/'context-index.json').read_bytes());rid=next(iter(index['resources']));r=index['resources'][rid]
        (out/r['path']).write_bytes(b'other source')
        with self.assertRaisesRegex(ValueError,'RESOURCE_HASH'):query(out,rid)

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
