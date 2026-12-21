"""SDK tests on explicitly derived fixtures; never label them the missing review sample."""
from pathlib import Path
import copy,os,shutil,tempfile,unittest
from cj_native import tool
from cj_context import tool as t
from cj_context.decoder import decode_dump,token_value

FIX=Path(__file__).parent/'fixtures'


class DumpTests(unittest.TestCase):
    def test_sdk_literal_newline_token(self):
        root=decode_dump('PMTOOL_CJ_AST_1_2\nProgram {\nToken {\nvalue: "\n\n"\nkind: NL\n}\n}')
        self.assertEqual(token_value(root.children[0]),'\n\n')


@unittest.skipUnless(Path(os.environ.get('CJ_CJC','E:/cangjie/bin/cjc.exe')).is_file(),'SDK1.2 required')
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='native-static-');cls.root=Path(cls.temp.name);cls.bundle=cls.root/'bundle'
        cls.expected=t.load(FIX/'expected.json')
        cls.result=tool.generate(FIX/'project',cls.bundle,cls.expected['files'],os.environ.get('CJ_CJC','E:/cangjie/bin/cjc.exe'))

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_discovery_and_independent_oracle(self):
        self.assertEqual((self.result['files'],self.result['tests'],self.result['assertions']),(4,7,22))
        self.assertEqual(tool.verify(self.bundle,FIX/'project',FIX/'expected.json')['status'],'PASS_NATIVE_INDEPENDENT_EXPECTED')

    def test_original_and_revised_object_chains(self):
        for aid,name in [('A2','getOriginal'),('A3','getRevised')]:
            result,_=tool.read(self.bundle,'testDiffUtilsDiff141',aid,0)
            doc=t.load(self.bundle/'lookup/index/index.json');calls=[doc['members'][v['member']]['name'] for v in result['origins'][0]['chain'] if 'member' in v]
            self.assertEqual(calls,['diff','getDeltas',name,'getLines'])

    def test_actual_on_right_and_same_body_different_member(self):
        _,one,_=tool.task(self.bundle,'cloneOne');_,two,_=tool.task(self.bundle,'cloneTwo');self.assertNotEqual(one['id'],two['id'])
        result,_=tool.read(self.bundle,'actualOnRight','A0')
        self.assertTrue(any(v['op']=='call' for v in result['origins'][1]['chain']))
        self.assertFalse(any(v['op']=='call' for v in result['origins'][0]['chain']))

    def test_same_class_names_are_file_scoped(self):
        index=tool.checked(self.bundle);same=[x for x in index['tests'] if x['owner']=='TestDiffUtilsB001']
        self.assertEqual(len(same),4);self.assertEqual(len({x['file'] for x in same}),4)

    def test_indices_zero_to_three(self):
        for n in range(4):
            r,_=tool.read(self.bundle,'testDiffUtilsDiff131','A'+str(2+3*n),0)
            self.assertEqual([v['indexValue'] for v in r['origins'][0]['chain'] if v['op']=='index'],[str(n)])

    def test_queries_are_scoped_and_size_is_final_utf8(self):
        _,wire=tool.read(self.bundle,'testDiffUtilsDiff141','A2');self.assertEqual(tool.read(self.bundle,'testDiffUtilsDiff141','A2',max_bytes=len(wire))[1],wire)
        with self.assertRaises(ValueError):tool.read(self.bundle,'testDiffUtilsDiff141','A2',max_bytes=len(wire)-1)
        with self.assertRaises(ValueError):tool.read(self.bundle,'testDiffUtilsDiff141','A20')

    def test_necessary_source_deleted_after_rehash_is_detected(self):
        copy_root=self.root/'mutation';shutil.copytree(self.bundle,copy_root)
        _,test,facts=tool.task(copy_root,'testDiffUtilsDiff141');removed=facts['calls'][0]['member'];facts['requiredMembers'].remove(removed)
        t.save(copy_root/test['facts'],facts);tool.seal(copy_root)
        with self.assertRaisesRegex(ValueError,'NATIVE_CALLED_SOURCE_REMOVED'):tool.verify(copy_root,FIX/'project',FIX/'expected.json')

    def test_no_java_or_dynamic_inputs_in_profile(self):
        index=tool.checked(self.bundle);self.assertFalse(index['javaInputs']);self.assertEqual(index['coverage'],'DISABLED')
        self.assertFalse(any('registry' in p.name or p.suffix=='.java' for p in self.bundle.rglob('*')))


if __name__=='__main__':unittest.main()
