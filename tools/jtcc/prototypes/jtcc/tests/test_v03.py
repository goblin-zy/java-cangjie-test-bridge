import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
import jtcc_v03 as v3
from semantic_index import SemanticIndex
from state_store import StateStore


class NativeIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-v03-')
        cls.root=Path(cls.tmp.name);cls.source=cls.root/'project'
        def put(name,text):
            path=cls.source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(text.replace('\n','\r\n').encode('utf-8'))
        put('pom.xml','<project><groupId>fixture</groupId><artifactId>root</artifactId><modules><module>a</module><module>b</module><module>c</module></modules></project>')
        for module in ['a','b','c']:
            dep='<dependencies><dependency><groupId>fixture</groupId><artifactId>a</artifactId></dependency></dependencies>' if module=='c' else ''
            put(module+'/pom.xml','<project><groupId>fixture</groupId><artifactId>'+module+'</artifactId>'+dep+'</project>')
        put('a/src/main/java/q/Utils.java','package q; public class Utils { public static int answer(){return 1;} } enum Pred { A {boolean test(int n){return true;}}, B {boolean test(int n){return false;}}; abstract boolean test(int n); }')
        put('b/src/main/java/q/Utils.java','package q; public class Utils { public static int answer(){return 2;} }')
        put('c/src/main/java/q/Client.java','package q; public class Client { public int value(){ return Utils.answer(); } public Object later(){return java.util.List.of(1);} public Object hidden(){ return new OnlyTest(); } }')
        put('c/src/test/java/q/OnlyTest.java','package q; public class OnlyTest {}')
        broken=cls.source/'c/src/test/java/q/BrokenEncodingTest.java';broken.parent.mkdir(parents=True,exist_ok=True);broken.write_bytes(b'// non UTF-8: \xff\xfe')
        put('c/src/test/java/org/junit/jupiter/api/Test.java','package org.junit.jupiter.api; public @interface Test {}')
        put('c/src/test/java/q/ClientTest.java','''package q;
import org.junit.jupiter.api.Test;
@Test @interface Fast {}
class ClientTest {
 @Test void branch(){ int x=0; if(System.nanoTime()>0) { x=1; } else { x=2; } assert x>0; }
 @Test void unicode(){ String s="😀"; assert s.length()==2; }
  @Fast void composed(){ assert true; }
}''')
        cls.out=cls.root/'snapshot'
        cls.report=v3.analyze(cls.source,cls.out,release=8,compiler_check=True)
        cls.generated=v3.generate(cls.out)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_environment_and_release_visibility(self):
        index=SemanticIndex(self.out)
        try:
            refs=index.db.execute("SELECT r.*,s.declared_signature,e.module_id FROM refs r JOIN symbols s ON r.target_symbol_id=s.id JOIN environments e ON s.environment_id=e.id WHERE s.declared_signature LIKE '%answer%' AND r.source_symbol_id IS NOT NULL").fetchall()
            self.assertTrue(any(r['module_id']=='a' for r in refs))
            self.assertFalse(any(r['module_id']=='b' for r in refs))
            unresolved=index.get_unresolved_refs()
            self.assertTrue(any('OnlyTest' in r['payload'] for r in unresolved))
            compiler=[json.loads(p.read_text()) for p in self.out.rglob('compiler-report.json')]
            self.assertTrue(any(p['status']=='COMPILER_REJECTED_OR_ENV_INCOMPLETE' for p in compiler))
            self.assertTrue(any('of' in p.read_text(errors='replace') for p in self.out.rglob('compiler.stderr.log')))
            self.assertFalse(any(r['evidence']=='RESOLVED' for r in index.db.execute("SELECT evidence FROM refs WHERE payload LIKE '%java.util.List.of%'") ))
        finally:index.close()

    def test_sql_nodes_and_roundtrip(self):
        index=SemanticIndex(self.out)
        try:
            index.check()
            self.assertEqual('PASS',self.generated['roundtrip'])
            self.assertGreater(index.db.execute('SELECT count(*) FROM nodes').fetchone()[0],0)
            self.assertFalse((self.out/'index/legacy').exists())
            self.assertFalse(list(self.out.rglob('semantic.json')))
            self.assertTrue(list(self.out.rglob('semantic.jsonl')))
            self.assertTrue(index.db.execute('SELECT count(*) FROM tests').fetchone()[0]>=2)
            self.assertEqual(3,index.db.execute('SELECT count(*) FROM tests').fetchone()[0])
            self.assertTrue(index.db.execute('SELECT count(*) FROM (SELECT file_id,start,end,count(*) n FROM nodes GROUP BY file_id,start,end HAVING n>1)').fetchone()[0]>0)
            symbol=index.db.execute('SELECT id FROM symbols WHERE external=0 LIMIT 1').fetchone()[0]
            command=[sys.executable,str(core.HOME/'scripts/jtcc.py'),'query','--index',str(self.out),'--symbol',symbol,'--kind','symbol']
            result=subprocess.run(command,capture_output=True,timeout=30)
            self.assertEqual(0,result.returncode,result.stderr.decode(errors='replace'))
            self.assertEqual(symbol,json.loads(result.stdout)['id'])
        finally:index.close()

    def test_branch_reaching_definitions_preserved(self):
        index=SemanticIndex(self.out)
        try:
            flow=json.loads(index.db.execute("SELECT f.payload FROM facts f JOIN symbols s ON f.symbol_id=s.id WHERE s.declared_signature LIKE '%branch()%' AND f.kind='LOCAL_DATAFLOW'").fetchone()[0])
            self.assertTrue(flow['assertionSeeds'])
            self.assertGreaterEqual(len(flow['sliceNodes']),3)
            self.assertTrue(any(len(value)>=2 for value in flow['reachingDefinitions'].values()))
            self.assertEqual('FULL_METHOD_PRESERVED',flow['fallback'])
        finally:index.close()

    def test_snapshot_is_reproducible(self):
        second=v3.analyze(self.source,self.root/'repeated-snapshot',release=8,compiler_check=True)
        self.assertEqual(self.report['sourceSnapshotId'],second['sourceSnapshotId'])

    def test_invalid_encoding_is_diagnosed_without_losing_other_files(self):
        self.assertEqual('UNSUPPORTED_SOURCE_ENCODING',self.generated['skippedFiles'][0]['reason'])
        self.assertGreater(self.generated['fragments'],0)

    def test_multifile_state_and_budget(self):
        fragments=core.read(self.out/'index/fragments.json')
        fileids=sorted({f['fileId'] for f in fragments})
        self.assertGreaterEqual(len(fileids),1)
        task=v3.skeleton(self.out,fileids[0],self.root/'skel')
        response={'snapshot':task['snapshot'],'targetCode':'\n'.join('/* FRAGMENT_BEGIN:S'+str(i)+' */' for i,_ in enumerate(task['fragmentIds'])),
                  'slots':[{'fragmentId':f,'slotId':'S'+str(i),'targetSignature':'fixture'} for i,f in enumerate(task['fragmentIds'])],'mappings':[],'unresolved':['protocol fixture']}
        store=StateStore(self.out,task['snapshot'])
        try:store.accept_skeleton(task,response,task['expectedRevision'])
        finally:store.close()
        first=v3.handoff(self.out,task['fragmentIds'][0],self.root/'packet-one',1)
        second=v3.handoff(self.out,task['fragmentIds'][0],self.root/'packet-two',1)
        self.assertEqual('BUDGET_OVERFLOW',first['status'])
        self.assertEqual(first['packetHash'],second['packetHash'])
        self.assertEqual(first['tokens'],second['tokens'])


class StateTransactions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='jtcc-state-');self.root=Path(self.tmp.name)
        core.write(self.root/'project.json',{'snapshot':'snapshot'})
    def tearDown(self):self.tmp.cleanup()

    def proposal(self,target='Target.one'):
        return {'sourceSymbolId':'source','targetQualifiedName':target,'targetSignature':'one()','status':'PROPOSED','version':1,'evidence':['fixture']}

    def task_result(self,file,revision,mappings=()):
        task={'snapshot':'snapshot','fileId':file,'fragmentIds':['F'+file],'expectedRevision':revision}
        result={'snapshot':'snapshot','targetCode':'/* FRAGMENT_BEGIN:S0 */','slots':[{'fragmentId':'F'+file,'slotId':'S0','targetSignature':'fixture'}],'mappings':list(mappings),'unresolved':[]}
        return task,result

    def test_two_files_conflict_rollback_and_rebuild(self):
        store=StateStore(self.root,'snapshot')
        try:
            task,result=self.task_result('a',0,[self.proposal()]);store.accept_skeleton(task,result,0)
            task,result=self.task_result('b',1);store.accept_skeleton(task,result,1)
            self.assertEqual(2,store.db.execute('SELECT count(*) FROM skeletons').fetchone()[0])
            task,result=self.task_result('c',2,[self.proposal('Target.other')])
            with self.assertRaises(ValueError):store.accept_skeleton(task,result,2)
            self.assertEqual(2,store.meta()['revision'])
            self.assertEqual(2,store.db.execute('SELECT count(*) FROM skeletons').fetchone()[0])
            (self.root/'translation-state/skeletons/a.json').unlink();store.export()
            self.assertTrue((self.root/'translation-state/skeletons/a.json').exists())
        finally:store.close()

    def test_concurrent_revision_and_agent_confirmation(self):
        def submit(file):
            store=StateStore(self.root,'snapshot')
            try:
                task,result=self.task_result(file,0)
                try:store.accept_skeleton(task,result,0);return 'ACCEPTED'
                except ValueError:return 'REJECTED'
            finally:store.close()
        store=StateStore(self.root,'snapshot');store.close()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(submit,['a','b']))
        self.assertEqual(['ACCEPTED','REJECTED'],sorted(results))
        store=StateStore(self.root,'snapshot')
        try:
            task,result=self.task_result('c',1,[{**self.proposal(),'status':'CONFIRMED'}])
            with self.assertRaises(ValueError):store.accept_skeleton(task,result,1)
        finally:store.close()

    def test_mapping_change_invalidates_reverse_dependencies(self):
        store=StateStore(self.root,'snapshot')
        try:
            task,result=self.task_result('a',0,[self.proposal()]);store.accept_skeleton(task,result,0)
            store.db.execute("INSERT INTO fragment_results VALUES('Fa','a',1,1,'PARTIAL','PROTOCOL_ONLY','{}')")
            store.db.execute("INSERT INTO fragment_results VALUES('dependent','a',1,1,'PARTIAL','PROTOCOL_ONLY','{}')")
            store.db.execute("INSERT INTO mapping_usages VALUES('Fa','source')")
            store.db.execute("INSERT INTO dependencies VALUES('dependent','Fa')");store.db.commit()
            task,result=self.task_result('a',1,[self.proposal('Target.changed')]);out=store.accept_skeleton(task,result,1)
            self.assertIn('dependent',out['invalidated'])
            self.assertEqual('STALE',store.db.execute("SELECT status FROM fragment_results WHERE fragment_id='dependent'").fetchone()[0])
        finally:store.close()

    def test_rule_evidence_and_partial_fragment_acceptance(self):
        store=StateStore(self.root,'snapshot')
        try:
            task,result=self.task_result('a',0,[self.proposal()]);store.accept_skeleton(task,result,0)
            core.write(self.root/'catalog.json',{'callables':[{'qualifiedName':'Target.one','signature':'one()'}]})
            checked=store.check_mapping_catalog('source',self.root/'catalog.json')
            self.assertEqual('RULE_CHECKED',checked['status'])
            self.assertFalse(checked['evidence']['behaviorEquivalent'])
            packet={'fragmentId':'Fa','fileId':'a','snapshot':'snapshot','mappingVersion':1,'targetRevision':1,'mappingGaps':['pending'],'status':'READY_WITH_GAPS','packetHash':'fixture'}
            store.issue(packet)
            response={'fragmentId':'Fa','mappingVersion':1,'status':'PARTIAL','targetCode':'// pending','usedMappings':['source'],'unresolved':['pending'],'preservedSourceRef':'source/Fa.java'}
            accepted=store.accept_fragment(packet,response,1)
            self.assertEqual('PROTOCOL_ONLY',accepted['validationStatus'])
            with self.assertRaises(ValueError):store.accept_fragment(packet,response,1)
        finally:store.close()

    def test_shared_mapping_survives_one_file_removing_claim(self):
        store=StateStore(self.root,'snapshot')
        try:
            for file,revision in [('a',0),('b',1)]:
                task,result=self.task_result(file,revision,[self.proposal()]);store.accept_skeleton(task,result,revision)
            task,result=self.task_result('a',2,[self.proposal('Target.changed')])
            with self.assertRaises(ValueError):store.accept_skeleton(task,result,2)
            task,result=self.task_result('a',2);store.accept_skeleton(task,result,2)
            self.assertEqual('source',store.registry()['mappings'][0]['sourceSymbolId'])
            self.assertEqual('b',store.db.execute("SELECT file_id FROM mappings WHERE source_id='source'").fetchone()[0])
        finally:store.close()

    def test_committed_state_survives_failed_export(self):
        store=StateStore(self.root,'snapshot')
        try:
            exporter=store.export
            def fail():raise OSError('simulated export failure')
            store.export=fail
            task,result=self.task_result('a',0)
            accepted=store.accept_skeleton(task,result,0)
            self.assertEqual('PENDING_REBUILD',accepted['exportStatus'])
            self.assertEqual(1,store.meta()['revision'])
            store.export=exporter;store.export()
            self.assertTrue((self.root/'translation-state/skeletons/a.json').exists())
        finally:store.close()


class BudgetSelection(unittest.TestCase):
    def test_required_information_and_short_source(self):
        from context_budget import select
        mandatory={'source':'assert value == 5;','gaps':['target not verified']}
        candidates=[{'symbolId':'helper','gain':2,'value':{'symbolId':'helper','level':'L2','facts':['verbose fact '*50]}},
                    {'symbolId':'helper','gain':4,'value':{'symbolId':'helper','level':'L4','source':'return 5;'}}]
        packet,cost,omissions=select(mandatory,candidates,1)
        self.assertIn('assert value == 5;',packet)
        self.assertGreater(cost,1)
        self.assertTrue(omissions)
        first=select(mandatory,candidates,200)
        self.assertEqual(first,select(mandatory,list(reversed(candidates)),200))
        self.assertIn('return 5;',first[0])


class BuildScopes(unittest.TestCase):
    def test_provided_is_not_transitive_and_test_scope_is_separate(self):
        from maven_resolver import scan
        with tempfile.TemporaryDirectory(prefix='jtcc-model-') as temporary:
            root=Path(temporary)
            for module in ['a','b','c']:
                folder=root/module;folder.mkdir()
                dependency='<dependencies><dependency><groupId>f</groupId><artifactId>b</artifactId><scope>provided</scope></dependency></dependencies>' if module=='a' else '<dependencies><dependency><groupId>f</groupId><artifactId>a</artifactId></dependency></dependencies>' if module=='c' else ''
                (folder/'pom.xml').write_text('<project><groupId>f</groupId><artifactId>'+module+'</artifactId>'+dependency+'</project>')
                for source in ['main','test']:
                    target=folder/'src'/source/'java'/'X.java';target.parent.mkdir(parents=True);target.write_text('class X {}')
            environments=scan(root)['environments']
            c=next(e for e in environments if e['moduleId']=='c' and e['sourceSet']=='main')
            self.assertIn('a/src/main/java',c['sourceRoots'])
            self.assertNotIn('b/src/main/java',c['sourceRoots'])
            self.assertFalse(any('/src/test/' in p for p in c['sourceRoots']))


if __name__=='__main__':unittest.main(verbosity=2)
