import codecs
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from source_text import SourceText,SourceError
from build_trust import verify_artifacts,freeze_scope,compare_references
from maven_resolver import scan,pom_model
from semantic_index import SemanticIndex
import jtcc_v03 as native
import jtcc as core


class StrictSource(unittest.TestCase):
    def test_multibyte_crlf_tabs_and_surrogate_boundary(self):
        raw='\t甲😀\r\nZ'.encode('utf-8');view=SourceText.decode(raw)
        self.assertEqual('😀',view.slice_text(2,4))
        self.assertEqual(raw[4:8],view.slice_bytes(2,4))
        with self.assertRaises(SourceError) as error:view.slice_bytes(2,3)
        self.assertEqual('SURROGATE_BOUNDARY',error.exception.code)
        self.assertEqual(raw,view.slice_bytes(0,view.manifest()['utf16Units']))

    def test_declared_encoding_is_required_no_latin1_guess(self):
        raw=b'// caf\xe9\r\nclass A {}'
        with self.assertRaises(SourceError) as error:SourceText.decode(raw)
        self.assertEqual(('DECODE_FAILED',6),(error.exception.code,error.exception.offset))
        self.assertIn('café',SourceText.decode(raw,'ISO-8859-1').text)

    def test_bom_not_in_utf16_coordinates_and_conflict_rejected(self):
        for prefix,encoding in [(codecs.BOM_UTF8,'utf-8'),(codecs.BOM_UTF16_LE,'utf-16-le'),(codecs.BOM_UTF16_BE,'utf-16-be'),(codecs.BOM_UTF32_LE,'utf-32-le')]:
            with self.subTest(encoding=encoding):
                raw=prefix+'class A { String s="😀"; }\r\n'.encode(encoding)
                view=SourceText.decode(raw)
                self.assertTrue(view.text.startswith('class'))
                self.assertEqual(len(prefix),view.byte_span(0,5)[0])
                self.assertEqual(raw[len(prefix):],view.slice_bytes(0,view.manifest()['utf16Units']))
                with self.assertRaises(SourceError) as error:SourceText.decode(raw,'ISO-8859-1')
                self.assertEqual('BOM_ENCODING_CONFLICT',error.exception.code)

    def test_precedence_and_strict_malformed_utf16(self):
        view=SourceText.decode('甲'.encode('utf-8'),'ISO-8859-1','UTF-8')
        self.assertEqual('FILE_OVERRIDE',view.decision['provenance'])
        with self.assertRaises(SourceError):SourceText.decode(b'\x00\xd8',override='UTF-16LE')
        with self.assertRaises(SourceError):SourceText.decode(b'A',override='UTF-16')

    def test_unicode_escape_stays_raw_and_invalid_offsets_fail(self):
        raw=b'class A { String s="\\uD800"; }';view=SourceText.decode(raw)
        self.assertEqual(raw,view.slice_bytes(0,len(raw)))
        for a,b in [(-1,1),(0,100),(10,3)]:
            with self.assertRaises(SourceError):view.byte_span(a,b)

    def test_stateful_encoding_cannot_fake_reversible_mapping(self):
        with self.assertRaises(SourceError) as error:SourceText.decode('日本語'.encode('iso2022_jp'),override='iso2022_jp')
        self.assertEqual('UNSUPPORTED_OFFSET_MAPPING',error.exception.code)


class BuildTrust(unittest.TestCase):
    def test_missing_corrupt_duplicate_and_conflicting_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for version in ['1','2']:
                with zipfile.ZipFile(root/(version+'.jar'),'w') as jar:
                    jar.writestr('q/A.class',b'class-placeholder')
                    jar.writestr('META-INF/maven/g/a/pom.properties',f'groupId=g\nartifactId=a\nversion={version}\n')
            (root/'bad.jar').write_bytes(b'not-a-jar')
            result=verify_artifacts([root/'2.jar',root/'1.jar',root/'missing.jar',root/'bad.jar'])
            self.assertEqual('INCOMPLETE',result['status'])
            self.assertEqual(['2.jar','1.jar','missing.jar','bad.jar'],[Path(a['path']).name for a in result['artifacts']])
            self.assertEqual(2,sum(i['kind']=='ARTIFACT_INVALID' for i in result['issues']))
            self.assertTrue(any(i['kind']=='CONFLICTING_VERSIONS' for i in result['issues']))
            self.assertTrue(any(i['kind']=='DUPLICATE_CLASS' for i in result['issues']))

    def test_classpath_order_and_model_status(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'src/main/java').mkdir(parents=True);(root/'src/main/java/A.java').write_text('class A {}')
            (root/'pom.xml').write_text('<project><artifactId>a</artifactId><build><plugins><plugin><artifactId>maven-compiler-plugin</artifactId><configuration><release>11</release><encoding>ISO-8859-1</encoding></configuration></plugin></plugins></build></project>')
            jars=[root/'z.jar',root/'a.jar']
            for jar in jars:
                with zipfile.ZipFile(jar,'w') as archive:archive.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\n')
            env=scan(root,jars)['environments'][0]
            self.assertEqual([str(p.resolve()) for p in jars],env['classpath'])
            self.assertEqual(11,env['javaRelease']);self.assertEqual('ISO-8859-1',env['sourceEncoding'])
            evidence={'.':{'effectivePom':str(root/'pom.xml'),'isolatedModule':str(root),'main_classpath':[]}}
            self.assertEqual('MODEL_RESOLVED',scan(root,jars,mode='BUILD_MODEL',evidence=evidence)['environments'][0]['completeness'])
            evidence['.']['incomplete']=True
            self.assertEqual('BUILD_MODEL_PARTIAL',scan(root,jars,mode='BUILD_MODEL',evidence=evidence)['environments'][0]['completeness'])

    def test_scope_keeps_blocked_files_and_unmatched_selectors(self):
        manifest={'sourceHashes':{'src/main/A.java':'a','src/test/Broken.java':'b'},'environments':[
            {'sourceSet':'main','sourceRoots':['src/main'],'files':['src/main/A.java']},
            {'sourceSet':'test','sourceRoots':['src/test','src/main'],'files':['src/test/Broken.java']}]}
        lock=freeze_scope(manifest,['**/Broken.java','**/Missing.java'])
        self.assertEqual(['src/test/Broken.java'],lock['translationFiles'])
        self.assertEqual(['**/Missing.java'],lock['unmatchedSelectors'])
        self.assertEqual(2,len(lock['analysisFiles']))


class EncodingPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-pr01-');cls.base=Path(cls.tmp.name);cls.project=cls.base/'project'
        cls.project.mkdir();(cls.project/'pom.xml').write_text('<project><artifactId>encoding</artifactId><properties><project.build.sourceEncoding>ISO-8859-1</project.build.sourceEncoding></properties></project>')
        def put(name,raw):
            path=cls.project/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        put('src/main/java/q/Library.java','package q; public class Library { public static String café(){return "café";} }'.encode('iso-8859-1'))
        cls.latin='src/test/java/q/LatinTest.java';cls.wide='src/test/java/q/WideTest.java';cls.bom='src/test/java/q/BomTest.java';cls.bad='src/test/java/q/BadTest.java';cls.conflict='src/test/java/q/ConflictTest.java'
        put(cls.latin,'package q; class LatinTest {\r\n\tvoid run(){ assert Library.café().equals("café"); }\r\n}'.encode('iso-8859-1'))
        put(cls.wide,codecs.BOM_UTF16_LE+'package q; class WideTest {\r\n\tvoid run(){String s="😀"; assert s.length()==2;}\r\n}'.encode('utf-16-le'))
        put(cls.bom,codecs.BOM_UTF8+b'package q; class BomTest { void run(){String s="\\uD800"; assert s!=null; missing("\\uD800");} }')
        put(cls.bad,b'// invalid:\xff\nclass BadTest {}')
        put(cls.conflict,codecs.BOM_UTF8+b'class ConflictTest {}')
        cls.escaped='src/test/java/q/EscapedTest.java'
        put(cls.escaped,b'package q; cl\\u0061ss EscapedTest { void run() \\u007b int x=1; // c\\u000a assert x==1; \\u007d }')
        cls.overrides={cls.wide:'UTF-16LE',cls.bom:'UTF-8',cls.bad:'UTF-8'}
        cls.before={p.relative_to(cls.project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in cls.project.rglob('*') if p.is_file()}
        cls.out=cls.base/'snapshot';native.analyze(cls.project,cls.out,encoding_overrides=cls.overrides,selectors=['**/*Test.java','**/Missing.java'])
        cls.generated=native.generate(cls.out)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_mixed_encoding_roundtrip_and_solver_path(self):
        self.assertEqual('PASS',self.generated['roundtrip']);self.assertGreaterEqual(self.generated['fragments'],3)
        index=SemanticIndex(self.out)
        try:
            self.assertTrue(index.db.execute("SELECT count(*) FROM refs WHERE evidence='RESOLVED' AND payload LIKE '%caf%'").fetchone()[0]>0)
            for file in [self.latin,self.wide,self.bom]:
                row=index.db.execute('SELECT * FROM files WHERE path=?',(file,)).fetchone();payload=json.loads(row['payload'])
                self.assertEqual('parsed',row['status']);self.assertTrue(payload['positionTrusted'])
                self.assertEqual(payload['decodedHash'],payload['encodingDecision']['decodedHash'])
                symbol=index.db.execute("SELECT * FROM symbols WHERE file_id=? AND kind='method'",(row['id'],)).fetchone();raw=json.loads(symbol['payload'])
                self.assertTrue(index.text(row['id'],raw['body_start'],raw['body_end']).startswith('{'))
            index.check()
        finally:index.close()
        self.assertEqual(self.before,{p.relative_to(self.project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.project.rglob('*') if p.is_file()})
        reports=[json.loads(p.read_text()) for p in self.out.rglob('roundtrip.json')]
        self.assertTrue(all(r['rawHash']==r['restoredHash'] for r in reports));self.assertTrue(any(r['bomBytes']==2 for r in reports))

    def test_explicit_failures_do_not_remove_scope(self):
        index=SemanticIndex(self.out)
        try:
            rows=[dict(r) for r in index.db.execute("SELECT * FROM diagnostics WHERE kind IN ('DECODE_FAILED','BOM_ENCODING_CONFLICT')")]
            self.assertEqual(2,len(rows));self.assertFalse(any('NullPointerException' in r['reason'] for r in rows))
            error=json.loads(next(r['payload'] for r in rows if r['kind']=='DECODE_FAILED'))
            self.assertEqual(11,error['byteOffset'])
        finally:index.close()
        scope=json.loads((self.out/'scope.lock.json').read_text())
        self.assertIn(self.bad,scope['translationFiles']);self.assertIn(self.conflict,scope['translationFiles'])
        self.assertEqual(['**/Missing.java'],scope['unmatchedSelectors'])
        self.assertGreaterEqual(len(self.generated['skippedFiles']),2)

    def test_generation_rejects_changed_frozen_source(self):
        copied=self.base/'tampered-snapshot';shutil.copytree(self.out,copied)
        path=copied/'source'/self.latin;path.write_bytes(path.read_bytes()+b'\n// changed')
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH_MISMATCH'):native.generate(copied)

    def test_unicode_escaped_keywords_braces_and_newline_keep_raw_positions(self):
        index=SemanticIndex(self.out)
        try:
            row=index.db.execute('SELECT * FROM files WHERE path=?',(self.escaped,)).fetchone();payload=json.loads(row['payload'])
            self.assertEqual('parsed',row['status'])
            fragments=index.db.execute('SELECT * FROM fragments WHERE file_id=?',(row['id'],)).fetchall()
            self.assertTrue(payload['positionTrusted']);self.assertEqual(1,len(fragments))
            text=index.text(row['id'],fragments[0]['start'],fragments[0]['end'])
            self.assertTrue(text.startswith('\\u007b') and text.endswith('\\u007d'))
        finally:index.close()

    def test_java_decoder_range_failure_and_surrogate_json(self):
        harness=self.base/'SourceProbe.java'
        harness.write_text(r'''import java.nio.charset.*;
import java.util.*;
import com.github.javaparser.ast.expr.NameExpr;
public class SourceProbe {
 public static void main(String[] args)throws Exception {
  var view=new SymbolFacts.SourceText("x😀y".getBytes(StandardCharsets.UTF_8),"UTF-8");
  if(!new String(view.sliceBytes(1,3),StandardCharsets.UTF_8).equals("😀"))throw new AssertionError();
  try {view.sliceBytes(1,2);throw new AssertionError();}catch(SymbolFacts.SourceFailure ex){if(!ex.code.equals("SURROGATE_BOUNDARY"))throw ex;}
  try {new SymbolFacts.SourceText(new byte[]{65,(byte)255},"UTF-8");throw new AssertionError();}catch(SymbolFacts.SourceFailure ex){if(!ex.code.equals("DECODE_FAILED") || ex.byteOffset!=1)throw ex;}
  if(!view.rangeOf(new NameExpr("x")).get("reasonCode").equals("RANGE_MISSING"))throw new AssertionError();
  String[][] pairs={{"cl\\u0061ss","class"},{"\\u005cu005a","\\u005a"},{"\\u005c\\u005a","\\Z"},{"\\\\u005a","\\\\u005a"},{"\\\\\\u006e","\\\\n"},{"\\uuuu0041","A"}};
  for(String[] pair:pairs)if(!new SymbolFacts.SourceText(pair[0].getBytes(StandardCharsets.UTF_8),"UTF-8").parserText.equals(pair[1]))throw new AssertionError(Arrays.toString(pair));
  System.out.print(SymbolFacts.jsonText(Map.of("surrogate",String.valueOf((char)0xd800),"status","PASS")));
 }
}''',encoding='utf-8')
        cp=str(self.out/'analyzer-classes')+__import__('os').pathsep+str(core.BASE/'vendor/java-libs/*')
        subprocess.run(['javac','-encoding','UTF-8','-cp',cp,'-d',str(self.base),str(harness)],check=True,capture_output=True)
        run=subprocess.run(['java','-cp',str(self.base)+__import__('os').pathsep+cp,'SourceProbe'],check=True,capture_output=True)
        result=json.loads(run.stdout);self.assertEqual('PASS',result['status']);self.assertEqual('\ud800',result['surrogate'])


class DependencyPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-pr01-pair-');cls.root=Path(cls.tmp.name);project=cls.root/'project'
        source=project/'src/test/java/q/CallerTest.java';source.parent.mkdir(parents=True);source.write_text('package q; class CallerTest { void run(){ assert lib.External.answer()==7; } }')
        external=cls.root/'External.java';external.write_text('package lib; public class External { public static int answer(){return 7;} }')
        subprocess.run(['javac','-d',str(cls.root/'classes'),str(external)],check=True,capture_output=True)
        jar=cls.root/'external.jar'
        with zipfile.ZipFile(jar,'w') as archive:archive.write(cls.root/'classes/lib/External.class','lib/External.class')
        cls.a=cls.root/'before';cls.b=cls.root/'after'
        native.analyze(project,cls.a,classpath=[cls.root/'missing.jar'])
        native.analyze(project,cls.b,classpath=[jar]);cls.pair=compare_references(cls.a,cls.b)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_reference_anchor_pairs_change_of_dependency_only(self):
        self.assertTrue(self.pair['dependencyOnlyPair']);self.assertGreater(self.pair['counts']['CHANGED'],0)
        self.assertEqual(0,self.pair['counts'].get('ADDED',0)+self.pair['counts'].get('REMOVED',0)+self.pair['counts'].get('AMBIGUOUS',0))
        self.assertTrue(any(r['after'][0]['resolution']=='RESOLVED_EXTERNAL' and r['before'][0]['evidence']=='UNKNOWN' for r in self.pair['rows']))

    def test_pair_rejects_source_or_configuration_change(self):
        path=self.b/'project.json';manifest=json.loads(path.read_text());manifest['environments'][0]['javaRelease']=8;path.write_text(json.dumps(manifest))
        try:self.assertFalse(compare_references(self.a,self.b)['dependencyOnlyPair'])
        finally:manifest['environments'][0]['javaRelease']=17;path.write_text(json.dumps(manifest))


if __name__=='__main__':unittest.main()
