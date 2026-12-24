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

    def test_partial_skeleton_allowed_by_default_only_without_structure_errors(self):
        report = dict(status="partial", blocked=["missing"], slots=1, errors=[])
        # 默认按工具契约放行：0 结构错误、受阻成员有原因、仍有有效槽位。
        self.assertTrue(self.flow._allow_partial(report))
        self.assertFalse(self.flow._allow_partial(dict(report, errors=["bad slot"])))
        self.assertFalse(self.flow._allow_partial(dict(report, slots=0)))
        self.assertFalse(self.flow._allow_partial(dict(report, missing_invocations=["A#t()"])))
        self.assertFalse(self.flow._allow_partial(dict(report, status="failed")))
        # 显式严格门禁时阻断；旧键 diagnose_partial=True 仍可放行。
        self.flow.task["policy"] = {"skeleton_partial": "block"}
        self.assertFalse(self.flow._allow_partial(report))
        self.flow.task["policy"] = {"skeleton_partial": "block", "diagnose_partial": True}
        self.assertTrue(self.flow._allow_partial(report))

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

    def test_eight_legacy_task_configs_match_resolved_configs(self):
        from common import CONFIGS_DIR, resolve_legacy_task_config, resolve_task_config

        legacy_files = sorted(CONFIGS_DIR.glob("task_*.json"))
        self.assertEqual(len(legacy_files), 8)
        pure_runs = self.flow.root / "never_created_runs"
        for cfg_file in legacy_files:
            raw = read_json(cfg_file)
            pid = raw["project_id"]
            old_task, old_env = resolve_legacy_task_config(cfg_file)
            new_task, new_env = resolve_task_config(pid)
            self.assertEqual(new_task, old_task, f"{pid} 任务字段与旧配置不一致")
            self.assertEqual(new_env, old_env, f"{pid} 环境字段与旧配置不一致")
            self.assertNotIn("exclude_add", new_task["scope"])
            # 纯计算不得创建运行目录或快照文件。
            resolve_task_config(pid, runs_dir=pure_runs)
            self.assertFalse(pure_runs.exists())
        for no_diff in ("03-jmustache", "05-diff-utils", "07-levenshtein"):
            self.assertFalse((CONFIGS_DIR / "projects" / f"{no_diff}.json").exists())

    def test_discover_and_resolve_minimal_sample_project(self):
        from common import discover_benchmark_projects, resolve_project_id, resolve_task_config

        bench = self.flow.root / "benchmarks"
        (bench / "99-sample" / "java").mkdir(parents=True)
        (bench / "99-sample" / "cangjie").mkdir(parents=True)
        (bench / "98-broken" / "java").mkdir(parents=True)
        runs = self.flow.root / "runs"

        found = discover_benchmark_projects(benchmarks_dir=bench, projects_dir=self.flow.root / "projects")
        by_id = {row["project_id"]: row for row in found}
        self.assertTrue(by_id["99-sample"]["complete"])
        self.assertIsNone(by_id["99-sample"]["override_file"])
        self.assertFalse(by_id["98-broken"]["complete"])
        self.assertEqual(resolve_project_id("99", benchmarks_dir=bench), "99-sample")
        with self.assertRaisesRegex(ValueError, "多个匹配"):
            resolve_project_id("9", benchmarks_dir=bench)
        with self.assertRaisesRegex(ValueError, "未找到项目"):
            resolve_project_id("77", benchmarks_dir=bench)

        task, env = resolve_task_config("99-sample", benchmarks_dir=bench,
                                        projects_dir=self.flow.root / "projects", runs_dir=runs)
        self.assertEqual(task["project_id"], "99-sample")
        self.assertEqual(task["paths"]["java_project"], str((bench / "99-sample" / "java").resolve()))
        self.assertEqual(task["paths"]["cangjie_business"], str((bench / "99-sample" / "cangjie").resolve()))
        self.assertEqual(task["scope"]["java_release"], 17)
        self.assertIn("java_home", env)
        self.assertFalse(runs.exists())

    def test_config_overrides_merge_nested_preserve_falsy_and_resolve_paths_per_source(self):
        from common import resolve_task_config

        root = self.flow.root
        user_dir = root / "caller"
        user_dir.mkdir()
        task, _ = resolve_task_config(
            "01-jsoup",
            overrides={
                "paths": {"java_project": "./custom_java", "run_dir": "./out/run-001"},
                "scope": {"exclude_add": ["**/SlowTest.java", "build/**"]},
                "codex": {"fix_model": "custom-fix-model", "max_fix_rounds": 0},
                "policy": {"context_static_only": False, "retranslate_weak_warnings": False},
            },
            override_base_dir=user_dir,
        )
        # 单独覆盖 fix_model 后其余模型及超时不变，且显式 0 / False 保留。
        self.assertEqual(task["codex"]["fix_model"], "custom-fix-model")
        self.assertEqual(task["codex"]["draft_model"], "gpt-6.3-astra")
        self.assertEqual(task["codex"]["skeleton_model"], "gpt-6.2-sol")
        self.assertEqual(task["codex"]["translation_model"], "gpt-6.2-sol")
        self.assertEqual(task["codex"]["max_fix_rounds"], 0)
        self.assertEqual(task["codex"]["stage_timeouts"]["project_materials"], 900)
        self.assertFalse(task["policy"]["context_static_only"])
        self.assertEqual(task["paths"]["java_project"], str((user_dir / "custom_java").resolve()))
        self.assertEqual(task["paths"]["run_dir"], str((user_dir / "out/run-001").resolve()))
        self.assertEqual(task["scope"]["exclude"], [
            "target/**", "build/**", "**/*Benchmark*.java", "**/BuildEntities.java", "**/SlowTest.java",
        ])
        self.assertNotIn("exclude_add", task["scope"])

        # 显式空列表整体替换原排除列表。
        cleared, _ = resolve_task_config("01-jsoup", overrides={"scope": {"exclude": []}})
        self.assertEqual(cleared["scope"]["exclude"], [])

    def test_run_allocation_increments_skips_gaps_ignores_legacy_and_handles_concurrency(self):
        from concurrent.futures import ThreadPoolExecutor
        from common import allocate_run_dir

        runs = self.flow.root / "runs_alloc"
        proj_runs = runs / "99-demo"
        (proj_runs / "run-optimized").mkdir(parents=True)
        (proj_runs / "run-001").mkdir()
        (proj_runs / "run-003").mkdir()

        fourth = allocate_run_dir("99-demo", runs_dir=runs)
        self.assertEqual(fourth.name, "run-004")

        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(allocate_run_dir, "99-demo", runs_dir=runs) for _ in range(8)]
            allocated = [fut.result().name for fut in futs]
        self.assertEqual(len(set(allocated)), 8)
        self.assertEqual(sorted(allocated), [f"run-{i:03d}" for i in range(5, 13)])

    def test_two_consecutive_runs_preserve_first_run_hashes_and_exclude_secrets(self):
        import os
        from common import CONFIGS_DIR, create_new_run, sha256_bytes
        from orchestrator import prepare_command_context

        root = self.flow.root
        bench = root / "bench_iso"
        (bench / "99-demo" / "java").mkdir(parents=True)
        (bench / "99-demo" / "cangjie").mkdir(parents=True)
        runs = root / "runs_iso"

        def dir_hashes(folder: Path) -> dict[str, str]:
            return {
                p.relative_to(folder).as_posix(): sha256_bytes(p.read_bytes())
                for p in sorted(folder.rglob("*")) if p.is_file()
            }

        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-secret-token-should-not-appear"}):
            _, _, run1 = create_new_run(
                "99-demo", benchmarks_dir=bench, projects_dir=root / "no_proj", runs_dir=runs,
                defaults_path=CONFIGS_DIR / "defaults.json",
            )
            self.assertEqual(run1.name, "run-001")
            snap_text = (run1 / "work/task_config.snapshot.json").read_text(encoding="utf-8")
            self.assertNotIn("sk-secret-token-should-not-appear", snap_text)
            self.assertNotIn("OPENAI_API_KEY", snap_text)
            self.assertIn("environment", read_json(run1 / "work/task_config.snapshot.json")["run_meta"])

            before_hashes = dir_hashes(run1)
            # 独立 discover 默认使用临时目录，不占用正式轮次也不影响后续 run。
            _, _, disc_root, cleanup = prepare_command_context(
                "discover", project="99-demo", benchmarks_dir=bench,
                projects_dir=root / "no_proj", runs_dir=runs,
            )
            try:
                self.assertFalse(disc_root.is_relative_to(runs))
            finally:
                cleanup.cleanup()

            _, _, run2 = create_new_run(
                "99-demo", benchmarks_dir=bench, projects_dir=root / "no_proj", runs_dir=runs,
                defaults_path=CONFIGS_DIR / "defaults.json",
            )
            self.assertEqual(run2.name, "run-002")
            self.assertEqual(dir_hashes(run1), before_hashes)

    def test_status_on_missing_run_creates_no_files_and_continuation_keeps_original_snapshot(self):
        from common import CONFIGS_DIR, create_new_run, load_existing_run, load_task_and_env
        from orchestrator import prepare_command_context

        root = self.flow.root
        bench = root / "bench_cont"
        (bench / "99-demo" / "java").mkdir(parents=True)
        (bench / "99-demo" / "cangjie").mkdir(parents=True)
        runs = root / "runs_cont"
        custom_defaults = root / "defaults.json"
        base_defaults = read_json(CONFIGS_DIR / "defaults.json")
        base_defaults["env_profile"] = str((CONFIGS_DIR / "env_profile.json").resolve())
        base_defaults["codex"]["draft_model"] = "old-draft-model"
        base_defaults["codex"]["fix_model"] = "old-fix-model"
        write_json(custom_defaults, base_defaults)

        # 对不存在的轮次查状态绝不创建任何目录或文件。
        with self.assertRaises(FileNotFoundError):
            prepare_command_context(
                "status", project="99-demo", run="999",
                benchmarks_dir=bench, projects_dir=root / "no_proj",
                runs_dir=runs, defaults_path=custom_defaults,
            )
        self.assertFalse(runs.exists())

        _, _, run1 = create_new_run(
            "99-demo", benchmarks_dir=bench, projects_dir=root / "no_proj",
            runs_dir=runs, defaults_path=custom_defaults,
        )
        orig_snapshot_bytes = (run1 / "work/task_config.snapshot.json").read_bytes()

        # 改写全局默认模型，继续运行旧轮次必须保留原快照模型。
        base_defaults["codex"]["draft_model"] = "new-global-draft"
        base_defaults["codex"]["fix_model"] = "new-global-fix"
        write_json(custom_defaults, base_defaults)

        with self.assertRaisesRegex(ValueError, "必须明确指定轮次"):
            prepare_command_context(
                "skeleton", project="99-demo", run=None,
                benchmarks_dir=bench, projects_dir=root / "no_proj",
                runs_dir=runs, defaults_path=custom_defaults,
            )
        with self.assertRaisesRegex(FileNotFoundError, "缺少前置关键文件"):
            prepare_command_context(
                "skeleton", project="99-demo", run="001",
                benchmarks_dir=bench, projects_dir=root / "no_proj",
                runs_dir=runs, defaults_path=custom_defaults,
            )

        for rel in (
            "work/01-test-scope/selected_tests.json",
            "work/02-java-skeleton/members.json",
            "materials/project_materials.json",
            "materials/target_signatures.json",
            "materials/context.json",
        ):
            write_json(run1 / rel, {"ok": True})

        cont_task, _, cont_root, _ = prepare_command_context(
            "skeleton", project="99-demo", run="001",
            benchmarks_dir=bench, projects_dir=root / "no_proj",
            runs_dir=runs, defaults_path=custom_defaults,
        )
        self.assertEqual(cont_root, run1)
        self.assertEqual(cont_task["codex"]["draft_model"], "old-draft-model")
        self.assertEqual(cont_task["codex"]["fix_model"], "old-fix-model")
        self.assertEqual((run1 / "work/task_config.snapshot.json").read_bytes(), orig_snapshot_bytes)

        # 只读 status 默认取最新轮次，不改写快照。
        st_task, _, st_root, _ = prepare_command_context(
            "status", project="99-demo", run=None,
            benchmarks_dir=bench, projects_dir=root / "no_proj",
            runs_dir=runs, defaults_path=custom_defaults,
        )
        self.assertEqual(st_root, run1)
        self.assertEqual(st_task["codex"]["fix_model"], "old-fix-model")

        # 项目不匹配必须拒绝。
        with self.assertRaisesRegex(ValueError, "项目不匹配"):
            load_existing_run(run1, expected_project_id="other-proj")

        # 旧 --config 续跑同样不得覆盖既有快照或替换模型。
        legacy_cfg = root / "legacy_task.json"
        legacy_data = read_json(run1 / "work/task_config.snapshot.json")
        legacy_data["codex"]["fix_model"] = "mutated-legacy-fix"
        write_json(legacy_cfg, legacy_data)
        loaded_task, _, _ = load_task_and_env(legacy_cfg, fresh=False, readonly=False)
        self.assertEqual(loaded_task["codex"]["fix_model"], "old-fix-model")
        self.assertEqual((run1 / "work/task_config.snapshot.json").read_bytes(), orig_snapshot_bytes)

    def test_precheck_blocks_04_missing_dep_broken_java_and_missing_jar_without_model_calls(self):
        from common import resolve_task_config

        root = self.flow.root
        # 1. 04-chardet 缺少额外仓颉依赖目录 charset4cj -> 阻塞拦截，后续预编译标记 skipped，零模型调用。
        t04, e04 = resolve_task_config("04-chardet", runs_dir=root / "runs_04")
        rep04 = tools.run_project_precheck(t04, e04)
        self.assertEqual(rep04["status"], "failed")
        by_name04 = {item["name"]: item for item in rep04["checks"]}
        self.assertEqual(by_name04["cangjie_deps"]["status"], "failed")
        self.assertIn("charset4cj", str(by_name04["cangjie_deps"]["path"]))
        self.assertEqual(by_name04["java_precompile"]["status"], "skipped")
        self.assertEqual(by_name04["cangjie_precompile"]["status"], "skipped")

        run04 = root / "prep_04"
        run04.mkdir()
        t04["paths"]["run_dir"] = str(run04)
        pipe04 = Pipeline(t04, e04, run04, StateStore(run04, "04-chardet"))
        with patch.object(tools, "generate_project") as gen_mock, patch.object(pipe04.channel, "agents") as agent_mock:
            with self.assertRaisesRegex(RuntimeError, "项目预检查未通过"):
                pipe04.prepare()
        gen_mock.assert_not_called()
        agent_mock.assert_not_called()

        # 2. 临时损坏的 Java 文件 -> java_precompile 失败，cangjie_precompile 标记 skipped，零模型调用。
        broken_bench = root / "bench_broken"
        write_text(broken_bench / "90-bad/java/src/main/java/demo/Calc.java",
                   "package demo; public class Calc { broken syntax !!! }")
        write_text(broken_bench / "90-bad/java/src/test/java/demo/CalcTest.java",
                   "package demo; import org.junit.jupiter.api.Test; public class CalcTest { @Test void ok() {} }")
        write_text(broken_bench / "90-bad/cangjie/src/calc.cj",
                   "package demo\npublic func add(a: Int64, b: Int64): Int64 { a + b }\n")
        run_bad = root / "prep_bad"
        run_bad.mkdir()
        tbad, ebad = resolve_task_config(
            "90-bad", benchmarks_dir=broken_bench, projects_dir=root / "no_proj",
            overrides={"paths": {"run_dir": str(run_bad)}},
        )
        pipe_bad = Pipeline(tbad, ebad, run_bad, StateStore(run_bad, "90-bad"))
        with patch.object(tools, "generate_project") as gen_mock, patch.object(pipe_bad.channel, "agents") as agent_mock:
            with self.assertRaisesRegex(RuntimeError, "java_precompile"):
                pipe_bad.prepare()
        gen_mock.assert_not_called()
        agent_mock.assert_not_called()
        saved_bad = read_json(run_bad / "work/00-precheck/precheck_report.json")
        by_name_bad = {item["name"]: item for item in saved_bad["checks"]}
        self.assertEqual(by_name_bad["java_precompile"]["status"], "failed")
        self.assertEqual(by_name_bad["cangjie_precompile"]["status"], "skipped")

        # 3. 缺 JAR -> java_jars 经共用 java_classpath 失败，后续预编译标记 skipped，零模型调用。
        write_text(broken_bench / "90-bad/java/src/main/java/demo/Calc.java",
                   "package demo; public class Calc { public static int add(int a, int b) { return a + b; } }")
        run_jar = root / "prep_jar"
        run_jar.mkdir()
        tjar, ejar = resolve_task_config(
            "90-bad", benchmarks_dir=broken_bench, projects_dir=root / "no_proj",
            overrides={"paths": {"run_dir": str(run_jar), "java_extra_jars": [str(root / "missing-dep.jar")]}},
        )
        pipe_jar = Pipeline(tjar, ejar, run_jar, StateStore(run_jar, "90-bad"))
        with patch.object(tools, "generate_project") as gen_mock, patch.object(pipe_jar.channel, "agents") as agent_mock:
            with self.assertRaisesRegex(RuntimeError, "java_jars"):
                pipe_jar.prepare()
        gen_mock.assert_not_called()
        agent_mock.assert_not_called()
        saved_jar = read_json(run_jar / "work/00-precheck/precheck_report.json")
        by_name_jar = {item["name"]: item for item in saved_jar["checks"]}
        self.assertEqual(by_name_jar["java_jars"]["status"], "failed")
        self.assertEqual(by_name_jar["java_precompile"]["status"], "skipped")
        self.assertEqual(by_name_jar["cangjie_precompile"]["status"], "skipped")

    def test_precheck_passes_03_without_creating_formal_run_dir(self):
        from common import resolve_task_config
        from orchestrator import prepare_command_context

        unused_runs = self.flow.root / "runs_check_only"
        task, env, root, _ = prepare_command_context("check", project="03", runs_dir=unused_runs)
        self.assertIsNone(root)
        report = tools.run_project_precheck(task, env)
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(report["selected"], {"selected_tests": 2, "support_files": 4})
        self.assertTrue(all(item["status"] == "passed" for item in report["checks"]))
        self.assertFalse(unused_runs.exists())
        # 确认 resolve_task_config 同样零写盘。
        resolve_task_config("03-jmustache", runs_dir=unused_runs)
        self.assertFalse(unused_runs.exists())

    def test_sa_entry_list_check_status_zero_model_calls_and_clear_error_hints(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from common import CONFIGS_DIR, WORKSPACE_ROOT

        if str(WORKSPACE_ROOT) not in sys.path:
            sys.path.insert(0, str(WORKSPACE_ROOT))
        import sa

        unused_runs = self.flow.root / "sa_unused_runs"
        with patch("codex_runner.invoke_codex_one") as model_mock:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc_list = sa.dispatch_action("list", runs_dir=unused_runs)
            self.assertEqual(rc_list, 0)
            self.assertIn("03-jmustache", out.getvalue())
            self.assertIn("04-chardet", out.getvalue())
            self.assertFalse(unused_runs.exists())

            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc_chk04 = sa.dispatch_action("check", "04", runs_dir=unused_runs)
            self.assertEqual(rc_chk04, 1)
            self.assertIn("charset4cj", out.getvalue())
            self.assertFalse(unused_runs.exists())

            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc_st = sa.dispatch_action("status", "03", run="999", runs_dir=unused_runs)
            self.assertEqual(rc_st, 1)
            self.assertIn("轮次不存在", err.getvalue())
            self.assertFalse(unused_runs.exists())

            # 未知编号、重复前缀、缺少环境均给出明确可执行提示。
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(sa.dispatch_action("check", "999", runs_dir=unused_runs), 1)
            self.assertIn("未找到项目", err.getvalue())

            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(sa.dispatch_action("check", "0", runs_dir=unused_runs), 1)
            self.assertIn("多个匹配", err.getvalue())

            bad_env = self.flow.root / "bad_env.json"
            write_json(bad_env, {"python_bin": str(self.flow.root / "no_python.exe"),
                                 "java_home": str(self.flow.root / "no_jdk")})
            bad_def = self.flow.root / "bad_defaults.json"
            d = read_json(CONFIGS_DIR / "defaults.json")
            d["env_profile"] = str(bad_env)
            write_json(bad_def, d)
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(sa.dispatch_action("check", "03", defaults_path=bad_def, runs_dir=unused_runs), 1)
            self.assertIn("初始化环境.bat", err.getvalue())

            # 交互菜单与命令行复用 dispatch_action。
            out = io.StringIO()
            with patch("builtins.input", side_effect=["1", "0"]), redirect_stdout(out):
                self.assertEqual(sa.interactive_menu(runs_dir=unused_runs), 0)
            self.assertIn("03-jmustache", out.getvalue())
            model_mock.assert_not_called()

    def test_sa_bat_runs_from_non_repo_working_directory(self):
        import subprocess
        from common import WORKSPACE_ROOT

        if sys.platform != "win32":
            self.skipTest("Windows BAT launcher test")
        bat = WORKSPACE_ROOT / "启动SA.bat"
        self.assertTrue(bat.is_file())
        proc = subprocess.run(
            ["cmd.exe", "/c", str(bat), "list"],
            cwd=tempfile.gettempdir(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("03-jmustache", proc.stdout)

    def test_candidate_audit_covers_explicit_abstract_excluded_plain_and_03_inherited_subclasses(self):
        from common import WORKSPACE_ROOT, resolve_task_config
        from orchestrator import do_discover

        # 1. 03-jmustache：保持既有 2 入口 + 4 支持选择不变，且所有候选（含两个参数化子类）去向明确。
        t03, _ = resolve_task_config("03-jmustache", runs_dir=self.flow.root / "runs_audit_03")
        run03 = self.flow.root / "audit_03"
        run03.mkdir()
        selected03 = do_discover(t03, run03, StateStore(run03, "03-jmustache"))
        self.assertEqual(selected03["counts"], {"selected_tests": 2, "support_files": 4})
        audit03 = read_json(run03 / "work/01-test-scope/candidate_audit.json")
        by_name03 = {Path(row["path"]).name: row for row in audit03["candidates"]}
        self.assertEqual(by_name03["MustacheTest.java"]["role"], "selected_test")
        self.assertEqual(by_name03["ThreadSafetyTest.java"]["role"], "selected_test")
        self.assertEqual(by_name03["SharedTests.java"]["role"], "abstract_test_base")
        self.assertTrue(by_name03["SharedTests.java"]["is_support"])
        self.assertEqual(by_name03["Spec.java"]["role"], "support_only")
        self.assertEqual(by_name03["SpecAwareTemplateLoader.java"]["role"], "support_only")
        self.assertEqual(by_name03["SpecTest.java"]["role"], "abstract_test_base")
        self.assertTrue(by_name03["SpecTest.java"]["is_support"])
        for sub in ("CustomSpecTest.java", "OfficialSpecTest.java"):
            self.assertEqual(by_name03[sub]["role"], "inherited_test_pending")
            self.assertTrue(by_name03[sub]["parameterized"])
            self.assertTrue(by_name03[sub]["inherits_test_from"].endswith("SpecTest.java"))
            self.assertTrue(by_name03[sub]["review_reason"])

        # 2. 通用合成样例：覆盖普通测试、抽象父类+继承子类、排除规则、显式选择四种场景。
        proj = self.flow.root / "proj_audit"
        write_text(proj / "src/test/java/demo/PlainTest.java",
                   "package demo; import org.junit.Test; public class PlainTest { Helper h; @Test public void ok() {} }")
        write_text(proj / "src/test/java/demo/Helper.java",
                   "package demo; public class Helper {}")
        write_text(proj / "src/test/java/demo/UnusedUtil.java",
                   "package demo; public class UnusedUtil {}")
        write_text(proj / "src/test/java/demo/AbstractBaseTest.java",
                   "package demo; import org.junit.Test; public abstract class AbstractBaseTest { @Test public void base() {} }")
        write_text(proj / "src/test/java/demo/SubSpecTest.java",
                   "package demo; import org.junit.runner.RunWith; import org.junit.runners.Parameterized; "
                   "@RunWith(Parameterized.class) public class SubSpecTest extends AbstractBaseTest {}")
        write_text(proj / "src/test/java/demo/SlowPerfTest.java",
                   "package demo; import org.junit.Test; public class SlowPerfTest { @Test public void perf() {} }")

        auto_res = tools.discover_tests(proj, {"test_files": "auto", "exclude": ["**/*PerfTest.java"]})
        auto_by = {Path(row["path"]).name: row for row in auto_res["candidate_audit"]}
        self.assertEqual(auto_by["PlainTest.java"]["role"], "selected_test")
        self.assertEqual(auto_by["Helper.java"]["role"], "support_only")
        self.assertEqual(auto_by["UnusedUtil.java"]["role"], "unreferenced_helper")
        self.assertEqual(auto_by["AbstractBaseTest.java"]["role"], "abstract_test_base")
        self.assertEqual(auto_by["SubSpecTest.java"]["role"], "inherited_test_pending")
        self.assertEqual(auto_by["SubSpecTest.java"]["inherits_test_from"], "src/test/java/demo/AbstractBaseTest.java")
        self.assertEqual(auto_by["SlowPerfTest.java"]["role"], "excluded_by_rule")
        self.assertEqual(auto_by["SlowPerfTest.java"]["matched_exclude_rules"], ["**/*PerfTest.java"])

        explicit_res = tools.discover_tests(
            proj,
            {"test_files": ["src/test/java/demo/SlowPerfTest.java"], "exclude": ["**/*PerfTest.java"]},
        )
        exp_by = {Path(row["path"]).name: row for row in explicit_res["candidate_audit"]}
        self.assertEqual(exp_by["SlowPerfTest.java"]["role"], "selected_test")
        self.assertEqual(exp_by["PlainTest.java"]["role"], "not_in_explicit_scope")

    def test_junit_discovery_counts_actual_parameterized_instances(self):
        from common import resolve_task_config

        proj = self.flow.root / "proj_param"
        write_text(
            proj / "src/test/java/demo/BaseParamTest.java",
            "package demo;\nimport org.junit.Test;\n"
            "public abstract class BaseParamTest {\n"
            "  protected final int value;\n"
            "  protected BaseParamTest(int value) { this.value = value; }\n"
            "  @Test public void checkPositive() { if (value <= 0) throw new AssertionError(); }\n"
            "}\n",
        )
        write_text(
            proj / "src/test/java/demo/ConcreteParamTest.java",
            "package demo;\nimport java.util.*;\n"
            "import org.junit.runner.RunWith;\nimport org.junit.runners.Parameterized;\n"
            "@RunWith(Parameterized.class)\n"
            "public class ConcreteParamTest extends BaseParamTest {\n"
            "  public ConcreteParamTest(int v) { super(v); }\n"
            "  @Parameterized.Parameters(name = \"case-{0}\")\n"
            "  public static Collection<Object[]> data() {\n"
            "    return Arrays.asList(new Object[][]{{1}, {2}, {3}});\n"
            "  }\n"
            "}\n",
        )
        task, env = resolve_task_config("03-jmustache", runs_dir=self.flow.root / "runs_param")
        report = tools.discover_junit_instances(
            proj,
            ["src/test/java/demo/ConcreteParamTest.java"],
            task,
            env,
            self.flow.root / "junit_discover_work",
        )
        self.assertEqual(report["status"], "ok", report)
        cls_info = report["classes"]["demo.ConcreteParamTest"]
        # 抽象父类仅声明 1 个 @Test 方法，但经已编译 JUnit 发现后应记录实际 3 个参数化实例。
        self.assertEqual(cls_info["leaf_count"], 3, cls_info)
        self.assertEqual(report["total_leaf_tests"], 3)

    def test_member_audit_left_join_tracks_inherited_invocations_missing_mapping_and_helper_warnings(self):
        import importlib.util
        from common import REPO_ROOT

        checker_path = REPO_ROOT / "tools/translation/skeleton-checker/check_skeleton.py"
        spec = importlib.util.spec_from_file_location("test_check_skeleton", checker_path)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)

        root = self.flow.root / "audit_skel"
        proj = root / "java_proj"
        target_src = root / "cj_src"
        work = root / "work"
        for rel in ("src/test/java/demo/BaseTest.java", "src/test/java/demo/SubATest.java", "src/test/java/demo/SubBTest.java"):
            write_text(proj / rel, "package demo;")
        write_text(target_src / "biz.cj", "package demo\npublic func run(): Int64 { 1 }\n")

        base_test_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#sharedCase()"
        check_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#check()"
        test_helper_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#runHelper()"
        ctx_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#context()"
        field_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#seed"
        ctor_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#<init>()"
        out_test_id = "src/test/java/demo/BaseTest.java::demo.BaseTest#unusedExtraTest()"

        write_json(work / "translation_config.json", {
            "project_root": str(proj),
            "test_files": ["src/test/java/demo/SubATest.java", "src/test/java/demo/SubBTest.java"],
            "test_support_files": ["src/test/java/demo/BaseTest.java"],
        })
        write_json(work / "02-java-skeleton/members.json", {
            "input_root": str(proj),
            "files": [
                {"source_file": "src/test/java/demo/BaseTest.java", "original_file": "original/BaseTest.java"},
                {"source_file": "src/test/java/demo/SubATest.java", "original_file": "original/SubATest.java"},
                {"source_file": "src/test/java/demo/SubBTest.java", "original_file": "original/SubBTest.java"},
            ],
            "classes": [
                {"qualified_name": "demo.BaseTest", "source_location": {"file": "original/BaseTest.java"}},
                {"qualified_name": "demo.SubATest", "source_location": {"file": "original/SubATest.java"}},
                {"qualified_name": "demo.SubBTest", "source_location": {"file": "original/SubBTest.java"}},
            ],
            "members": [
                {"id": base_test_id, "role": "test", "owner": "demo.BaseTest", "name": "sharedCase",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "public void sharedCase()", "original_body": "{ check(); int x = seed; new BaseTest(); }"},
                {"id": check_id, "role": "helper", "owner": "demo.BaseTest", "name": "check",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "void check()", "original_body": "{ runHelper(); }"},
                {"id": test_helper_id, "role": "helper", "owner": "demo.BaseTest", "name": "runHelper",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "void runHelper()", "original_body": "{ context(); }"},
                {"id": ctx_id, "role": "helper", "owner": "demo.BaseTest", "name": "context",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "Object context()", "original_body": "{ return null; }"},
                {"id": field_id, "role": "field", "owner": "demo.BaseTest", "name": "seed",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "int seed", "initializer": "1"},
                {"id": ctor_id, "role": "constructor", "owner": "demo.BaseTest", "name": "<init>",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "public BaseTest()", "original_body": "{}"},
                {"id": out_test_id, "role": "test", "owner": "demo.BaseTest", "name": "unusedExtraTest",
                 "source_location": {"file": "original/BaseTest.java"},
                 "signature_source": "public void unusedExtraTest()", "original_body": "{}"},
            ],
            "test_invocations": [
                {"source_member_id": base_test_id, "declaring_class": "demo.BaseTest",
                 "execution_class": "demo.SubATest", "selector": "demo.SubATest#sharedCase()"},
                {"source_member_id": base_test_id, "declaring_class": "demo.BaseTest",
                 "execution_class": "demo.SubBTest", "selector": "demo.SubBTest#sharedCase()"},
            ],
        })
        write_text(
            work / "05-cangjie-skeleton/SubATest_test.cj",
            "package demo\nclass SubATest {\n"
            "    func sharedCase(): Unit {\n        /* FRAGMENT_BEGIN:S1 */\n        return\n        /* FRAGMENT_END:S1 */\n    }\n"
            "    func check(): Unit {\n        /* FRAGMENT_BEGIN:S2 */\n        return\n        /* FRAGMENT_END:S2 */\n    }\n"
            "}\n",
        )
        write_text(
            work / "05-cangjie-skeleton/SubBTest_test.cj",
            "package demo\nclass SubBTest {\n"
            "    func sharedCase(): Unit {\n        /* FRAGMENT_BEGIN:S3 */\n        return\n        /* FRAGMENT_END:S3 */\n    }\n"
            "}\n",
        )
        full_mapping = [
            {"source_member_id": base_test_id, "source_members_file": "02-java-skeleton/members.json",
             "source_execution_class": "demo.SubATest", "status": "mapped",
             "target_file": "SubATest_test.cj", "target_class": "SubATest", "target_member": "sharedCase",
             "target_signature": "func sharedCase(): Unit", "fill_slot": "body", "slot_id": "S1"},
            {"source_member_id": check_id, "source_members_file": "02-java-skeleton/members.json",
             "status": "mapped", "target_file": "SubATest_test.cj", "target_class": "SubATest",
             "target_member": "check", "target_signature": "func check(): Unit", "fill_slot": "body", "slot_id": "S2"},
            {"source_member_id": base_test_id, "source_members_file": "02-java-skeleton/members.json",
             "source_execution_class": "demo.SubBTest", "status": "mapped",
             "target_file": "SubBTest_test.cj", "target_class": "SubBTest", "target_member": "sharedCase",
             "target_signature": "func sharedCase(): Unit", "fill_slot": "body", "slot_id": "S3"},
        ]
        write_json(work / "05-cangjie-skeleton/member_mapping.json", full_mapping)

        # 首版：全部执行入口已映射，疑似辅助/字段/构造器缺口仅告警不阻塞。
        report = checker.verify(work, (target_src,), (base_test_id,))
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(report["missing_invocations"], [])
        self.assertTrue(report["warnings"], "未映射但被引用的辅助/字段/构造器应发出告警")

        audit = read_json(work / "05-cangjie-skeleton/member_audit.json")
        self.assertEqual(audit["summary"]["source_members"], 7)
        by_id = {row["source_member_id"]: row for row in audit["members"]}
        self.assertEqual(by_id[base_test_id]["disposition"], "slot")
        self.assertEqual(by_id[base_test_id]["slot_ids"], ["S1", "S3"])
        self.assertEqual(by_id[out_test_id]["disposition"], "excluded_out_of_scope")
        self.assertEqual(by_id[field_id]["disposition"], "pending_review")
        self.assertEqual(by_id[ctor_id]["disposition"], "pending_review")
        self.assertEqual(audit["helper_chains"][check_id]["sample_chain"], [check_id, test_helper_id, ctx_id])

        # 删除一条继承执行映射（SubBTest#sharedCase）后必须阻塞并精确指出源成员与受影响入口。
        write_json(work / "05-cangjie-skeleton/member_mapping.json", full_mapping[:2])
        broken = checker.verify(work, (target_src,), (base_test_id,))
        self.assertEqual(broken["status"], "failed")
        self.assertEqual(len(broken["missing_invocations"]), 1)
        self.assertEqual(broken["missing_invocations"][0]["source_member_id"], base_test_id)
        self.assertEqual(broken["missing_invocations"][0]["selector"], "demo.SubBTest#sharedCase()")

    def test_member_audit_03_snapshot_reconciles_all_members_and_helper_chains(self):
        import importlib.util
        import shutil
        from common import REPO_ROOT, WORKSPACE_ROOT

        trial_work = WORKSPACE_ROOT / "runs/03-jmustache/trial-chg01-20261221-1759/work"
        if not (trial_work / "05-cangjie-skeleton/member_mapping.json").is_file():
            self.skipTest("03 trial snapshot not present")
        checker_path = REPO_ROOT / "tools/translation/skeleton-checker/check_skeleton.py"
        spec = importlib.util.spec_from_file_location("test_check_skeleton_03", checker_path)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)

        tmp_work = self.flow.root / "audit_03_copy"
        (tmp_work / "02-java-skeleton").mkdir(parents=True)
        (tmp_work / "05-cangjie-skeleton").mkdir(parents=True)
        shutil.copy2(trial_work / "translation_config.json", tmp_work / "translation_config.json")
        shutil.copy2(trial_work / "02-java-skeleton/members.json", tmp_work / "02-java-skeleton/members.json")
        shutil.copy2(trial_work / "05-cangjie-skeleton/member_mapping.json", tmp_work / "05-cangjie-skeleton/member_mapping.json")
        for cj in (trial_work / "05-cangjie-skeleton").glob("*.cj"):
            shutil.copy2(cj, tmp_work / "05-cangjie-skeleton" / cj.name)

        report = checker.verify(tmp_work, (WORKSPACE_ROOT / "benchmarks/03-jmustache/cangjie/src",))
        self.assertEqual(report["status"], "passed", report)
        audit = read_json(tmp_work / "05-cangjie-skeleton/member_audit.json")
        self.assertEqual(audit["summary"]["source_members"], 175)
        self.assertEqual(audit["summary"]["invocations"]["total"], 126)
        self.assertEqual(audit["summary"]["invocations"]["missing"], 0)
        # 确认构造函数与字段均有去向或待核实标记，且 context()/test()/check() 辅助调用链可追踪。
        self.assertEqual(sum(audit["summary"]["role_disposition"]["constructor"].values()), 3)
        self.assertEqual(sum(audit["summary"]["role_disposition"]["field"].values()), 15)
        helper_by_name: dict[str, list[dict]] = {}
        for info in audit["helper_chains"].values():
            helper_by_name.setdefault(info["name"], []).append(info)
        self.assertTrue(any(info["direct_callers"] for info in helper_by_name.get("context", [])))
        self.assertTrue(any(info["direct_callers"] for info in helper_by_name.get("test", [])))
        self.assertTrue(any(info["direct_callers"] for info in helper_by_name.get("check", [])))
        chain_names = [
            [mid.rsplit("#", 1)[-1].split("(", 1)[0] for mid in info["sample_chain"]]
            for info in audit["helper_chains"].values()
        ]
        self.assertTrue(any("test" in ch and "check" in ch for ch in chain_names), chain_names[:10])

    def test_structured_summary_replays_historical_experiments_and_flags_reused_cost(self):
        from common import WORKSPACE_ROOT, build_results_summary, render_summary_markdown

        exp_root = WORKSPACE_ROOT / "experiments"
        if not (exp_root / "01-first-run").is_dir():
            self.skipTest("experiments archive not present")

        # 1. 优化前：编译失败、仓颉未执行、Token 897815
        s1 = build_results_summary(exp_root / "01-first-run")
        self.assertEqual(s1["verification"]["cangjie_compile"]["state"], "compile_failed")
        self.assertEqual(s1["verification"]["cangjie_execution"]["state"], "not_run")
        self.assertIsNone(s1["verification"]["cangjie_execution"]["executed_total"])
        self.assertEqual(s1["timing_and_cost"]["total_tokens"], 897815)

        # 2. 优化后：97/126 通过、20 暂缓、9 模型判为不支持、Token 687763
        s2 = build_results_summary(exp_root / "02-optimized-run")
        self.assertEqual(s2["verification"]["reconciliation"]["scope_passed"], 97)
        self.assertEqual(s2["verification"]["reconciliation"]["total_selected_scope"], 126)
        self.assertEqual(s2["verification"]["reconciliation"]["deferred_count"], 20)
        self.assertEqual(s2["verification"]["reconciliation"]["unsupported_count"], 9)
        self.assertEqual(s2["timing_and_cost"]["total_tokens"], 687763)

        # 3. 回调专项复验：100/100 已执行通过、100/126 总范围通过、17 暂缓、9 不支持；明确标记复用译文，不可将 64148 当作从零成本。
        s3 = build_results_summary(exp_root / "03-callbacks")
        self.assertEqual(s3["verification"]["cangjie_execution"]["executed_passed"], 100)
        self.assertEqual(s3["verification"]["cangjie_execution"]["executed_total"], 100)
        self.assertEqual(s3["verification"]["reconciliation"]["scope_passed"], 100)
        self.assertEqual(s3["verification"]["reconciliation"]["total_selected_scope"], 126)
        self.assertEqual(s3["verification"]["reconciliation"]["deferred_count"], 17)
        self.assertEqual(s3["verification"]["reconciliation"]["unsupported_count"], 9)
        self.assertEqual(s3["timing_and_cost"]["total_tokens"], 64148)
        self.assertEqual(s3["identity"]["reused_history"], "yes")
        self.assertEqual(s3["timing_and_cost"]["cost_scope"], "incremental_reused")
        md3 = render_summary_markdown(s3)
        self.assertIn("100/100", md3)
        self.assertIn("100/126", md3)
        self.assertIn("不可当作从零运行总成本", md3)

    def test_structured_summary_handles_static_disabled_missing_logs_and_interruption_without_masking_errors(self):
        from common import write_results_summary
        import orchestrator as orch

        # 1. 全通过但静态关闭：runtime=passed, overall=incomplete, 说明退出码 2 非翻译失败；缺失日志不填 0。
        run_inc = self.flow.root / "sum_incomplete"
        run_inc.mkdir()
        st_inc = StateStore(run_inc, "99-sum")
        st_inc.mark_stage("verification", "incomplete", rounds=0, runtime="passed", static="unavailable",
                          issues=["本轮未启用静态验证"])
        st_inc.update_slot("S1", status="pass_verified")
        write_json(run_inc / "results/reports/java_baseline.json",
                   {"status": "ok", "counts": {"passed": 1, "failed": 0, "skipped": 0}, "cases": {"A#t1": {"status": "passed"}}})
        write_json(run_inc / "results/reports/compile_report.json", {"status": "ok", "diagnostics": [], "failed_slots": []})
        write_json(run_inc / "results/reports/cangjie_run.json",
                   {"exit_code": 0, "discovered_cases": 1, "cases": {"A.t1": "passed"}})
        write_json(run_inc / "results/reports/comparison_report.json", {
            "tier_counts": {"PASS_VERIFIED": 1, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0,
                            "EXEC_MISMATCH": 0, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 0, "BLOCKED_UNSUPPORTED": 0},
            "migratable_pass_rate": {"passed_methods": 1, "eligible_methods": 1, "rate": 1.0},
            "items": [{"slot_id": "S1", "verdict": "PASS_VERIFIED"}],
        })
        # 删除 events.jsonl 验证日志缺失时不填 0。
        (run_inc / "logs/events.jsonl").unlink(missing_ok=True)
        summary_inc = write_results_summary(run_inc, st_inc)
        self.assertTrue((run_inc / "results/reports/summary.json").is_file())
        self.assertTrue((run_inc / "results/summary_report.md").is_file())
        self.assertEqual(summary_inc["verification"]["overall_status"], "incomplete")
        self.assertEqual(summary_inc["verification"]["runtime_status"], "passed")
        self.assertEqual(summary_inc["verification"]["static_status"], "unavailable")
        self.assertIn("不可仅凭退出码判定翻译失败", summary_inc["verification"]["exit_code_semantics"])
        self.assertIsNone(summary_inc["timing_and_cost"]["wall_clock_sec"])
        self.assertIsNone(summary_inc["timing_and_cost"]["agent_calls"])
        self.assertIsNone(summary_inc["timing_and_cost"]["total_tokens"])
        self.assertIsNone(summary_inc["timing_and_cost"]["agent_cumulative_elapsed_sec"])

        # 2. 阶段中断时仍生成截至当时的报告；且若汇总自身抛错，绝不覆盖原始异常。
        run_int = self.flow.root / "sum_interrupted"
        run_int.mkdir()
        task_cfg = {"project_id": "99-int", "paths": {"run_dir": str(run_int)}}
        with patch.object(orch, "prepare_command_context", return_value=(task_cfg, {}, run_int, None)), \
                patch.object(orch, "execute", side_effect=RuntimeError("boom-primary")):
            with self.assertRaisesRegex(RuntimeError, "boom-primary"):
                orch.main(["prepare", "--project", "99-int"])
        saved_int = read_json(run_int / "results/reports/summary.json")
        self.assertEqual(saved_int["verification"]["overall_status"], "interrupted")
        self.assertEqual(saved_int["verification"]["interruption"]["reason"], "boom-primary")
        self.assertTrue((run_int / "results/summary_report.md").is_file())

        with patch.object(orch, "prepare_command_context", return_value=(task_cfg, {}, run_int, None)), \
                patch.object(orch, "execute", side_effect=RuntimeError("boom-must-not-be-masked")), \
                patch.object(orch, "write_results_summary", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "boom-must-not-be-masked"):
                orch.main(["prepare", "--project", "99-int"])

    def test_diagnosis_replays_show_whitespace_offline_reassembly_with_zero_model_calls(self):
        from common import RunLayout

        run = self.flow.root / "diag_show_ws"
        run.mkdir()
        layout = RunLayout(run)
        layout.ensure_base_dirs()

        raw_body = (
            "func showWhitespace(s: String): String {\n"
            "    return s.replace(\"\\n\", \"\\\\n\")\n"
            "}\n"
            "try {\n"
            "    let out = showWhitespace(\"a\\nb\")\n"
            "    @Assert(out, \"a\\\\nb\")\n"
            "} catch (e: Exception) {\n"
            "    @Fail(e.message)\n"
            "}"
        )
        # 模拟旧清洗器误删首行局部函数包裹导致 results/<sid>.json 丢失代码并触发编译错误。
        corrupted_body = "    return s.replace(\"\\n\", \"\\\\n\")\n}\ntry {\n    let out = \"x\"\n}"
        write_text(
            layout.cangjie_skeleton_dir / "DemoTest_test.cj",
            "package demo\nclass DemoTest {\n"
            "    @TestCase\n    func testCase(): Unit {\n"
            "        /* FRAGMENT_BEGIN:C001_T117 */\n        return\n        /* FRAGMENT_END:C001_T117 */\n"
            "    }\n}\n",
        )
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", [{
            "source_member_id": "DemoTest.java::demo.DemoTest#testCase()",
            "target_file": "DemoTest_test.cj", "target_class": "DemoTest", "target_member": "testCase",
            "target_signature": "func testCase(): Unit", "fill_slot": "body", "slot_id": "C001_T117",
            "status": "mapped",
        }])
        write_json(layout.fragment_dir / "responses/B001_response.json", {
            "items": [{"slot_id": "C001_T117", "status": "ok", "code": raw_body, "imports": []}],
        })
        write_json(layout.fragment_dir / "results/C001_T117.json", {
            "slot_id": "C001_T117", "source_member_id": "DemoTest.java::demo.DemoTest#testCase()",
            "target_file": "DemoTest_test.cj", "code": corrupted_body, "imports": [],
        })
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": []})
        write_json(layout.java_skeleton_dir / "members.json", {"members": []})
        state = StateStore(run, "99-ws")
        state.update_slot("C001_T117", status="translated")
        tools.assemble_cangjie_tests(run)

        bad_compile = {
            "status": "compile_failed", "failed_slots": ["C001_T117"],
            "diagnostics": [{"file": "DemoTest_test.cj", "line": 7, "severity": "error",
                             "message": "expected declaration, found keyword 'try'", "slot_id": "C001_T117"}],
        }
        write_json(layout.compile_report, bad_compile)
        ok_outcome = {
            "compile": {"status": "ok", "failed_slots": [], "diagnostics": []},
            "execution": {"exit_code": 0, "discovered_cases": 1, "cases": {"DemoTest.testCase": "passed"}},
            "comparison": {"tier_counts": {"PASS_VERIFIED": 1}, "mismatch_slots": [], "weak_warning_slots": []},
        }
        fail_outcome = {"compile": bad_compile, "execution": None, "comparison": None}

        task = {
            "project_id": "99-ws",
            "paths": {"java_project": str(run), "cangjie_business": str(run), "run_dir": str(run)},
            "codex": {"max_fix_rounds": 2},
            "policy": {"static_validation": "disabled"},
        }
        pipe = Pipeline(task, {"rules_file": str(run / "rules.json")}, run, state)
        with patch.object(pipe, "runtime", side_effect=[fail_outcome, ok_outcome]), \
                patch.object(pipe.channel, "request_agents") as agent_mock:
            verdict = pipe.verify()

        # 离线重洗并重装配修复，模型调用必须为 0，原响应/清洗结果/装配源码三者一致，并保留 verification_history.json。
        agent_mock.assert_not_called()
        self.assertEqual(verdict["runtime"], "passed")
        cleaned = read_json(layout.fragment_dir / "results/C001_T117.json")["code"]
        self.assertEqual(cleaned, raw_body)
        assembled = (layout.results_tests / "DemoTest_test.cj").read_text(encoding="utf-8")
        self.assertIn("func showWhitespace(s: String): String", assembled)
        self.assertIn("try {", assembled)
        hist = read_json(layout.runtime_build_dir / "verification_history.json")["attempts"]
        self.assertEqual(hist[0]["diagnosis"]["action"], "offline_reassemble")
        self.assertEqual(len(hist), 2)

    def test_diagnosis_isolates_single_slot_blocks_shared_root_cause_and_stops_safely(self):
        from common import RunLayout
        from material_scheduler import MaterialScheduler
        from materials import Materials

        run = self.flow.root / "diag_cases"
        run.mkdir()
        layout = RunLayout(run)
        layout.ensure_base_dirs()

        write_text(layout.cangjie_skeleton_dir / "T_test.cj", "package demo\nclass T {}\n")
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", [
            {"source_member_id": "M1", "target_file": "T_test.cj", "target_signature": "func t1(): Unit",
             "fill_slot": "body", "slot_id": "S1", "status": "mapped"},
            {"source_member_id": "M2", "target_file": "T_test.cj", "target_signature": "func t2(): Unit",
             "fill_slot": "body", "slot_id": "S2", "status": "mapped"},
        ])
        write_json(layout.java_skeleton_dir / "members.json", {
            "members": [
                {"id": "F1", "name": "sharedField", "role": "field"},
                {"id": "M1", "name": "t1", "role": "test", "original_body": "{ ok(); }"},
                {"id": "M2", "name": "t2", "role": "test", "original_body": "{ bad(); }"},
            ],
        })
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": []})
        write_json(layout.fragment_dir / "results/S1.json", {"slot_id": "S1", "code": "good()", "imports": []})
        write_json(layout.fragment_dir / "results/S2.json", {"slot_id": "S2", "code": "wrongApi()", "imports": []})
        state = StateStore(run, "99-diag")
        state.update_slot("S1", status="translated")
        state.update_slot("S2", status="translated")

        # 1. 明确的单槽位 API 错误：仅 S2 进入修复包。
        one_err = {
            "status": "compile_failed", "failed_slots": ["S2"],
            "diagnostics": [{"file": "T_test.cj", "line": 20, "severity": "error",
                             "message": "undeclared identifier 'wrongApi'", "slot_id": "S2"}],
        }
        write_json(layout.compile_report, one_err)
        diag_one = tools.diagnose_verification_failure(
            run, {"compile": one_err, "execution": None, "comparison": None}, {"status": "unavailable"}, state
        )
        self.assertEqual(diag_one["action"], "targeted_retranslate")
        self.assertEqual(diag_one["retranslate_slots"], [{"slot_id": "S2", "trigger": "COMPILE_FAIL"}])
        sched = MaterialScheduler(Materials(run, {"rules_file": str(run / "r.json")}))
        jobs = tools.build_fix_packets(run, sched.request, state, round_no=1, allowed_slots=diag_one["retranslate_slots"])
        self.assertEqual([j["slot_id"] for j in jobs], ["S2"])

        # 2. 相同错误在下一轮重复出现 -> 熔断停止，不再生成修复包。
        jobs_repeat = tools.build_fix_packets(run, sched.request, state, round_no=2, allowed_slots=diag_one["retranslate_slots"])
        self.assertEqual(jobs_repeat, [])
        self.assertEqual(state.data["slots"]["S2"]["status"], "blocked")

        # 3. 多槽位共用字段/声明错误 -> 归因 07 骨架共因，不盲目重译。
        state.update_slot("S2", status="translated")
        shared_err = {
            "status": "compile_failed", "failed_slots": ["S1", "S2"],
            "diagnostics": [
                {"file": "T_test.cj", "line": 10, "severity": "error",
                 "message": "undeclared identifier 'sharedField'", "slot_id": "S1"},
                {"file": "T_test.cj", "line": 20, "severity": "error",
                 "message": "undeclared identifier 'sharedField'", "slot_id": "S2"},
            ],
        }
        write_json(layout.compile_report, shared_err)
        diag_shared = tools.diagnose_verification_failure(
            run, {"compile": shared_err, "execution": None, "comparison": None}, {"status": "unavailable"}, state
        )
        self.assertEqual(diag_shared["action"], "stop_skeleton_root_cause")
        self.assertFalse(diag_shared["should_retranslate"])
        self.assertIn("07_skeleton", diag_shared["responsibilities"])

        # 3b. 多槽位同时拼错外部/标准库 API（不在源成员与骨架声明中）-> 归因方法体错误，放行进入定点修复。
        batch_api_err = {
            "status": "compile_failed", "failed_slots": ["S1", "S2"],
            "diagnostics": [
                {"file": "T_test.cj", "line": 10, "severity": "error",
                 "message": "undeclared identifier 'FakeStdStream'", "slot_id": "S1"},
                {"file": "T_test.cj", "line": 20, "severity": "error",
                 "message": "undeclared identifier 'FakeStdStream'", "slot_id": "S2"},
            ],
        }
        write_json(layout.compile_report, batch_api_err)
        diag_batch_api = tools.diagnose_verification_failure(
            run, {"compile": batch_api_err, "execution": None, "comparison": None}, {"status": "unavailable"}, state
        )
        self.assertEqual(diag_batch_api["action"], "targeted_retranslate", diag_batch_api)
        self.assertTrue(diag_batch_api["should_retranslate"])
        self.assertEqual([item["slot_id"] for item in diag_batch_api["retranslate_slots"]], ["S1", "S2"])

        # 4. 仅数量不一致/已暂缓 -> 归因 06/07/10，不凭计数批量重译。
        state.update_slot("S2", status="deferred")
        ok_compile = {"status": "ok", "failed_slots": [], "diagnostics": []}
        write_json(layout.compile_report, ok_compile)
        comp_only_count = {"tier_counts": {"PASS_VERIFIED": 1, "COUNT_MISMATCH": 1}, "mismatch_slots": [], "weak_warning_slots": []}
        write_json(layout.comparison_report, comp_only_count)
        diag_count = tools.diagnose_verification_failure(
            run, {"compile": ok_compile, "execution": {"exit_code": 0, "discovered_cases": 1}, "comparison": comp_only_count},
            {"status": "unavailable"}, state,
        )
        self.assertEqual(diag_count["action"], "stop_scope_or_deferred")
        self.assertFalse(diag_count["should_retranslate"])

        # 5. max_fix_rounds=0 时安全停止且不调用修复模型。
        state.update_slot("S2", status="translated", last_error_sig=None, fix_rounds=0)
        write_json(layout.compile_report, one_err)
        task0 = {
            "project_id": "99-diag",
            "paths": {"java_project": str(run), "cangjie_business": str(run), "run_dir": str(run)},
            "codex": {"max_fix_rounds": 0},
            "policy": {"static_validation": "disabled"},
        }
        pipe0 = Pipeline(task0, {"rules_file": str(run / "r.json")}, run, state)
        with patch.object(pipe0, "runtime", return_value={"compile": one_err, "execution": None, "comparison": None}), \
                patch.object(pipe0.channel, "request_agents") as agent_mock0:
            pipe0.verify()
        agent_mock0.assert_not_called()
        self.assertTrue((layout.runtime_build_dir / "verification_history.json").is_file())

    def test_coverage_disabled_is_lazy_imported_and_does_not_require_jacoco_jars(self):
        from common import resolve_task_config

        # 1. 关闭态下调用 enrich_context_with_coverage 不得导入 dynamic_coverage。
        run = self.flow.root / "cov_off"
        run.mkdir()
        saved_mod = sys.modules.pop("dynamic_coverage", None)
        try:
            res = tools.enrich_context_with_coverage(
                {"selected_test_files": [], "test_support_files": []},
                {"policy": {"coverage_mode": "off"}},
                {},
                run,
            )
            self.assertEqual(res, {"requested": 0, "collected": 0, "reason": "disabled"})
            self.assertNotIn("dynamic_coverage", sys.modules)
        finally:
            if saved_mod is not None:
                sys.modules["dynamic_coverage"] = saved_mod

        # 2. 关闭态下缺少 jacoco_*.jar 不阻断项目预检查；开启 on_demand 时则严格拦截。
        t03, e03 = resolve_task_config("03-jmustache", runs_dir=self.flow.root / "runs_cov_chk")
        e_no_jacoco = dict(e03)
        e_no_jacoco["jacoco_agent_jar"] = str(self.flow.root / "missing-jacocoagent.jar")
        e_no_jacoco["jacoco_cli_jar"] = str(self.flow.root / "missing-jacococli.jar")

        rep_off = tools.run_project_precheck(t03, e_no_jacoco)
        self.assertEqual(rep_off["status"], "passed", rep_off)

        t03_on = dict(t03, policy={**t03["policy"], "coverage_mode": "on_demand"})
        rep_on = tools.run_project_precheck(t03_on, e_no_jacoco)
        self.assertEqual(rep_on["status"], "failed")
        by_name = {item["name"]: item for item in rep_on["checks"]}
        self.assertEqual(by_name["java_jars"]["status"], "failed")
        self.assertIn("jacoco", by_name["java_jars"]["reason"])

    def test_skeleton_incremental_part_allows_omitted_package_and_rejects_mismatch(self):
        skel_dir = Path(__file__).resolve().parents[1] / "tools/translation/cangjie-skeleton-translator"
        if str(skel_dir) not in sys.path:
            sys.path.insert(0, str(skel_dir))
        from skeleton_parts import merge_class_parts

        base = (
            "package demoPkg\n\n"
            "import std.unittest.*\n"
            "@Test\nclass DemoTest {\n"
            "    @TestCase\n    func t1(): Unit { /* FRAGMENT_BEGIN:C001_T001 */ @Fail(\"SKELETON_PLACEHOLDER\") /* FRAGMENT_END:C001_T001 */ }\n"
            "}\n"
        )
        inc_no_pkg = (
            "import std.collection.ArrayList\n"
            "@Test\nclass DemoTest {\n"
            "    @TestCase\n    func t2(): Unit { /* FRAGMENT_BEGIN:C001_T002 */ @Fail(\"SKELETON_PLACEHOLDER\") /* FRAGMENT_END:C001_T002 */ }\n"
            "}\n"
        )
        merged = merge_class_parts([base, inc_no_pkg], "DemoTest")
        self.assertIn("package demoPkg", merged)
        self.assertIn("import std.collection.ArrayList", merged)
        self.assertIn("FRAGMENT_BEGIN:C001_T001", merged)
        self.assertIn("FRAGMENT_BEGIN:C001_T002", merged)

        # 基座分片缺少 package 仍必须报错。
        with self.assertRaisesRegex(ValueError, "缺少 package"):
            merge_class_parts([inc_no_pkg, inc_no_pkg], "DemoTest")

        # 增量分片若显式声明了不一致的 package，仍必须报错。
        inc_wrong_pkg = "package otherPkg\n\n" + inc_no_pkg
        with self.assertRaisesRegex(ValueError, "package 不一致"):
            merge_class_parts([base, inc_wrong_pkg], "DemoTest")

    def test_sa_dispatch_writes_interruption_summary_on_failure(self):
        root_dir = Path(__file__).resolve().parents[2]
        if str(root_dir) not in sys.path:
            sys.path.insert(0, str(root_dir))
        import sa

        tmp_runs = self.flow.root / "sa_fail_runs"
        tmp_runs.mkdir()
        with patch.object(sa, "execute", side_effect=RuntimeError("模拟骨架阶段中断")):
            rc = sa.dispatch_action("run", "03", runs_dir=tmp_runs)
        self.assertEqual(rc, 1)
        run_dir = tmp_runs / "03-jmustache/run-001"
        summary_json = run_dir / "results/reports/summary.json"
        summary_md = run_dir / "results/summary_report.md"
        self.assertTrue(summary_json.is_file(), "sa.py 异常中断时应落盘 summary.json")
        self.assertTrue(summary_md.is_file(), "sa.py 异常中断时应落盘 summary_report.md")
        data = read_json(summary_json)
        self.assertEqual(data["verification"]["overall_status"], "interrupted")
        self.assertIn("模拟骨架阶段中断", data["verification"]["interruption"]["reason"])
        self.assertEqual(data["identity"]["project_id"], "03-jmustache")

    def test_diagnosis_inline_slot_markers_and_repaired_slots_do_not_false_trigger_offline_reassemble(self):
        from common import RunLayout

        run = self.flow.root / "diag_inline_slot"
        run.mkdir()
        layout = RunLayout(run)
        layout.ensure_base_dirs()

        # 1. 行内方法体槽位与字段初值槽位：装配后首尾行自带声明前后缀，不得被误判为装配损坏。
        skel = (
            "package demo\n"
            "class InlineTest {\n"
            "    private static let TAG: String = /* FRAGMENT_BEGIN:S_INIT */ \"\" /* FRAGMENT_END:S_INIT */\n"
            "    @TestCase\n"
            "    func testInline(): Unit { /* FRAGMENT_BEGIN:S_BODY */ @Fail(\"SKELETON_PLACEHOLDER\") /* FRAGMENT_END:S_BODY */ }\n"
            "}\n"
        )
        write_text(layout.cangjie_skeleton_dir / "InlineTest_test.cj", skel)
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", [
            {
                "source_member_id": "InlineTest.java::demo.InlineTest#field:TAG",
                "target_file": "InlineTest_test.cj", "target_class": "InlineTest", "target_member": "TAG",
                "target_signature": "private static let TAG: String", "fill_slot": "initializer", "slot_id": "S_INIT",
                "status": "mapped",
            },
            {
                "source_member_id": "InlineTest.java::demo.InlineTest#testInline()",
                "target_file": "InlineTest_test.cj", "target_class": "InlineTest", "target_member": "testInline",
                "target_signature": "func testInline(): Unit", "fill_slot": "body", "slot_id": "S_BODY",
                "status": "mapped",
            },
        ])
        body_code = "let raw = \"abc\"\nlet bytes = raw.toUtf8Array()\n@Assert(bytes.size, 3)"
        write_json(layout.fragment_dir / "responses/B001_response.json", {
            "items": [
                {"slot_id": "S_INIT", "status": "ok", "code": "\"v1\"", "imports": []},
                {"slot_id": "S_BODY", "status": "ok", "code": body_code, "imports": []},
            ],
        })
        write_json(layout.fragment_dir / "results/S_INIT.json", {
            "slot_id": "S_INIT", "source_member_id": "InlineTest.java::demo.InlineTest#field:TAG",
            "target_file": "InlineTest_test.cj", "code": "\"v1\"", "imports": [],
        })
        write_json(layout.fragment_dir / "results/S_BODY.json", {
            "slot_id": "S_BODY", "source_member_id": "InlineTest.java::demo.InlineTest#testInline()",
            "target_file": "InlineTest_test.cj", "code": body_code, "imports": [],
        })
        write_json(layout.materials / "target_signatures.json", {"types": [], "callables": []})
        write_json(layout.java_skeleton_dir / "members.json", {"members": []})
        state = StateStore(run, "99-inline")
        state.update_slot("S_INIT", status="translated")
        state.update_slot("S_BODY", status="translated")
        tools.assemble_cangjie_tests(run)

        api_err = {
            "status": "compile_failed", "failed_slots": ["S_BODY"],
            "diagnostics": [{"file": "InlineTest_test.cj", "line": 6, "severity": "error",
                             "message": "'toUtf8Array' is not a member of struct 'String'", "slot_id": "S_BODY"}],
        }
        write_json(layout.compile_report, api_err)
        diag = tools.diagnose_verification_failure(
            run, {"compile": api_err, "execution": None, "comparison": None}, {"status": "unavailable"}, state,
        )
        self.assertEqual(diag["action"], "targeted_retranslate", diag)
        self.assertTrue(diag["should_retranslate"])
        self.assertEqual([item["slot_id"] for item in diag["retranslate_slots"]], ["S_BODY"])

        # 2. 已进入修复轮次的槽位（fix_rounds=1），results 与旧批次初始响应不同时不得倒退回 offline_reassemble。
        write_json(layout.fragment_dir / "results/S_BODY.json", {
            "slot_id": "S_BODY", "source_member_id": "InlineTest.java::demo.InlineTest#testInline()",
            "target_file": "InlineTest_test.cj", "code": "let bytes = \"abc\".toWrong()", "imports": [],
        })
        state.update_slot("S_BODY", status="translated", fix_rounds=1)
        tools.assemble_cangjie_tests(run)
        diag_after_fix = tools.diagnose_verification_failure(
            run, {"compile": api_err, "execution": None, "comparison": None}, {"status": "unavailable"}, state,
        )
        self.assertEqual(diag_after_fix["action"], "targeted_retranslate", diag_after_fix)
        self.assertTrue(diag_after_fix["should_retranslate"])

        # 3. 即使首轮触发 offline_reassemble，重装配后仍失败时次轮必须降级进入定点修复而非再次卡在 offline_reassemble。
        state.update_slot("S_BODY", status="translated", fix_rounds=0)
        write_json(layout.fragment_dir / "results/S_BODY.json", {
            "slot_id": "S_BODY", "source_member_id": "InlineTest.java::demo.InlineTest#testInline()",
            "target_file": "InlineTest_test.cj", "code": "corrupted()", "imports": [],
        })
        tools.assemble_cangjie_tests(run)
        fail_outcome = {"compile": api_err, "execution": None, "comparison": None}
        ok_outcome = {
            "compile": {"status": "ok", "failed_slots": [], "diagnostics": []},
            "execution": {"exit_code": 0, "discovered_cases": 1, "cases": {"InlineTest.testInline": "passed"}},
            "comparison": {"tier_counts": {"PASS_VERIFIED": 1}, "mismatch_slots": [], "weak_warning_slots": []},
        }
        task = {
            "project_id": "99-inline",
            "paths": {"java_project": str(run), "cangjie_business": str(run), "run_dir": str(run)},
            "codex": {"max_fix_rounds": 2},
            "policy": {"static_validation": "disabled"},
        }
        pipe = Pipeline(task, {"rules_file": str(run / "r.json")}, run, state)

        def fake_agents(stage, jobs, schema, **kw):
            for job in jobs:
                write_json(Path(job["response"]), {
                    "slot_id": job["slot_id"], "verdict": "fixed",
                    "code": "let raw = \"abc\"\nlet bytes = raw.toArray()\n@Assert(bytes.size, 3)",
                    "imports": [], "explanation": "use toArray",
                })
            return {"executed": len(jobs), "failed": []}

        with patch.object(pipe, "runtime", side_effect=[fail_outcome, fail_outcome, ok_outcome]), \
                patch.object(pipe.channel, "request_agents", side_effect=fake_agents) as agent_mock:
            verdict = pipe.verify()
        self.assertEqual(verdict["runtime"], "passed")
        self.assertEqual(agent_mock.call_count, 1)
        hist = read_json(layout.runtime_build_dir / "verification_history.json")["attempts"]
        self.assertEqual(hist[0]["diagnosis"]["action"], "offline_reassemble")
        self.assertEqual(hist[1]["diagnosis"]["action"], "targeted_retranslate")

    def test_assemble_isolates_lifecycle_and_stacked_macros_without_leaving_orphans(self):
        from common import RunLayout
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        layout = RunLayout(run)
        layout.ensure_base_dirs()
        skel_file = layout.cangjie_skeleton_dir / "LifecycleTest_test.cj"
        write_text(skel_file, "\n".join([
            "package demo",
            "import std.unittest.*",
            "import std.unittest.testmacro.*",
            "@Test",
            "class LifecycleTest {",
            "    @BeforeAll",
            "    public static func initAll(): Unit { /* FRAGMENT_BEGIN:S_BA */ @Fail(\"P\") /* FRAGMENT_END:S_BA */ }",
            "    @BeforeEach",
            "    public func setUp(): Unit { /* FRAGMENT_BEGIN:S_BE */ @Fail(\"P\") /* FRAGMENT_END:S_BE */ }",
            "    @Tag[slow]",
            "    @TestCase",
            "    public func testSkipped(): Unit { /* FRAGMENT_BEGIN:S_T1 */ @Fail(\"P\") /* FRAGMENT_END:S_T1 */ }",
            "    @TestCase",
            "    public func testKeep(): Unit { /* FRAGMENT_BEGIN:S_T2 */ @Fail(\"P\") /* FRAGMENT_END:S_T2 */ }",
            "    @AfterEach",
            "    public func tearDown(): Unit { /* FRAGMENT_BEGIN:S_AE */ @Fail(\"P\") /* FRAGMENT_END:S_AE */ }",
            "}",
        ]))
        write_json(layout.cangjie_skeleton_dir / "member_mapping.json", [
            {"slot_id": "S_BA", "target_file": "LifecycleTest_test.cj", "target_member": "initAll", "kind": "method"},
            {"slot_id": "S_BE", "target_file": "LifecycleTest_test.cj", "target_member": "setUp", "kind": "method"},
            {"slot_id": "S_T1", "target_file": "LifecycleTest_test.cj", "target_member": "testSkipped", "kind": "method"},
            {"slot_id": "S_T2", "target_file": "LifecycleTest_test.cj", "target_member": "testKeep", "kind": "method"},
            {"slot_id": "S_AE", "target_file": "LifecycleTest_test.cj", "target_member": "tearDown", "kind": "method"},
        ])
        write_json(layout.fragment_dir / "results/S_T2.json", {
            "slot_id": "S_T2", "source_member_id": "LifecycleTest#testKeep",
            "target_file": "LifecycleTest_test.cj", "code": "@Assert(1, 1)", "imports": [],
        })
        rep = tools.assemble_cangjie_tests(run)
        self.assertEqual({x["slot_id"] for x in rep["isolated_slots"]}, {"S_BA", "S_BE", "S_T1", "S_AE"})
        assembled = (layout.results_tests / "LifecycleTest_test.cj").read_text(encoding="utf-8")
        for orphan in ("@BeforeAll", "@BeforeEach", "@Tag[slow]", "@AfterEach"):
            self.assertNotIn(orphan, assembled)
        self.assertIn("@Test\nclass LifecycleTest {", assembled)
        self.assertIn("@TestCase\n    public func testKeep(): Unit { @Assert(1, 1) }", assembled)

    def test_callback_adapter_handles_hashable_equatable_and_skips_unknown_superinterfaces(self):
        from batch_slicer import callback_adapters
        index = {
            "types": [
                {
                    "kind": "interface", "name": "Listener", "qualified_name": "demo.Listener",
                    "modifiers": ["public"],
                    "header": "public interface Listener <: Hashable & Equatable<Listener> {",
                },
                {
                    "kind": "interface", "name": "ComplexSub", "qualified_name": "demo.ComplexSub",
                    "modifiers": ["public"],
                    "header": "public interface ComplexSub <: BaseOther {",
                },
            ],
            "callables": [
                {"kind": "method", "owner": "demo.Listener", "excerpt": "func onEvent(x: String): Unit"},
                {"kind": "method", "owner": "demo.ComplexSub", "excerpt": "func run(x: String): Unit"},
            ],
        }
        adapters = callback_adapters(index)
        self.assertIn("demo.Listener", adapters)
        cls, body = adapters["demo.Listener"]
        self.assertEqual(cls, "TestAdapterListener")
        self.assertIn("public func hashCode(): Int64", body)
        self.assertIn("public operator func ==(other: Listener): Bool", body)
        self.assertNotIn("demo.ComplexSub", adapters)

    def test_write_text_retries_transient_permission_error_on_windows(self):
        with tempfile.TemporaryDirectory(prefix="sa-win-replace-") as td:
            target = Path(td) / "state.json"
            write_text(target, "v0\n")
            orig_replace = Path.replace
            calls = {"n": 0}

            def flaky_replace(self_path, dst):
                calls["n"] += 1
                if calls["n"] <= 3:
                    raise PermissionError(13, "Access is denied")
                return orig_replace(self_path, dst)

            with patch.object(Path, "replace", flaky_replace), patch.object(sys, "platform", "win32"):
                write_text(target, "v1\n")

            self.assertEqual(calls["n"], 4)
            self.assertEqual(target.read_text(encoding="utf-8"), "v1\n")
            self.assertEqual([p.name for p in Path(td).iterdir()], ["state.json"])
