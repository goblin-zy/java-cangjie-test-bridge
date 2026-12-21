"""离线流程测试。只使用临时材料与模拟响应。"""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestrator"))
from common import StateStore, read_json, write_json, write_text
from communication import Channel, Handoff
from orchestrator import Pipeline, assess, tools


PASS = {"compile": {"status": "ok"}, "execution": {"exit_code": 0, "discovered_cases": 1},
        "comparison": {"tier_counts": {"PASS_VERIFIED": 1}}}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.state = StateStore(root, "demo")
        task = {"paths": {"java_project": str(root), "cangjie_business": str(root)}}
        self.flow = Pipeline(task, {"rules_file": str(root / "rules.json")}, root, self.state)

    def test_shared_classpath_keeps_order_and_excludes_agent(self):
        from common import java_classpath
        root = self.flow.root
        junit, extra, agent = [root / name for name in ("junit.jar", "extra.jar", "agent.jar")]
        for path in (junit, extra, agent):
            path.touch()
        cfg = dict(junit_console_jar=junit, extra_test_jars_dir=root, jacoco_agent_jar=agent)
        task = {"paths": {"java_extra_jars": [str(extra)]}}
        self.assertEqual(java_classpath(task, cfg), [str(junit.resolve()), str(extra.resolve())])
        extra.unlink()
        with self.assertRaises(FileNotFoundError):
            java_classpath(task, cfg)

    def test_local_function_and_following_statement_stay_intact(self):
        from batch_slicer import _clean_code_body
        body = "func local(x: String): String { return x }\ntry { local(\"a\") } catch (e: Exception) {}"
        self.assertEqual(_clean_code_body(body, "body"), body)

    def test_callback_adapter_is_available_only_for_simple_public_interfaces(self):
        from batch_slicer import callback_adapters
        interface = dict(kind="interface", name="Lookup", qualified_name="demo.Lookup", modifiers=["public"])
        method = dict(kind="method", owner="demo.Lookup", excerpt="func find(key: String): String")
        index = dict(types=[interface], callables=[method])
        name, body = callback_adapters(index)["demo.Lookup"]
        self.assertEqual(name, "TestAdapterLookup")
        self.assertIn("return this.on_find(key)", body)
        self.assertFalse(callback_adapters(dict(index, callables=[method, method])))
        interface["modifiers"] = ["private"]
        self.assertFalse(callback_adapters(index))

    def test_same_package_protected_constructor_keeps_access_label(self):
        from material_scheduler import relevant_c03_signatures
        owner = dict(kind="class", qualified_name="pkg.Part", package="pkg", owner="pkg",
                     name="Part", modifiers=["protected"], signature="class Part")
        init = dict(kind="constructor", qualified_name="pkg.Part.init", package="pkg", owner="pkg.Part",
                    name="init", modifiers=["public"], signature="init(value: String)")
        other = dict(init, name="size", kind="method", owner="pkg.Other", qualified_name="pkg.Other.size", signature="size()")
        index = dict(types=[owner], callables=[other, init])
        lines = relevant_c03_signatures("new Part(s); size()", index, limit=1, target_package="pkg")
        self.assertIn("[同包 protected] init(value: String)", lines[0])
        for package in ("foreign", None):
            lines = relevant_c03_signatures("new Part(s)", index, target_package=package)
            self.assertNotIn("Part", str(lines))
        owner["modifiers"] = ["private"]
        self.assertNotIn("Part", str(relevant_c03_signatures("Part", index, target_package="pkg")))

    def test_multi_callback_adapter_keeps_defaults_and_rejects_complex_methods(self):
        from batch_slicer import callback_adapters
        index = dict(types=[dict(kind="interface", name="Hook", qualified_name="a.Hook", modifiers=["public"])],
                     callables=[dict(kind="method", owner="a.Hook", excerpt=text) for text in (
                         "func start(x: String): Unit", "func stop(x: String): Bool",
                         "func ignore(_: String): Bool { return false }")])
        _, body = callback_adapters(index)["a.Hook"]
        self.assertIn("this.on_start(x)", body)
        self.assertIn("this.on_stop(x)", body)
        self.assertNotIn("on_ignore", body)
        index["callables"][0]["excerpt"] = "func start(x: String, y: String): Unit"
        self.assertFalse(callback_adapters(index))

    def test_symbol_cache_respects_package_boundary(self):
        flow = self.flow
        paths = flow.materials.paths
        write_json(paths["mapping"], [dict(slot_id=name, target_file=name + ".cj") for name in ["bank", "other"]])
        for name in ("bank", "other"):
            write_text(flow.layout.cangjie_skeleton_dir / (name + ".cj"), "package " + name)
        row = dict(name="Part", qualified_name="bank.Part", package="bank", modifiers=["protected"],
                   kind="class", signature="class Part")
        write_json(paths["signatures"], dict(types=[row], callables=[]))
        write_json(paths["java_index"], {})
        flow.scheduler.query = Mock(return_value=[])
        self.assertTrue(flow.scheduler.symbols(slot="bank", queries=["bank.Part"]))
        self.assertFalse(flow.scheduler.symbols(slot="other", queries=["bank.Part"]))

    def test_type_lookup_includes_direct_members_and_registration(self):
        from material_scheduler import target_symbol_evidence
        api = dict(name="Loader", qualified_name="a.Loader", signature="interface Loader")
        getter = dict(qualified_name="a.Loader.get", owner="a.Loader", signature="get(): String",
                      excerpt="func get(): String")
        register = dict(qualified_name="a.Builder.use", owner="a.Builder", signature="use(v: Loader)")
        index = dict(types=[api], callables=[getter, register])
        results = target_symbol_evidence("Loader", "a.Loader", [api], index)
        self.assertEqual({x["id"] for x in results}, {"a.Loader", "a.Loader.get", "a.Builder.use"})
        self.assertEqual(results[1]["detail"], getter["excerpt"])

    def test_visibility_and_review_status(self):
        from material_scheduler import project_notes, relevant_c03_signatures
        row = dict(name="run", kind="method", signature="run()", modifiers=["private"])
        self.assertFalse(relevant_c03_signatures("run()", {"callables": [row]}))
        material = dict(category="C03", status="conflict", content={"note": "test"})
        self.assertIn("conflict", project_notes({"items": [material]}, {"C03"}))

    def test_single_agent_group_preserves_order(self):
        from codex_runner import dispatch_single_group, response_ready
        root = self.flow.root
        schema = root / "schema.json"
        write_json(schema, {"type": "object", "required": ["slot_id"]})
        jobs = []
        for key in ("A", "B"):
            packet = root / (key + ".md")
            write_text(packet, key)
            jobs.append(dict(packet=packet, response=root / (key + ".json")))

        def respond(group, output_schema):
            self.assertEqual(len(group), 1)
            path = group[0]["response"]
            write_json(path, {"part_1": {"slot_id": "A"}})
            self.assertFalse(response_ready(path, output_schema))
            write_json(path, {"part_2": {"slot_id": "B"}, "part_1": {"slot_id": "A"}})
            self.assertTrue(response_ready(path, output_schema))
            return {"failed": []}

        dispatch_single_group("fix", jobs, schema, respond)
        self.assertEqual([read_json(j["response"])["slot_id"] for j in jobs], ["A", "B"])

    def test_unavailable_is_not_passed(self):
        decision = assess(PASS, {"status": "unavailable"}, self.state, False)
        self.assertEqual(decision["status"], "incomplete")
        self.assertFalse(decision["needs_fix"])

    def test_material_lookup_and_reuse(self):
        store = self.flow.materials
        write_json(store.paths["java_index"], {})
        write_json(store.paths["project"], {"items": [1, 2]})
        lookup = Mock(return_value=[{"query": "Account", "id": "A", "detail": "class Account"}])
        self.flow.scheduler.query = lookup
        request = self.flow.channel.request_material
        self.assertEqual(request("project"), store.paths["project"])
        for slot in ("s1", "s2"):
            self.assertEqual(request("symbols", slot=slot, queries=["Account"])[0]["id"], "A")
        lookup.assert_called_once()

    def test_handoff_stops_consumption(self):
        channel = Channel(self.flow.root, Mock(return_value={"pending": 1}), Mock())
        with self.assertRaises(Handoff):
            channel.request_agents("batch", [], None)

    def test_partial_requires_opt_in_and_no_structure_errors(self):
        report = dict(status="partial", blocked=["missing"], slots=1, errors=[])
        self.assertFalse(self.flow._allow_partial(report))
        self.flow.task["policy"] = {"diagnose_partial": True}
        self.assertTrue(self.flow._allow_partial(report))
        self.assertFalse(self.flow._allow_partial(dict(report, errors=["bad slot"])))

    def test_usage_guard_rejects_before_launch(self):
        flow = self.flow
        flow.task["codex"] = {"usage_limits": dict(packet_bytes=2, per_call=30, total=50)}
        packet = flow.root / "packet.md"
        write_text(packet, "too big")
        job = dict(packet=packet, response=flow.root / "response.json")
        with patch("codex_runner.invoke_codex_one") as invoke:
            with self.assertRaises(ValueError):
                flow.channel.request_agents("batch", [job], flow.root / "schema.json")
            invoke.assert_not_called()

    def test_reserve_before_first_call_and_stop_on_quota(self):
        flow = self.flow
        limits = dict(packet_bytes=100, per_call=30, total=20)
        flow.task["codex"] = {"usage_limits": limits}
        packet = flow.root / "packet.md"
        write_text(packet, "demo")
        jobs = [dict(packet=packet, response=flow.root / f"response{i}.json") for i in range(2)]
        def reject(*args, **kw):
            write_text(kw["log_file"], "ERROR: You've hit your usage limit.")
            return Mock(returncode=1)
        with patch("codex_runner.resolve_codex_command", return_value=["codex"]), \
             patch("codex_runner.run_cmd", side_effect=reject) as run:
            with self.assertRaisesRegex(RuntimeError, "预留"):
                flow.channel.request_agents("batch", jobs, flow.root / "schema.json")
            run.assert_not_called()
            limits["total"] = 60
            with self.assertRaises(RuntimeError):
                flow.channel.request_agents("batch", jobs, flow.root / "schema.json")
            run.assert_called_once()

    def test_builder_method_survives_signature_limit(self):
        from material_scheduler import relevant_c03_signatures
        index = {"callables": [
            dict(name="add", owner="Trie", kind="method", signature="add()"),
            dict(name="build", owner="TrieBuilder", kind="method", signature="build(): Trie")]}
        self.assertIn("build()", relevant_c03_signatures("Trie.builder().build()", index, limit=1)[0])

    def test_repeated_symbol_without_new_evidence(self):
        store = self.flow.materials
        write_json(store.paths["java_index"], {})
        query = self.flow.scheduler.query = Mock(side_effect=[
            [{"query": "a", "id": "A", "detail": "one"}], [],
            [{"query": "b", "id": "B", "detail": "two"}]])
        lookup = self.flow.scheduler.symbols
        self.assertTrue(lookup(slot="S", queries=["a"]))
        self.assertEqual(lookup(slot="S", queries=["a", "missing"]), [])
        self.assertEqual(lookup(slot="S", queries=["missing"]), [])
        self.assertTrue(lookup(slot="S", queries=["b"]))
        self.assertEqual(query.call_count, 3)
        self.assertEqual(len(read_json(store.paths["extra_context"])["S"]), 2)

    def test_disabled_static_does_not_start_review(self):
        self.flow.task["policy"] = {"static_validation": "disabled"}
        self.flow.static = Mock()
        self.flow.runtime = Mock(return_value=PASS)
        self.assertEqual(self.flow.verify()["status"], "incomplete")
        self.flow.static.assert_not_called()

    def test_only_plain_test_shards_can_be_rendered_without_a_model(self):
        root = self.flow.root
        job = dict(target_file="Demo_test.cj", class_name="Demo", response=root / "out.json",
                   target_package="demo", part_index=2, slots_by_member={"m": "C001_T002"})
        member = dict(id="m", name="testOne", role="test", return_type="void",
                      parameters=[], annotations=[{"source": "@Test"}])
        members = {"members": [member]}
        self.assertEqual(tools.render_plain_test_parts([job], members), [])
        data = read_json(job["response"])
        self.assertIn("FRAGMENT_BEGIN:C001_T002", data["cangjie_skeleton"])
        self.assertEqual(data["member_mapping"][0]["source_member_id"], "m")
        for changes in ({"parameters": ["int"]}, {"annotations": [{"source": "@Test(expected=E.class)"}]}):
            self.assertEqual(tools.render_plain_test_parts([job], {"members": [{**member, **changes}]}), [job])
        base = {**job, "part_index": 1}
        self.assertEqual(tools.render_plain_test_parts([base], members), [base])

    def test_native_skeleton_packets_and_mapping(self):
        flow = self.flow
        paths = flow.materials.paths
        write_json(paths["scope"], {"selected_test_files": ["Demo.java"]})
        write_json(paths["members"], dict(
            files=[dict(source_file="Demo.java", skeleton_file="skeleton/Demo.java")],
            members=[dict(id="M", role="test", kind="method", source_location={"file": "Demo.java"})]))
        write_text(flow.layout.java_skeleton_dir / "skeleton/Demo.java", "class Demo {}")
        for key in ("project", "rules", "signatures"):
            write_json(paths[key], {"marker": "fixture-" + key})

        def answer(stage, jobs, schema):
            job, = jobs
            self.assertEqual(stage, "05_skeleton")
            text = job["packet"].read_text(encoding="utf8")
            for token in ("fixture-project", "fixture-rules", "class Demo {}", "`M`"):
                self.assertIn(token, text)
            write_json(job["response"], dict(target_file=job["target_file"], cangjie_skeleton="package demo",
                       member_mapping=[dict(source_member_id="M", slot_id="C001_T001")]))
            return {}

        flow.channel.agents = answer
        with patch.object(tools, "run_skeleton_checker", return_value=dict(exit_code=0, status="passed")):
            flow.skeleton()
        row, = flow.materials.read("mapping")
        self.assertEqual(row["source_execution_class"], "Demo")

    def test_feedback_import_without_other_business_tools(self):
        import subprocess
        folder = Path(__file__).resolve().parents[1] / "tools/support/feedback-retranslator"
        subprocess.run([sys.executable, "-I", "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); import feedback_retranslator; "
                        "assert not {'batch_slicer', 'runtime_verifier', 'codex_runner'} & sys.modules.keys()",
                        str(folder)], check=True)

    def test_scheduler_packs_infra_tests_context_retry_and_fix(self):
        flow = self.flow
        paths = flow.materials.paths
        flow.task["project_id"] = "demo"
        members = [dict(id="H", name="setup", role="helper", owner="Sample", original_body="{ prepare(); }"),
                   dict(id="T", name="check", role="test", owner="Sample", original_body="{ execute(); }")]
        write_json(paths["members"], {"members": members})
        write_json(paths["mapping"], [
            dict(status="mapped", slot_id=m["id"], source_member_id=m["id"], target_file="Sample_test.cj",
                 target_signature=m["name"], fill_slot="body") for m in members])
        write_text(flow.layout.cangjie_skeleton_dir / "Sample_test.cj", "package sample")
        for key in ["project", "context", "rules", "signatures", "java_index"]:
            write_json(paths[key], {"marker": "fixture-" + key})
        flow.scheduler.query = Mock(return_value=[dict(query="Sample.execute", id="execute", detail="extra-body")])
        packets = []

        def answer(stage, jobs, schema, **options):
            job, = jobs
            sid, = job["slot_ids"]
            text = Path(job["packet"]).read_text(encoding="utf8")
            packets.append((sid, text))
            self.assertLessEqual(len(packets), 3)
            status = "need_context" if len(packets) == 2 else "ok"
            item = dict(slot_id=sid, status=status, code="translated" + sid + "()",
                        imports=[], queries=["Sample.execute"], note="")
            write_json(Path(job["response"]), dict(batch_id=job["batch_id"], items=[item]))
            return {}

        flow.channel.agents = answer
        tools.translate_fragments(flow.root, flow.task, self.state, flow.channel)
        self.assertEqual([sid for sid, _ in packets], ["H", "T", "T"])
        for _, text in packets:
            self.assertIn("fixture-project", text)
            self.assertIn("fixture-context", text)
        self.assertIn("translatedH()", packets[1][1])
        self.assertNotIn("extra-body", packets[1][1])
        self.assertIn("extra-body", packets[2][1])
        write_json(flow.layout.compile_report, dict(failed_slots=["T"], diagnostics=[
            dict(slot_id="T", line=3, message="compile-error")]))
        job, = tools.build_fix_packets(flow.root, flow.channel.request_material, self.state, round_no=1)
        text = job["packet"].read_text(encoding="utf8")
        for expected in ["execute();", "translatedT()", "compile-error"]:
            self.assertIn(expected, text)

        write_json(job["response"], dict(slot_id="T", verdict="fixed", code="@Assert(true)",
                                         imports=["import std.unittest.*;"], explanation="ok"))
        self.assertEqual(tools.apply_fix_responses(flow.root, [job], self.state), 1)
        self.assertEqual(read_json(paths["slots"] / "T.json")["imports"], ["std.unittest.*"])

    def test_repair_reassembles_without_initial_translation(self):
        flow = self.flow
        write_json(flow.materials.paths["signatures"], {})
        flow.runtime = Mock(side_effect=[{"compile": {"status": "compile_failed"}}, PASS])
        flow.static = Mock(side_effect=[{"status": "failed", "issues": [{"slot_id": "S", "message": "error"}]},
                                        {"status": "passed"}])
        flow.channel.request_agents = Mock()
        flow.assemble = Mock()
        flow.translate = Mock()
        with patch.object(tools, "build_fix_packets", return_value=[{"slot_id": "S"}]) as build, \
             patch.object(tools, "apply_fix_responses", return_value=1):
            self.assertEqual(flow.verify()["status"], "passed")
        self.assertEqual(build.call_args.kwargs["static_issues"][0]["slot_id"], "S")
        flow.assemble.assert_called_once()
        flow.translate.assert_not_called()
        self.assertEqual(flow.runtime.call_count, 2)
        self.assertEqual(flow.static.call_count, 2)
