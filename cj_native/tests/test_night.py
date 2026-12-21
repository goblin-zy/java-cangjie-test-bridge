import os,subprocess,sys,tempfile,unittest,json
from pathlib import Path
from cj_context import tool as t
from cj_native.origins import Origins
from orchestrator.review_task import run


class NightTests(unittest.TestCase):
    def test_invalid_argument_is_rejected_before_bundle_io(self):
        from cj_native.tool import read
        for argument in [-1,True,0.5]:
            with self.assertRaisesRegex(ValueError,'INVALID_ASSERTION_ARGUMENT'):read('absent','x','A0',argument)

    def test_empty_scope_is_rejected_before_compiler(self):
        from cj_native.tool import generate
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError,'EXPLICIT_UNIQUE'):generate(root,Path(root).parent/'unused-result',[], 'missing-cjc')

    def test_structured_failure_and_atomic_output(self):
        with tempfile.TemporaryDirectory(prefix='夜间 smoke ') as root:
            root=Path(root);request=root/'request.json';t.save(request,dict(mode='after',java='absent',native='absent',review='absent'))
            q=subprocess.run([sys.executable,'-m','orchestrator.review_task','--request',str(request),'--output',str(root/'out')],capture_output=True)
            self.assertEqual(q.returncode,2);self.assertEqual(json.loads(q.stdout)['status'],'BLOCKED');self.assertFalse((root/'out').exists())

    def test_no_sdk_fails_without_success_marker(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);t.save(root/'request.json',dict(mode='native',project='.',tests=['test.cj'],cjc='absent'))
            with self.assertRaises(Exception):run(root/'request.json',root/'out')
            self.assertFalse((root/'out/result.json').exists())

    def test_old_output_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);(root/'out').mkdir();t.save(root/'r.json',dict(mode='native'))
            with self.assertRaisesRegex(ValueError,'NEW_REVIEW_OUTPUT'):run(root/'r.json',root/'out')

    @unittest.skipUnless(os.environ.get('JTCC_NIGHT_SAMPLE'),'external frozen audit sample required')
    def test_supplied_seventeen_negatives(self):
        script=Path(os.environ['JTCC_NIGHT_KIT'])/'regress.py'
        q=subprocess.run([sys.executable,str(script),str(Path(__file__).parents[2]),os.environ['JTCC_NIGHT_SAMPLE']],capture_output=True)
        text=q.stdout.decode();self.assertEqual(q.returncode,0,text+q.stderr.decode());self.assertEqual(text.count('REJECT '),17);self.assertNotIn('CRASH',text);self.assertIn('UNEXPECTED 0',text)


if __name__=='__main__':unittest.main()
