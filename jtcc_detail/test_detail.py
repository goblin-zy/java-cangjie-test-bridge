"""Independent fixed source expectations and resealed deletion/reference negatives."""
import json,os,random,shutil,subprocess,sys,tempfile,unittest,jsonschema
from pathlib import Path
from .core import load,save,sha
from .export import export
from .reader import catalog,read


@unittest.skipUnless(os.environ.get('JTCC_DETAIL_SAMPLE'),'frozen source fixture required')
class DetailGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);sample=Path(os.environ['JTCC_DETAIL_SAMPLE'])
        for language,native in [('JAVA',sample/'prepared/java'),('CANGJIE',sample/'flow-final/native/native')]:export(language,native,cls.root/language)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def reseal(self,root):save(root/'manifest.json',dict(schema='jtcc-detail-manifest-v1',files={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob('*') if p.is_file() and p.name!='manifest.json'}))
    def test_golden_five_twenty_positions_and_semantic_direction(self):
        expected={'testDiff_Insert':5,'testDiff_Delete':5,'testDiff_Change':5,'testDiff_EmptyList':2,'testDiff_EmptyListWithNonEmpty':3}
        for language in ['JAVA','CANGJIE']:
            root=self.root/language;index=catalog(root);self.assertEqual({x['name'] for x in index['tasks']},set(expected));total=0;exact=0;equals=0
            for task in index['tasks']:
                d=read(root,task['task'],'contract');self.assertEqual(len(d['assertions']),expected[task['name']]);total+=len(d['assertions'])
                for a in d['assertions']:
                    span=next(x for x in d['spans'] if x['id']==a['location']);source=next(x for x in d['sources'] if x['id']==span['source']);text=(root/source['storage']).read_bytes()[span['start']:span['end']].decode(source['encoding']);self.assertIn('Assert' if language=='CANGJIE' else 'assert',text)
                    self.assertTrue(a['parameters']);self.assertTrue(a['evidence'])
                    if a['exactness']=='EXACT_RUNTIME_CLASS':exact+=1;self.assertEqual(language,'JAVA');self.assertTrue(a['targetType'])
                    if a['observation']=='EXPLICIT_EQUALS_RESULT':equals+=1;self.assertTrue(a['receiver']);self.assertEqual(len(a['arguments']),1);self.assertEqual(a['direction'],'EXPLICIT_RECEIVER_TO_ARGUMENT')
            self.assertEqual(total,20);self.assertEqual(exact,4 if language=='JAVA' else 0);self.assertEqual(equals,6 if language=='CANGJIE' else 0)
    def test_resealed_field_reference_hash_and_duplicate_rejected(self):
        for mutation in ['field','cross','source','duplicate']:
            dst=self.root/mutation;shutil.copytree(self.root/'JAVA',dst);index=load(dst/'index.json');path=dst/index['tasks'][0]['path'];doc=load(path)
            if mutation=='field':del doc['assertions'][0]['parameters'];save(path,doc)
            if mutation=='cross':
                other=load(dst/index['tasks'][1]['path']);doc['assertions'][0]['parameters'][0]['value']=other['values'][0]['id'];save(path,doc)
            if mutation=='source':(dst/doc['sources'][0]['storage']).write_bytes(b'changed')
            if mutation=='duplicate':index['tasks'].append(index['tasks'][0]);save(dst/'index.json',index)
            self.reseal(dst)
            with self.assertRaises((ValueError,jsonschema.ValidationError)):catalog(dst)
    def test_order_independence_and_hidden_native_reader(self):
        isolated=self.root/'isolated';isolated.mkdir();shutil.copytree(Path(__file__).parent,isolated/'jtcc_detail',ignore=shutil.ignore_patterns('__pycache__'))
        for language in ['JAVA','CANGJIE']:
            root=self.root/language;index=load(root/'index.json');random.Random(42).shuffle(index['tasks']);save(root/'index.json',index);self.reseal(root)
            for item in index['tasks']:self.assertEqual(read(root,item['task'])['task']['name'],item['name'])
            env=dict(os.environ);env.pop('PYTHONPATH',None)
            p=subprocess.run([sys.executable,'-m','jtcc_detail','read','--bundle',str(root),'--task',index['tasks'][0]['task'],'--view','assertions'],cwd=isolated,env=env,capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr);self.assertTrue(json.loads(p.stdout)['items'])
    def test_static_export_is_byte_identical(self):
        sample=Path(os.environ['JTCC_DETAIL_SAMPLE'])
        for lang,native in [('JAVA',sample/'prepared/java'),('CANGJIE',sample/'flow-final/native/native')]:
            a=self.root/(lang+'-off');b=self.root/(lang+'-on');export(lang,native,a);export(lang,native,b)
            self.assertEqual(load(a/'manifest.json'),load(b/'manifest.json'))

if __name__=='__main__':unittest.main()
