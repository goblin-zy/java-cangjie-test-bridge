import copy,json,tempfile,unittest
from pathlib import Path
from r06.lookup import closure,register_facts,query61
from r06.context import save,hash_bytes

def document():
    return {'contract':{'tests':[{'testId':'one','retainedEventSet':['e1'],'sourceAnchorRef':'a1'},
                               {'testId':'two','retainedEventSet':['e2'],'sourceAnchorRef':'a2'}],
        'events':{'e1':{'testId':'one','eventId':'raw1','originValueId':'v1','sourceAnchorRef':'a1'},
                  'e2':{'testId':'two','eventId':'raw2','originValueId':'v2','sourceAnchorRef':'a2'}},
        'values':{'v1':{'testId':'one','valueId':'v1','origin':{'eventId':'raw1'}},'v2':{'testId':'two','valueId':'v2'}},'symbols':{},'referenceTokens':{}},
        'origins':{'tests':[],'values':{'v1':{'testId':'one','valueId':'v1'},'v2':{'testId':'two','valueId':'v2'}},'references':{}},
        'assertions':{'assertions':[],'uninterpretedCandidates':[]},'evidenceMap':{'entries':{'a1':{'id':'a1','anchor':{'span':{'start':1,'end':2}}},'a2':{'id':'a2'}}},
        'business':{'applications':[],'summaries':{}}}

class LookupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.doc=document();save(self.root/'lookup/facts.json',self.doc)
        self.index={'schemaVersion':'jtcc-r061-context-v1','snapshot':'snapshot','resources':{},'aliases':{},'fragments':[{'fragmentId':'f1'},{'fragmentId':'f2'}]}
        h=hash_bytes((self.root/'lookup/facts.json').read_bytes())
        register_facts(self.index,'lookup/facts.json',self.doc,{'f1':{'testIds':['one'],'candidates':[],'fileHash':h},'f2':{'testIds':['two'],'candidates':[],'fileHash':h}})
        save(self.root/'context-index.json',self.index)

    def test_complete_task_closure_matches_handwritten_oracle(self):
        c=query61(self.root,'contract:f1',fragment='f1')['content']
        self.assertEqual({'e1'},set(c['facts']['event']));self.assertEqual({'v1'},set(c['facts']['value']))
        self.assertEqual({'a1'},set(c['facts']['evidence']));self.assertEqual({'v1'},set(c['facts']['origin']))
        self.assertEqual(['one'],[t['testId'] for t in c['tests']])

    def test_evidence_query_is_small_and_standalone(self):
        q=query61(self.root,'a1',fragment='f1',kind='evidence')
        self.assertEqual('a1',q['content']['id']);self.assertLess(len(json.dumps(q)),1000)

    def test_wrong_task_rejected(self):
        with self.assertRaisesRegex(ValueError,'OUT_OF_SCOPE'):query61(self.root,'a1',fragment='f2')

    def test_raw_event_alias(self):
        self.assertEqual('raw1',query61(self.root,'raw1',fragment='f1',kind='event')['content']['eventId'])

    def test_ambiguous_value_and_origin_require_kind(self):
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):query61(self.root,'v1',fragment='f1')
        self.assertEqual('v1',query61(self.root,'v1',fragment='f1',kind='origin')['content']['valueId'])

    def test_snapshot_and_size_limits_explicit(self):
        with self.assertRaisesRegex(ValueError,'STALE'):query61(self.root,'a1',snapshot='old')
        with self.assertRaisesRegex(ValueError,'TOO_LARGE'):query61(self.root,'contract:f1',max_bytes=10)

    def test_missing_pointer_even_after_rehash_rejected(self):
        del self.doc['evidenceMap']['entries']['a1'];save(self.root/'lookup/facts.json',self.doc)
        for r in self.index['resources'].values():r['fileHash']=hash_bytes((self.root/'lookup/facts.json').read_bytes())
        save(self.root/'context-index.json',self.index)
        with self.assertRaisesRegex(ValueError,'MISSING_FACT_POINTER'):query61(self.root,'a1',fragment='f1')

    def test_cross_task_normative_link_is_rejected(self):
        self.doc['contract']['events']['e1']['originValueId']='v2'
        with self.assertRaisesRegex(ValueError,'CROSS_TASK'):closure(self.doc,{'one'})
