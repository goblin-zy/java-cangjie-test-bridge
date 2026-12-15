"""Independent named source goldens and adversarial rehash tests for the new consumer."""
import copy,json,shutil,tempfile,unittest
from pathlib import Path
from r06.tests import test_context as old
from r06.context import Project,native,build_semantics,load,save,hash_bytes,query,verify
from r06.consumer61 import generate61

BUSINESS='''package demo;
public class Business<T> {
  private static final Business INSTANCE = new Business();
  private final Integer threshold;
  public Business() { this((Integer)null); }
  public Business(Integer threshold) { if (threshold != null && threshold < 0) { throw new IllegalArgumentException("threshold"); } this.threshold=threshold; }
  public Business(String unused) { this.threshold=null; }
  public Integer apply(CharSequence left, CharSequence right) {
    if (threshold != null) { return limited(left,right,threshold); }
    return unlimited(left,right);
  }
  private static Integer limited(CharSequence left, CharSequence right, int threshold) {
    if (left == null || right == null) { throw new IllegalArgumentException("input"); }
    return left.length()+right.length()+threshold;
  }
  private static Integer unlimited(CharSequence left, CharSequence right) {
    if (left == null || right == null) { throw new IllegalArgumentException("input"); }
    return left.length()+right.length();
  }
  public static int impure(Object value) { sideEffect(); if (value == null) { throw new IllegalArgumentException(); } return 1; }
  public static int reassigned(Object value) { value=new Object(); if (value == null) { throw new IllegalArgumentException(); } return 1; }
  public static int lateAssigned(Object value) { if (value == null) { throw new IllegalArgumentException(); } value=new Object(); return 1; }
  public static int branch(int value) { if (value == 0) { throw new IllegalArgumentException(); } return value; }
  public static int identity(Integer left,Integer right) { if (left == right) { throw new IllegalArgumentException(); } return 1; }
  private static void sideEffect() { System.nanoTime(); }
}
'''
EXTRA='''
    @org.junit.jupiter.api.Test public void exceptionGoal() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> new Business(0).apply(null,null));
    }
    @org.junit.Test public void normalGoal() { assertEquals((Integer)2,new Business(0).apply("a","b")); }
    @org.junit.jupiter.api.Test public void impureGuard() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.impure(null));
    }
    @org.junit.jupiter.api.Test public void assignedGuard() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.reassigned(null));
    }
    @org.junit.jupiter.api.Test public void zeroBranch() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.branch(0));
    }
    @org.junit.jupiter.api.Test public void lateAssignment() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.lateAssigned(null));
    }
    @org.junit.jupiter.api.Test public void boxedIdentity() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.identity(1000,1000));
    }
    @org.junit.jupiter.api.Test public void otherBranch() {
      org.assertj.core.api.Assertions.assertThatIllegalArgumentException().isThrownBy(() -> Business.branch(2));
    }
    @org.junit.Test public void anonymousDeclaration() {
      Object value=new Object() { int nestedField; int nestedMethod() { return 1; } };
      org.junit.Assert.assertNotNull(value);
    }
'''

class Consumer61Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-r061-golden-');cls.root=Path(cls.tmp.name)
        cls.addClassCleanup(cls.tmp.cleanup)
        project=cls.root/'project';src=project/'src/test/java/demo';src.mkdir(parents=True)
        java=old.JAVA;start=java.index('class Base {');end=java.index('public class ExampleTest')
        (src/'Base.java').write_bytes(('package demo; import org.junit.Before;\n'+java[start:end]).encode())
        body=java[:start]+java[end:];body=body.replace('public class ExampleTest extends Base {','public class ExampleTest extends Base {'+EXTRA)
        (src/'ExampleTest.java').write_bytes(b'\xef\xbb\xbf'+body.replace('\n','\r\n').encode())
        unsupported='''@org.junit.jupiter.api.Test public void unsupportedAssertion() { org.junit.jupiter.api.Assertions.assertThrows(IllegalArgumentException.class, () -> Business.branch(0)); }'''
        (src/'BareTest.java').write_bytes(('package demo; public class BareTest {'+EXTRA.split('@org.junit.Test')[0]+unsupported+'}').encode())
        target=project/'src/main/java/demo/Business.java';target.parent.mkdir(parents=True);target.write_bytes(BUSINESS.encode())
        resource=project/'src/test/resources/demo/fixture.txt';resource.parent.mkdir(parents=True);resource.write_bytes(b'expected fixture\n')
        repo=Path(__file__).resolve().parents[2];libs=repo/'tools/jtcc/prototypes/jtcc/vendor'
        jars=[*(libs/'test-libs').glob('*.jar'),*(libs/'r02-libs').glob('*.jar')]
        native.analyze(project,cls.root/'analysis',release=8,classpath=list(map(str,jars)))
        from compiler_evidence import analyze_snapshot
        analyze_snapshot(cls.root/'analysis',cls.root/'compiler');cls.p=Project(cls.root/'compiler')
        cls.addClassCleanup(cls.p.close)
        cls.paths=['src/test/java/demo/ExampleTest.java','src/test/java/demo/BareTest.java']
        cls.sem=build_semantics(cls.p,cls.paths,cls.root/'semantics');cls.base=cls.root/'base'
        generate61(cls.p,cls.base,cls.paths,semantics=cls.sem)
        assert verify(cls.p,cls.base)['status']=='PASS'
        cls.index=load(cls.base/'context-index.json')
    @classmethod
    def tearDownClass(cls):cls.p.close();cls.tmp.cleanup()
    def task(self,name,path='ExampleTest.java'):
        return next(t for t in self.index['fragments'] if t['sourcePath'].endswith('/'+path) and self.p.symbols[t['ownerSymbolId']]['detail'].get('name')==name)
    def detail(self,name,path='ExampleTest.java'):return load(self.base/self.task(name,path)['analysis'])
    def modes(self,name):
        return {self.p.symbols[d['symbolId']]['detail']['name']:d['mode'] for d in self.detail(name)['selection'] if self.p.symbols[d['symbolId']]['kind']=='method'}
    def mutate(self,label,fn):
        out=self.root/label;shutil.copytree(self.base,out);fn(out)
        idx=load(out/'context-index.json')
        for t in idx['fragments']:t['primaryHash']=hash_bytes((out/t['primary']).read_bytes())
        # Refresh every declared integrity field, leaving semantic correctness to the verifier.
        for r in idx['resources'].values():r['fileHash']=hash_bytes((out/r['path']).read_bytes())
        save(out/'context-index.json',idx)
        save(out/'manifest.json',{'artifacts':{p.relative_to(out).as_posix():hash_bytes(p.read_bytes()) for p in out.rglob('*') if p.is_file() and p.name!='manifest.json'}})
        return out
    def test_exception_guard_and_normal_return_have_different_selections(self):
        self.assertEqual('EXCERPT',self.modes('exceptionGoal')['limited']);self.assertEqual('EXCERPT',self.modes('exceptionGoal')['unlimited'])
        self.assertEqual('FULL',self.modes('normalGoal')['limited']);self.assertEqual('FULL',self.modes('normalGoal')['unlimited'])
    def test_effects_before_guard_and_parameter_assignment_prevent_excerpt(self):
        self.assertEqual('FULL',self.modes('impureGuard')['impure']);self.assertEqual('FULL',self.modes('assignedGuard')['reassigned'])
        self.assertEqual('EXCERPT',self.modes('lateAssignment')['lateAssigned'])
    def test_distinct_business_branches_are_not_treated_alike(self):
        self.assertEqual('EXCERPT',self.modes('zeroBranch')['branch']);self.assertEqual('FULL',self.modes('otherBranch')['branch'])
    def test_boxed_reference_identity_is_not_inferred_from_equal_numeric_values(self):
        self.assertEqual('FULL',self.modes('boxedIdentity')['identity'])
        text=(self.base/self.task('exceptionGoal')['primary']).read_bytes().decode();self.assertIn('public class Business<T>',text)
    def test_helpers_fixture_overload_and_initializers_remain_present(self):
        d=self.detail('testCalculate');names={self.p.symbols[i['symbolId']]['detail']['name'] for i in d['items']}
        self.assertTrue({'calculate','normalize','setup','prepare','changed','adjust','base','parentSetup'}<=names)
        text=(self.base/self.task('testCalculate')['primary']).read_bytes().decode();self.assertNotIn('return 900',text)
    def test_fixture_and_initialization_gaps_are_distinct(self):
        d=self.detail('exceptionGoal','BareTest.java');codes={g['code'] for g in d['gaps']}
        self.assertNotIn('FIXTURE_EFFECT_NOT_ANALYZED',codes);self.assertIn('CLASS_INITIALIZATION_NOT_EXECUTED',codes);self.assertIn('INSTANCE_INITIALIZATION_NOT_EXECUTED',codes)
        self.assertIn('FIXTURE_EFFECT_NOT_ANALYZED',{g['code'] for g in self.detail('testValue')['gaps']})
    def test_source_is_canonical_and_primary_sections_are_fixed(self):
        d=self.detail('exceptionGoal');self.assertNotIn('source',d);self.assertTrue(all('source' not in i for i in d['items']))
        text=(self.base/self.task('exceptionGoal')['primary']).read_bytes().decode()
        for name in ['Source','Required source context','Additional semantics','Gaps and lookup']:self.assertIn('## '+name,text)
        for noise in ['classEntry','sha256','classId','Array.length']:self.assertNotIn(noise,text)
    def test_direct_jupiter_unsupported_is_explicit(self):
        d=self.detail('unsupportedAssertion','BareTest.java')
        self.assertIn('UNSUPPORTED_ASSERTION',{g['code'] for g in d['gaps']})
    def test_rehashed_required_query_removal_rejected(self):
        out=self.root/'budget';generate61(self.p,out,self.paths,max_nodes=1,semantics=self.sem)
        self.assertEqual('PASS',verify(self.p,out)['status'])
        idx=load(out/'context-index.json');t=next(t for t in idx['fragments'] if t['fragmentId']==self.task('exceptionGoal')['fragmentId'])
        self.assertTrue(t['reading']['requiredQueries']);t['reading']['requiredQueries']=[];save(out/'context-index.json',idx)
        manifest=load(out/'manifest.json');manifest['artifacts']['context-index.json']=hash_bytes((out/'context-index.json').read_bytes());save(out/'manifest.json',manifest)
        with self.assertRaisesRegex(ValueError,'READING_GAP_OR_REQUIRED_QUERY_COVERAGE'):verify(self.p,out)
    def test_failed_cli_validation_does_not_publish_output(self):
        from unittest.mock import patch
        import contextlib,io
        from r06.context import main
        out=self.root/'failed-publish'
        with patch('r06.context.verify',side_effect=ValueError('INDEPENDENT_CHECK_REJECTED')),contextlib.redirect_stdout(io.StringIO()):
            code=main(['generate','--index',str(self.p.index),'--file',self.paths[0],'--output',str(out)])
        self.assertEqual(2,code);self.assertFalse(out.exists());self.assertFalse(load(out.with_name(out.name+'.failure.json'))['published'])
    def test_contract_and_evidence_work_without_original_index(self):
        task=self.task('exceptionGoal');q=query(self.base,task['lookup']['contract'],fragment=task['fragmentId'],max_bytes=64000000)['content']
        self.assertTrue(q['facts']['event']);self.assertTrue(q['facts']['value']);self.assertTrue(q['facts']['evidence'])
        a=q['tests'][0]['assertions'][0];e=query(self.base,a['sourceAnchorRef'],fragment=task['fragmentId'],kind='evidence')
        self.assertIn('anchor',e['content']);self.assertLess(len(json.dumps(e)),10000)
    def test_rehashed_gap_deletion_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            d=load(out/t['analysis']);d['gaps'].pop();save(out/t['analysis'],d)
        with self.assertRaisesRegex(ValueError,'UNIFIED_GAP'):verify(self.p,self.mutate('delete-gap',change))
    def test_reading_queries_execute_without_reading_index(self):
        from r06.reading62 import route,entries
        t=self.task('exceptionGoal');d=load(self.base/t['analysis'])
        for label,lookup in entries(self.index,t,d):
            self.assertIn('content',route(self.base,t['primary'],lookup,max_bytes=64000000))
        with self.assertRaisesRegex(ValueError,'UNKNOWN_READING_TASK'):route(self.base,'missing.md','contract')
        with self.assertRaisesRegex(ValueError,'UNKNOWN_READING_MEMBER'):route(self.base,t['primary'],'source:wrong#member()')
    def test_rehashed_reading_entry_deletion_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            path=out/t['primary'];path.write_bytes(path.read_bytes().replace(b'Complete fragment contract (deep inspection):',b''))
        with self.assertRaisesRegex(ValueError,'READING_QUERY_COVERAGE'):verify(self.p,self.mutate('delete-reading-route',change))
    def test_required_route_preserves_source_and_task_scope(self):
        from r06.reading62 import route
        t=self.task('exceptionGoal');other=self.task('normalGoal')
        out=self.mutate('required-route',lambda out:None)
        idx=load(out/'context-index.json');row=next(r for r in idx['fragments'] if r['fragmentId']==t['fragmentId'])
        row['reading']['requiredQueries']=[t['lookup']['currentSource']];save(out/'context-index.json',idx)
        self.assertEqual(self.p.fragment_text(t),route(out,t['primary'],'required')['content'][0]['content'])
        row['reading']['requiredQueries']=[other['lookup']['currentSource']];save(out/'context-index.json',idx)
        with self.assertRaisesRegex(ValueError,'UNKNOWN_OR_OUT_OF_SCOPE'):route(out,t['primary'],'required')
    def test_rehashed_initialization_reason_deletion_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            path=out/t['primary'];text=path.read_bytes().decode('utf-8')
            path.write_bytes(''.join(line for line in text.splitlines(keepends=True) if 'initialization may affect this task' not in line).encode('utf-8'))
        with self.assertRaisesRegex(ValueError,'SUPPORT_REASON_COVERAGE'):verify(self.p,self.mutate('delete-support-reason',change))
    def test_rehashed_human_unknown_deletion_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            path=out/t['primary'];path.write_bytes(path.read_bytes().replace(b'Class initialization source is available; this tool has not executed it or proved its effects and ordering.',b''))
        with self.assertRaisesRegex(ValueError,'PRIMARY_GAP_COVERAGE'):verify(self.p,self.mutate('delete-readable-gap',change))
    def test_rehashed_gap_availability_cannot_be_promoted(self):
        t=self.task('exceptionGoal')
        def change(out):
            d=load(out/t['analysis']);gap=next(g for g in d['gaps'] if g['kind']=='discovery')
            gap['availability']='AVAILABLE';gap['blocksSelfContainedClaim']=False;save(out/t['analysis'],d)
        with self.assertRaisesRegex(ValueError,'GAP_CLASSIFICATION'):verify(self.p,self.mutate('promote-gap',change))
    def test_rehashed_scope_expansion_rejected(self):
        t=self.task('exceptionGoal');other=self.task('normalGoal')
        def change(out):
            idx=load(out/'context-index.json');packet=query(out,t['lookup']['contract'],fragment=t['fragmentId'],max_bytes=64000000)['content']
            evidence=packet['tests'][0]['assertions'][0]['sourceAnchorRef']
            rid=next(r for r in idx['aliases'][evidence] if idx['resources'][r]['kind']=='evidence')
            idx['resources'][rid]['fragmentIds'].append(other['fragmentId']);save(out/'context-index.json',idx)
        with self.assertRaisesRegex(ValueError,'RESOURCE_TASK_SCOPE'):verify(self.p,self.mutate('expand-scope',change))
    def test_rehashed_unused_source_bytes_cannot_change(self):
        def change(out):
            source=out/'lookup/source/src/main/java/demo/Business.java';source.write_bytes(source.read_bytes()+b'\n// altered outside current member\n')
        with self.assertRaisesRegex(ValueError,'SOURCE_RESOURCE_IDENTITY'):verify(self.p,self.mutate('alter-raw-source',change))
    def test_rehashed_helper_deletion_rejected(self):
        t=self.task('testCalculate')
        def change(out):
            d=load(out/t['analysis']);d['items']=[i for i in d['items'] if self.p.symbols[i['symbolId']]['detail']['name']!='normalize'];save(out/t['analysis'],d)
        with self.assertRaisesRegex(ValueError,'CONTEXT_COVERAGE'):verify(self.p,self.mutate('delete-helper',change))
    def test_rehashed_guard_span_forgery_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            d=load(out/t['analysis']);next(c for c in d['selection'] if c['mode']=='EXCERPT')['proof']['span']['end']-=1;save(out/t['analysis'],d)
        with self.assertRaisesRegex(ValueError,'GUARD_SOURCE'):verify(self.p,self.mutate('forge-guard',change))
    def test_rehashed_skeleton_binding_removal_rejected(self):
        def change(out):
            entry=self.index['skeletonContexts'][0];path=out/entry['primary'];text=path.read_bytes().decode()
            lines=[line for line in text.splitlines() if not line.startswith('- ANNOTATION:')];path.write_bytes('\n'.join(lines).encode())
        with self.assertRaisesRegex(ValueError,'SKELETON_TYPE_BINDING_COVERAGE'):verify(self.p,self.mutate('delete-skeleton-binding',change))
    def test_rehashed_exception_deferred_effect_deletions_rejected(self):
        t=self.task('exceptionGoal')
        for mutation in ['comparison','deferred','effects']:
            def change(out):
                idx=load(out/'context-index.json');path=idx['resources'][t['lookup']['contract']]['path'];doc=load(out/path)
                test=next(x for x in doc['contract']['tests'] if x['symbolId']==t['ownerSymbolId'])
                if mutation=='comparison':test['assertions'][0]['comparison']={}
                elif mutation=='deferred':test['assertions'][0]['comparison']['deferredInvocationLinks']=[]
                else:test['effects']=[]
                save(out/path,doc)
            with self.subTest(mutation=mutation),self.assertRaisesRegex(ValueError,'SEMANTIC_PARENT_COVERAGE'):verify(self.p,self.mutate('delete-'+mutation,change))
    def test_rehashed_missing_fact_pointer_rejected(self):
        t=self.task('exceptionGoal')
        def change(out):
            idx=load(out/'context-index.json');key=next(k for k,r in idx['resources'].items() if r['kind']=='evidence' and t['fragmentId'] in r['fragmentIds']);del idx['resources'][key];save(out/'context-index.json',idx)
        with self.assertRaises((KeyError,ValueError)):verify(self.p,self.mutate('delete-evidence-entry',change))
