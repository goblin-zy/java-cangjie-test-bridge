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

    def test_citation_resolves_truncated_drifted_and_overloaded_siblings(self):
        # 1. 漏抄 1 位（23 位 hex）与前 10 位唯一匹配漂移均可按同文件覆盖成员校正。
        short_target = "M-f4b1b6a35dae85526bd0ed7d"
        drift_target = "M-06a9bfc2cf28a060ddc00b1a"
        outer_cls = "M-4e66a07405720b784f115305"
        overload_1 = "M-dc4c24a6e93100a2ed1f5481"
        overload_2 = "M-17bfdd24b4c7c85375536568"
        ctor_cls = "M-111111111111111111111111"
        ctor_1 = "M-222222222222222222222222"
        ctor_2 = "M-333333333333333333333333"
        members = {
            short_target: ("F1", 96, 98, "makePart"),
            drift_target: ("F1", 412, 413, "toText"),
            outer_cls: ("F1", 398, 425, "Key"),
            overload_1: ("F2", 102, 107, "addItem"),
            overload_2: ("F2", 114, 118, "addItem"),
            ctor_cls: ("F3", 1, 40, "Box"),
            ctor_1: ("F3", 5, 8, "Box"),
            ctor_2: ("F3", 12, 16, "Box"),
        }
        self.assertEqual(
            _resolve_citation(dict(member_id="M-f4b1b6a35dae8554e34361b", file_id="F1",
                                   start_line=96, end_line=98, quote="part()"), members),
            short_target,
        )
        self.assertEqual(
            _resolve_citation(dict(member_id="M-06a9bfc2a2bdb51d7aadd291", file_id="F1",
                                   start_line=412, end_line=413, quote="toText()"), members),
            drift_target,
        )
        # 2. 同文件同名重载错标相邻成员时，校正到覆盖该行范围的同名成员。
        self.assertEqual(
            _resolve_citation(dict(member_id=overload_2, file_id="F2",
                                   start_line=102, end_line=106, quote="items.add(x);"), members),
            overload_1,
        )
        # 3. 构造器与外层类同名时，选择最窄的唯一覆盖成员。
        self.assertEqual(
            _resolve_citation(dict(member_id=ctor_2, file_id="F3",
                                   start_line=5, end_line=7, quote="this.v = v;"), members),
            ctor_1,
        )
        # 4. 名称不同且行范围不相交时不做猜测，保留原值交由原生校验拒绝。
        self.assertEqual(
            _resolve_citation(dict(member_id=short_target, file_id="F1",
                                   start_line=412, end_line=413, quote="toText()"), members),
            short_target,
        )

    def test_member_aliases_roundtrip_and_preserve_raw_response(self):
        self.run.mkdir(exist_ok=True)
        real_a = "M-aaaaaaaaaaaaaaaaaaaaaaaa"
        real_b = "M-bbbbbbbbbbbbbbbbbbbbbbbb"
        path = self.run / "response.json"
        raw = dict(
            reviewed_file_ids=["f1"],
            items=[dict(
                id="A1-01",
                related_members=["m0", "m99"],
                sources=[dict(file_id="f1", start_line=10, end_line=12, member_id="m1", quote="return 1;")],
            )],
            issues=[],
            analysis_notes=["ok"],
        )
        write_json(path, raw)
        job = dict(
            response=path,
            files=["f1"],
            members={real_a: ["f1", 1, 8, "init"], real_b: ["f1", 10, 14, "calc"]},
            member_aliases={"m0": real_a, "m1": real_b},
        )
        merged, = merge_inputs(self.run, {"issues": []}, [job])
        self.assertEqual(read_json(path), raw)
        out = read_json(merged)
        self.assertEqual(out["items"][0]["sources"][0]["member_id"], real_b)
        self.assertEqual(out["items"][0]["related_members"], [real_a])
        self.assertTrue(any("m99" in note for note in out["analysis_notes"]))

    def test_evidence_bounds_preserve_quote(self):
        path = self.run / "response.json"
        source = dict(file_id="a", start_line=2, end_line=7, member_id="m", quote="return x;")
        write_json(path, dict(reviewed_file_ids=["a"], items=[dict(sources=[source])], issues=[]))
        job = dict(response=path, files=["a"], members={"m": ["a", 3, 6, "foo"]})
        merged, = merge_inputs(self.run, {"issues": []}, [job])
        self.assertEqual(read_json(merged)["items"][0]["sources"][0],
                         dict(source, start_line=3, end_line=6))
        self.assertEqual(read_json(path)["items"][0]["sources"][0], source)

    def test_merge_inputs_disambiguates_cross_shard_items_and_remaps_issue_refs(self):
        self.run.mkdir(exist_ok=True)
        r1 = self.run / "part1.json"
        r2 = self.run / "part2.json"
        draft = {
            "items": [{"id": "P-base", "category": "C01", "subject": "Base", "title": "Base title"}],
            "issues": [],
        }
        item1 = {"id": "A1-01", "category": "C01", "subject": "Foo", "title": "Foo contract", "content": {"v": 1}, "sources": []}
        item2_same_id = {"id": "A1-01", "category": "C01", "subject": "Bar", "title": "Bar contract", "content": {"v": 2}, "sources": []}
        item2_same_sem = {"id": "A2-02", "category": "C01", "subject": "Foo", "title": "Foo contract", "content": {"v": 3}, "sources": []}
        item2_dup = dict(item1)
        resp1 = dict(reviewed_file_ids=["f1"], items=[item1], issues=[], analysis_notes=["p1"])
        resp2 = dict(
            reviewed_file_ids=["f2"],
            items=[item2_dup, item2_same_id, item2_same_sem],
            issues=[dict(id="A1-I1", kind="pending", subject="s", description="d", related_items=["A1-01"], sources=[])],
            analysis_notes=["p2"],
        )
        write_json(r1, resp1)
        write_json(r2, resp2)
        jobs = [dict(response=r1, files=["f1"]), dict(response=r2, files=["f2"])]
        p1, p2 = merge_inputs(self.run, draft, jobs)
        self.assertEqual(read_json(r2), resp2)  # 原始响应只读不改
        merged2 = read_json(p2)
        # 重复条目被去重，同 ID 异内容改名，同语义定位标题补分片后缀，且 issue.related_items 同步改名。
        self.assertEqual(len(merged2["items"]), 2)
        self.assertEqual(merged2["items"][0]["id"], "review-2-A1-01")
        self.assertIn("分片 2", merged2["items"][1]["title"])
        self.assertEqual(merged2["issues"][0]["related_items"], ["review-2-A1-01"])

    def test_merge_inputs_conservatively_downgrades_invalid_basis_status_combos(self):
        self.run.mkdir(exist_ok=True)
        resp_path = self.run / "resp.json"
        raw = dict(
            reviewed_file_ids=["f1"],
            items=[
                {"id": "A1-1", "category": "C01", "subject": "S1", "title": "T1", "basis": "ai_analysis",
                 "status": "extracted", "confirmation_note": "", "sources": [{"file_id": "f1", "start_line": 1, "end_line": 1, "quote": "a"}]},
                {"id": "A1-2", "category": "C01", "subject": "S2", "title": "T2", "basis": "heuristic_candidate",
                 "status": "confirmed", "confirmation_note": "ok", "sources": [{"file_id": "f1", "start_line": 1, "end_line": 1, "quote": "a"}]},
                {"id": "A1-3", "category": "C01", "subject": "S3", "title": "T3", "basis": "ai_analysis",
                 "status": "confirmed", "confirmation_note": "   ", "sources": [{"file_id": "f1", "start_line": 1, "end_line": 1, "quote": "a"}]},
                {"id": "A1-4", "category": "C01", "subject": "S4", "title": "T4", "basis": "source_fact",
                 "status": "extracted", "confirmation_note": "", "sources": []},
                {"id": "A1-5", "category": "C01", "subject": "S5", "title": "T5", "basis": "ai_analysis",
                 "status": "confirmed", "confirmation_note": "verified by code", "sources": [{"file_id": "f1", "start_line": 1, "end_line": 1, "quote": "a"}]},
            ],
            issues=[],
            analysis_notes=["raw"],
        )
        write_json(resp_path, raw)
        merged_path, = merge_inputs(self.run, {"items": [], "issues": []}, [dict(response=resp_path, files=["f1"])])
        self.assertEqual(read_json(resp_path), raw)  # 原始响应只读不改
        merged = read_json(merged_path)
        statuses = {it["id"]: it["status"] for it in merged["items"]}
        self.assertEqual(statuses, {"A1-1": "pending", "A1-2": "pending", "A1-3": "pending", "A1-4": "pending", "A1-5": "confirmed"})
        self.assertTrue(any("A1-1" in n and "pending" in n for n in merged["analysis_notes"]))

    @unittest.skipUnless(os.environ.get("PM_TEST_ENV"), "set PM_TEST_ENV to a resolved environment JSON")
    def test_large_project_packets_shard_by_budget_pair_cross_language_and_merge_cleanly(self):
        env = read_json(Path(os.environ["PM_TEST_ENV"]))
        # 扩充多组 Java 业务 + 仓颉业务 + Java 测试文件，通过低阈值触发通用分片逻辑（不依赖真实大仓库）。
        pad = "\n".join(f"    // filler comment line {i:03d} " + ("x" * 60) for i in range(45))
        write_text(self.java / "src/main/java/example/Alpha.java", f"package example;\npublic class Alpha {{\n{pad}\n    public int a() {{ return 1; }}\n}}\n")
        write_text(self.cj / "src/alpha.cj", f"package bank\npublic class Alpha {{\n{pad}\n    public func a(): Int64 {{ return 1 }}\n}}\n")
        write_text(self.src / "AlphaTest.java", f"package example;\nclass AlphaTest {{ @org.junit.Test public void testA() {{\n{pad}\n    new Alpha().a(); }} }}\n")
        write_text(self.java / "src/main/java/example/Beta.java", f"package example;\npublic class Beta {{\n{pad}\n    public int b() {{ return 2; }}\n}}\n")
        write_text(self.cj / "src/beta.cj", f"package bank\npublic class Beta {{\n{pad}\n    public func b(): Int64 {{ return 2 }}\n}}\n")
        write_text(self.src / "BetaTest.java", f"package example;\nclass BetaTest {{ @org.junit.Test public void testB() {{\n{pad}\n    new Beta().b(); }} }}\n")

        self.task["batching"] = {"project_packet_max_chars": 26000}
        selected = do_discover(self.task, self.run, self.state)
        work = self.layout.work / "project_materials"
        captured_jobs = []

        def simulate(stage, jobs, schema):
            self.assertEqual(stage, "project_materials")
            captured_jobs.extend(jobs)
            draft = read_json(work / "draft.json")
            for idx, job in enumerate(jobs, 1):
                text = job["packet"].read_text(encoding="utf-8")
                self.assertLessEqual(len(text), 26000, f"{job['packet'].name} 超出预算：{len(text)}")
                self.assertIn(f"A{idx}-", text)
                write_json(job["response"], dict(
                    schema_version="4.0",
                    snapshot_id=draft["snapshot_id"],
                    reviewed_file_ids=job["files"],
                    reviewed_categories=["C01", "C02", "C03", "C04"],
                    items=[],
                    issues=[],
                    analysis_notes=[f"C01/C02/C03/C04 分片 {idx} 已审阅"],
                ))
            return {}

        channel = Channel(self.run, simulate, MaterialScheduler(Materials(self.run, env)).request)
        generate_project(self.layout, self.task, env, selected, channel, run_pmtool)

        self.assertGreater(len(captured_jobs), 1)
        draft = read_json(work / "draft.json")
        allowed = set(draft["read_scope"]["reviewable_file_ids"])
        seen = []
        for job in captured_jobs:
            seen.extend(job["files"])
        # 全部分片互不重叠且并集严格覆盖所有可审阅文件。
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), allowed)
        # 跨语言同名文件（Alpha.java / alpha.cj / AlphaTest.java）应聚在同一分片。
        alpha_shards = [i for i, j in enumerate(captured_jobs) if any("alpha" in f.lower() for f in j["files"])]
        self.assertEqual(len(set(alpha_shards)), 1, f"Alpha 跨语言文件应聚在同一分片：{alpha_shards}")
        # PMTool 合并、live 校验与导出全部通过。
        materials = read_json(self.layout.materials / "project_materials.json")
        self.assertEqual(materials["phase"], "codex_reviewed")
        self.assertEqual(set(materials["reviewed_file_ids"]), allowed)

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
                self.assertIn('"m0":', packet)
                self.assertEqual(set(jobs[0]["member_aliases"].values()), set(jobs[0]["members"]))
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
