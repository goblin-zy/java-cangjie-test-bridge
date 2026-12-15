"""Real javac JPMS/decoded-source regressions, independent of context selection."""
import hashlib,json,os,subprocess,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BACKEND=ROOT/'tools/jtcc/prototypes/java-test-context-v2'
JDK=Path(os.environ.get('JAVA_HOME','C:/Program Files/Java/jdk-17'))/'bin'

class Compiler62Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jtcc-jpms-');cls.root=Path(cls.tmp.name)
        cls.classes=cls.root/'classes';cls.classes.mkdir()
        cls.cp=str(cls.classes)+os.pathsep+str(BACKEND/'vendor/java-libs/*')
        sources=[BACKEND/'tools/SymbolFacts.java',*sorted((BACKEND/'tools/compiler').glob('*.java'))]
        subprocess.run([str(JDK/'javac'),'-encoding','UTF-8','-cp',str(BACKEND/'vendor/java-libs/*'),'-d',str(cls.classes),*map(str,sources)],check=True,capture_output=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def analyze(self,name,broken=False,module=True):
        folder=self.root/name;folder.mkdir();rows=[]
        texts={'p/A.java':'package p;\r\n// astral: \U0001f600\r\npublic class A { int value=3; int helper(int x){return x+value;} String helper(String x){return x;} int run(){return helper(2);} '+('Missing missing;' if broken else '')+' }'}
        if module:texts['module-info.java']='module sample { exports p; }'
        for relative,text in texts.items():
            path=folder/relative;path.parent.mkdir(parents=True,exist_ok=True);raw=b'\xef\xbb\xbf'+text.encode();path.write_bytes(raw)
            rows.append(dict(file=str(path),relativePath=relative,rawHash=hashlib.sha256(raw).hexdigest(),decodedHash=hashlib.sha256(text.encode('utf-16-le')).hexdigest(),encoding='UTF-8',bomBytes=3))
        job=folder/'job.json';out=folder/'facts.jsonl';job.write_text(json.dumps(dict(sources=rows,sourceRoots=[str(folder)],emitFiles=list(texts),release=11,classpath=[])),encoding='utf-8')
        p=subprocess.run([str(JDK/'java'),'-cp',self.cp,'JavacBackend',str(job),str(out)],capture_output=True);self.assertEqual(p.returncode,0,p.stderr)
        records=[json.loads(line) for line in out.read_text(encoding='utf-8').splitlines()]
        return folder,records
    def test_module_attribution_and_overload_field_identity(self):
        folder,rows=self.analyze('module')
        summary=next(r['payload'] for r in rows if r['entity']=='summary');self.assertEqual(summary['status'],'ATTRIBUTED');self.assertEqual(summary['errors'],0)
        refs=[r['payload'] for r in rows if r['entity']=='reference']
        self.assertTrue(any('helper(I)' in (r.get('target') or {}).get('elementKey','') for r in refs))
        self.assertTrue(any('#value:' in (r.get('target') or {}).get('elementKey','') for r in refs))
        for r in refs:
            loc=r.get('location')
            if not loc:continue
            raw=(folder/loc['file']).read_bytes();text=raw[3:].decode('utf-8')
            self.assertEqual(raw[loc['byteStart']:loc['byteEnd']].decode(),text.encode('utf-16-le')[loc['start']*2:loc['end']*2].decode('utf-16-le'))
    def test_real_errors_not_suppressed(self):
        _,rows=self.analyze('broken',broken=True)
        summary=next(r['payload'] for r in rows if r['entity']=='summary');self.assertEqual(summary['status'],'ATTRIBUTED_WITH_ERRORS');self.assertGreater(summary['errors'],0)
    def test_non_module_unchanged(self):
        _,rows=self.analyze('plain',module=False)
        self.assertEqual(next(r['payload']['status'] for r in rows if r['entity']=='summary'),'ATTRIBUTED')
