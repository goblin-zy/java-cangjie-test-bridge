"""Real archived-source integration controls, enabled with explicit external fixtures."""
import os,json,shutil,tempfile,unittest
from pathlib import Path
from cj_context import tool as t
from orchestrator.review_task import run
from orchestrator.compare_native import compare


class PreparationValidationTests(unittest.TestCase):
    def test_empty_or_duplicate_inputs_fail_without_publication(self):
        from orchestrator.prepare_java import prepare
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);(tmp/'project').mkdir();(tmp/'project/Test.java').write_bytes(b'class Test {}')
            for i,files in enumerate([[],['Test.java','Test.java']]):
                t.save(tmp/'request.json',dict(project='project',files=files))
                with self.assertRaisesRegex(ValueError,'EXPLICIT_UNIQUE'):prepare(tmp/'request.json',tmp/str(i))
                self.assertFalse((tmp/str(i)).exists())


@unittest.skipUnless(os.environ.get('JTCC_ARCH_SAMPLE'),'external Java fixture required')
class JavaBoundaryTests(unittest.TestCase):
    def test_bad_identity_digest_does_not_block_static(self):
        sample=Path(os.environ['JTCC_ARCH_SAMPLE']);request=t.load(sample/'requests/testDiff_Insert.on.json')
        for key in ('java','extraction','slotMap','skeleton','project','dynamicJava'):
            request[key]=str((sample/'requests'/request[key]).resolve())
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);off=dict(request);off.pop('dynamicJava');t.save(tmp/'off.json',off);run(tmp/'off.json',tmp/'off')
            for i,bad in enumerate([None,7,[],{},'not-a-sha256']):
                bundle=tmp/('bundle'+str(i));shutil.copytree(request['dynamicJava'],bundle)
                row=t.load(bundle/'lookup/run-manifest.json');row['execution']['identityReports'][0]['sha256']=bad;t.save(bundle/'lookup/run-manifest.json',row)
                manifest=t.load(bundle/'manifest.json');manifest['files']={p.relative_to(bundle).as_posix():t.sha(p.read_bytes()) for p in bundle.rglob('*') if p.is_file() and p.name!='manifest.json'};t.save(bundle/'manifest.json',manifest)
                current=dict(request,dynamicJava=str(bundle));fp=tmp/(str(i)+'.json');t.save(fp,current);output=tmp/str(i);result=run(fp,output)
                self.assertEqual(result['evidence']['status'],'UNAVAILABLE');self.assertEqual(result['evidence']['reason'],'INVALID_CAPTURED_SHA256')
                for name in ('skeleton','fragment'):
                    rel='inputs/'+name+'-agent-input.md';self.assertEqual((output/rel).read_bytes(),(tmp/'off'/rel).read_bytes())
                self.assertEqual(result['materials']['layers'],2)


@unittest.skipUnless(os.environ.get('JTCC_ARCH_NATIVE'),'external reviewed native fixture required')
class ReviewScopeTests(unittest.TestCase):
    def test_single_view_matches_full_and_retains_audit_type(self):
        root=Path(os.environ['JTCC_ARCH_NATIVE']);java=root.parent/'fresh-java-materials';native=root/'constant/native';review=root/'constant/review.json'
        full=compare(java,native,review);task_id=full['tests'][0]['java'];one=compare(java,native,review,task_id)
        self.assertEqual(one['tests'],[full['tests'][0]]);self.assertEqual(one['pairing'],t.load(review)['review']);self.assertEqual(one['scope']['reviewedTests'],len(full['tests']))
        with self.assertRaisesRegex(ValueError,'UNIQUE_REVIEWED'):compare(java,native,review,'missing')
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);r=t.load(review);r['tests']=r['tests'][:1];shutil.copy2(review.parent/'baseline-review.json',tmp/'baseline-review.json');t.save(tmp/'review.json',r)
            with self.assertRaisesRegex(ValueError,'FULL_UNIQUE'):compare(java,native,tmp/'review.json',task_id)

    def test_after_publishes_shared_material_entries(self):
        root=Path(os.environ['JTCC_ARCH_NATIVE']);review=t.load(root/'constant/review.json');task_id=review['tests'][0]['java']
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);t.save(tmp/'request.json',dict(mode='after',java=str(root.parent/'fresh-java-materials'),native=str(root/'constant/native'),review=str(root/'constant/review.json'),task=task_id))
            result=run(tmp/'request.json',tmp/'run');self.assertEqual(result['denominator']['tests'],1)
            self.assertEqual(result['materials']['tasks'],[task_id]);self.assertEqual(result['materials']['primary']['comparison'],['comparison.json']);self.assertEqual(result['result']['pairing'],'EXPERIMENTAL_REBIND')


@unittest.skipUnless(os.environ.get('JTCC_ARCH_FLOW'),'fresh source flow fixture required')
class HandoffQueryTests(unittest.TestCase):
    def test_changed_final_file_is_rejected(self):
        from orchestrator.handoff import verify_after
        flow=Path(os.environ['JTCC_ARCH_FLOW']);row=t.load(flow/'flow-result.json')['tasks'][0]
        with tempfile.TemporaryDirectory() as tmp:
            changed=Path(tmp)/'changed.cj';changed.write_bytes((flow/'native-project/test/translated_test.cj').read_bytes()+b'\n// changed')
            with self.assertRaisesRegex(ValueError,'HANDOFF_TRANSLATED_SOURCE_MISMATCH'):
                verify_after(flow/'fragment-inputs'/row['task'],flow.parent/'prepared/java',flow/'native/native',t.load(flow/'after-all/comparison.json'),changed)

    def test_queries_are_static_and_size_bounded(self):
        from orchestrator.lookup import query
        flow=Path(os.environ['JTCC_ARCH_FLOW']);row=t.load(flow/'flow-result.json')['tasks'][0]
        self.assertTrue(query(flow/'fragment-inputs'/row['task'],'JAVA'))
        self.assertTrue(query(flow/'native','CANGJIE'))
        with self.assertRaisesRegex(ValueError,'QUERY_TOO_LARGE'):query(flow/'native','CANGJIE',max_bytes=1)


if __name__=='__main__':unittest.main()
