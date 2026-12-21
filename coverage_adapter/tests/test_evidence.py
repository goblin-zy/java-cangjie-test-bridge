"""Independent curated overload/range expectations, archived reports and hostile inputs."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from coverage_adapter.common import load, save, sha, encode_response, EvidenceError
from coverage_adapter import jacoco, cjcov
from coverage_adapter.consumer import ingest
from coverage_adapter.query import read, hint
from orchestrator.coverage_evidence import collect

FIX=Path(__file__).parent/'fixtures'


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.run=self.root/'run';self.run.mkdir();self.static=self.root/'static';self.static.mkdir();self.seq=0

    def record(self,rel,raw):
        p=self.run/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        return dict(path=rel,sha256=sha(raw))

    def fixture(self,language='CANGJIE',variant='positive'):
        self.language=language
        raw=(FIX/('cj/src/patch.cj' if language=='CANGJIE' else 'java/Counter.java')).read_bytes()
        file='src/patch.cj' if language=='CANGJIE' else 'demo/Counter.java'
        p=self.static/('source/'+file if language=='CANGJIE' else 'lookup/source/'+file);p.parent.mkdir(parents=True);p.write_bytes(raw)
        if language=='CANGJIE':
            start=raw.index(b'    public func getDeltas');end=raw.index(b'\n    }',start)+len(b'\n    }')
            save(self.static/'index.json',dict(snapshot='reviewed-snapshot',fingerprint=dict(sources={file:sha(raw)}),members={'M8585b58b9126afa6bb51d470':dict(kind='FuncDecl',span=dict(start=start,end=end),file=file,sourceHash=sha(raw))}))
            xml=(FIX/'cj'/variant/'coverage.json').read_bytes();native=(FIX/'cj'/variant/'patch.gcov.extract.txt').read_bytes()
            reports=[dict(tool='cjcov',version=None,**self.record('coverage.json',xml)),dict(tool='llvm-gcov',version=None,unit='archive-subset',sourceFile=file,**self.record('patch.gcov',native))]
            sourcemap={'src/patch.cj':file};test=(FIX/'cj'/variant/'translated_test.cj').read_bytes()
        else:
            bindings={}
            for desc,needle in [('(I)I',b'    public int count(int'),('(Ljava/lang/String;)I',b'    public int count(String')]:
                start=raw.index(needle);end=raw.index(b'}',start)+1;mid='demo.Counter#count'+desc
                bindings[mid]=dict(trusted=True,target=dict(kind='METHOD',elementKey=mid,origin=dict(kind='SOURCE',declaration=dict(file=file,sourceHash=sha(raw),byteStart=start,byteEnd=end))))
            facts=encode_response(dict(bindings=bindings));p=self.static/'facts.json';p.write_bytes(facts)
            save(self.static/'context-index.json',dict(snapshot='reviewed-snapshot',fragments=[dict(fragmentId='task',sourceHash=sha(raw))],resources={'contract:task':dict(path='facts.json',fileHash=sha(facts))}))
            reports=[dict(tool='jacoco',version=None,**self.record('jacoco.xml',(FIX/'java/jacoco.synthetic.xml').read_bytes()))]
            sourcemap={'demo/Counter.java':file};test=raw
        m=dict(schema='jtcc-coverage-run-v1',runId='independent-run',language=language,provenance='ARCHIVE' if language=='CANGJIE' else 'SYNTHETIC',
               scope='SINGLE_TEST',taskId='task',snapshot='reviewed-snapshot',businessSources={file:sha(raw)},
               sourceMap=sourcemap,test=dict(id='Review.test',source=self.record('test.txt',test)),build={},
               execution=dict(requestedTest='Review.test',actualTests=['Review.test'],discovered=1,executed=1,skipped=0,failed=0,exitCode=0,isolated=True,log=self.record('execution.log',b'archive metadata')),
               collection=dict(status='SUCCESS',exitCode=0,clean=True),reports=reports)
        self.m=m;return m

    def import_(self,m=None):
        self.seq+=1;save(self.run/'run.json',m or self.m);out=self.root/('result'+str(self.seq))
        return ingest(self.run/'run.json',self.static,out),out

    def test_archived_positive_and_constant(self):
        for variant,count in [('positive',2),('constant',1)]:
            with self.subTest(variant=variant):
                # Independent expected files are supplied by the review kit.
                if variant=='constant':
                    self.m['reports'][0]=dict(tool='cjcov',version=None,**self.record('coverage.json',(FIX/'cj/constant/coverage.json').read_bytes()))
                    self.m['reports'][1]=dict(tool='llvm-gcov',version=None,unit='archive-subset',sourceFile='src/patch.cj',**self.record('patch.gcov',(FIX/'cj/constant/patch.gcov.extract.txt').read_bytes()))
                else:self.fixture()
                d,_=self.import_();expected=load(FIX/'expected'/(variant+'.json'))['members'][0]
                self.assertEqual(d['members'][0],expected);self.assertEqual(d['status'],'PARTIAL')
                self.assertEqual(d['members'][0]['nativeCalled'],count)

    def test_java_overloads_are_separate_and_no_call_counts(self):
        self.fixture('JAVA');d,_=self.import_();expected=load(FIX/'expected/java-synthetic.json')
        self.assertEqual({v['memberId']:v['methodHit'] for v in d['members']},{v['memberId'].replace('demo/Counter#','demo.Counter#'):v['methodHit'] for v in expected['members']})
        self.assertTrue(all(v['nativeCalled'] is None for v in d['members']))

    def test_java_hit_lines_use_covered_instructions(self):
        self.fixture('JAVA');doc,bundle=self.import_();rows={m['memberId']:m for m in doc['members']}
        self.assertEqual(rows['demo.Counter#count(I)I']['hitLines'],[3])
        other='demo.Counter#count(Ljava/lang/String;)I';self.assertEqual(rows[other]['hitLines'],[])
        response,_=read(bundle,doc['runId'],member=other,view='details')
        self.assertEqual(response['details'][0]['lines']['4']['ci'],0)
        self.assertEqual(response['details'][0]['lines']['4']['mi'],3)

    def test_java_partial_line_and_missing_ci(self):
        m=self.fixture('JAVA');raw=(self.run/'jacoco.xml').read_bytes().replace(b'mi="0" ci="2"',b'mi="1" ci="1"').replace(b' ci="0"',b'')
        m['reports'][0].update(self.record('jacoco.xml',raw));doc,_=self.import_()
        self.assertEqual([r['hitLines'] for r in doc['members']],[[3],[]])

    def test_empty_and_array_reports_are_unavailable_but_empty_hit_file_is_valid(self):
        self.fixture();self.m['reports']=self.m['reports'][:1]
        for raw in (b'[]',b'{"fileLists":[]}'):
            self.m['reports'][0].update(self.record('coverage.json',raw));doc,_=self.import_()
            self.assertEqual(doc['status'],'UNAVAILABLE');self.assertEqual(doc['members'],[])
        self.m['reports'][0].update(self.record('coverage.json',b'{"fileLists":[{"filepath":"src/patch.cj","hitLines":[]}]}'))
        doc,_=self.import_();self.assertEqual(doc['status'],'PARTIAL');self.assertEqual(doc['members'][0]['hitLines'],[])

    def test_synthetic_and_conflicting_archive_cannot_prompt(self):
        self.fixture();self.m['provenance']='SYNTHETIC';doc,b=self.import_()
        result=hint(b,doc['runId'],'task',doc['snapshot'],doc['testSha256'],[doc['members'][0]['memberId']],'Review.test')
        self.assertIn('SYNTHETIC_NOT_FOR_AGENT',result)
        self.m['provenance']='ARCHIVE';self.m['execution']['format']='CANGJIE_LOG'
        self.m['execution']['log']=self.record('execution.log',b'TCS: Review\n[ PASSED ] CASE: test\nTOTAL: 1\nPASSED: 1, SKIPPED: 0, ERROR: 0\nFAILED: 0\n')
        doc,b=self.import_();result=hint(b,doc['runId'],'task',doc['snapshot'],doc['testSha256'],[doc['members'][0]['memberId']],'Review.test')
        self.assertIn('Optional CANGJIE dynamic evidence',result)
        self.m['test']['id']=self.m['execution']['requestedTest']='Review.wrong';self.m['execution']['actualTests']=['Review.wrong']
        doc,_=self.import_();self.assertEqual(doc['status'],'MISMATCH')

    def test_no_native_does_not_become_zero(self):
        self.fixture();self.m['reports']=self.m['reports'][:1];d,_=self.import_()
        self.assertEqual(d['members'][0]['hitLines'],[34,35,36]);self.assertIsNone(d['members'][0]['nativeCalled'])
        self.assertEqual(d['members'][0]['methodHit'],'UNKNOWN')

    def test_native_generics_remain_ambiguous(self):
        self.fixture();record=self.m['reports'][1]
        raw=(self.run/record['path']).read_bytes();record.update(self.record(record['path'],raw+raw.replace(b'PatchIG_E',b'PatchIString_E')))
        d,_=self.import_();self.assertIsNone(d['members'][0]['nativeCalled']);self.assertTrue(any('AMBIGUOUS_NATIVE' in g for g in d['gaps']))

    def test_native_without_line_keeps_unknown_location(self):
        records=cjcov.gcov(b'function native called 4\n',{},'unit','src/file.cj')
        self.assertIsNone(records[0]['firstLine']);self.assertEqual(records[0]['called'],4)

    def test_bad_reports_are_unavailable(self):
        for language,raw in [('JAVA',b'<broken'),('CANGJIE',b'{broken')]:
            with self.subTest(language=language):
                if language=='JAVA':self.fixture(language)
                else:
                    self.static=self.root/'static-cj';self.static.mkdir();self.fixture(language)
                r=self.m['reports'][0];r.update(self.record(r['path'],raw));d,_=self.import_()
                self.assertEqual(d['status'],'UNAVAILABLE');self.assertEqual(d['members'],[])

    def test_missing_report(self):
        self.fixture();(self.run/self.m['reports'][0]['path']).unlink();d,_=self.import_()
        self.assertEqual(d['status'],'UNAVAILABLE');self.assertEqual(d['members'],[])

    def test_hash_tamper_mismatch(self):
        self.fixture();(self.run/'coverage.json').write_bytes(b'{}');d,_=self.import_()
        self.assertEqual(d['status'],'MISMATCH');self.assertEqual(d['members'],[])

    def test_source_snapshot_and_test_replacement(self):
        self.fixture();good=copy.deepcopy(self.m)
        for alter in ('snapshot','source','test'):
            self.m=copy.deepcopy(good)
            if alter=='snapshot':self.m['snapshot']='old'
            elif alter=='source':self.m['businessSources']['src/patch.cj']='0'*64
            else:(self.run/'test.txt').write_bytes(b'replacement')
            d,_=self.import_();self.assertEqual(d['status'],'MISMATCH');self.assertEqual(d['members'],[])

    def test_suite_not_attributed_to_single_test(self):
        self.fixture();self.m['execution'].update(actualTests=['Review.test','Other.test'],executed=2,discovered=2)
        d,b=self.import_();self.assertEqual(d['scope'],'SUITE');self.assertIsNone(d['testId'])
        with self.assertRaises(EvidenceError):read(b,d['runId'],'Review.test')
        self.assertIn('unavailable',hint(b,d['runId'],'task',d['snapshot'],sha(b''),[]))

    def test_zero_or_only_skipped_unavailable(self):
        self.fixture();self.m['execution'].update(actualTests=[],executed=0,discovered=1,skipped=1)
        d,_=self.import_();self.assertEqual(d['status'],'UNAVAILABLE');self.assertEqual(d['members'],[])

    def test_failed_test_is_diagnostic_not_passed(self):
        self.fixture();self.m['execution'].update(failed=1,exitCode=1);d,_=self.import_()
        self.assertEqual(d['outcome'],'FAILED');self.assertFalse(d['releaseGate'])

    def test_unclean_and_failed_collection(self):
        self.fixture();self.m['collection']['clean']=False;d,_=self.import_();self.assertEqual(d['status'],'MISMATCH')
        self.m['collection'].update(clean=True,status='FAILED',exitCode=1);d,_=self.import_();self.assertEqual(d['status'],'UNAVAILABLE')

    def test_duplicate_files_and_unknown_counters(self):
        self.fixture();report=load(self.run/'coverage.json');report['fileLists'].append(next(x for x in report['fileLists'] if x['filepath'].endswith('patch.cj')))
        self.m['reports'][0].update(self.record('coverage.json',encode_response(report)));d,_=self.import_();self.assertEqual(d['status'],'MISMATCH')
        parsed=jacoco.parse(b'<report><package name="demo"><class name="demo/Counter" sourcefilename="Counter.java"><method name="count" desc="(I)I"/></class></package></report>',{'demo/Counter.java':'demo/Counter.java'})
        self.assertEqual(parsed['methods']['demo/Counter#count(I)I']['hit'],'UNKNOWN')

    def test_full_path_only_no_basename_binding(self):
        self.fixture('JAVA');self.m['sourceMap']={'Counter.java':'demo/Counter.java'};d,_=self.import_()
        self.assertTrue(all(v['methodHit']=='UNKNOWN' and not v['hitLines'] for v in d['members']))

    def test_query_identity_final_utf8_limit_and_tamper(self):
        self.fixture();d,b=self.import_();_,wire=read(b,d['runId'],'Review.test')
        self.assertEqual(read(b,d['runId'],'Review.test',max_bytes=len(wire))[1],wire)
        for kwargs in [dict(max_bytes=len(wire)-1),dict(test_id='Other'),dict(test_sha='0'*64),dict(snapshot='old'),dict(member='other')]:
            with self.assertRaises(EvidenceError):read(b,d['runId'],**kwargs)
        with self.assertRaises(EvidenceError):read(b,'other-run')
        (b/'evidence.json').write_bytes(b'{}')
        with self.assertRaises(EvidenceError):read(b,d['runId'])

    def test_report_paths_cannot_escape(self):
        self.fixture();self.m['reports'][0]['path']='../outside';d,_=self.import_();self.assertEqual(d['status'],'MISMATCH')

    def test_disabled_does_no_io_or_tool_discovery(self):
        with patch('orchestrator.coverage_evidence.load',side_effect=AssertionError('config read')):
            self.assertEqual(collect('missing',self.root/'never-created')['status'],'DISABLED')
        self.assertFalse((self.root/'never-created').exists())

    def test_live_requires_external_execution_identity(self):
        self.fixture();self.m['provenance']='LIVE';d,_=self.import_()
        self.assertEqual(d['status'],'UNAVAILABLE');self.assertIn('LIVE_EXECUTION_IDENTITY_UNVERIFIED',d['gaps'])

    def test_jacoco_class_id_mismatch(self):
        reports=[(dict(tool='jacoco-classinfo'),b'class 0x0000000000000001 demo/Counter'),(dict(tool='jacoco-execinfo'),b'0000000000000002 1 of 2 demo/Counter')]
        with self.assertRaises(EvidenceError):jacoco.class_ids(reports)

    def test_live_execution_log_cannot_be_relabelled(self):
        from coverage_adapter.run_manifest import execution_identity
        log=b'TCS: Actual\n[ PASSED ] CASE: actualTest\nTOTAL: 1\nPASSED: 1, SKIPPED: 0, ERROR: 0\nFAILED: 0\n'
        execution=dict(format='CANGJIE_LOG',log=self.record('runtime.log',log),actualTests=['Other.wrong'],discovered=1,skipped=0,failed=0)
        with self.assertRaises(EvidenceError):execution_identity(self.run,execution)
        execution['actualTests']=['Actual.actualTest'];execution_identity(self.run,execution)

    def test_xml_entity_is_rejected(self):
        with self.assertRaises(EvidenceError):jacoco.parse(b'<!DOCTYPE report [<!ENTITY x "secret">]><report/>',{})

    def test_foreign_native_build_rejected(self):
        from coverage_adapter.run_manifest import native_unit
        m=dict(build=dict(originalRoot='D:/expected/build',artifacts=[dict(path='build/unit.gcno')]))
        raw=b'        -: 0:Graph:D:/other/build/unit.gcno\n        -: 0:Data:D:/other/build/unit.gcda\n'
        with self.assertRaises(EvidenceError):native_unit(raw,m,dict(unit='unit.gcno'))

    def test_same_file_wrong_java_task_is_not_single_test_evidence(self):
        self.fixture('JAVA')
        path=self.static/'facts.json';facts=load(path);facts['contract']=dict(tests=[dict(testId='reviewed-id',className='Review',name='actual')]);save(path,facts)
        index=load(self.static/'context-index.json');index['resources']['contract:task'].update(fileHash=sha(path.read_bytes()),testIds=['reviewed-id']);save(self.static/'context-index.json',index)
        d,_=self.import_();self.assertEqual(d['status'],'MISMATCH');self.assertIn('JAVA_TEST_TASK_MISMATCH',d['gaps'])

    def test_scoped_detail_query(self):
        self.fixture('JAVA');d,b=self.import_();mid='demo.Counter#count(I)I'
        detail,wire=read(b,d['runId'],member=mid,view='details')
        self.assertEqual(len(detail['details']),1);self.assertEqual(detail['details'][0]['method']['counters']['METHOD']['covered'],1)
        with self.assertRaises(EvidenceError):read(b,d['runId'],member=mid,view='details',max_bytes=len(wire)-1)

    def test_output_schema(self):
        try:from jsonschema import Draft202012Validator
        except ImportError:self.skipTest('jsonschema is an optional test dependency')
        self.fixture();doc,_=self.import_();validator=Draft202012Validator(load(Path(__file__).parents[1]/'coverage-evidence.schema.json'));validator.validate(doc)
        self.m['snapshot']='bad';doc,_=self.import_();validator.validate(doc)


if __name__=='__main__':unittest.main()
