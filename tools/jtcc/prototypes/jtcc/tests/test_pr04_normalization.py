import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from semantic_fact_normalizer import intern_target,normalize_reference,restore_reference,normalize_contract,restore_contract


class Normalization(unittest.TestCase):
    def reference(self,identifier='r1',target=None):
        target=target or {'elementKey':'p.A#f()','declaredSignature':'p.A.f()','owner':'p.A','parameters':[],'type':'java.lang.String','origin':{'kind':'SOURCE','declaration':{'file':'A.java','start':0,'end':30}}}
        return {'id':identifier,'sourceAnchor':'anchor-'+identifier,'sourceSymbolId':'owner','span':{'start':1,'end':2},'byteSpan':{'start':1,'end':2},'kind':'method','name':'f',
                'status':'AGREED','trusted':True,'role':'METHOD_CALL','target':target,'inferredType':'java.lang.String','cause':'BOUND',
                'parserObservation':{'targetOwner':'p.A','targetSignature':'p.A.f()'},'bindingEvidence':{'compilerTarget':target,'status':'AGREED','trusted':True,'reason':'TARGET_SAME'}}

    def test_t01_same_target_keeps_both_occurrences(self):
        targets={};a=normalize_reference(self.reference('r1'),'env',targets);b=normalize_reference(self.reference('r2'),'env',targets)
        self.assertEqual(a['targetId'],b['targetId']);self.assertNotEqual(a['id'],b['id']);self.assertNotEqual(a['sourceAnchor'],b['sourceAnchor']);self.assertEqual(1,len(targets))

    def test_t02_overloads_and_environments_never_merge(self):
        targets={};raw=self.reference()['target'];other={**raw,'parameters':['int'],'elementKey':'p.A#f(I)'}
        ids={intern_target(raw,'e1',targets),intern_target(raw,'e2',targets),intern_target(other,'e1',targets)}
        self.assertEqual(3,len(ids))

    def test_t03_generic_instantiation_and_inferred_type_remain(self):
        targets={};a=self.reference();b=copy.deepcopy(a);b.update(id='r2',inferredType='java.lang.Integer')
        na=normalize_reference(a,'env',targets);nb=normalize_reference(b,'env',targets)
        self.assertEqual(na['targetId'],nb['targetId']);self.assertNotEqual(na['inferredType'],nb['inferredType'])
        changed=copy.deepcopy(a['target']);changed['type']='List<Integer>'
        self.assertNotEqual(intern_target(changed,'env',targets),na['targetId'])

    def test_t09_t10_unknown_and_conflict_sides_roundtrip(self):
        for status,trusted in [('CONFLICT',False),('COMPARISON_UNKNOWN',False),('SOLVER_ONLY',False)]:
            targets={};raw=self.reference();raw.update(status=status,trusted=trusted);raw['bindingEvidence'].update(status=status,trusted=trusted)
            normalized=normalize_reference(raw,'env',targets,['evidence-2','evidence-1'])
            self.assertEqual(raw,restore_reference(normalized,targets));self.assertFalse(normalized['trusted']);self.assertEqual(['evidence-1','evidence-2'],normalized['evidenceIds'])

    def test_null_absent_and_solver_fallback_targets_roundtrip(self):
        for binding in [None,{}, {'compilerTarget':None},{'compilerTarget':{}}]:
            raw=self.reference();raw['bindingEvidence']=binding
            if binding and binding.get('compilerTarget')=={}:raw['target']={}
            targets={};value=normalize_reference(raw,'env',targets)
            self.assertEqual(raw,restore_reference(value,targets))

    def test_contract_reference_overlay_restores_all_original_fields(self):
        reference=self.reference();target=reference['target']
        row={'referenceId':'r1','sourceAnchor':reference['sourceAnchor'],'status':'AGREED','trusted':True,'role':reference['role'],'elementKey':target['elementKey'],
             'declaredSignature':target['declaredSignature'],'inferredType':reference['inferredType'],'origin':target['origin'],'category':'ASSERTION','relation':'DIRECT'}
        raw={'testSymbolId':'s','references':[row],'calls':[row],'typeEdges':[],'gaps':[{'kind':'UNKNOWN_DYNAMIC_EFFECT'}]}
        value=normalize_contract(raw,{'r1':reference},[])
        self.assertNotIn('origin',value['references'][0]);self.assertEqual(['r1'],value['calls']);self.assertEqual(raw,restore_contract(value,{'r1':reference},{}))

    def test_contract_overlay_keeps_changed_uncertainty_and_missing_fields(self):
        reference=self.reference();raw={'references':[{'referenceId':'r1','trusted':False,'category':'ASSERTION'}],'calls':[],'typeEdges':[]}
        value=normalize_contract(raw,{'r1':reference},[]);self.assertFalse(value['references'][0]['trusted'])
        self.assertEqual(raw,restore_contract(value,{'r1':reference},{}))

    def test_external_contract_row_and_duplicate_type_evidence_stay_standalone(self):
        raw={'references':[{'referenceId':'outside','status':'CONFLICT'}],'calls':[{'referenceId':'outside','status':'CONFLICT'}],'typeEdges':[{'status':'UNKNOWN'}]}
        edges=[{'id':'a','data':{'status':'UNKNOWN'}},{'id':'b','data':{'status':'UNKNOWN'}}]
        normalized=normalize_contract(raw,{},edges)
        self.assertIn('standalone',normalized['references'][0]);self.assertIn('standalone',normalized['typeEdges'][0])
        self.assertEqual(raw,restore_contract(normalized,{},{}))


if __name__=='__main__':unittest.main()
