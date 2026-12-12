"""Exact declaration identity and conservative proof gates over fresh javac facts."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
HOME=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HOME/'scripts'))
import jtcc as core
from jtcc_v03 import analyze
from compiler_evidence import analyze_snapshot
from agent_context.evidence_view import EvidenceView
from agent_context.source_link import locate
from agent_context.environment_proof import prove


class SourceLinksR03(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);project=cls.root/'project'
        main=project/'src/main/java/p';main.mkdir(parents=True);test=project/'src/test/java';test.mkdir(parents=True)
        (main/'Api.java').write_text('package p; public class Api { public static Integer f(Integer v){return v;} public static long f(long v){return v;} }',encoding='utf-8')
        (test/'Use.java').write_text('class Use { Integer check(){ return p.Api.f(Integer.valueOf(1)); } Integer again(){return check();} }',encoding='utf-8')
        analyze(project,cls.root/'analysis',release=8)
        analyze_snapshot(cls.root/'analysis',cls.root/'compiler')

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def setUp(self):
        self.view=EvidenceView(self.root/'compiler')
        self.caller=next(k for k,v in self.view.environments.items() if v['sourceSet']=='test')
        self.target=next(json.loads(r[0])['compilerTarget'] for r in self.view.db.execute('SELECT payload FROM merged_bindings') if (json.loads(r[0]).get('compilerTarget') or {}).get('elementKey')=='p.Api#f(Ljava/lang/Integer;)Ljava/lang/Integer;')
        self.match=locate(self.view,self.target,self.caller)

    def tearDown(self):self.view.close()

    def compared(self):
        base={'summary':{'status':'ATTRIBUTED','errors':0},'unbound':0,'references':['same'],'types':['same'],
            'referenceCount':1,'typeCount':1,'streamSha256':'frozen','jobSha256':'frozen'}
        return {'main':{**base,'environmentId':self.match['declarationEnvironmentId']},'test':{**base,'environmentId':self.caller},
            'manifest':{'watchedFiles':[self.match['sourceAnchor']['path']]},'originalAgreement':True}

    def test_exact_descriptor_selects_integer_overload(self):
        self.assertEqual(self.match['status'],'EXACT')
        self.assertEqual(self.match['declarationElementKey'],self.target['elementKey'])

    def test_wrong_descriptor_and_return_type_rejected(self):
        t=copy.deepcopy(self.target);t['elementKey']='p.Api#f(J)J'
        self.assertEqual(locate(self.view,t,self.caller)['reason'],'DECLARATION_DESCRIPTOR_CONFLICT')

    def test_source_hash_and_byte_anchor_cannot_be_approximated(self):
        t=copy.deepcopy(self.target);t['origin']['declaration']['sourceHash']='wrong'
        self.assertEqual(locate(self.view,t,self.caller)['status'],'MISSING')
        t=copy.deepcopy(self.target);t['origin']['declaration']['byteStart']+=1
        self.assertEqual(locate(self.view,t,self.caller)['reason'],'SOURCE_BYTE_ANCHOR_CONFLICT')

    def test_bounded_policy_never_claims_runtime_or_attaches_application(self):
        p=prove(self.view,self.match,self.caller,self.compared())
        self.assertEqual(p['verdict'],'PROVEN_BOUNDED_COMPATIBILITY')
        self.assertFalse(p['permitsRuntimeEquivalence'])
        self.assertEqual(p['applicationStatus'],'NOT_ATTACHED_R03_1_CHECKPOINT')

    def test_platform_change_rejected(self):
        self.view.environments[self.caller]['javaRelease']=11
        self.assertEqual(prove(self.view,self.match,self.caller,self.compared())['reason'],'ENV_PLATFORM_OR_MODULE_CONFLICT')

    def test_changed_or_unbound_comparison_not_promoted(self):
        c=self.compared();c['test']['references']=['different']
        self.assertEqual(prove(self.view,self.match,self.caller,c)['reason'],'ENV_BINDING_CONFLICT')
        c=self.compared();c['test']['unbound']=1
        self.assertEqual(prove(self.view,self.match,self.caller,c)['reason'],'ENV_ATTRIBUTION_INCOMPLETE')

    def test_non_visible_or_cross_module_rejected(self):
        self.view.environments[self.caller]['moduleId']='unrelated'
        self.assertEqual(locate(self.view,self.target,self.caller)['status'],'NOT_VISIBLE')

    def test_main_to_test_rejected_even_with_added_test_root(self):
        t=next(json.loads(r[0])['compilerTarget'] for r in self.view.db.execute('SELECT payload FROM merged_bindings') if (json.loads(r[0]).get('compilerTarget') or {}).get('elementKey')=='Use#check()Ljava/lang/Integer;')
        main=self.match['declarationEnvironmentId']
        self.view.environments[main]['sourceRoots'].append('src/test/java')
        self.assertEqual(locate(self.view,t,main)['status'],'NOT_VISIBLE')

    def test_missing_comparison_scope_not_promoted(self):
        c=self.compared();c['manifest']['watchedFiles']=[]
        self.assertEqual(prove(self.view,self.match,self.caller,c)['reason'],'COMPARISON_SCOPE_MISSING')


if __name__=='__main__':unittest.main()
