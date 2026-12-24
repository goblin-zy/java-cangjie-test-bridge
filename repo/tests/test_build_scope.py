"""Offline fixtures for isolated source selection and package compilation."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "orchestrator"))
from common import ensure_repo_import_paths, read_json, write_text, RunLayout

ensure_repo_import_paths()
import runtime_verifier as cj
from project_precheck import run_project_precheck
from project_workflow import _config
from test_scope import discover_tests


class BuildScope(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=REPO)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lib = self.root / "lib"
        self.java = self.root / "java"
        self.task = dict(project_id="fixture", paths=dict(java_project=str(self.java),
                         cangjie_business=str(self.lib)))
        self.env = dict(java_home="", cangjie_home="", cangjie_stdx_path="", cj_ast_dump="")

    def test_materials_exclude_reference_files_in_every_library(self):
        self.task["paths"]["cangjie_extra_deps"] = ["dep"]
        with patch("project_workflow.java_classpath", return_value=[]):
            sources = _config(self.task, self.env, dict(selected_test_files=[], test_support_files=[]))["sources"]
        targets = [s for s in sources if s["language"] == "cangjie"]
        self.assertEqual(len(targets), 2)
        for source in targets:
            self.assertTrue({"**/test/**", "**/tests/**", "**/*_test.cj", "**/*Test.cj"}
                            <= set(source["exclude"]))

    def test_source_root_and_reference_isolation(self):
        write_text(self.lib / "cjpm.toml", '[package]\nsrc-dir = "./code"')
        for name in ["src/other.cj", "code/tests/h.cj", "code/test/h.cj", "code/a_test.cj", "code/ATest.cj"]:
            write_text(self.lib / name, "package hidden")
        for i, marker in enumerate(["@TestCase", "@Test", "import std.unittest.*"]):
            write_text(self.lib / f"code/hidden{i}.cj", marker)
        keep = self.lib / "code/ok.cj"
        write_text(keep, "package sample")
        self.assertEqual(cj._collect_business_cj_files(self.lib), [keep])

    def test_topology_and_final_link(self):
        write_text(self.lib / "src/a.cj", "package demo\nimport demo.api.{item}\n")
        write_text(self.lib / "src/b.cj", "package demo.api\ninternal import demo.core.*\n")
        write_text(self.lib / "src/c.cj", "package demo.core\n// import demo.api.*\n")
        layout = RunLayout(self.root / "trial")
        write_text(layout.results_tests / "spec.cj", "package demo\n@Test class Spec {}")
        calls = []

        def compiler(cmd, cwd, **kwargs):
            calls.append(cmd)
            if "--test" in cmd:
                return CompletedProcess(cmd, 1, "", "error: stop before execution")
            self.assertIn("--output-type=staticlib", cmd)
            name = next(cwd.glob("bus_*.cj")).read_text().split()[1]
            out = Path(cmd[cmd.index("--output-dir") + 1])
            (out / f"lib{name}.a").touch()
            (out / f"{name}.cjo").touch()
            return CompletedProcess(cmd, 0, "", "")

        with patch.object(cj, "run_cmd", side_effect=compiler), patch.object(cj, "stage_windows_cangjie_runtime"):
            cj.compile_and_run_cangjie(self.lib, [], self.env, self.root / "trial", None)
        self.assertEqual(len(calls), 3)
        self.assertIn("-ldemo.core", calls[1])
        for flag in ["--test", "--import-path", "-L", "-ldemo.api", "-ldemo.core", "bus_000_a.cj", "spec.cj"]:
            self.assertIn(flag, calls[2])

    def test_single_package_compatibility(self):
        for name in ("a", "b"):
            write_text(self.lib / f"src/{name}.cj", "package demo")
        with patch.object(cj, "run_cmd", return_value=CompletedProcess([], 0, "", "")) as compiler:
            result = cj.precompile_cangjie_business(self.lib, [], self.env, self.root / "build", self.root / "log")
        self.assertEqual(result["status"], "passed")
        compiler.assert_called_once()
        self.assertEqual(compiler.call_args.kwargs["cwd"].name, "pkg_src")
        self.assertEqual(compiler.call_args.args[0][2:4], ["bus_000_a.cj", "bus_001_b.cj"])

    def test_cycle_fails_before_compilation(self):
        write_text(self.lib / "src/a.cj", "package a\nimport b.*")
        write_text(self.lib / "src/b.cj", "package b\nimport a.*")
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            cj._package_plan(cj._collect_business_cj_files(self.lib))

    def test_invalid_java_roots_fail_closed(self):
        self.java.mkdir()
        for root in ["../", "missing", str(self.root)]:
            with self.assertRaises(ValueError):
                discover_tests(self.java, dict(java_main_dirs=[root]))

    @unittest.skipUnless(os.environ.get("PM_TEST_ENV"), "requires local toolchains")
    def test_module_and_explicit_scope_precheck(self):
        env = read_json(Path(os.environ["PM_TEST_ENV"]))
        write_text(self.lib / "src/core.cj", "package sample.core\npublic func value(): Int64 { 1 }")
        write_text(self.lib / "src/api.cj", "package sample\nimport sample.core.*\npublic func read(): Int64 { value() }")
        write_text(self.java / "module/src/main/java/Value.java", "class Value {}")
        write_text(self.java / "unused/src/test/java/Bad.java", "@Test class Bad { invalid }")
        write_text(self.java / "spec/Bad.java", "class Bad { invalid }")
        write_text(self.java / "spec/Base.java", "class Base { Value value; }")
        write_text(self.java / "spec/Spec.java", "class Spec extends Base { @org.junit.Test public void testA() {} }")
        self.task["scope"] = dict(java_main_dirs=["module/src/main/java"], java_test_dirs=["spec"],
                                  test_files=["spec/Spec.java"])
        work = self.root / "work"
        report = run_project_precheck(self.task, env, work_dir=work)
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(report["selected"], dict(selected_tests=1, support_files=1))
        self.assertTrue((work / "java/classes/Value.class").exists())
        out = work / "cangjie/out"
        self.assertTrue((out / "libsample.core.a").exists(), list(out.iterdir()))
        self.assertTrue((out / "sample.core.cjo").exists(), list(out.iterdir()))

    def test_jdk_only_and_duplicate_helpers(self):
        from java_test_build import build_java_tests
        write_text(self.java / "src/main/java/SystemClass.java", "package java.base;")
        write_text(self.java / "test/a/Helper.java", "class Helper {}")
        write_text(self.java / "test/b/Helper.java", "class Helper {}")
        write_text(self.java / "test/a/Spec.java", "class Spec extends Helper {}")
        scope = dict(java_main_dirs=[], java_test_dirs=["test/a"], test_files=["test/a/Spec.java"])
        selected = discover_tests(self.java, scope)
        with patch("java_test_build.java_classpath", return_value=[]), patch("java_test_build.run_cmd") as javac:
            javac.return_value.returncode = 0
            build_java_tests(self.java, selected, dict(scope=scope), self.env, self.root, self.root / "log")
        sources = (self.root / "sources.txt").read_text().splitlines()
        self.assertEqual(len(sources), 2)
        self.assertTrue(all("/test/a/" in source for source in sources))

    def test_context_tool_and_project_workflow_forward_explicit_java_dirs_without_affecting_default(self):
        import tool_adapters as ta
        # 1. project_workflow._config: 仅非空 java_main_dirs 收窄 business include；空列表或未配置保持 **/*.java。
        with patch("project_workflow.java_classpath", return_value=[]):
            default_cfg = _config(self.task, self.env, dict(selected_test_files=[], test_support_files=[]))
            self.assertEqual(default_cfg["sources"][0]["include"], ["**/*.java"])
            empty_cfg = _config({**self.task, "scope": {"java_main_dirs": []}}, self.env,
                                dict(selected_test_files=[], test_support_files=[]))
            self.assertEqual(empty_cfg["sources"][0]["include"], ["**/*.java"])
            scoped_cfg = _config({**self.task, "scope": {"java_main_dirs": ["mod-core/src/main/java"]}}, self.env,
                                 dict(selected_test_files=[], test_support_files=[]))
            self.assertEqual(scoped_cfg["sources"][0]["include"], ["mod-core/src/main/java/**/*.java"])

        # 2. run_context_tool: 仅在配置了非空 java_main_dirs / java_test_dirs 时透传 --business-root / --test-root。
        run_dir = self.root / "ctx_run"
        members_json = self.root / "members.json"
        write_text(members_json, '{"files":[],"classes":[]}')
        env = {**self.env, "context_tool_v2_py": str(self.root / "ctx.py"), "java_home": str(self.root)}
        selected = {"selected_test_files": ["tck/DemoTest.java"], "test_support_files": []}
        seen_cmds = []

        def fake_run(cmd, **kwargs):
            seen_cmds.append(cmd)
            return CompletedProcess(cmd, 0, "", "")

        with patch.object(ta, "run_cmd", side_effect=fake_run), patch.object(ta, "build_runtime_env", return_value={}):
            ta.run_context_tool(self.java, selected, members_json, env, run_dir, classpath=[])
            ta.run_context_tool(
                self.java, selected, members_json, env, run_dir, classpath=[],
                scope={"java_main_dirs": [], "java_test_dirs": ["tck"]},
            )
            ta.run_context_tool(
                self.java, selected, members_json, env, run_dir, classpath=[],
                scope={"java_main_dirs": ["mod/src/main/java"], "java_test_dirs": ["mod/src/test/java"]},
            )
        self.assertNotIn("--test-root", seen_cmds[0])
        self.assertNotIn("--business-root", seen_cmds[0])
        self.assertIn("--test-root", seen_cmds[1])
        self.assertEqual(seen_cmds[1][seen_cmds[1].index("--test-root") + 1], "tck")
        self.assertNotIn("--business-root", seen_cmds[1])
        self.assertEqual(seen_cmds[2][seen_cmds[2].index("--business-root") + 1], "mod/src/main/java")
        self.assertEqual(seen_cmds[2][seen_cmds[2].index("--test-root") + 1], "mod/src/test/java")
