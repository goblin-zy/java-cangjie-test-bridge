from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from binding_comparator import compare_target


class ConservativeBindingReview(unittest.TestCase):
    def test_inherited_name_alone_does_not_prove_identity(self):
        parser={'target_owner':'java.util.Properties','target_signature':'java.util.Properties.remove(java.lang.Object)'}
        compiler={'target':{'owner':'java.util.Hashtable','kind':'METHOD','name':'remove','parameters':['java.lang.Object']}}
        self.assertEqual('CONFLICT',compare_target(parser,compiler))

    def test_overload_or_additional_varargs_parameter_cannot_be_erased(self):
        parser={'target_owner':'p.A','target_signature':'p.A.create(java.lang.Object,java.lang.Object...)'}
        compiler={'target':{'owner':'p.A','kind':'METHOD','name':'create','parameters':['p.A','java.lang.Object','java.lang.Object[]']}}
        self.assertEqual('CONFLICT',compare_target(parser,compiler))


if __name__=='__main__':unittest.main()
