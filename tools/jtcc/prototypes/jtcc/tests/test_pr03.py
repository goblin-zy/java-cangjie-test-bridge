import codecs
import copy
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
import jtcc_v03 as native
from compiler_evidence import analyze_snapshot,table_digest,reference_digest
from semantic_index import SemanticIndex,encoded
from source_text import SourceText,SourceError
from static_partition import partition_file,reconstruct_skeleton
from static_delivery import export_context,hashfile
from static_delivery_verify import verify_bundle
from static_context_model import StaticMaterialView


class PartitionRules(unittest.TestCase):
    def symbol(self,sid,start,end,kind='method'):
        return {'id':sid,'kind':kind,'detail':{'start':0,'end':100,'initializer_start' if kind=='field' else 'body_start':start,'initializer_end' if kind=='field' else 'body_end':end}}

    def test_nested_members_are_kept_in_outer_without_duplicate_units(self):
        view=SourceText.decode(b'x'*100)
        result=partition_file('file',[self.symbol('outer',5,80),self.symbol('local',10,20),self.symbol('inner',12,18),self.symbol('field',85,90,'field')],view)
        self.assertEqual(2,len(result['units']));self.assertEqual(['local','inner'],result['units'][0]['nestedMembers'])
        _,_,restored=reconstruct_skeleton(view,result);self.assertEqual('PASS',restored['status'])

    def test_crossing_and_duplicate_spans_are_blocked(self):
        for symbols in [[self.symbol('a',5,20),self.symbol('b',15,25)],[self.symbol('a',5,20),self.symbol('b',5,20)],
                        [self.symbol('o',1,90),self.symbol('a',5,20),self.symbol('b',5,20)]]:
            with self.subTest(symbols=symbols),self.assertRaises(SourceError):partition_file('f',symbols,SourceText.decode(b'x'*100))

    def test_untrusted_positions_cannot_cut_members(self):
        view=SourceText.decode(b'interface A {}')
        with self.assertRaisesRegex(SourceError,'verified'):partition_file('f',[],view,position_trusted=False)
        self.assertEqual('FILE_ONLY',partition_file('f',[],view,'file',False)['contextMode'])

    def test_type_only_falls_back_to_file_context(self):
        result=partition_file('f',[],SourceText.decode(b'interface A {}'))
        self.assertEqual('NO_SEPARATE_EXECUTABLE_MEMBERS',result['reason']);self.assertEqual('FILE_ONLY',result['contextMode'])

    def test_invalid_ranges_never_get_silently_clipped(self):
        for start,end in [(2,None),(8,5),(-1,5),(5,120)]:
            with self.subTest(start=start,end=end),self.assertRaises(SourceError):partition_file('f',[self.symbol('m',start,end)],SourceText.decode(b'x'*100))

    def test_non_utf8_bom_crlf_and_emoji_restore_exact_original(self):
        for encoding,bom,text in [('utf-16-le',codecs.BOM_UTF16_LE,'x{ "😀"; }\r\n'),('iso-8859-1',b'','x{ "café"; }\r\n')]:
            raw=bom+text.encode(encoding);view=SourceText.decode(raw,override=encoding)
            end=len(text[:text.index('}')+1].encode('utf-16-le'))//2
            symbols=[self.symbol('m',1,end)];symbols[0]['detail']['end']=len(view.boundaries)-1
            result=partition_file('f',symbols,view);_,_,r=reconstruct_skeleton(view,result)
            self.assertEqual('PASS',r['status']);self.assertEqual(bom,raw[:view.decision['bomBytes']])

    def test_surrogate_interior_is_not_a_fragment_boundary(self):
        view=SourceText.decode('a😀b'.encode())
        with self.assertRaises(SourceError):partition_file('f',[self.symbol('m',1,2)],view)


class StaticDeliveryIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-pr03-');cls.root=Path(cls.temp.name);cls.project=cls.root/'project';cls.project.mkdir()
        def put(path,text,encoding='utf-8',bom=b''):
            target=cls.project/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(bom+text.encode(encoding))
        put('src/main/java/p/Calc.java','package p; public class Calc { public static int add(int a,int b){return a+b;} public static String add(String a,String b){return a+b;} }')
        for annotation in ['Test','BeforeEach']:
            put('src/test/java/org/junit/jupiter/api/'+annotation+'.java','package org.junit.jupiter.api; public @interface '+annotation+' {}')
        put('src/test/java/org/junit/jupiter/api/Assertions.java','package org.junit.jupiter.api; public class Assertions { public static void assertEquals(int a,int b){} }')
        put('src/test/java/p/SpecTest.java','''package p;
import org.junit.jupiter.api.Test; import org.junit.jupiter.api.BeforeEach;
import static org.junit.jupiter.api.Assertions.assertEquals;
class SpecTest {
 int value=Calc.add(1,2); static int total;
 static {total=1;} { value++; } SpecTest(){value++;}
 @BeforeEach void setup(){value=3;}
 @Test void good(){assertEquals(3,Calc.add(1,2)); helper();}
 @Test void bad(){assertEquals(3,value);}
 void helper(){ Runnable r=()->{assertEquals(3,value);}; Runnable x=new Runnable(){public void run(){r.run();}}; class Local { int f(){return value;} } x.run(); }
 void over(int x){} void over(String x){}
}''')
        put('src/test/java/p/OnlyTypeTest.java','package p; interface OnlyTypeTest { void declaration(); }')
        cls.escaped='src/test/java/p/EscapedTest.java'
        put(cls.escaped,r'package p; import org.junit.jupiter.api.Test; cl\u0061ss EscapedTest { @Test void run() \u007b String emoji="😀"; assert emoji.length()==2; \u007d }'+'\r\n','utf-16-le',codecs.BOM_UTF16_LE)
        resource=cls.project/'src/test/resources/data/blob.bin';resource.parent.mkdir(parents=True);resource.write_bytes(b'\x00\xff\x01resource')
        cls.parent=cls.root/'analysis';native.analyze(cls.project,cls.parent,encoding_overrides={cls.escaped:'UTF-16LE'})
        cls.parent_hash=hashfile(cls.parent/'index/semantic.db')
        # Deliberately omit generate(), target skeleton and StateStore.
        cls.overlay=cls.root/'compiler';analyze_snapshot(cls.parent,cls.overlay)
        cls.bundle=cls.root/'members';cls.result=export_context(cls.overlay,cls.bundle)
        cls.file_bundle=cls.root/'whole';export_context(cls.overlay,cls.file_bundle,'file')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def contexts(self,bundle=None):
        root=bundle or self.bundle
        return {c['file']:c for c in [core.read(p) for p in (root/'files').glob('*/file.ctx.json')]}

    def copy_snapshot(self,name):
        target=self.root/name;shutil.copytree(self.overlay,target);return target

    def test_raw_analysis_to_compiler_contracts_without_translation_state(self):
        self.assertEqual(self.parent_hash,hashfile(self.parent/'index/semantic.db'))
        for root in [self.parent,self.overlay,self.bundle]:self.assertFalse((root/'translation-state').exists())
        contexts=self.contexts();spec=contexts['src/test/java/p/SpecTest.java']
        self.assertEqual(2,len(spec['testContracts']));self.assertTrue(all(c['executionStatus']=='NOT_EXECUTED' for c in spec['testContracts']))
        self.assertTrue(any(m['role']=='LIFECYCLE_CANDIDATE' for m in spec['members']))

    def test_portable_bundle_checks_original_materials_and_fragment_coverage(self):
        result=verify_bundle(self.bundle);self.assertEqual('PASS',result['status']);self.assertFalse(result['inputIndexRequired'])
        resource=self.bundle/'materials/original/src/test/resources/data/blob.bin';self.assertEqual(b'\x00\xff\x01resource',resource.read_bytes())
        forbidden={'translation-state','semantic.db','task.json','output.schema.json'}
        self.assertFalse(any(p.name in forbidden for p in self.bundle.rglob('*')))

    def test_readonly_export_never_calls_subprocess_or_state_store(self):
        before=hashfile(self.overlay/'index/semantic.db')
        with patch('subprocess.run',side_effect=AssertionError('No process in static export')),patch('state_store.StateStore.__init__',side_effect=AssertionError('No target state')):
            output=self.root/'readonly';export_context(self.overlay,output);verify_bundle(output)
        self.assertEqual(before,hashfile(self.overlay/'index/semantic.db'))
        with StaticReadOnly(self.overlay) as view:
            with self.assertRaises(sqlite3.OperationalError):view.db.execute('DELETE FROM tests')

    def test_file_policy_and_bodyless_fallback_need_only_file_context(self):
        verify_bundle(self.file_bundle);entries=core.read(self.file_bundle/'stages/fragments.json')['units']
        self.assertTrue(all(e['contextMode']=='FILE_ONLY' and e['fragmentContext'] is None for e in entries))
        self.assertFalse((self.file_bundle/'fragments').exists())
        fallback=[u for u in core.read(self.bundle/'stages/fragments.json')['units'] if u['fileId']==self.contexts()['src/test/java/p/OnlyTypeTest.java']['fileId']]
        self.assertEqual(1,len(fallback));self.assertEqual('FILE_ONLY',fallback[0]['contextMode'])

    def test_nested_bodies_and_overloads_have_clear_ownership(self):
        ctx=self.contexts()['src/test/java/p/SpecTest.java'];units=core.read(self.bundle/ctx['partition'])['units']
        helper=next(m for m in ctx['members'] if m['name']=='helper');unit=next(u for u in units if u['ownerSymbolId']==helper['id'])
        self.assertEqual(2,len(unit['nestedMembers']))
        source=(self.bundle/'fragments'/unit['id']/'source.java').read_text(encoding='utf-8')
        self.assertIn('()->',source);self.assertIn('class Local',source);self.assertIn('new Runnable()',source)
        overloads=[m for m in ctx['members'] if m['name']=='over'];self.assertEqual(2,len({m['fragmentId'] for m in overloads}))
        self.assertTrue({'field','constructor','initializer','method'}<={u['kind'] for u in units})

    def test_identical_input_produces_identical_delivery_id(self):
        output=self.root/'repeat';result=export_context(self.overlay,output)
        self.assertEqual(self.result['deliveryId'],result['deliveryId']);self.assertEqual(core.read(self.bundle/'manifest.json'),core.read(output/'manifest.json'))

    def test_moved_bundle_verifies_without_its_input(self):
        output=self.root/'moved';shutil.copytree(self.bundle,output)
        with patch('static_context_model.StaticMaterialView.__init__',side_effect=AssertionError('No original index')):self.assertEqual('PASS',verify_bundle(output)['status'])

    def test_tampered_material_or_evidence_fails_before_publication(self):
        for kind in ['source','evidence']:
            source=self.copy_snapshot('tampered-'+kind);out=self.root/('rejected-'+kind)
            if kind=='source':(source/'source'/self.escaped).write_bytes(b'changed')
            else:
                db=sqlite3.connect(source/'index/semantic.db');db.execute("UPDATE merged_bindings SET payload='{}' WHERE reference_id=(SELECT reference_id FROM merged_bindings LIMIT 1)");db.commit();db.close()
            with self.subTest(kind=kind),self.assertRaises(ValueError):export_context(source,out)
            self.assertFalse(out.exists())

    def test_delivered_file_corruption_is_detected(self):
        output=self.root/'corrupt';shutil.copytree(self.bundle,output);target=next((output/'fragments').glob('*/source.java'));target.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'ARTIFACT_HASH'):verify_bundle(output)

    def test_source_parse_issue_blocks_only_affected_file_and_keeps_scope(self):
        snapshot=self.copy_snapshot('partial');db=sqlite3.connect(snapshot/'index/semantic.db')
        db.execute("UPDATE files SET status='parse_error' WHERE path=?",(self.escaped,));db.commit();db.close()
        out=self.root/'partial-delivery';result=export_context(snapshot,out);verify_bundle(out)
        self.assertEqual('COMPLETE_WITH_GAPS',result['status']);self.assertEqual('BLOCKED',self.contexts(out)[self.escaped]['status'])
        self.assertEqual(len(self.contexts()),len(self.contexts(out)))

    def test_untrusted_reference_stays_visible_without_polluting_other_methods(self):
        snapshot=self.copy_snapshot('conflict');index=SemanticIndex(snapshot)
        try:
            method=index.db.execute("SELECT id FROM symbols WHERE declared_signature LIKE '%#bad(%'").fetchone()
            self.assertIsNotNone(method)
            row=index.db.execute('SELECT m.reference_id,m.payload FROM merged_bindings m JOIN refs r ON r.id=m.reference_id WHERE r.source_symbol_id=? ORDER BY r.id LIMIT 1',(method['id'],)).fetchone()
            value=json.loads(row['payload']);value.update(status='CONFLICT',trusted=False,primaryCause='CONTROLLED_NEGATIVE_CASE')
            index.db.execute('UPDATE merged_bindings SET status=?,trusted=0,payload=? WHERE reference_id=?',('CONFLICT',encoded(value),row['reference_id']));index.db.commit()
            overlay=core.read(snapshot/'compiler-evidence.json');overlay['dataHashes']['merged_bindings']=table_digest(index.db,'merged_bindings','reference_id')
            # This controlled fixture updates the revision, never a real experiment snapshot.
            overlay['evidenceRevision']=core.digest({k:v for k,v in overlay.items() if k not in {'evidenceRevision','parent','analysisSeconds'}});core.write(snapshot/'compiler-evidence.json',overlay)
        finally:index.close()
        output=self.root/'conflict-delivery';export_context(snapshot,output);verify_bundle(output)
        ctx=self.contexts(output)['src/test/java/p/SpecTest.java'];self.assertEqual('WITH_GAPS',ctx['status'])
        statuses={m['name']:core.read(output/'fragments'/m['fragmentId']/'fragment.ctx.json')['status'] for m in ctx['members'] if m['name'] in {'bad','good'}}
        self.assertEqual({'bad':'WITH_GAPS','good':'AVAILABLE'},statuses)

    def test_export_without_compiler_reports_unverified_materials(self):
        output=self.root/'solver-only';result=export_context(self.parent,output);verify_bundle(output)
        self.assertEqual('COMPLETE_WITH_GAPS',result['status']);self.assertEqual('UNAVAILABLE',result['report']['compilerEvidenceIntegrity'])
        self.assertTrue(any(g['kind']=='COMPILER_EVIDENCE_UNAVAILABLE' for c in self.contexts(output).values() for g in c['gaps']))

    def test_output_never_overwrites_input_or_existing_delivery(self):
        for output in [self.overlay,self.overlay/'child',self.bundle]:
            with self.subTest(output=output),self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):export_context(self.overlay,output)


class StaticReadOnly:
    def __init__(self,root):self.root=root
    def __enter__(self):self.view=StaticMaterialView(self.root);return self.view
    def __exit__(self,*args):self.view.close()


if __name__=='__main__':unittest.main()
