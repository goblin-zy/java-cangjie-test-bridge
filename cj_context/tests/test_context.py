"""SDK integration tests; expected source literals never come from the selector."""
import copy
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from cj_context import tool


ENTRY = 'public func bounded(d: Int64, limit: Int64): Int64 {\r\n\tif (d > limit) { return -1 }\r\n\treturn normalize(d)\r\n}'
HELPER = 'func normalize(d: Int64): Int64 {\n\tif (d < 0) { return normalize(-d) }\n\treturn d\n}'
OVERLOAD = 'public func bounded(d: String): String { return d }'
UNRELATED = 'public func unrelated(): Int64 { return 91 }'
MAIN = ('package fixture\r\n/* 中文 😀 */\t'+ENTRY+'\r\n'+OVERLOAD+'\r\n'+UNRELATED+'\r\n'
        'public func dispatch(): Int64 { return bounded(1, 2) }\r\n'
        'class Box {\r\n let state: Int64 = 2\r\n let title: String = "中文😀"\r\n init() {}\r\n'
        ' func check(d: Int64): Int64 { if (d < state) { throw Exception("low") }; return normalize(d) }\r\n}\r\n')


@unittest.skipUnless(Path(os.environ.get('CJ_CJC', 'E:/cangjie/bin/cjc.exe')).is_file(), 'NOT_RUN: Cangjie SDK required')
class ContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='cjctx-test-')
        cls.root = Path(cls.tmp.name)
        cls.project = cls.root/'输入/fixture'
        (cls.project/'src').mkdir(parents=True)
        (cls.project/'src/entry.cj').write_bytes(MAIN.encode())
        (cls.project/'src/helper.cj').write_bytes(('package fixture\n// ASCII and 中文 😀\n'+HELPER+'\n').encode())
        (cls.project/'cjpm.toml').write_text('[package]\nname = "fixture"\n')
        cls.index = cls.root/'输出/index'
        if getattr(cls,'REPLAY',False):
            shutil.copytree(Path(__file__).parent/'fixtures/index',cls.index)
        else:
            cls.result = tool.index(cls.project, cls.index, os.environ.get('CJ_CJC','E:/cangjie/bin/cjc.exe'))
        cls.doc = tool.load(cls.index/'index.json')
        def one(name, types=None):
            items=[m for m in cls.doc['members'].values() if m['name']==name and (types is None or [p['type'] for p in m['parameters']]==types)]
            assert len(items)==1, (name,items)
            return items[0]['id']
        cls.entry=one('bounded',['Int64','Int64']);cls.helper=one('normalize');cls.other=one('unrelated');cls.overload=one('bounded',['String'])
        cls.dispatch=one('dispatch');cls.check=one('check');cls.title=one('title')
        cls.expected={'task':'fixture-task','entry':cls.entry,'required':[cls.entry,cls.helper], 'forbidden':[cls.other,cls.overload], 'ranges':{},'mustContain':['d > limit','normalize(d)'], 'facts':[[cls.entry,'IfExpr','d > limit']], 'references':[[cls.entry,'normalize',cls.helper]],'gaps':['TYPE_AND_OVERLOAD_BINDING_UNPROVEN','RUNTIME_EFFECTS_NOT_PROVED']}
        for mid,rel,literal in [(cls.entry,'src/entry.cj',ENTRY),(cls.helper,'src/helper.cj',HELPER)]:
            raw=(cls.project/rel).read_bytes();a=raw.index(literal.encode());cls.expected['ranges'][mid]=[a,a+len(literal.encode())]
        cls.expected.update(mode='standalone',snapshot=cls.doc['snapshot'])
        tool.save(cls.root/'expected.json',cls.expected)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def setUp(self):
        self.case=tempfile.TemporaryDirectory(prefix='case-',dir=self.root)
        self.bundle=Path(self.case.name)/'bundle'
        tool.context(self.index,self.bundle,'fixture-task',self.entry)

    def tearDown(self): self.case.cleanup()

    def rehash(self):
        p=self.bundle/'material-manifest.json';m=tool.load(p)
        for rel in m:m[rel]=tool.sha((self.bundle/rel).read_bytes())
        tool.save(p,m)

    def test_exact_byte_ranges_unicode_tabs_crlf_lf(self):
        for mid,literal in [(self.entry,ENTRY),(self.helper,HELPER),(self.overload,OVERLOAD)]:
            self.assertEqual(tool.source(self.index,self.doc,mid),literal)
        self.assertNotIn('unrelated',tool.source(self.index,self.doc,self.entry))
        self.assertEqual(self.doc['profile'],'SDK1.2-UTF8_BYTE_COLUMN_1_BASED')

    def test_helpers_and_recursion_have_finite_task_scope(self):
        ctx=tool.load(self.bundle/'context-index.json')
        self.assertEqual(set(ctx['defaultMembers']),{self.entry,self.helper})
        self.assertEqual(set(ctx['allowedMembers']),{self.entry,self.helper})

    def test_unrelated_and_unreferenced_overload_are_not_default(self):
        text=(self.bundle/'primary/fragment.md').read_bytes().decode()
        self.assertNotIn(UNRELATED,text);self.assertNotIn(OVERLOAD,text)

    def test_no_unique_name_or_overload_is_promoted_to_binding(self):
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS_MEMBER'):tool.member(self.doc,'bounded')
        with self.assertRaisesRegex(ValueError,'EXACT_MEMBER_ID_REQUIRED'):tool.member(self.doc,'normalize')
        self.assertTrue(all(m['binding']=='SYNTAX_ONLY' for m in self.doc['members'].values()))

    def test_call_retains_both_overload_candidates(self):
        refs=self.doc['members'][self.dispatch]['references']
        call=next(r for r in refs if r['kind']=='call' and r['identifier']=='bounded')
        self.assertEqual(set(call['candidates']),{self.entry,self.overload})

    def test_original_parameter_and_header(self):
        m=self.doc['members'][self.entry]
        self.assertEqual(m['parameters'][0]['syntax'],'d: Int64,')
        self.assertEqual(m['originalHeader'],'public func bounded(d: Int64, limit: Int64): Int64 ')
        self.assertTrue(m['bodySpan']['start']>m['span']['start'])

    def test_conditions_returns_throw_and_field_are_queryable(self):
        m=self.doc['members'][self.check]
        self.assertTrue({'IfExpr','ReturnExpr','ThrowExpr'} <= {f['kind'] for f in m['facts']})
        self.assertTrue(any(r['identifier']=='state' and r['candidates'] for r in m['references']))
        facts=self.doc['members'][self.entry]['facts']
        self.assertIn('d > limit',[f['expression'] for f in facts if f['kind']=='IfExpr'])

    def test_member_facts_references_evidence_and_catalog(self):
        for view in ('source','declaration','facts','references','evidence'):
            self.assertTrue(tool.read(self.bundle,'fixture-task',mid=self.entry,view=view)['content'])
        catalog=tool.read(self.bundle,'fixture-task')['content']['members']
        self.assertEqual(len(catalog),2)
        self.assertNotIn('ast',catalog[0])

    def test_full_file_query_is_original_bytes(self):
        self.assertEqual(tool.read(self.bundle,'fixture-task',file='src/entry.cj')['content'].encode(),MAIN.encode())

    def test_independent_expected_passes(self):
        self.assertEqual(tool.verify(self.bundle,self.project,self.root/'expected.json')['status'],'PASS_BOUNDED_STATIC')

    def test_stale_snapshot_and_wrong_task_rejected(self):
        with self.assertRaisesRegex(ValueError,'STALE_SNAPSHOT'):tool.read(self.bundle,'fixture-task',snapshot='old')
        with self.assertRaisesRegex(ValueError,'OUT_OF_SCOPE_TASK'):tool.read(self.bundle,'different')

    def test_unrelated_member_file_escape_and_size_rejected(self):
        with self.assertRaisesRegex(ValueError,'OUT_OF_SCOPE_MEMBER'):tool.read(self.bundle,'fixture-task',mid=self.other)
        with self.assertRaisesRegex(ValueError,'OUT_OF_SCOPE_FILE'):tool.read(self.bundle,'fixture-task',file='../index.json')
        with self.assertRaisesRegex(ValueError,'QUERY_TOO_LARGE'):tool.read(self.bundle,'fixture-task',mid=self.entry,max_bytes=20)

    def test_tampered_source_rejected(self):
        (self.bundle/'lookup/index/source/src/entry.cj').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH'):tool.read(self.bundle,'fixture-task',mid=self.entry)

    def test_deleted_helper_after_rehash_rejected_independently(self):
        path=self.bundle/'context-index.json';ctx=tool.load(path)
        ctx['defaultMembers'].remove(self.helper);ctx['allowedMembers'].remove(self.helper);tool.save(path,ctx); self.rehash()
        # An attacker may recompute internal hashes; the reviewed expectation stays external.
        doc=tool.load(self.bundle/'lookup/index/index.json');doc['members'].pop(self.helper)
        doc['factsHash']=tool.sha(tool.json.dumps([doc['members'],doc['gaps']],sort_keys=True).encode())
        tool.save(self.bundle/'lookup/index/index.json',doc)
        with self.assertRaisesRegex(ValueError,'MISSING_DEFAULT_MEMBER'):tool.verify(self.bundle,self.project,self.root/'expected.json')

    def test_wrong_range_after_rehash_rejected_independently(self):
        p=self.bundle/'lookup/index/index.json';doc=tool.load(p)
        doc['members'][self.entry]['span']['end']-=1
        doc['factsHash']=tool.sha(tool.json.dumps([doc['members'],doc['gaps']],sort_keys=True).encode());tool.save(p,doc)
        with self.assertRaisesRegex(ValueError,'INDEPENDENT_RANGE_OR_PRIMARY_SOURCE'):tool.verify(self.bundle,self.project,self.root/'expected.json')

    def test_context_and_index_snapshot_must_agree(self):
        path=self.bundle/'context-index.json';ctx=tool.load(path);ctx['snapshot']='bad';tool.save(path,ctx); self.rehash()
        with self.assertRaisesRegex(ValueError,'CONTEXT_SNAPSHOT_MISMATCH'):tool.read(self.bundle,'fixture-task')

    def test_deleted_condition_fact_after_rehash_rejected(self):
        p=self.bundle/'lookup/index/index.json';doc=tool.load(p)
        doc['members'][self.entry]['facts']=[]
        doc['factsHash']=tool.sha(tool.json.dumps([doc['members'],doc['gaps']],sort_keys=True).encode());tool.save(p,doc)
        with self.assertRaisesRegex(ValueError,'MISSING_EXPECTED_FACT'):tool.verify(self.bundle,self.project,self.root/'expected.json')

    def test_deleted_unknown_rejected(self):
        p=self.bundle/'context-index.json';ctx=tool.load(p);ctx['gaps']=[];tool.save(p,ctx); self.rehash()
        with self.assertRaisesRegex(ValueError,'MISSING_EXPECTED_GAP'):tool.verify(self.bundle,self.project,self.root/'expected.json')

    def test_manual_mapping_snapshot_guard(self):
        mapping={'cangjieSnapshot':'old','cangjieMember':self.entry,'confirmation':'MANUAL_REVIEWED','parameterAdaptation':'no arguments'}
        with self.assertRaisesRegex(ValueError,'MAPPING_IDENTITY'):tool.context(self.index,Path(self.case.name)/'bad','x',self.entry,mapping)

    def test_mapped_context_requires_java_evidence(self):
        mapping={'cangjieSnapshot':self.doc['snapshot'],'cangjieMember':self.entry,'confirmation':'MANUAL_REVIEWED','parameterAdaptation':'no arguments'}
        with self.assertRaisesRegex(ValueError,'JAVA_BUNDLE_REQUIRED'):tool.context(self.index,Path(self.case.name)/'bad','x',self.entry,mapping)

    def test_field_initializer_and_empty_constructor_file_fallback(self):
        dest=Path(self.case.name)/'check';tool.context(self.index,dest,'check',self.check)
        ctx=tool.load(dest/'context-index.json')
        state=next(m for m in self.doc['members'].values() if m['name']=='state')
        self.assertIn(state['id'],ctx['defaultMembers'])
        self.assertIn('let state: Int64 = 2',(dest/'primary/fragment.md').read_bytes().decode())
        ctor=next(m for m in self.doc['members'].values() if m['name']=='init')
        # SDK 1.2 inserts a synthetic newline in an empty one-line body and shifts
        # its closing token. Refuse that range rather than "correcting" coordinates.
        self.assertIsNone(ctor['span'])
        ctor_bundle=Path(self.case.name)/'ctor';tool.context(self.index,ctor_bundle,'ctor',ctor['id'])
        self.assertEqual(tool.read(ctor_bundle,'ctor',file='src/entry.cj')['content'],MAIN)
        self.assertIn(MAIN,(ctor_bundle/'primary/fragment.md').read_bytes().decode())

    def test_string_endpoint_is_gap_and_full_file_available(self):
        self.assertIsNone(self.doc['members'][self.title]['span'])
        dest=Path(self.case.name)/'field';tool.context(self.index,dest,'field-task',self.title)
        self.assertIn(MAIN,(dest/'primary/fragment.md').read_bytes().decode())
        self.assertEqual(tool.read(dest,'field-task',file='src/entry.cj')['content'],MAIN)

    def test_project_configuration_is_in_snapshot(self):
        self.assertIn('cjpm.toml',self.doc['fingerprint']['config']['projectConfig'])


if __name__=='__main__':unittest.main()
