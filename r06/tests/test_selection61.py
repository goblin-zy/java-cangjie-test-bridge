import unittest
from types import SimpleNamespace
from r06.selection import Syntax

class UnknownPositionTests(unittest.TestCase):
    def syntax(self,node):
        project=SimpleNamespace(symbols={'method':{'file_id':'f','detail':{'start':0,'end':100,'nodeId':'method-node'}}})
        s=Syntax(project);s.files['f']={'synthetic':node};return s
    def test_positionless_synthetic_nonwrite_does_not_crash(self):
        s=self.syntax({'kind':'NameExpr','location':{'start':None},'expression':{}})
        self.assertFalse(s.parameter_writes('method'))
    def test_positionless_write_blocks_safe_excerpt(self):
        s=self.syntax({'kind':'AssignExpr','location':{'start':None},'expression':{}})
        self.assertTrue(s.parameter_writes('method'))
    def test_positionless_parameter_cannot_be_used_as_identity_proof(self):
        s=self.syntax({'kind':'Parameter','parentId':'method-node','location':{'start':None}})
        self.assertEqual([],s.params('method'))
