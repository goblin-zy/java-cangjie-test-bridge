from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
from projection_render import render_projection,compact
from projection_budget import select_optional_facts,measure_projection_tokens


class ProjectionBudget(unittest.TestCase):
    def model(self):return {'kind':'FILE','file':'A.java','source':'archive/A.java','status':'AVAILABLE','facts':{'symbol:abcdef111':{'kind':'SYMBOL','value':{'declaredSignature':'p.A<T>','type_parameters':['T']}}},'boundaries':[{'runtime':'UNKNOWN'}],'missingDependencies':[]}

    def test_t11_mandatory_facts_survive_zero_budget(self):
        model=self.model();selected,report=select_optional_facts(model,[],0)
        self.assertEqual(model['facts'],selected['facts']);self.assertEqual('MANDATORY_OVER_BUDGET',report['status'])

    def test_optional_selection_uses_real_delta_and_preserves_mandatory(self):
        model=self.model();required=measure_projection_tokens(model)['markdown'];candidates=[{'id':'small','gain':10,'value':{'value':'x'}},{'id':'large','gain':1,'value':{'value':'long '*500}}]
        selected,report=select_optional_facts(model,candidates,required+100)
        self.assertEqual(model['facts'],selected['facts']);self.assertIn('small',selected['optionalFacts']);self.assertNotIn('large',selected['optionalFacts']);self.assertLessEqual(report['actualTokens']['markdown'],required+100)

    def test_t16_render_and_real_text_measurement_are_deterministic(self):
        model=self.model();self.assertEqual(render_projection(model),render_projection(model))
        measured=measure_projection_tokens(model);self.assertEqual(core.tokens(compact(model)+'\n'),measured['json']);self.assertEqual(core.tokens(render_projection(model)),measured['markdown'])

    def test_short_display_ids_extend_on_collision_without_merging(self):
        model=self.model();model['facts']['symbol:abcdef222']={'kind':'SYMBOL','value':{'declaredSignature':'p.B'}}
        text=render_projection(model);self.assertIn('## symbol:abcdef1',text);self.assertIn('## symbol:abcdef2',text);self.assertIn('p.A<T>',text);self.assertIn('p.B',text)


if __name__=='__main__':unittest.main()
