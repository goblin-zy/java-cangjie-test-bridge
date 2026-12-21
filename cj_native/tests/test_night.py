import os,subprocess,sys,tempfile,unittest,json
from pathlib import Path
from cj_context import tool as t
from cj_native.origins import Origins
from orchestrator.review_task import run


class NightTests(unittest.TestCase):
    @unittest.skipUnless(Path('E:/cangjie/bin/cjc.exe').exists(),'SDK required')
    def test_unique_method_generic_mismatch_stays_unknown(self):
        from cj_native.tool import generate,read
        with tempfile.TemporaryDirectory(prefix='native-type-') as root:
            root=Path(root);project=root/'project';(project/'src').mkdir(parents=True);(project/'test').mkdir()
            (project/'src/body.cj').write_text('package sample\nimport std.collection.*\nclass B { public static func f(a: ArrayList<String>): Int64 { return 1 } }')
            (project/'test/cases.cj').write_text('package sample\nimport std.collection.*\nimport std.unittest.testmacro.*\n@Test class Checks { @TestCase func check(): Unit { let bad=B.f(ArrayList<Int64>([1])); @Assert(bad,1) } }')
            generate(project,root/'out',['test/cases.cj'],'E:/cangjie/bin/cjc.exe');result,_=read(root/'out','check','A0',0)
            self.assertTrue(any(v['op']=='unknown' for v in result['origins'][0]['chain']))
    @unittest.skipUnless(Path('E:/cangjie/bin/cjc.exe').exists(),'SDK required')
    def test_same_file_same_method_different_class_identity(self):
        from cj_native.tool import generate,checked,task
        with tempfile.TemporaryDirectory(prefix='native-owner-') as root:
            root=Path(root);project=root/'project';(project/'src').mkdir(parents=True);(project/'test').mkdir()
            (project/'src/body.cj').write_text('package sample\nclass Body {}')
            (project/'test/cases.cj').write_text('import std.unittest.testmacro.*\n@Test class A { @TestCase func check(): Unit { @Assert(0,0) } }\n@Test class B { @TestCase func check(): Unit { @Assert(0,0) } }')
            generate(project,root/'out',['test/cases.cj'],'E:/cangjie/bin/cjc.exe');tests=checked(root/'out')['tests'];self.assertEqual(len(tests),2);self.assertNotEqual(tests[0]['id'],tests[1]['id']);self.assertEqual({t0['owner'] for t0 in tests},{'A','B'})
            with self.assertRaisesRegex(ValueError,'UNIQUE_NATIVE_TEST_ID'):task(root/'out','check')
    @unittest.skipUnless(Path('E:/cangjie/bin/cjc.exe').exists(),'SDK required')
    def test_field_shadow_and_explicit_this(self):
        from cj_native.tool import generate,task,read
        with tempfile.TemporaryDirectory(prefix='scope-native-') as root:
            root=Path(root);project=root/'project';(project/'src').mkdir(parents=True);(project/'test').mkdir()
            (project/'src/business.cj').write_text('package scope\nclass Box { init() {} }')
            code='import std.collection.*\nimport std.unittest.testmacro.*\n@Test\nclass Scope { var state=ArrayList<String>(["field"])\n@TestCase\nfunc check(): Unit { let state=ArrayList<String>(["local"]); @Assert(state.size,1); @Assert(this.state.size,1) } }'
            (project/'test/test.cj').write_text(code);generate(project,root/'out',['test/test.cj'],'E:/cangjie/bin/cjc.exe')
            a,_=read(root/'out','check','A0',0);b,_=read(root/'out','check','A1',0)
            self.assertEqual([v['literal'] for v in a['origins'][0]['chain'] if v['op']=='literal'],['local'])
            self.assertEqual([v['literal'] for v in b['origins'][0]['chain'] if v['op']=='literal'],['field'])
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
            root=Path(root);(root/'project/src').mkdir(parents=True);(root/'project/src/body.cj').write_text('package sample\nclass Body {}');(root/'project/test.cj').write_text('import std.unittest.testmacro.*\n@TestCase func test(): Unit {}')
            t.save(root/'request.json',dict(mode='native',project='project',tests=['test.cj'],cjc='absent'))
            with self.assertRaises(FileNotFoundError):run(root/'request.json',root/'out')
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
