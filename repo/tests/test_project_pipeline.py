"""Offline smoke test. Uses local parser helpers and a simulated agent response."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "orchestrator"))
from orchestrator import do_discover
from common import RunLayout, StateStore, read_json, write_json, write_text
from communication import Channel, Handoff
from material_scheduler import MaterialScheduler
from materials import Materials
from codex_runner import agent_dispatcher, response_ready
from project_workflow import PM_ROOT, merge_inputs, _resolve_citation
from tool_adapters import generate_project, run_pmtool, run_skeleton_extractor, summarize_context


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=REPO)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.java = self.root / "java"
        self.cj = self.root / "cj"
        self.run = self.root / "run"
        self.layout = RunLayout(self.run)
        self.layout.ensure_base_dirs()
        self.state = StateStore(self.run, "sample")
        self.task = dict(project_id="sample", paths=dict(java_project=str(self.java),
                         cangjie_business=str(self.cj)), codex=dict(mode="chat_handoff"))
        self.src = self.java / "src/test/java/example"
        write_text(self.src / "WalletTest.java", "package example;\nclass WalletTest extends Base { @org.junit.Test public void check() { setup(); } }")
        write_text(self.src / "Base.java", "package example;\nabstract class Base { void setup() { Helper.create(); } }")
        write_text(self.src / "Helper.java", "package example;\nclass Helper { static void create() {} }")
        write_text(self.src / "Other.java", "package example;\nclass Other { /* @Test */ }")
        write_text(self.java / "src/main/java/example/Wallet.java", "package example;\npublic class Wallet {}")
        write_text(self.cj / "src/account.cj", "package bank\npublic class Account {\n public func balance(): Int64 { return 1 }\n}\n")

    def test_issue_conflict_preserves_both_records(self):
        self.run.mkdir(exist_ok=True)
        path = self.run / "response.json"
        draft = {"issues": [{"id": "I1", "kind": "pending", "description": "original"}]}
        response = dict(reviewed_file_ids=["a"], items=[], analysis_notes=["reviewed"],
                        issues=[dict(draft["issues"][0], description="additional")])
        write_json(path, response)
        job = dict(response=path, files=["a"])
        merged, = merge_inputs(self.run, draft, [job])
        self.assertEqual(read_json(path), response)
        self.assertEqual(draft["issues"][0]["description"], "original")
        self.assertEqual(read_json(merged)["issues"][0]["id"], "review-1-I1")
        with self.assertRaisesRegex(ValueError, "审阅范围"):
            merge_inputs(self.run, draft, [dict(job, files=["a", "b"])])

    def test_citation_requires_unique_member_and_matching_location(self):
        prefix = "M-0123456789ab"
        actual, typo = prefix + "a" * 12, prefix + "b" * 12
        members = {actual: ("F", 2, 6, None)}
        source = dict(member_id=typo, file_id="F", start_line=2, end_line=6, quote="foo")
        self.assertEqual(_resolve_citation(source, members), actual)
        for change in (dict(file_id="G"), dict(start_line=1), dict(end_line=7),
                       dict(quote=" "), dict(member_id=prefix + "x" * 12), dict(member_id=actual)):
            item = {**source, **change}
            self.assertEqual(_resolve_citation(item, members), item["member_id"])
        members[prefix + "c" * 12] = ("F", 2, 6, None)
        self.assertEqual(_resolve_citation(source, members), typo)

    def test_evidence_bounds_preserve_quote(self):
        path = self.run / "response.json"
        source = dict(file_id="a", start_line=2, end_line=7, member_id="m", quote="return x;")
        write_json(path, dict(reviewed_file_ids=["a"], items=[dict(sources=[source])], issues=[]))
        job = dict(response=path, files=["a"], members={"m": ["a", 3, 6, "foo"]})
        merged, = merge_inputs(self.run, {"issues": []}, [job])
        self.assertEqual(read_json(merged)["items"][0]["sources"][0],
                         dict(source, start_line=3, end_line=6))
        self.assertEqual(read_json(path)["items"][0]["sources"][0], source)

    def test_incomplete_review_rejected(self):
        path = self.run / "contribution.json"
        schema = PM_ROOT / "schemas/analysis_contribution.schema.json"
        valid = dict(schema_version="4.0", snapshot_id="demo", reviewed_file_ids=["example"],
                     reviewed_categories=["C01"], items=[], issues=[], analysis_notes=["fixture"])
        write_json(path, valid)
        self.assertTrue(response_ready(path, schema))
        for key in ("reviewed_file_ids", "reviewed_categories", "analysis_notes"):
            write_json(path, {**valid, key: []})
            self.assertFalse(response_ready(path, schema), key)

    def test_review_schema_checks_nested_items_and_closed_objects(self):
        from project_workflow import _review_schema
        schema = _review_schema(self.run)
        spec = read_json(schema)
        content = spec["$defs"]["ContributionItem"]["properties"]["content"]
        for obj in [spec, *spec["$defs"].values(), content]:
            self.assertFalse(obj["additionalProperties"])
            self.assertEqual(set(obj["required"]), set(obj["properties"]))
        path = self.run / "review.json"
        data = dict(schema_version="4.0", snapshot_id="s", reviewed_file_ids=["f"],
                    reviewed_categories=["C01"], items=[], issues=[], analysis_notes=["ok"])
        write_json(path, data)
        self.assertTrue(response_ready(path, schema))
        write_json(path, dict(data, items=[{"related_members": ["bad"]}]))
        self.assertFalse(response_ready(path, schema))

    def test_discovery(self):
        selected = do_discover(self.task, self.run, self.state)
        self.assertEqual(selected["selected_test_files"], ["src/test/java/example/WalletTest.java"])
        self.assertEqual([Path(p).name for p in selected["test_support_files"]], ["Base.java", "Helper.java"])
        self.assertFalse((self.layout.materials / "target_signatures.json").exists())

    def test_explicit_scope_and_invalid_path(self):
        self.task["scope"] = {"test_files": ["src/test/java/example/Other.java"]}
        selected = do_discover(self.task, self.run, self.state)
        self.assertEqual(selected["selected_test_files"], self.task["scope"]["test_files"])
        self.assertEqual(selected["test_support_files"], [])
        self.task["scope"]["test_files"] = ["../outside.java"]
        with self.assertRaises(ValueError):
            do_discover(self.task, self.run, self.state)

    @unittest.skipUnless(os.environ.get("PM_TEST_ENV"), "set PM_TEST_ENV to a resolved environment JSON")
    def test_handoff(self):
        env = read_json(Path(os.environ["PM_TEST_ENV"]))
        selected = do_discover(self.task, self.run, self.state)
        self.assertTrue(run_skeleton_extractor(self.java, selected, env, self.run).exists())
        work = self.layout.work / "project_materials"
        dispatch = agent_dispatcher(self.run, self.task, env)

        def simulate(stage, jobs, schema):
            if stage == "project_materials":
                self.assertEqual(len(jobs), 1)
                packet = "".join(job["packet"].read_text(encoding="utf-8") for job in jobs)
                self.assertIn("public func balance()", packet)
                self.assertIn("class WalletTest extends Base", packet)
                self.assertIn("packet_000", packet)
                self.assertFalse(jobs[0].get("read_packet_evidence"))
            result = dispatch(stage, jobs, schema)
            self.assertTrue(result["pending"])
            if stage == "context":
                return result
            self.assertEqual(stage, "project_materials")
            for job in jobs:
                self.supply_contribution(env, work, job["response"], job["files"])
            return {}

        channel = Channel(self.run, simulate, MaterialScheduler(Materials(self.run, env)).request)
        generate_project(self.layout, self.task, env, selected, channel, run_pmtool)
        self.check_exports()
        write_json(self.layout.context_dir / "suites/WalletTest/agent_context.json",
                   {"records": [{"content": "class WalletTest extends Base {}"}]})
        with self.assertRaises(Handoff) as waiting:
            summarize_context(self.layout, self.task, channel)
        self.assertEqual(waiting.exception.result["stage"], "context")

    def supply_contribution(self, env, work, response_path, files):
        draft = read_json(work / "draft.json")
        self.assertEqual(draft["read_scope"]["coverage"]["status_counts"].get("parsed"), 5, draft["issues"])
        self.assertEqual(draft["read_scope"]["coverage"]["test_entries"], 1)
        response = dict(schema_version="4.0", snapshot_id=draft["snapshot_id"],
                        reviewed_file_ids=files,
                        reviewed_categories=["C01","C02","C03","C04"], items=[], issues=[],
                        analysis_notes=["Synthetic fixture only"])
        write_json(response_path, dict(response, snapshot_id="wrong"))
        with self.assertRaisesRegex(RuntimeError, "merge"):
            run_pmtool(env, work, "merge", "--index", work / "index.sqlite",
                       "--base", work / "draft.json", "--analysis", response_path,
                       "--mark-complete", "--output", work / "invalid.json")
        write_json(response_path, response)

    def check_exports(self):
        materials = read_json(self.layout.materials / "project_materials.json")
        self.assertEqual(materials["phase"], "codex_reviewed")
        self.assertEqual(materials["schema_version"], "4.0")
        signatures = read_json(self.layout.materials / "target_signatures.json")
        self.assertEqual(signatures["snapshot_id"], materials["snapshot_id"])
        self.assertIn("balance", [m["name"] for m in signatures["callables"]])
        self.assertTrue(any("balance" in m.get("excerpt", "") for m in signatures["callables"]))
        self.assertEqual(read_json(self.layout.translation_config)["target_package"], "bank")
        self.assertTrue((self.layout.materials / "project_materials.md").exists())


if __name__ == "__main__":
    unittest.main()
