import unittest
from r06.gaps import unified_gaps,reading_summary

class GapTests(unittest.TestCase):
    def test_semantic_unknown_is_not_empty_unavailable(self):
        tests=[{'testId':'t','coverageGaps':[{'code':'MAY_WRITE_BARRIER','eventId':'a'}],
                'discoveryBoundaries':[{'code':'RUNTIME_NOT_EXECUTED'}]}]
        gaps=unified_gaps({'gaps':[]},tests)
        self.assertEqual({'MAY_WRITE_BARRIER','RUNTIME_NOT_EXECUTED'},set(reading_summary(gaps)['unavailable']))

    def test_occurrences_and_scopes_are_not_collapsed_by_code(self):
        test={'testId':'t','coverageGaps':[{'code':'UNKNOWN','eventId':'a'},{'code':'UNKNOWN','eventId':'b'}]}
        self.assertEqual(2,len(unified_gaps({},[test])))
        self.assertEqual(4,len(unified_gaps({},[test,{**test,'testId':'another'}])))

    def test_required_source_and_unsupported_assertion(self):
        gaps=unified_gaps({'gaps':[{'code':'CONTEXT_NODE_LIMIT','resourceId':'Sx'}]},[{'testId':'t'}],
            [{'testId':'t','status':'UNSUPPORTED_SIGNATURE','signature':'assertThrows'},{'testId':'other','status':'unsupported'}])
        r=reading_summary(gaps);self.assertEqual(['Sx'],r['requiredQueries']);self.assertIn('UNSUPPORTED_SIGNATURE',r['unavailable'])
        self.assertEqual(2,len(gaps))

    def test_initialization_does_not_invent_fixture(self):
        gaps=unified_gaps({},[],initialization=[{'code':'CLASS_INITIALIZATION_NOT_EXECUTED','symbolId':'f'}])
        self.assertNotIn('FIXTURE_EFFECT_NOT_ANALYZED',reading_summary(gaps)['unavailable'])

    def test_deleted_occurrence_changes_independent_expected_set(self):
        expected=unified_gaps({},[{'testId':'t','coverageGaps':[{'code':'UNKNOWN','eventId':'one'},{'code':'UNKNOWN','eventId':'two'}]}])
        actual=expected[:-1]
        self.assertNotEqual({('t','one'),('t','two')},{(g['scope'],g['origin']['eventId']) for g in actual})
