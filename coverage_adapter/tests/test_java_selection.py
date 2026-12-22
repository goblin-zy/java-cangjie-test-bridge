import tempfile
import unittest
from pathlib import Path


class DeclarationTest(unittest.TestCase):
    def test_independent_unicode_overloads(self):
        from coverage_adapter.java_source import index, source
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);f=root/'model/Record.java';f.parent.mkdir()
            f.write_bytes(('package model; // 中文😀\r\npublic class Record<T> {\r\n'
                'static int unrelated=helper(); static int helper(){return 7;}\r\n'
                'public Record(){} public Record(T[] x){}\r\n'
                '@Override public boolean equals(Object x){return x==this;}\r\n'
                'public boolean equals(String x){return false;}\r\n'
                'public void fail(){throw new IllegalArgumentException();}\r\n'
                'public Runnable later(){return () -> fail();}\r\n}\r\n').encode())
            rows=index(root,['model/Record.java'],{})
            self.assertIn('model.Record#<init>([Ljava/lang/Object;)V',rows)
            eq=rows['model.Record#equals(Ljava/lang/Object;)Z']
            self.assertTrue(eq['overridesEquals'])
            self.assertFalse(rows['model.Record#equals(Ljava/lang/String;)Z']['overridesEquals'])
            self.assertTrue(source(root,eq).startswith('@Override'))
            self.assertIn('\r\n',f.read_bytes().decode())

    def test_selection_uses_renamed_types_and_excludes_overloads(self):
        from coverage_adapter.java_selection import promotions
        eq='other.Parcel#equals(Ljava/lang/Object;)Z'
        ctor='other.Action#<init>()V'
        rows={eq:{'overridesEquals':True},ctor:{},'other.Action#<init>(I)V':{},'other.Parcel#equals(Ljava/lang/String;)Z':{'overridesEquals':False},'other.Noise#<init>()V':{}}
        data={'source':b'package scenario; import other.*;', 'values':{
            'literal':{'kind':'CLASS_LITERAL','typeSyntax':'Action'},
            'actual':{'kind':'CALL_RESULT','bindingStatus':'TRUSTED','target':{'elementKey':'java.lang.Object#getClass()Ljava/lang/Class;'}},
            'expected':{'kind':'CONSTRUCTOR_RESULT','bindingStatus':'TRUSTED','target':{'binaryOwner':'other.Parcel'}}},
            'assertions':[{'assertionId':'type','kind':'OBJECT_EQUALS','expectedValueId':'literal','actualValueId':'actual','observation':'EXACT_RUNTIME_CLASS'},
                          {'assertionId':'object','kind':'OBJECT_EQUALS','expectedValueId':'expected'}]}
        self.assertEqual(set(promotions(data,rows,{eq:{},ctor:{},'other.Noise#<init>()V':{}})),{eq,ctor})
        self.assertEqual(set(promotions(data,rows,{eq:{},ctor:{},'other.Action#<init>(I)V':{}})),{eq})
        rows[eq]['overridesEquals']=False
        self.assertEqual(promotions(data,rows,{eq:{}}),{})
        data['assertions'][1]['kind']='REFERENCE_SAME'
        self.assertEqual(promotions(data,rows,{eq:{}}),{})

    def test_query_rejects_changed_snapshot(self):
        from orchestrator.java_member import query
        from cj_context import tool as t
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'lookup').mkdir()
            t.save(root/'lookup/selection.json',dict(task='a',snapshot='new',mapped={},unmapped=[]))
            t.save(root/'assembly-manifest.json',dict(task='b',javaSnapshot='new',selectionSha256=t.sha((root/'lookup/selection.json').read_bytes())))
            with self.assertRaisesRegex(ValueError,'TASK'):
                query(root,root,'member')


if __name__=='__main__':unittest.main()
