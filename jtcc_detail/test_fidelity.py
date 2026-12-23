"""Consumer-side regression tests. Run with JTCC_DETAIL_SAMPLE pointing to 34102e9 实际样例."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from .core import load, save, sha
from .export import export
from .reader import catalog, read


@unittest.skipUnless(os.environ.get("JTCC_DETAIL_SAMPLE"), "supply the reference sample")
class FidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.sample = Path(os.environ["JTCC_DETAIL_SAMPLE"])
        cls.root = Path(cls.tmp.name)
        cls.java = cls.root / "java"
        cls.native = cls.sample / "prepared/java"
        idx = export("JAVA", cls.native, cls.java)
        cls.entry = next(x for x in idx["tasks"] if x["name"] == "testDiff_Insert")
        cls.doc = load(cls.java / cls.entry["path"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_junit_order_and_roles(self):
        params = self.doc["assertions"][1]["parameters"]
        self.assertEqual([(p["position"],p["role"]) for p in params], [(0,"expected"),(1,"actual")])
        spans = {p["id"]:p for p in self.doc["spans"]}
        values = {p["id"]:p for p in self.doc["values"]}
        sources = {p["id"]:p for p in self.doc["sources"]}
        for a in self.doc["assertions"][1:]:
            starts = [spans[values[p["value"]]["location"]]["start"] for p in a["parameters"]]
            self.assertLess(starts[0],starts[1])
        s = spans[values[params[0]["value"]]["location"]]
        self.assertEqual((self.java/sources[s["source"]]["storage"]).read_bytes()[s["start"]:s["end"]], b"1")

    def test_changed_business_source_is_not_republished(self):
        root = self.root / "mutated"
        shutil.copytree(self.native, root)
        f = root/"lookup/source/src/main/java/difflib/DiffUtils.java"
        f.write_bytes(f.read_bytes()+b"\n// stale file\n")
        output = self.root/"bad-output"
        with self.assertRaises(ValueError):
            export("JAVA",root,output)
        self.assertFalse(output.exists())

    def test_unsealed_business_source_is_not_republished(self):
        root = self.root / "unsealed"
        shutil.copytree(self.native, root)
        manifest = load(root / "manifest.json")
        del manifest["artifacts"]["lookup/source/src/main/java/difflib/DiffUtils.java"]
        save(root / "manifest.json", manifest)
        output = self.root / "unsealed-output"
        with self.assertRaisesRegex(ValueError, "DETAIL_NATIVE_SOURCE_SET"):
            export("JAVA", root, output)
        self.assertFalse(output.exists())

    def test_reversed_and_renumbered_arguments_require_reexport(self):
        root = self.root / "reversed"
        shutil.copytree(self.java, root)
        path = root / self.entry["path"]
        doc = load(path)
        params = doc["assertions"][1]["parameters"]
        params.reverse()
        for i, param in enumerate(params):
            param["position"] = i
        save(path, doc)
        manifest = load(root / "manifest.json")
        manifest["files"][self.entry["path"]] = sha(path.read_bytes())
        save(root / "manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "SOURCE_ORDER_REEXPORT_REQUIRED"):
            catalog(root)

    def test_selectors_never_ignored(self):
        for q in [dict(view="values"),dict(task=self.entry["task"],view="summary",node="missing"),
                  dict(task=self.entry["task"],view="contract",node="missing"),dict(view="not-a-view")]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                read(self.java,**q)

    def test_index_and_reference_integrity(self):
        for key in ("name","orphan","unused","position","source_path","task_span"):
            with self.subTest(key=key):
                root = self.root/key
                shutil.copytree(self.java,root)
                i = load(root/"index.json")
                p = root/self.entry["path"]
                doc = load(p)
                if key=="name":i["tasks"][0]["name"]="wrongName"
                if key=="orphan":i["tasks"].pop()
                if key=="unused":(root/"source/unused.bin").write_bytes(b"unused")
                if key=="position":doc["assertions"][1]["parameters"][1]["position"]=0
                if key=="source_path":doc["sources"][0]["path"]="other.java"
                if key=="task_span":
                    old = doc["task"]["location"]
                    new = "foreign:span:123"
                    for s in doc["spans"]:
                        if s["id"]==old:s["id"]=new
                    doc["task"]["location"]=new
                    for e in doc["evidence"]:
                        if e["location"]==old:e["location"]=new
                    for g in doc["gaps"]:
                        g["affects"]=[new if a==old else a for a in g["affects"]]
                save(root/"index.json",i)
                save(p,doc)
                save(root/"manifest.json",dict(schema="jtcc-detail-manifest-v1",
                     files={x.relative_to(root).as_posix():sha(x.read_bytes()) for x in root.rglob("*")
                            if x.is_file() and x.name!="manifest.json"}))
                with self.assertRaises(ValueError):
                    catalog(root)

    def test_one_observation(self):
        a = self.doc["assertions"][1]
        got=read(self.java,self.entry["task"],"observation",a["id"],max_bytes=4500)
        self.assertEqual(got["expression"], "assertEquals(1, patch.getDeltas().size())")
        self.assertEqual(got["assertion"]["id"],a["id"])
        self.assertEqual([p["expression"] for p in got["parameters"]],["1","patch.getDeltas().size()"])
        for node in [None,"missing"]:
            with self.assertRaises(ValueError):read(self.java,self.entry["task"],"observation",node)
        with self.assertRaises(ValueError):read(self.java,self.entry["task"],"observation",a["id"],20)

    def test_cangjie_statement_is_not_argument_text(self):
        # Use the shared sample available in the legacy fixtures as well.
        dest = self.root/"cj"
        idx = export("CANGJIE", self.sample/"flow-final/native/native", dest)
        entry = next(x for x in idx["tasks"] if x["name"]=="testDiff_Insert")
        a = load(dest/entry["path"])["assertions"][3]
        result = read(dest,entry["task"],"observation",a["id"])
        self.assertEqual(result["precision"],"STATEMENT")
        self.assertEqual(result["assertion"]["direction"],"EXPLICIT_RECEIVER_TO_ARGUMENT")
        self.assertTrue(all(p["expression"] is None for p in result["parameters"]))

    def test_nested_output_refused(self):
        root = self.root/"native-copy"
        shutil.copytree(self.native,root)
        with self.assertRaisesRegex(ValueError,"OUTPUT_INSIDE_INPUT"):
            export("JAVA",root,root/"detail")
        self.assertFalse((root/"detail").exists())


class ArgumentOrderTests(unittest.TestCase):
    def test_producer_before_terminal_and_repeated_values(self):
        from .export import java_parameters
        a = {"roleValueIds":{"expected":"v","actual":"v"}}
        fact = {"rule":{"roleSources":{"actual":{},"expected":{}}},
                "roles":{k:{"anchor":{"byteSpan":{"start":n}}}
                         for k,n in [("expected",34),("actual",11)]}}
        self.assertEqual(java_parameters(a,fact),[("actual","v"),("expected","v")])
        fact["roles"]["actual"]["anchor"]["byteSpan"]["start"]=34
        with self.assertRaises(ValueError):
            java_parameters(a,fact)

    def test_message_stays_in_framework_position(self):
        from .export import java_parameters
        a = {"roleValueIds":{"actual":"a","expected":"e","message":"m"}}
        for order in (["message","expected","actual"],["expected","actual","message"]):
            fact = {"rule":{"parameterRoles":{k:i for i,k in enumerate(order)}}}
            self.assertEqual([r for r,_ in java_parameters(a,fact)],order)
