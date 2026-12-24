"""离线验证上下文交付、拒收失败响应和符号消歧。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestrator"))
from orchestrator import tools
from common import RunLayout, StateStore, read_json, write_json, write_text
from codex_runner import response_ready
from context_workflow import match_symbols
from material_scheduler import MaterialScheduler, compact_material, fragment_packets, trace_symbol_delivery
from materials import Materials


class ContextDelivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.layout = layout = RunLayout(Path(tmp.name))
        layout.ensure_base_dirs()
        self.scheduler = MaterialScheduler(Materials(layout.root, {"rules_file": "rules.json"}))
        write_json(layout.materials / "target_signatures.json", {"callables": [{"signature": "func pay()"}]})
        for name in ["Alpha", "Beta"]:
            write_json(layout.context_dir / "suites" / name / "agent_context.json",
                       {"records": [{"content": f"class {name} {{}}"}]})

    def test_delivery(self):
        def dispatch(stage, jobs, schema):
            self.assertEqual(len(jobs), 2)
            for name, job in zip(["Alpha", "Beta"], jobs):
                text = job["packet"].read_text(encoding="utf-8")
                self.assertIn("class " + name, text)
                self.assertIn("func pay()", text)
                self.assertNotIn("coverage_index.json", text)
                self.assertNotIn(str(self.layout.context_dir), text)
                finding = dict(subject=name, note="业务调用", evidence=name + ".java:1")
                write_json(job["response"], dict(findings=[finding], unresolved=[]))
                self.assertTrue(response_ready(job["response"], schema))
        tools.summarize_context(self.layout, {}, Mock(request_material=self.scheduler.request, request_agents=dispatch))
        result = read_json(self.layout.materials / "context.json")
        self.assertEqual([f["subject"] for f in result["findings"]], ["Alpha", "Beta"])

    def test_read_failure_is_not_published(self):
        def fail(stage, jobs, schema):
            write_json(jobs[0]["response"], {"findings": [], "unresolved": ["未能读取材料"]})
            self.assertFalse(response_ready(jobs[0]["response"], schema))
        with self.assertRaises(RuntimeError):
            tools.summarize_context(self.layout, {}, Mock(request_material=self.scheduler.request, request_agents=fail))
        self.assertFalse((self.layout.materials / "context.json").exists())

    def test_symbols(self):
        ids = ["p.PayloadTrie#parseText(String)", "p.PayloadTrie#parseText(int)",
               "p.Trie#parseText(String)", "p.Trie#parseText(int)"]
        rows = [{"id": name} for name in ids]
        self.assertEqual(match_symbols("Trie.parseText", rows), rows[2:])
        self.assertEqual(match_symbols("p.Trie#parseText(int)", rows), rows[-1:])
        self.assertEqual(match_symbols("Other.parseText", rows), [])
        self.assertEqual(match_symbols("parseText", rows), rows)
        self.assertEqual(match_symbols("Trie.parseText(java.lang.String)", rows), rows[2:3])

    def test_query_disambiguation_across_pages(self):
        def result(**fields):
            return Mock(returncode=0, stdout=json.dumps(fields))
        first = result(records=[dict(id="p.PayloadTrie#parseText(String)", key="wrong")], next_offset=1)
        second = result(records=[dict(id="p.Trie#parseText(String)", key="correct"),
                                 dict(id="p.Trie#parseText(int)", key="other")], next_offset=None)
        content = "x" * 4500
        with patch.object(tools, "build_runtime_env", return_value={}), patch.object(
                tools, "run_cmd", side_effect=[first, second, first, second, result(content=content)]) as run:
            hits = tools.query_context_symbols(self.layout.context_dir,
                ["Trie.parseText", "Trie.parseText(String)"], {"context_tool_v2_py": "context_tool.py"})
        self.assertNotIn("PayloadTrie", hits[0]["detail"])
        self.assertIn("p.Trie#parseText(int)", hits[0]["detail"])
        self.assertIn("correct", run.call_args.args[0])
        self.assertEqual(hits[1]["detail"], content)

    def test_compact(self):
        path = self.layout.materials / "sample.json"
        data = {"内容": ["  keep spaces  ", {"nested": ["x", "x"]}]}
        write_json(path, data)
        text = compact_material(path)
        self.assertEqual(json.loads(text), data)
        self.assertLess(len(text.encode()), path.stat().st_size)

    def test_delivery_manifest_four_states_visibility_conflicts_and_slot_relevance(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_root = Path(tmp.name)
        layout = RunLayout(run_root)
        layout.ensure_base_dirs()

        rules_file = run_root / "rules.json"
        write_json(rules_file, {"rules": [{"id": "SYNTAX-01", "name": "基础语法", "tags": ["baseline"], "target": "t"}]})
        store = Materials(run_root, {"rules_file": str(rules_file)})
        state = StateStore(run_root, "99-delivery")

        # 1. 缺失状态（产物未生成目标符号）
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": []})
        write_json(layout.materials / "index.json", {"signatures": str(layout.materials / "target_signatures.json")})
        res_missing = trace_symbol_delivery(run_root, "biz.Template.execute")
        self.assertEqual(res_missing["state"], "missing_in_artifact")

        # 2. 已生成未登记状态（仅存在于 work/project_materials，未登记到 materials/index.json）
        write_json(layout.work / "project_materials/target_signatures.json", {
            "types": [],
            "callables": [{"kind": "method", "name": "execute", "owner": "biz.Template", "package": "biz",
                           "qualified_name": "biz.Template.execute", "modifiers": ["public"],
                           "signature": "public func execute(ctx: DataModel): String"}],
        })
        write_json(layout.materials / "index.json", {})
        res_unreg = trace_symbol_delivery(run_root, "biz.Template.execute")
        self.assertEqual(res_unreg["state"], "generated_unregistered")

        # 3. 构造完整签名表（含跨包 protected 成员、50+ 干扰签名、公开 Template.execute）与带待确认/冲突标记的项目约定。
        callables = [
            {"kind": "method", "name": "execute", "owner": "biz.Template", "package": "biz",
             "qualified_name": "biz.Template.execute", "modifiers": ["public"],
             "signature": "public func execute(ctx: DataModel): String"},
            {"kind": "method", "name": "secretExec", "owner": "biz.Template", "package": "biz",
             "qualified_name": "biz.Template.secretExec", "modifiers": ["protected"],
             "signature": "protected func secretExec(): Unit"},
            {"kind": "method", "name": "escape", "owner": "biz.Compiler", "package": "biz",
             "qualified_name": "biz.Compiler.escape", "modifiers": ["public"],
             "signature": "public func escape(s: String): String"},
        ] + [
            {"kind": "method", "name": f"noiseMethod{i}", "owner": "biz.Noise", "package": "biz",
             "qualified_name": f"biz.Noise.noiseMethod{i}", "modifiers": ["public"],
             "signature": f"public func noiseMethod{i}(): Unit"}
            for i in range(55)
        ]
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": callables})
        write_json(layout.materials / "project_materials.json", {
            "items": [{
                "id": "A1-C03-01", "category": "C03", "subject": "DataModel 约束",
                "status": "pending_review", "basis": "model_review",
                "limitations": ["冲突说明：部分重载待核实"], "content": {"rule": "use DataModel"},
            }],
        })
        write_json(layout.materials / "context.json", {"mode": "static", "suites": {"DemoTest": {"summary": "ok"}}})
        write_text(layout.cangjie_skeleton_dir / "DemoTest_test.cj", "package otherpkg\nclass DemoTest {}\n")
        store.publish()

        members_table = {
            "members": [
                {"id": "DemoTest.java::DemoTest#testExec()", "role": "test", "owner": "DemoTest", "name": "testExec",
                 "original_body": "{ tmpl.execute(ctx); }"},
                {"id": "DemoTest.java::DemoTest#testEsc()", "role": "test", "owner": "DemoTest", "name": "testEsc",
                 "original_body": "{ compiler.escape(\"x\"); }"},
            ],
            "test_invocations": [],
        }
        mappings = [
            {"source_member_id": "DemoTest.java::DemoTest#testExec()", "target_file": "DemoTest_test.cj",
             "target_signature": "func testExec(): Unit", "fill_slot": "body", "slot_id": "S_EXEC"},
            {"source_member_id": "DemoTest.java::DemoTest#testEsc()", "target_file": "DemoTest_test.cj",
             "target_signature": "func testEsc(): Unit", "fill_slot": "body", "slot_id": "S_ESC"},
        ]
        units = {"DemoTest_test.cj": [("test", mappings, 4)]}

        # 正常模式：仅记录选中项与排除计数，不输出逐条 debug_excluded。
        manifest = fragment_packets(store, units, state, members_table, mappings, "")
        bid = manifest[0]["batch_id"]
        delivery = read_json(layout.fragment_dir / "delivery_manifest.json")
        batch_entry = delivery["batches"][bid]
        self.assertEqual(batch_entry["debug_excluded"], [])
        self.assertGreaterEqual(batch_entry["excluded_counts"]["visibility"]["protected_cross_package"], 1)
        self.assertGreaterEqual(batch_entry["excluded_counts"]["zero_keyword_score"], 50)

        # 跨包 protected 成员绝不能作为公开接口交付；trace 应归类为 registered_not_selected 且指出 protected_cross_package。
        res_prot = trace_symbol_delivery(run_root, "biz.Template.secretExec", batch_id=bid)
        self.assertEqual(res_prot["state"], "registered_not_selected")
        self.assertIn("protected_cross_package", res_prot["reason"])
        # 已登记未选中（零关键词得分）
        res_noise = trace_symbol_delivery(run_root, "biz.Noise.noiseMethod0", batch_id=bid)
        self.assertEqual(res_noise["state"], "registered_not_selected")
        self.assertIn("zero_keyword_score", res_noise["reason"])

        # 已交付状态：区分“该批次可见”与“该槽位相关”。
        res_exec_slot = trace_symbol_delivery(run_root, "biz.Template.execute", slot_id="S_EXEC")
        self.assertEqual(res_exec_slot["state"], "delivered")
        self.assertTrue(res_exec_slot["batch_visible"])
        self.assertTrue(res_exec_slot["slot_relevant"])
        self.assertTrue(res_exec_slot["verified_in_packet"])

        res_esc_slot = trace_symbol_delivery(run_root, "biz.Template.execute", slot_id="S_ESC")
        self.assertEqual(res_esc_slot["state"], "delivered")
        self.assertTrue(res_esc_slot["batch_visible"])
        self.assertFalse(res_esc_slot["slot_relevant"])

        # 待确认与冲突标记保留在共享材料表中，且槽位按共享 ID 引用、不重复写整份源码。
        note_rec = delivery["shared_materials"]["project:A1-C03-01"]
        self.assertTrue(note_rec["needs_confirmation"])
        self.assertTrue(note_rec["has_conflict"])
        self.assertIn("冲突说明：部分重载待核实", note_rec["limitations"])
        self.assertIn("project:A1-C03-01", delivery["slots"]["S_EXEC"]["shared_material_ids"])

        # 调试指定符号时才输出逐条排除理由。
        fragment_packets(store, units, state, members_table, mappings, "", debug_symbols=["secretExec", "noiseMethod0"])
        debug_delivery = read_json(layout.fragment_dir / "delivery_manifest.json")
        debug_reasons = {row["qualified_name"]: row["reason"] for row in debug_delivery["batches"][bid]["debug_excluded"]}
        self.assertEqual(debug_reasons.get("biz.Template.secretExec"), "protected_cross_package")
        self.assertEqual(debug_reasons.get("biz.Noise.noiseMethod0"), "zero_keyword_score")

        # 若真实模型请求正文缺失清单声称的签名，trace 必须识别 manifest_mismatch。
        pkt_path = Path(manifest[0]["packet"])
        pkt_path.write_text(pkt_path.read_text(encoding="utf-8").replace("biz.Template.execute", "REMOVED"), encoding="utf-8")
        res_mismatch = trace_symbol_delivery(run_root, "biz.Template.execute", slot_id="S_EXEC")
        self.assertEqual(res_mismatch["state"], "manifest_mismatch")
        self.assertFalse(res_mismatch["verified_in_packet"])

    def test_forty_five_slots_execute_regression_distinguishes_batch_visible_and_slot_relevant(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_root = Path(tmp.name)
        layout = RunLayout(run_root)
        layout.ensure_base_dirs()

        rules_file = run_root / "rules.json"
        write_json(rules_file, {"rules": [{"id": "SYNTAX-01", "name": "基础语法", "tags": ["baseline"], "target": "t"}]})
        store = Materials(run_root, {"rules_file": str(rules_file)})
        state = StateStore(run_root, "99-45slots")

        callables = [
            {"kind": "method", "name": "execute", "owner": "biz.Template", "package": "biz",
             "qualified_name": "biz.Template.execute", "modifiers": ["public"],
             "signature": "public func execute(context: DataModel): String"},
            {"kind": "method", "name": "escape", "owner": "biz.Compiler", "package": "biz",
             "qualified_name": "biz.Compiler.escape", "modifiers": ["public"],
             "signature": "public func escape(text: String): String"},
        ] + [
            {"kind": "method", "name": f"extraOp{i}", "owner": "biz.Extra", "package": "biz",
             "qualified_name": f"biz.Extra.extraOp{i}", "modifiers": ["public"],
             "signature": f"public func extraOp{i}(): Unit"}
            for i in range(60)
        ]
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": callables})
        write_json(layout.materials / "project_materials.json", {"items": []})
        write_json(layout.materials / "context.json", {"mode": "static", "suites": {"BulkTest": {"summary": "ok"}}})
        write_text(layout.cangjie_skeleton_dir / "BulkTest_test.cj", "package biz\nclass BulkTest {}\n")
        store.publish()

        members, mappings = [], []
        for i in range(45):
            mid = f"BulkTest.java::BulkTest#testExec{i}()"
            members.append({"id": mid, "role": "test", "owner": "BulkTest", "name": f"testExec{i}",
                            "original_body": "{ Template t = compile(\"x\"); t.execute(ctx); }"})
            mappings.append({"source_member_id": mid, "target_file": "BulkTest_test.cj",
                             "target_signature": f"func testExec{i}(): Unit", "fill_slot": "body", "slot_id": f"E{i:02d}"})
        for i in range(5):
            mid = f"BulkTest.java::BulkTest#testOther{i}()"
            members.append({"id": mid, "role": "test", "owner": "BulkTest", "name": f"testOther{i}",
                            "original_body": "{ compiler.escape(\"a\"); }"})
            mappings.append({"source_member_id": mid, "target_file": "BulkTest_test.cj",
                             "target_signature": f"func testOther{i}(): Unit", "fill_slot": "body", "slot_id": f"O{i:02d}"})

        chunks = [("test", mappings[i:i + 12], 12) for i in range(0, len(mappings), 12)]
        fragment_packets(store, {"BulkTest_test.cj": chunks}, state, {"members": members, "test_invocations": []}, mappings, "")

        for i in range(45):
            tr = trace_symbol_delivery(run_root, "biz.Template.execute", slot_id=f"E{i:02d}")
            self.assertEqual(tr["state"], "delivered", tr)
            self.assertTrue(tr["batch_visible"])
            self.assertTrue(tr["slot_relevant"])
        # 与 execute 同批的无关槽位：批次可见但非该槽位相关。
        tr_other = trace_symbol_delivery(run_root, "biz.Template.execute", slot_id="O00")
        self.assertEqual(tr_other["state"], "delivered", tr_other)
        self.assertTrue(tr_other["batch_visible"])
        self.assertFalse(tr_other["slot_relevant"])

    def test_third_party_library_knowledge_is_batch_scoped_and_guards_collision_and_version(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_root = Path(tmp.name)
        layout = RunLayout(run_root)
        layout.ensure_base_dirs()

        rules_file = run_root / "rules.json"
        write_json(rules_file, {"rules": [{"id": "SYNTAX-01", "name": "基础语法", "tags": ["baseline"], "target": "t"}]})
        store = Materials(run_root, {"rules_file": str(rules_file)})
        state = StateStore(run_root, "99-libknow")

        # 签名同时包含需要 DataModel 的接口与完全无关的纯字符串接口（加 50 个噪声签名触发按批次筛选）。
        callables = [
            {"kind": "method", "name": "render", "owner": "biz.Engine", "package": "biz",
             "qualified_name": "biz.Engine.render", "modifiers": ["public"],
             "signature": "public func render(ctx: DataModelStruct): String"},
            {"kind": "method", "name": "trimText", "owner": "biz.TextUtil", "package": "biz",
             "qualified_name": "biz.TextUtil.trimText", "modifiers": ["public"],
             "signature": "public func trimText(s: String): String"},
        ] + [
            {"kind": "method", "name": f"pad{i}", "owner": "biz.Pad", "package": "biz",
             "qualified_name": f"biz.Pad.pad{i}", "modifiers": ["public"],
             "signature": f"public func pad{i}(): Unit"}
            for i in range(50)
        ]
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": callables})
        write_json(layout.materials / "project_materials.json", {"items": []})
        write_json(layout.materials / "context.json", {
            "mode": "static",
            "suites": {"NeedModelTest": {"summary": "m"}, "PlainTest": {"summary": "p"}},
        })
        write_text(layout.cangjie_skeleton_dir / "NeedModelTest_test.cj",
                   "package biz\nimport stdx.serialization.serialization.*\nclass NeedModelTest {}\n")
        write_text(layout.cangjie_skeleton_dir / "PlainTest_test.cj",
                   "package biz\nclass PlainTest {}\n")
        store.publish()

        members_table = {
            "members": [
                {"id": "NeedModelTest.java::NeedModelTest#testRender()", "role": "test", "owner": "NeedModelTest",
                 "name": "testRender", "original_body": "{ engine.render(model); }"},
                {"id": "PlainTest.java::PlainTest#testTrim()", "role": "test", "owner": "PlainTest",
                 "name": "testTrim", "original_body": "{ TextUtil.trimText(\"a\"); }"},
            ],
            "test_invocations": [],
        }
        m_need = {"source_member_id": "NeedModelTest.java::NeedModelTest#testRender()", "target_file": "NeedModelTest_test.cj",
                  "target_signature": "func testRender(): Unit", "fill_slot": "body", "slot_id": "S_NEED"}
        m_plain = {"source_member_id": "PlainTest.java::PlainTest#testTrim()", "target_file": "PlainTest_test.cj",
                   "target_signature": "func testTrim(): Unit", "fill_slot": "body", "slot_id": "S_PLAIN"}
        write_json(layout.java_skeleton_dir / "members.json", members_table)
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", [m_need, m_plain])
        store.publish()

        # 1. fragment_inputs 不再按整个项目盲目注入 stdx 示例。
        scheduler = MaterialScheduler(store)
        f_inputs = scheduler.fragment_inputs("99-libknow")
        self.assertNotIn("DataModelStruct", f_inputs["target_evidence"])

        # 2. 同项目两个批次：需要 DataModelStruct 的批次收到示例，无关批次不带该段且体积更小。
        units = {
            "NeedModelTest_test.cj": [("test", [m_need], 1)],
            "PlainTest_test.cj": [("test", [m_plain], 1)],
        }
        manifest = fragment_packets(
            store, units, state, members_table, [m_need, m_plain], "",
            env_versions={"cangjie_version": "1.2.0", "stdx_version": "1.2.0.1"},
        )
        by_file = {row["target_file"]: row for row in manifest}
        need_pkt = Path(by_file["NeedModelTest_test.cj"]["packet"]).read_text(encoding="utf-8")
        plain_pkt = Path(by_file["PlainTest_test.cj"]["packet"]).read_text(encoding="utf-8")
        self.assertIn("DataModelStruct().add(field<String>", need_pkt)
        self.assertNotIn("来源待确认", need_pkt)
        self.assertNotIn("DataModelStruct().add(field<String>", plain_pkt)
        self.assertLess(by_file["PlainTest_test.cj"]["packet_bytes"], by_file["NeedModelTest_test.cj"]["packet_bytes"])

        # 3. 仅短类型名命中且无 stdx 导入时标注来源待确认。
        write_text(layout.cangjie_skeleton_dir / "NeedModelTest_test.cj", "package biz\nclass NeedModelTest {}\n")
        m_unc = fragment_packets(
            store, {"NeedModelTest_test.cj": [("test", [m_need], 1)]}, state, members_table, [m_need], "",
            env_versions={"cangjie_version": "1.2.0", "stdx_version": "1.2.0.1"},
        )
        unc_pkt = Path(m_unc[0]["packet"]).read_text(encoding="utf-8")
        self.assertIn("来源待确认", unc_pkt)

        # 4. 工程定义了同名自定义 DataModelStruct 类型且无 stdx 导入时，不得误发 stdx 示例。
        write_json(layout.materials / "target_signatures.json", {
            "types": [{"kind": "class", "name": "DataModelStruct", "package": "biz.custom",
                       "qualified_name": "biz.custom.DataModelStruct", "modifiers": ["public"],
                       "signature": "public class DataModelStruct"}],
            "callables": callables,
        })
        m_custom = fragment_packets(
            store, {"NeedModelTest_test.cj": [("test", [m_need], 1)]}, state, members_table, [m_need], "",
            env_versions={"cangjie_version": "1.2.0", "stdx_version": "1.2.0.1"},
        )
        custom_pkt = Path(m_custom[0]["packet"]).read_text(encoding="utf-8")
        self.assertNotIn("DataModelStruct().add(field<String>", custom_pkt)
        delivery = read_json(layout.fragment_dir / "delivery_manifest.json")
        skipped_custom = delivery["batches"][m_custom[0]["batch_id"]]["excluded_counts"]["library_knowledge_skipped"]
        self.assertEqual(skipped_custom[0]["reason"], "custom_type_collision")

        # 5. SDK 版本不匹配时不投放不兼容示例。
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": callables})
        write_text(layout.cangjie_skeleton_dir / "NeedModelTest_test.cj",
                   "package biz\nimport stdx.serialization.serialization.*\nclass NeedModelTest {}\n")
        m_ver = fragment_packets(
            store, {"NeedModelTest_test.cj": [("test", [m_need], 1)]}, state, members_table, [m_need], "",
            env_versions={"cangjie_version": "0.53.18", "stdx_version": "0.53.18"},
        )
        ver_pkt = Path(m_ver[0]["packet"]).read_text(encoding="utf-8")
        self.assertNotIn("DataModelStruct().add(field<String>", ver_pkt)
        delivery_ver = read_json(layout.fragment_dir / "delivery_manifest.json")
        skipped_ver = delivery_ver["batches"][m_ver[0]["batch_id"]]["excluded_counts"]["library_knowledge_skipped"]
        self.assertEqual(skipped_ver[0]["reason"], "version_mismatch")

    def test_symbol_lookup_audit_classifies_gaps_packages_multi_queries_and_preserves_partial_on_interrupt(self):
        from fragment_workflow import translate_fragments

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_root = Path(tmp.name)
        layout = RunLayout(run_root)
        layout.ensure_base_dirs()

        rules_file = run_root / "rules.json"
        write_json(rules_file, {"rules": [{"id": "SYNTAX-01", "name": "基础语法", "tags": ["baseline"], "target": "t"}]})
        write_json(layout.context_dir / "index/project_schema.json", {"records": []})
        write_json(layout.materials / "target_signatures.json", {
            "types": [
                {"kind": "class", "name": "Engine", "package": "biz", "qualified_name": "biz.Engine",
                 "modifiers": ["public"], "signature": "public class Engine", "excerpt": "public class Engine { init() {} }"},
            ],
            "callables": [
                {"kind": "method", "name": "hiddenHelper", "owner": "biz.Engine", "package": "biz",
                 "qualified_name": "biz.Engine.hiddenHelper", "modifiers": ["protected"],
                 "signature": "protected func hiddenHelper(): Int64"},
                {"kind": "method", "name": "compile", "owner": "biz.Engine", "package": "biz",
                 "qualified_name": "biz.Engine.compile", "modifiers": ["public"],
                 "signature": "public func compile(s: String): Engine"},
            ],
        })
        write_json(layout.cangjie_skeleton_dir / "SamePkg_test.cj", {})
        write_text(layout.cangjie_skeleton_dir / "SamePkg_test.cj", "package biz\nclass SamePkg {}\n")
        write_text(layout.cangjie_skeleton_dir / "OtherPkg_test.cj", "package other\nclass OtherPkg {}\n")
        mappings = [
            {"source_member_id": "M1", "status": "mapped", "target_file": "SamePkg_test.cj",
             "target_signature": "func t1(): Unit", "fill_slot": "body", "slot_id": "S_SAME"},
            {"source_member_id": "M2", "status": "mapped", "target_file": "OtherPkg_test.cj",
             "target_signature": "func t2(): Unit", "fill_slot": "body", "slot_id": "S_OTHER"},
        ]
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", mappings)
        write_json(layout.cangjie_skeleton_dir / "member_audit.json", {
            "members": [{
                "source_member_id": "BaseTest.java::BaseTest#missingHelper()",
                "role": "helper", "name": "missingHelper", "disposition": "pending_review",
            }],
        })
        # 模拟 08 交付清单：biz.Engine 签名已发给 S_SAME，但 biz.Engine.compile 漏交。
        write_json(layout.fragment_dir / "delivery_manifest.json", {
            "shared_materials": {
                "sig:class:biz.Engine:11111111": {
                    "material_id": "sig:class:biz.Engine:11111111",
                    "category": "target_signature",
                    "qualified_name": "biz.Engine",
                },
            },
            "batches": {},
            "slots": {
                "S_SAME": {"shared_material_ids": ["sig:class:biz.Engine:11111111"]},
                "S_OTHER": {"shared_material_ids": []},
            },
        })

        store = Materials(run_root, {"rules_file": str(rules_file)})
        store.publish()
        scheduler = MaterialScheduler(store, query=lambda idx, qs: [])

        # 1. 单槽位一次请求多个符号，各自独立归类。
        hits1 = scheduler.symbols(
            queries=["biz.Engine", "biz.Engine.compile", "missingHelper", "totallyUnknownSym"],
            slot="S_SAME",
        )
        self.assertTrue(hits1)
        audit = read_json(layout.fragment_dir / "symbol_lookup_audit.json")
        by_q = {row["raw_query"]: row for row in audit["slots"]["S_SAME"][0]["queries"]}
        self.assertEqual(by_q["biz.Engine"]["category"], "signature_delivered_incomplete_evidence")
        self.assertTrue(by_q["biz.Engine"]["existing_evidence_ids"])
        self.assertTrue(by_q["biz.Engine"]["new_evidence_ids"])
        self.assertEqual(by_q["biz.Engine.compile"]["category"], "delivered_omission_recovered")
        self.assertEqual(by_q["missingHelper"]["category"], "skeleton_or_semantic_gap")
        self.assertTrue(by_q["missingHelper"]["source_basis"])
        self.assertEqual(by_q["totallyUnknownSym"]["category"], "index_miss_not_proven_absent")
        self.assertTrue(by_q["totallyUnknownSym"]["search_scope"])

        # 2. 同一符号重复查询无新证据 -> 停止补查并标 duplicate_no_new_evidence。
        hits_repeat = scheduler.symbols(queries=["biz.Engine.compile"], slot="S_SAME")
        self.assertEqual(hits_repeat, [])
        audit = read_json(layout.fragment_dir / "symbol_lookup_audit.json")
        rep_row = audit["slots"]["S_SAME"][1]["queries"][0]
        self.assertEqual(rep_row["category"], "duplicate_no_new_evidence")
        self.assertIsNotNone(rep_row["stop_reason"])

        # 3. 不同包同名受限成员（protected）：同包命中补发，跨包按 visibility_restricted 阻断。
        hits_same_prot = scheduler.symbols(queries=["biz.Engine.hiddenHelper"], slot="S_SAME")
        self.assertTrue(hits_same_prot)
        hits_other_prot = scheduler.symbols(queries=["biz.Engine.hiddenHelper"], slot="S_OTHER")
        self.assertEqual(hits_other_prot, [])
        audit = read_json(layout.fragment_dir / "symbol_lookup_audit.json")
        self.assertEqual(audit["slots"]["S_OTHER"][0]["queries"][0]["category"], "visibility_restricted")

        # 4. translate_fragments 端到端行为：有新证据仅重试受影响槽位；无新证据止损；中断时保留已完成响应。
        write_json(layout.materials / "project_materials.json", {"items": []})
        write_json(layout.materials / "context.json", {
            "mode": "static",
            "suites": {"SamePkg": {"summary": "s"}, "OtherPkg": {"summary": "o"}},
        })
        write_json(layout.java_skeleton_dir / "members.json", {
            "members": [
                {"id": "M1", "role": "test", "owner": "SamePkg", "name": "t1", "original_body": "{ a(); }"},
                {"id": "M2", "role": "test", "owner": "OtherPkg", "name": "t2", "original_body": "{ b(); }"},
            ],
            "test_invocations": [],
        })
        state = StateStore(run_root, "99-lookup")
        dispatched_slots: list[list[str]] = []

        def fake_agents(stage, jobs, schema, **kwargs):
            for job in jobs:
                dispatched_slots.append(list(job["slot_ids"]))
                if job["slot_ids"] == ["S_SAME"]:
                    if len(dispatched_slots) == 1:
                        write_json(Path(job["response"]), {
                            "items": [{"slot_id": "S_SAME", "status": "need_context", "queries": ["biz.Engine.compile"]}],
                        })
                    else:
                        write_json(Path(job["response"]), {
                            "items": [{"slot_id": "S_SAME", "status": "ok", "code": "assert(true)", "imports": []}],
                        })
                else:
                    # 模拟第二个批次写完响应后发生中断，必须保留已完成响应。
                    write_json(Path(job["response"]), {
                        "items": [{"slot_id": "S_OTHER", "status": "ok", "code": "assert(true)", "imports": []}],
                    })
                    raise RuntimeError("simulated interrupt after response")

        fresh_scheduler = MaterialScheduler(store, query=lambda idx, qs: [])
        # 清空已有 extra_context 使 S_SAME 首轮能拿到新证据。
        (layout.fragment_dir / "extra_context.json").unlink(missing_ok=True)
        channel = Mock(request_material=fresh_scheduler.request, request_agents=fake_agents, progress=Mock())
        with self.assertRaisesRegex(RuntimeError, "simulated interrupt"):
            translate_fragments(run_root, {"project_id": "99-lookup", "batching": {"max_methods": 12}}, state, channel)
        # 中断后已写出的 S_OTHER 响应被保留落盘。
        self.assertTrue((layout.fragment_dir / "results/S_OTHER.json").is_file())
        self.assertEqual(state.data["slots"]["S_OTHER"]["status"], "translated")

        # 继续运行：S_OTHER 已被中断前保留不再重派，仅 S_SAME 首次请求补查拿到新证据后重试一轮并完成。
        dispatched_slots.clear()
        translate_fragments(run_root, {"project_id": "99-lookup", "batching": {"max_methods": 12}}, state, channel)
        self.assertEqual(dispatched_slots, [["S_SAME"], ["S_SAME"]])
        self.assertTrue((layout.fragment_dir / "results/S_SAME.json").is_file())
