import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jtcc', ROOT / 'scripts/jtcc.py')
j = importlib.util.module_from_spec(spec)
spec.loader.exec_module(j)


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='jtcc-test-')
        cls.root = Path(cls.temp.name)
        cls.source = cls.root / 'source'
        fixtures = {
            'src/test/java/org/junit/jupiter/api/Test.java': 'package org.junit.jupiter.api; public @interface Test {}',
            'src/test/java/org/junit/jupiter/api/BeforeEach.java': 'package org.junit.jupiter.api; public @interface BeforeEach {}',
            'src/test/java/p/SampleTest.java': '''package p;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
class Base { int value; @BeforeEach void setup() { value=5; } }
class SampleTest extends Base {
  String unicode="😀"; int a=1,b=2;
  static { int x=1; } { int y=2; }
  SampleTest(){ super(); }
  SampleTest(int n){ this(); value=n; }
  int helper(int n) { return value+n; }
  int helper(String s) { return s.length(); }
  @Test void add(){ Runnable r=()->{ helper(0); }; assert helper(0)==5; }
  @Test void divide(){ Object o=new Object(){ int hidden(){ return 7; } }; assert value!=0; }
  abstract static class Empty { abstract void noBody(); }
}
enum Pred { A { boolean test(int n){return true;} }, B { boolean test(int n){return false;} }; abstract boolean test(int n); }
'''
        }
        for name, value in fixtures.items():
            file = cls.source / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(value.replace('\n', '\r\n').encode('utf-8'))
        cls.out = cls.root / 'snapshot'
        cls.analysis = j.analyze(cls.source, cls.out)
        cls.context = j.contexts(cls.out)
        cls.fragments = j.read(cls.out / 'index/fragments.json')
        cls.fileid = next(f['fileId'] for f in cls.fragments if f['file'].endswith('SampleTest.java'))
        cls.skel = cls.root / 'skeleton'
        j.skeleton_handoff(cls.out, cls.fileid, cls.skel)
        task = j.read(cls.skel / 'task.json')
        cls.result = {'snapshot': task['snapshot'], 'targetCode': '\n'.join('/* FRAGMENT_BEGIN:T' + str(i) + ' */' for i, _ in enumerate(task['fragmentIds'])),
                      'slots': [{'fragmentId': fid, 'slotId': 'T'+str(i), 'targetSignature': 'func fixture' + str(i) + '(): Unit'} for i, fid in enumerate(task['fragmentIds'])], 'mappings': [], 'unresolved': ['Fixture response only, not a real Cangjie translation']}
        j.write(cls.root / 'response.json', cls.result)
        j.accept(cls.out, cls.skel / 'task.json', cls.root / 'response.json')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_ast_roundtrip_unicode_crlf_and_no_overlap(self):
        self.assertEqual(self.context['roundtrip'], 'PASS')
        rows = [f for f in self.fragments if f['fileId'] == self.fileid]
        spans = sorted((f['span']['start'], f['span']['end']) for f in rows)
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])))
        self.assertFalse(any('hidden' in f['symbolId'] or 'noBody' in f['symbolId'] for f in rows))
        self.assertEqual(2, sum(f['kind'] == 'CONSTRUCTOR_BODY' for f in rows))

    def test_mapping_version_and_missing_slots_rejected(self):
        with self.assertRaises(ValueError): j.mapping(self.out, 99)
        bad = dict(self.result, slots=[])
        j.write(self.root / 'bad.json', bad)
        with self.assertRaises(ValueError): j.accept(self.out, self.skel/'task.json', self.root/'bad.json')

    def test_packet_determinism_budget_and_query(self):
        fid = next(f['id'] for f in self.fragments if 'add()' in f['symbolId'])
        first = j.handoff(self.out, fid, self.root/'handoff1', budget=1)
        second = j.handoff(self.out, fid, self.root/'handoff2', budget=100000)
        self.assertEqual('BUDGET_OVERFLOW', first['status'])
        self.assertEqual(first['packetHash'], second['packetHash'])
        packet = (self.root/'handoff2/fragment.ctx.md').read_text(encoding='utf-8')
        self.assertIn('setup', packet)
        self.assertNotIn('Object o=new Object()', packet)
        symbol = next(f['symbolId'] for f in self.fragments if f['id'] == fid)
        self.assertIn('add', j.query(self.out, symbol, 'signature')['content'])
        with self.assertRaises(ValueError): j.query(self.out, symbol, 'slice')

    def test_no_automatic_confirmation(self):
        result = dict(self.result, mappings=[{'sourceSymbolId': 'p:x', 'targetQualifiedName': 'x', 'targetSignature': 'x()', 'status': 'CONFIRMED', 'version': 1, 'evidence': ['agent generated']}])
        j.write(self.root/'confirmed.json', result)
        with self.assertRaises(ValueError): j.accept(self.out, self.skel/'task.json', self.root/'confirmed.json')

    def test_multi_module_blocked_and_input_unchanged(self):
        multi = self.root/'multi'
        (multi/'child').mkdir(parents=True, exist_ok=True)
        (multi/'pom.xml').write_text('<project/>')
        (multi/'child/pom.xml').write_text('<project/>')
        with self.assertRaises(ValueError): j.analyze(multi, self.root/'blocked')
        self.assertTrue((self.root/'blocked-blocked.json').exists())
        self.assertEqual(j.load_project(self.source)['source_hashes'], j.read(self.out/'project.json')['source_hashes'])

    def test_failure_evidence_retained(self):
        with self.assertRaises(ValueError):
            with j.staging_directory(self.root) as folder:
                j.write(folder/'parser-log.json', {'message': 'test failure evidence'})
                raise RuntimeError('deliberate test failure')
        self.assertEqual('RuntimeError', j.read(folder/'FAILED.json')['type'])
        self.assertTrue((folder/'parser-log.json').exists())

    def test_self_parent_is_unknown_and_does_not_loop(self):
        from internal_analysis import build_internal_analysis
        raw = {'member_start': 0, 'member_kind': 'field', 'ast_kind': 'ConditionalExpr', 'start': 5, 'end': 10,
               'parent_span': [5, 10], 'node_kind': 'container', 'role_in_parent': 'NESTED_SYNTAX', 'deferred': False, 'try_with_resources': False}
        members = {'m': {'file': 'X.java', 'start': 0, 'kind': 'field', 'roles': []}}
        result = build_internal_analysis({'files': [{'file': 'X.java', 'body_nodes': [raw]}]}, {}, {}, members, {})
        self.assertEqual('SELF_PARENT_RANGE', result['structure_issues'][0]['kind'])
        node = next(iter(result['nodes'].values()))
        self.assertIsNone(node['parent_key'])
        self.assertEqual('UNKNOWN_SELF_PARENT', node['parent_resolution'])

    def test_surrogate_metadata_can_be_serialized(self):
        j.write(self.root/'surrogate.json', {'value': '\ud800'})
        self.assertEqual('\ud800', j.read(self.root/'surrogate.json')['value'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
