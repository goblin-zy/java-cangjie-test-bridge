from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from semantic_fact_store import FactStore
from semantic_dependency_graph import build_dependency_graph,detect_dependency_cycles
from dependency_resolver import resolve_required_closure
from semantic_fact_index import SemanticFactIndex


class DependencyGraph(unittest.TestCase):
    def store(self,count=8):
        store=FactStore();store.files['file']={'path':'A.java','sourceSet':'test','source':'materials/source/A.java'};store.contexts['file']={}
        for i in range(count):
            sid='s'+str(i);store.add('symbol:'+sid,'SYMBOL','file',{'id':sid,'name':'f'+str(i),'file':'A.java','kind':'method','span':{'start':i*10,'end':i*10+9}}, {},sid)
            target='t'+str(i);next_index=(i+1)%count
            store.targets[target]={'id':target,'environmentId':'env','value':{'kind':'METHOD','name':'f'+str(next_index),'origin':{'declaration':{'file':'A.java','start':next_index*10,'end':next_index*10+9}}}}
            store.add('ref:r'+str(i),'REFERENCE','file',{'id':'r'+str(i),'kind':'method','targetId':target},{},sid)
        return store

    def test_t05_t06_cyclic_helpers_have_no_fixed_depth_cutoff(self):
        store=self.store();graph=build_dependency_graph(store);required,missing=resolve_required_closure(['symbol:s0'],graph,store)
        self.assertEqual(24,len(required));self.assertFalse(missing);self.assertEqual(1,len(detect_dependency_cycles(graph)))

    def test_file_structure_does_not_expand_all_method_bodies(self):
        store=self.store();graph=build_dependency_graph(store);required,_=resolve_required_closure(['symbol:s0'],graph,store,False)
        self.assertEqual(['symbol:s0'],required)

    def test_missing_test_body_graph_is_explicit(self):
        store=self.store();store.contexts={};graph=build_dependency_graph(store);_,missing=resolve_required_closure(['symbol:s0'],graph,store)
        self.assertEqual(8,len(missing));self.assertTrue(all(m['kind']=='HELPER_REFERENCE_GRAPH_UNAVAILABLE' for m in missing))

    def test_production_implementation_boundary_does_not_claim_runtime_effects(self):
        store=self.store();store.files['file']['sourceSet']='main';required,_=resolve_required_closure(['symbol:s0'],build_dependency_graph(store),store)
        self.assertEqual(['symbol:s0'],required)

    def test_class_locator_does_not_match_same_named_constructor(self):
        facts={}
        for name,kind,start,end in [('type','type',0,100),('ctor','constructor',10,30)]:
            facts[name]={'id':name,'kind':'SYMBOL','fileId':'file','owner':name,'value':{'file':'A.java','name':'A','kind':kind,'span':{'start':start,'end':end}}}
        index=SemanticFactIndex(facts,{})
        self.assertEqual('type',index.source_declaration({'value':{'kind':'CLASS','name':'A','origin':{'declaration':{'file':'A.java','start':0,'end':100}}}}))

    def test_local_variable_never_matches_nested_same_named_field(self):
        facts={'field':{'id':'field','kind':'SYMBOL','fileId':'file','owner':'field','value':{'file':'A.java','name':'x','kind':'field','span':{'start':20,'end':30}}}}
        self.assertIsNone(SemanticFactIndex(facts,{}).source_declaration({'value':{'kind':'LOCAL_VARIABLE','name':'x','origin':{'declaration':{'file':'A.java','start':0,'end':100}}}}))

    def test_field_initializer_type_is_not_shared_declaration_type(self):
        store=FactStore();store.files['file']={'path':'A.java','sourceSet':'test'};store.contexts['file']={}
        store.add('symbol:f','SYMBOL','file',{'id':'f','name':'f','file':'A.java','kind':'field','span':{'start':1,'end':30},'bodySpan':{'start':None,'end':None},'initializerSpan':{'start':10,'end':30}},{},'f')
        store.add('type:t','TYPE','file',{'id':'t','kind':'TYPE_USE','data':{'location':{'start':15,'end':20}}},{})
        graph=build_dependency_graph(store);edge=next(e for e in graph['edges'] if e['target']=='type:t')
        self.assertEqual('BODY_TYPE',edge['kind']);self.assertNotIn('type:t',resolve_required_closure(['symbol:f'],graph,store,False)[0])


if __name__=='__main__':unittest.main()
