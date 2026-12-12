import codecs
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
import jtcc_v03 as native
from compiler_evidence import analyze_snapshot,reference_digest
from semantic_index import SemanticIndex,encoded
from binding_comparator import compare_bindings,compare_target
from evidence_matcher import EvidenceMatcher
from state_store import StateStore


class EvidenceRules(unittest.TestCase):
    def test_ambiguous_and_wrong_spans_remain_unknown(self):
        row={'location':{'file':'A.java','start':1,'end':5},'family':'method'}
        matcher=EvidenceMatcher([row,{**row,'target':{'elementKey':'other'}}])
        raw={'kind':'method','location':{'start':1,'end':5}}
        self.assertEqual('AMBIGUOUS',matcher.match('A.java',raw,lambda a,b:'')['status'])
        raw['location']['end']=6
        self.assertEqual('UNMATCHED',matcher.match('A.java',raw,lambda a,b:'')['status'])

    def test_varargs_erasure_and_conflicting_overload(self):
        compiler={'target':{'kind':'METHOD','owner':'p.C','name':'run','parameters':['java.lang.String[]'],'erasedParameters':['java.lang.String[]']}}
        self.assertEqual('SAME',compare_target({'target_owner':'p.C','target_signature':'p.C.run(java.lang.String...)'},compiler))
        self.assertEqual('CONFLICT',compare_target({'target_owner':'p.C','target_signature':'p.C.run(int)'},compiler))
        compiler['target']['parameters']=['T'];compiler['target']['erasedParameters']=['java.lang.Object']
        self.assertEqual('INCOMPARABLE',compare_target({'target_owner':'p.C','target_signature':'p.C.run(X)'},compiler))


class CompilerPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-pr02-');cls.root=Path(cls.temp.name);cls.project=cls.root/'project'
        def put(name,text,encoding='utf-8',bom=b''):
            path=cls.project/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(bom+text.encode(encoding))
        put('pom.xml','<project><artifactId>compiler-fixture</artifactId><properties><maven.compiler.release>8</maven.compiler.release><project.build.sourceEncoding>ISO-8859-1</project.build.sourceEncoding></properties></project>')
        put('src/main/java/p/Client.java','''package p;
public class Client {
 public static String text(){return String.valueOf(7);}
 public static int over(int x){return x;}
 public static String over(String x){return x;}
 public static <T> T identity(T x){return x;}
 public static String join(String... x){return String.join(",",x);}
 public Object unavailable(){return java.util.List.of(1);}
 public Object hidden(){return new OnlyTest();}
 public Object missing(){return new missing.Dependency();}
 public static int external(){return lib.External.answer();}
 public Object anonymous(){return new Client(){};}
 public char[] copy(){return new char[]{'x'}.clone();}
}
enum Color { RED; }
''')
        put('src/main/java/p/Generic.java','''package p;
import java.util.*; import java.io.*;
class Generic<T extends Number & Comparable<T>> extends ArrayList<List<String>> implements Serializable {
 Map<String,List<? extends Number>> field;
 @Deprecated List<T> convert(List<String> x)throws IOException {return new ArrayList<T>();}
}''')
        for annotation in ['Test','BeforeEach','AfterEach']:
            put('src/test/java/org/junit/jupiter/api/'+annotation+'.java','package org.junit.jupiter.api; public @interface '+annotation+' {}')
        put('src/test/java/org/junit/jupiter/api/Assertions.java','package org.junit.jupiter.api; public class Assertions { public static void assertEquals(int a,int b){} public static void assertEquals(Object a,Object b){} }')
        put('src/test/java/p/OnlyTest.java','package p; class OnlyTest {}')
        put('src/test/java/p/ClientTest.java','''package p;
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static p.Client.over;
class ClientTest {
 @BeforeEach void setup(){Client.text();}
 @Test void testBinding(){assertEquals(7,over(7)); assertEquals("x",Client.identity("x")); Client.join("a","b"); Color.values(); Color.valueOf("RED"); helper();}
 void helper(){assertEquals("7",Client.text());}
 @Test void receiver(){String String=" x "; assertEquals("x",String.trim()); java.util.function.Supplier<String> s=Client::text; assertEquals("7",s.get());}
}''')
        cls.escaped='src/test/java/p/EscapeTest.java'
        put(cls.escaped,r'package p; import org.junit.jupiter.api.Test; cl\u0061ss EscapeTest { @Test void run() \u007b String s="😀"; // c\u000a assert Client.text().length()==1; \u007d }','utf-16-le',codecs.BOM_UTF16_LE)
        external=cls.root/'External.java';external.write_text('package lib; public class External { public static int answer(){return 7;} }',encoding='utf-8')
        subprocess.run(['javac','--release','8','-d',str(cls.root/'classes'),str(external)],check=True,capture_output=True)
        cls.jar=cls.root/'external.jar'
        with zipfile.ZipFile(cls.jar,'w') as archive:archive.write(cls.root/'classes/lib/External.class','lib/External.class')
        cls.parent=cls.root/'baseline';native.analyze(cls.project,cls.parent,classpath=[cls.jar],encoding_overrides={cls.escaped:'UTF-16LE'})
        native.generate(cls.parent)
        cls.overlay=cls.root/'compiler';cls.result=analyze_snapshot(cls.parent,cls.overlay)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def open(self):return SemanticIndex(self.overlay)
    def rows(self,needle,file=None):
        index=self.open()
        try:
            sql='SELECT r.*,f.path,m.payload AS merged FROM refs r JOIN files f ON r.file_id=f.id JOIN merged_bindings m ON r.id=m.reference_id WHERE r.payload LIKE ?'
            args=['%'+needle+'%']
            if file:sql+=' AND f.path LIKE ?';args.append('%'+file)
            return [{**dict(r),'raw':json.loads(r['payload']),'merged':json.loads(r['merged'])} for r in index.db.execute(sql,args)]
        finally:index.close()

    def test_original_evidence_and_scope_are_immutable(self):
        a=SemanticIndex(self.parent);b=self.open()
        try:self.assertEqual(reference_digest(a.db),reference_digest(b.db));b.check()
        finally:a.close();b.close()
        self.assertEqual((self.parent/'scope.lock.json').read_bytes(),(self.overlay/'scope.lock.json').read_bytes())

    def test_java8_api_rejected_but_local_good_binding_survives(self):
        rows=self.rows('java.util.List.of')
        self.assertTrue(any(r['merged']['status']=='PLATFORM_REJECTED' for r in rows))
        values=self.rows('String.valueOf')
        self.assertTrue(any(r['merged']['trusted'] for r in values))
        index=self.open()
        try:
            runs=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM compiler_runs')]
            self.assertTrue(all(r['status']=='ATTRIBUTED_WITH_ERRORS' for r in runs))
            self.assertTrue(all(r['processors']=='DISABLED' and r['generate']=='NOT_INVOKED' for r in runs))
            self.assertFalse(list((self.overlay/'source').rglob('*.class')))
        finally:index.close()

    def test_missing_type_does_not_validate_error_symbols(self):
        index=self.open()
        try:
            observations=[json.loads(r[0]) for r in index.db.execute("SELECT payload FROM compiler_observations WHERE family='constructor'")]
            bad=[r for r in observations if 'missing.Dependency' in r['sourceText']]
            self.assertTrue(bad);self.assertTrue(all(r['status']!='COMPILER_BOUND' for r in bad))
        finally:index.close()

    def test_static_import_overloads_and_inferred_generic_call(self):
        rows=self.rows('over', 'ClientTest.java')
        methods=[r for r in rows if r['kind']=='method' and r['raw'].get('name')=='over']
        self.assertTrue(methods);self.assertTrue(all(r['merged']['trusted'] for r in methods))
        self.assertTrue(any('(I)I' in r['merged']['elementKey'] for r in methods))
        generic=[r for r in self.rows('identity','ClientTest.java') if r['kind']=='method' and r['raw'].get('name')=='identity']
        self.assertEqual('java.lang.String',generic[0]['merged']['inferredType'])
        self.assertEqual(['T'],generic[0]['merged']['compilerTarget']['parameters'])

    def test_type_qualifier_and_same_name_value_receiver_differ(self):
        index=self.open()
        try:
            values=[json.loads(r[0]) for r in index.db.execute("SELECT payload FROM compiler_observations WHERE family='identifier'")]
            same_name=[r for r in values if r['sourceText']=='String' and r['location']['file'].endswith('/ClientTest.java')]
            self.assertTrue(any(r['role']=='VALUE_REFERENCE' for r in same_name));self.assertTrue(any(r['role']=='TYPE_REFERENCE' for r in same_name))
            self.assertTrue(any(r['sourceText']=='String' and r['role']=='TYPE_QUALIFIER' for r in values))
        finally:index.close()

    def test_implicit_enum_members_have_own_identity(self):
        index=self.open()
        try:
            members=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM compiler_members')]
            self.assertTrue(any(m['name']=='values' and m['origin']['kind']=='IMPLICIT_MEMBER' for m in members))
            self.assertTrue(any(m['name']=='valueOf' for m in members))
            calls=[json.loads(r[0]) for r in index.db.execute("SELECT payload FROM merged_bindings WHERE json_extract(payload,'$.compilerTarget.implicit')=1")]
            self.assertTrue(calls);self.assertTrue(all(r['trusted'] for r in calls))
        finally:index.close()

    def test_handoff_carries_compiler_contract_revision_and_gap_distinction(self):
        index=self.open()
        try:
            fragment=dict(index.db.execute('SELECT f.* FROM fragments f JOIN test_semantic_contracts t ON f.owner_symbol_id=t.symbol_id LIMIT 1').fetchone())
            self.assertGreaterEqual(len(index.get_unresolved_refs(fragment['file_id'])),len(index.get_active_reference_gaps(fragment['file_id'])))
        finally:index.close()
        task=native.skeleton(self.overlay,fragment['file_id'],self.root/'handoff-skeleton')
        response={'snapshot':task['snapshot'],'targetCode':'\n'.join('/* FRAGMENT_BEGIN:S'+str(i)+' */' for i,_ in enumerate(task['fragmentIds'])),
                  'slots':[{'fragmentId':fid,'slotId':'S'+str(i),'targetSignature':'protocol-fixture'} for i,fid in enumerate(task['fragmentIds'])],
                  'mappings':[],'unresolved':['PROTOCOL_FIXTURE_NOT_TRANSLATION']}
        store=StateStore(self.overlay,task['snapshot'])
        try:store.accept_skeleton(task,response,task['expectedRevision'])
        finally:store.close()
        result=native.handoff(self.overlay,fragment['id'],self.root/'handoff-context',20000)
        packet=(self.root/'handoff-context/fragment.ctx.md').read_text(encoding='utf-8')
        self.assertIn('compilerSemantics',packet);self.assertIn('parserUnresolvedObservations',packet)
        self.assertEqual(core.read(self.overlay/'compiler-evidence.json')['evidenceRevision'],result['compilerEvidenceRevision'])

    def test_main_and_test_source_sets_remain_separate(self):
        index=self.open()
        try:
            errors=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM compiler_diagnostics')]
            self.assertTrue(any('OnlyTest' in r['message'] for r in errors))
            main=index.db.execute("SELECT c.payload FROM compiler_observations c JOIN environments e ON c.environment_id=e.id WHERE e.source_set='main' AND json_extract(c.payload,'$.sourceText')='new OnlyTest()'").fetchall()
            self.assertTrue(main);self.assertTrue(all(json.loads(r[0])['status']!='COMPILER_BOUND' for r in main))
        finally:index.close()

    def test_type_edges_cover_nested_generics_hierarchy_annotations(self):
        index=self.open()
        try:
            kinds={r[0] for r in index.db.execute('SELECT DISTINCT kind FROM type_edges')}
            self.assertTrue({'GENERIC_ARG','EXTENDS','IMPLEMENTS','BOUND','ANNOTATION','PARAM_TYPE','RETURN_TYPE','FIELD_TYPE','THROWS'}<=kinds,kinds)
            paths=[json.loads(r[0])['semanticPath'] for r in index.db.execute('SELECT payload FROM type_edges')]
            self.assertTrue(any('parameter[0]' in path and 'arg[0]' in path for path in paths))
        finally:index.close()

    def test_array_clone_and_anonymous_constructor_have_explicit_derivations(self):
        index=self.open()
        try:
            rows=[json.loads(r[0]) for r in index.db.execute("SELECT payload FROM compiler_observations WHERE family IN ('method','constructor')")]
            clone=[r for r in rows if r.get('target',{}).get('name')=='clone']
            self.assertTrue(any(r['target']['origin'].get('rule')=='JLS_10.7' and r['inferredType']=='char[]' for r in clone))
            self.assertTrue(any(r.get('constructorTargetDerivation')=='ATTRIBUTED_ANONYMOUS_SUPER_INVOCATION' and r.get('constructedConstructor') for r in rows))
        finally:index.close()

    def test_invalid_unicode_escape_is_a_compiler_diagnostic(self):
        project=self.root/'syntax-project';folder=project/'src/main/java';folder.mkdir(parents=True)
        (folder/'Broken.java').write_bytes(b'class Broken { String s="\\uQQQQ"; }')
        (folder/'Good.java').write_bytes(b'class Good { String text(){return String.valueOf(1);} }')
        baseline=self.root/'syntax-baseline';native.analyze(project,baseline)
        out=self.root/'syntax-compiler';analyze_snapshot(baseline,out)
        index=SemanticIndex(out)
        try:
            diagnostics=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM compiler_diagnostics')]
            self.assertTrue(any('unicode' in r['code'] for r in diagnostics))
        finally:index.close()

    def test_overlay_keeps_fragment_metadata_for_skeleton_and_context(self):
        fragments=core.read(self.overlay/'index/fragments.json');self.assertTrue(fragments)
        task=native.skeleton(self.overlay,fragments[0]['fileId'],self.root/'source-skeleton')
        self.assertTrue(task['fragmentIds'])

    def test_mixed_encoding_bom_unicode_escapes_align_original_positions(self):
        index=self.open()
        try:
            records=[json.loads(r[0]) for r in index.db.execute('SELECT m.payload FROM merged_bindings m JOIN refs r ON m.reference_id=r.id JOIN files f ON r.file_id=f.id WHERE f.path=?',(self.escaped,))]
            self.assertTrue(records);self.assertFalse(any(r['status']=='MATCH_UNKNOWN' for r in records))
            self.assertTrue(all(r['trusted'] for r in records))
        finally:index.close()

    def test_artifact_source_platform_origins_are_distinct(self):
        index=self.open()
        try:
            origins={json.loads(r[0]).get('target',{}).get('origin',{}).get('kind') for r in index.db.execute("SELECT payload FROM compiler_observations WHERE status='COMPILER_BOUND'")}
            self.assertTrue({'ARTIFACT','PLATFORM','SOURCE'}<=origins,origins)
        finally:index.close()

    def test_test_contract_contains_assertion_target_fixture_and_helper(self):
        index=self.open()
        try:
            contracts=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM test_semantic_contracts')]
            target=next(c for c in contracts if 'testBinding' in c['declaration'])
            self.assertTrue(target['testAnnotations']);self.assertTrue(target['fixtures'])
            self.assertTrue(any(c['category']=='ASSERTION' and c['trusted'] for c in target['calls']))
            self.assertTrue(any(c['category']=='TESTED_METHOD' for c in target['calls']))
            self.assertTrue(any(c['relation']=='TRANSITIVE_HELPER' for c in target['calls']))
        finally:index.close()

    def test_conflict_is_preserved_and_never_auto_trusted(self):
        row=next(r for r in self.rows('String.valueOf') if r['kind']=='method');parser=copy.deepcopy(row['raw'])
        parser['target_signature']='java.lang.String.valueOf(double)'
        index=self.open()
        try:compiler=json.loads(index.db.execute('SELECT payload FROM reference_evidence WHERE reference_id=? AND backend=\'JAVAC\'',(row['id'],)).fetchone()[0])
        finally:index.close()
        match={'status':'MATCHED','rule':'EXACT_SPAN_AND_FAMILY','candidates':[compiler]}
        result=compare_bindings(row,parser,match,[],{'artifactVerification':{'status':'VERIFIED'}})
        self.assertEqual('CONFLICT',result['status']);self.assertFalse(result['trusted'])

    def test_changed_dependency_is_rejected_before_attribution(self):
        raw=self.jar.read_bytes();self.jar.write_bytes(raw+b'changed')
        try:
            with self.assertRaisesRegex(ValueError,'DEPENDENCY_HASH_MISMATCH'):analyze_snapshot(self.parent,self.root/'bad-dependency')
        finally:self.jar.write_bytes(raw)

    def test_native_evidence_query_keeps_original_and_compiler_observation(self):
        index=self.open()
        try:
            row=index.db.execute('SELECT id,payload FROM refs LIMIT 1').fetchone();result=index.get_reference_evidence(row['id'])
            self.assertEqual(row['id'],result[0]['reference']['id']);self.assertGreaterEqual(len(result[0]['observations']),2)
            anchor=json.loads(row['payload'])['sourceAnchor'];self.assertEqual(result,index.get_reference_evidence(anchor))
        finally:index.close()

if __name__=='__main__':unittest.main()
