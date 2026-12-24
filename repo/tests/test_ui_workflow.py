"""离线回归测试：优化 05（UI 与 CLI 配置统一、独立暂存区、新版产物与轮次兼容）。"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
ORCH_DIR = REPO_ROOT / "orchestrator"
UI_DIR = REPO_ROOT / "ui"
for folder in (ORCH_DIR, UI_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from common import CONFIGS_DIR, create_new_run, load_task_and_env, read_json, resolve_task_config, write_json, write_text
import artifacts as ui_artifacts
from live_jobs import Jobs
import server as ui_server
import workbench as ui_workbench


class TestUiCliUnification(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sa-ui-test-")
        self.root = Path(self._tmp.name).resolve()
        self.bench = self.root / "benchmarks"
        self.runs = self.root / "runs"
        self.projects_dir = self.root / "projects"
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.defaults_path = self.root / "defaults.json"

        # 构造最小无 task_*.json 的通用项目，验证 UI 与 CLI 同源发现。
        write_text(self.bench / "98-sample/java/src/main/java/demo/App.java", "package demo; public class App {}")
        write_text(self.bench / "98-sample/cangjie/src/app.cj", "package demo\npublic func ok(): Bool { true }\n")

        base_defaults = read_json(CONFIGS_DIR / "defaults.json")
        base_defaults["env_profile"] = str((CONFIGS_DIR / "env_profile.json").resolve())
        base_defaults["codex"]["draft_model"] = "model-draft-v2"
        base_defaults["codex"]["fix_model"] = "model-fix-v2"
        write_json(self.defaults_path, base_defaults)

    def tearDown(self):
        self._tmp.cleanup()

    def _strip_allowed_diffs(self, task: dict) -> dict:
        normalized = json.loads(json.dumps(task))
        normalized.pop("run_meta", None)
        normalized.pop("env_profile", None)
        normalized.get("paths", {}).pop("run_dir", None)
        return normalized

    def test_ui_and_cli_new_run_match_ignoring_stale_snapshot_and_continue_keeps_old_model(self):
        # 1. 在 run-001 中放置一份故意过期的历史快照（旧模型、旧批次与旧推理强度）。
        stale_run = self.runs / "98-sample/run-001"
        stale_task, _ = resolve_task_config(
            "98-sample",
            defaults_path=self.defaults_path,
            projects_dir=self.projects_dir,
            benchmarks_dir=self.bench,
            runs_dir=self.runs,
        )
        stale_task["paths"]["run_dir"] = str(stale_run)
        stale_task["codex"]["draft_model"] = "stale-draft-v1"
        stale_task["codex"]["fix_model"] = "stale-fix-v1"
        stale_task["codex"]["reasoning_effort"] = "low"
        stale_task["batching"]["max_methods"] = 3
        write_json(stale_run / "work/task_config.snapshot.json", stale_task)
        orig_snapshot_bytes = (stale_run / "work/task_config.snapshot.json").read_bytes()

        # 2. UI 发现最小项目（无任何 task_*.json）并定位到最新轮次。
        projects = ui_artifacts.discover(
            self.runs,
            benchmarks_dir=self.bench,
            projects_dir=self.projects_dir,
            defaults_path=self.defaults_path,
        )
        self.assertIn("98-sample", projects)
        project = projects["98-sample"]
        self.assertEqual(project.run.name, "run-001")

        # 3. 分别从 CLI 与 UI 为同一项目准备新任务，比较最终配置。
        cli_task, _, cli_run = create_new_run(
            "98-sample",
            defaults_path=self.defaults_path,
            projects_dir=self.projects_dir,
            benchmarks_dir=self.bench,
            runs_dir=self.runs,
        )
        self.assertEqual(cli_run.name, "run-002")

        # UI 新建轮次应原子分配到 run-003，且 prepare_job 后 run-003 必须保持完全为空。
        ui_new_run = self.runs / "98-sample/run-003"
        ui_new_run.mkdir(parents=True)
        ui_project_new = ui_artifacts.replace(project, run=ui_new_run)
        cfg_path, _ = ui_server.prepare_job(
            self.runs, ui_project_new, "run", None, is_new_run=True, job_id="job-new-1"
        )
        self.assertTrue(cfg_path.is_relative_to(self.runs / "_ui_cache"))
        self.assertEqual(list(ui_new_run.iterdir()), [], "UI 临时配置不得提前写入新运行目录")

        ui_loaded, _, loaded_run = load_task_and_env(cfg_path, fresh=True)
        self.assertEqual(loaded_run, ui_new_run)
        self.assertEqual(self._strip_allowed_diffs(ui_loaded), self._strip_allowed_diffs(cli_task))
        self.assertEqual(ui_loaded["codex"]["draft_model"], "model-draft-v2")
        self.assertEqual(ui_loaded["codex"]["fix_model"], "model-fix-v2")
        self.assertEqual(ui_loaded["batching"]["max_methods"], 12)
        self.assertNotIn("reasoning_effort", ui_loaded["codex"])

        # 4. 替换全局默认模型后：新任务使用新模型，继续旧轮次 run-001 必须保留旧快照模型。
        updated_defaults = read_json(self.defaults_path)
        updated_defaults["codex"]["fix_model"] = "model-fix-v3"
        write_json(self.defaults_path, updated_defaults)

        ui_run4 = self.runs / "98-sample/run-004"
        ui_run4.mkdir(parents=True)
        cfg_v3, _ = ui_server.prepare_job(
            self.runs, ui_artifacts.replace(project, run=ui_run4), "run", None, is_new_run=True, job_id="job-new-2"
        )
        self.assertEqual(read_json(cfg_v3)["codex"]["fix_model"], "model-fix-v3")

        cfg_cont, _ = ui_server.prepare_job(
            self.runs, project.with_run("run-001"), "verify", None, is_new_run=False, job_id="job-cont-1"
        )
        self.assertEqual(read_json(cfg_cont)["codex"]["fix_model"], "stale-fix-v1")
        cont_loaded, _, _ = load_task_and_env(cfg_cont, fresh=False)
        self.assertEqual(cont_loaded["codex"]["fix_model"], "stale-fix-v1")
        self.assertEqual((stale_run / "work/task_config.snapshot.json").read_bytes(), orig_snapshot_bytes)

    def test_mock_executor_enters_run_and_check_without_collision_or_extra_run_dir(self):
        projects = ui_artifacts.discover(
            self.runs,
            benchmarks_dir=self.bench,
            projects_dir=self.projects_dir,
            defaults_path=self.defaults_path,
        )
        project = projects["98-sample"]

        # 模拟总控脚本：对 run 调用真实 load_task_and_env(fresh=True) 验证空目录与快照冻结；对 check 仅打印状态。
        mock_orch = self.root / "mock_orchestrator.py"
        write_text(
            mock_orch,
            "\n".join([
                "import argparse, json, sys",
                "from pathlib import Path",
                f"sys.path.insert(0, {str(ORCH_DIR)!r})",
                "from common import load_task_and_env, resolve_legacy_task_config",
                "p = argparse.ArgumentParser()",
                "p.add_argument('cmd')",
                "p.add_argument('--config', type=Path, required=True)",
                "a = p.parse_args()",
                "if a.cmd == 'check':",
                "    task, _ = resolve_legacy_task_config(a.config)",
                "    print(json.dumps({'status': 'passed', 'project_id': task['project_id']}))",
                "    raise SystemExit(0)",
                "task, _, root = load_task_and_env(a.config, fresh=(a.cmd == 'run'))",
                "print(json.dumps({'entered': a.cmd, 'run_name': root.name, 'fix_model': task['codex']['fix_model']}))",
            ]) + "\n",
        )

        jobs = Jobs(self.runs, ui_server.prepare_job, Path(sys.executable), mock_orch)

        # check 不创建任何正式轮次目录。
        chk_job, accepted = jobs.submit(project, "check", None, None)
        self.assertTrue(accepted)
        chk_job.thread.join(15)
        self.assertTrue(chk_job.done)
        self.assertFalse((self.runs / "98-sample").exists(), "check 不得创建正式轮次目录")

        # UI 启动完整 run：自动分配 run-001，成功通过 fresh=True 空目录校验并冻结快照。
        run_job, accepted = jobs.submit(project, "run", "new", None)
        self.assertTrue(accepted)
        run_job.thread.join(15)
        self.assertTrue(run_job.done)
        self.assertEqual(run_job.project.run.name, "run-001")
        done_payload = [payload for _, name, payload in run_job.events if name == "done"][-1]
        self.assertEqual(done_payload["exit_code"], 0, run_job.events)
        frozen = read_json(self.runs / "98-sample/run-001/work/task_config.snapshot.json")
        self.assertEqual(frozen["codex"]["fix_model"], "model-fix-v2")

        # CLI 紧接着创建下一轮，同样成功进入且分配为 run-002，与 UI 快照一致。
        cli_task, _, cli_run = create_new_run(
            "98-sample",
            defaults_path=self.defaults_path,
            projects_dir=self.projects_dir,
            benchmarks_dir=self.bench,
            runs_dir=self.runs,
        )
        self.assertEqual(cli_run.name, "run-002")
        self.assertEqual(self._strip_allowed_diffs(frozen), self._strip_allowed_diffs(cli_task))

    def test_ui_supports_custom_runs_materials_preview_review_fix_packets_and_new_stage_keys(self):
        custom_run = self.runs / "98-sample/trial-custom-20261222"
        write_json(custom_run / "work/state.json", {
            "project_id": "98-sample",
            "stages": {
                "00_precheck": {"status": "done"},
                "01_test_scope": {"status": "done"},
                "02_java_skeleton": {"status": "done"},
                "03_context": {"status": "done", "coverage": {}},
                "prepare": {"status": "done"},
                "05_cangjie_skeleton": {"status": "done"},
                "06_batch_translation": {"status": "done"},
                "07_fragment_translation": {"status": "done"},
                "verification": {"status": "incomplete", "runtime": "passed", "rounds": 1},
            },
            "slots": {},
        })
        write_json(custom_run / "materials/target_signatures.json", {"types": [], "callables": []})
        write_text(custom_run / "work/ui/secret.json", "{}")
        write_text(
            custom_run / "work/08-runtime-build/review-abc/round_0/fix_packets/R1_C001_T001_packet.md",
            "Trigger: `COMPILE_FAIL`\n\n## 验证反馈证据\n```text\nerror: unknown\n```\n\n## 当前仓颉译文\n```cangjie\nold()\n```\n",
        )
        write_json(
            custom_run / "work/08-runtime-build/review-abc/round_0/fix_packets/R1_C001_T001_response.json",
            {"slot_id": "C001_T001", "verdict": "fixed", "code": "fixed()", "explanation": "ok"},
        )

        projects = ui_artifacts.discover(
            self.runs,
            benchmarks_dir=self.bench,
            projects_dir=self.projects_dir,
            defaults_path=self.defaults_path,
        )
        project = projects["98-sample"]
        self.assertIn("trial-custom-20261222", project.run_names())
        selected = project.with_run("trial-custom-20261222")

        # 放行 materials/ 预览，仍拦截 work/ui 与路径穿越。
        preview = ui_workbench.preview_file(selected, "materials/target_signatures.json")
        self.assertEqual(preview["path"], "materials/target_signatures.json")
        with self.assertRaises(ValueError):
            ui_workbench.preview_file(selected, "work/ui/secret.json")
        with self.assertRaises(ValueError):
            ui_workbench.preview_file(selected, "../escape.json")

        # 读取新版 review-*/round_*/fix_packets/ 与新阶段键名 prepare / verification。
        highlights = selected.highlights()
        self.assertEqual(len(highlights["fixed"]), 1)
        self.assertEqual(highlights["fixed"][0]["slot_id"], "C001_T001")
        self.assertEqual(highlights["fixed"][0]["before"], "old()")
        self.assertEqual(highlights["fixed"][0]["after"], "fixed()")
        fb_files = [row["path"] for row in ui_workbench.files_for_stage(selected, "09_feedback")]
        self.assertTrue(any("review-abc/round_0/fix_packets/R1_C001_T001_response.json" in p for p in fb_files))

        overview = selected.overview()
        by_key = {step["key"]: step["status"] for step in overview["steps"]}
        self.assertEqual(by_key["context"], "done")
        self.assertEqual(by_key["08_runtime_validation"], "done")
        self.assertEqual(by_key["09_feedback"], "done")

    def test_ui_pipeline_exposes_failed_status_and_layout_guards(self):
        failed_run = self.runs / "98-sample/trial-failed-20261222"
        write_json(failed_run / "work/state.json", {
            "project_id": "98-sample",
            "stages": {
                "01_test_scope": {"status": "done"},
                "prepare": {"status": "done"},
                "05_cangjie_skeleton": {"status": "done"},
                "verification": {"status": "failed", "rounds": 1},
            },
            "slots": {},
        })
        projects = ui_artifacts.discover(
            self.runs,
            benchmarks_dir=self.bench,
            projects_dir=self.projects_dir,
            defaults_path=self.defaults_path,
        )
        selected = projects["98-sample"].with_run("trial-failed-20261222")
        by_key = {step["key"]: step["status"] for step in selected.overview()["steps"]}
        self.assertEqual(by_key["08_runtime_validation"], "failed")
        self.assertEqual(by_key["09_feedback"], "failed")

        app_js = (UI_DIR / "static/app.js").read_text(encoding="utf-8")
        styles_css = (UI_DIR / "static/styles.css").read_text(encoding="utf-8")
        self.assertIn("function stepStatusMeta(", app_js)
        self.assertIn("未全通过", app_js)
        self.assertIn("/logs/${name}${runQuery}", app_js)
        self.assertIn(".kpi-icon { display: inline-flex;", styles_css)
        self.assertIn("repeat(6,minmax(0,1fr))", styles_css)

    def test_ui_exposes_summary_precheck_diagnosis_audits_and_partial_pass_semantics(self):
        # 1. 预检查失败轮次：STEP 0 必须显式标红且带 precheck_failed 徽章。
        pre_fail = self.runs / "98-sample/run-001"
        write_json(pre_fail / "work/state.json", {
            "project_id": "98-sample",
            "stages": {"00_precheck": {"status": "failed", "failed_checks": ["java_precompile"]}},
            "slots": {},
        })
        write_json(pre_fail / "work/00-precheck/precheck_report.json", {
            "status": "failed",
            "failed_checks": ["java_precompile"],
            "checks": [{"name": "java_precompile", "status": "failed", "reason": "missing jar", "suggestion": "add jar"}],
        })

        # 2. 实跑 100% 通过但含合法受阻槽位的轮次：STEP 4/8/9 应显示 partial 而非红色 failed，并读取 summary/audit/featured。
        pass_run = self.runs / "98-sample/run-002"
        write_json(pass_run / "work/state.json", {
            "project_id": "98-sample",
            "stages": {
                "00_precheck": {"status": "done"},
                "01_test_scope": {"status": "done"},
                "02_java_skeleton": {"status": "done"},
                "03_context": {"status": "done", "coverage": {"reason": "disabled"}},
                "prepare": {"status": "done"},
                "05_cangjie_skeleton": {"status": "partial", "blocked": ["m1"]},
                "06_batch_translation": {"status": "done"},
                "07_fragment_translation": {"status": "done"},
                "verification": {"status": "failed", "runtime": "failed", "rounds": 1},
            },
            "slots": {"C001_T001": {"status": "translated"}, "C001_T002": {"status": "blocked"}},
        })
        write_json(pass_run / "results/reports/compile_report.json", {"status": "ok", "diagnostics": []})
        write_json(pass_run / "results/reports/cangjie_run.json", {"discovered_cases": 2, "cases": {"A.t1": "passed", "A.t2": "passed"}})
        write_json(pass_run / "results/reports/java_baseline.json", {"counts": {"passed": 3, "failed": 0, "skipped": 0}, "cases": {"A#t1": {"status": "passed"}, "A#t2": {"status": "passed"}, "A#t3": {"status": "passed"}}})
        write_json(pass_run / "results/reports/comparison_report.json", {
            "tier_counts": {"PASS_VERIFIED": 2, "BLOCKED_UNSUPPORTED": 1},
            "migratable_pass_rate": {"passed_methods": 2, "eligible_methods": 2, "rate": 1.0},
            "items": [],
        })
        write_json(pass_run / "results/reports/summary.json", {
            "identity": {"code_version": "abc1234", "configured_models": {"draft_model": "m-a", "translation_model": "m-b"}},
            "timing_and_cost": {
                "wall_clock_sec": 120.5, "agent_calls": 4, "agent_cumulative_elapsed_sec": 150.0, "total_tokens": 50000,
                "by_stage_and_attempt": [
                    {"stage": "project_materials", "calls": 1, "ok_calls": 1, "cumulative_elapsed_sec": 40.0, "tokens_used": 20000, "models": ["m-a"]},
                    {"stage": "07_batch_B1", "calls": 3, "ok_calls": 3, "cumulative_elapsed_sec": 110.0, "tokens_used": 30000, "models": ["m-b"]},
                ],
            },
            "pipeline_counts": {"execution_entries": 3, "slot_status_counts": {"translated": 2, "blocked": 1}},
            "verification": {"overall_status": "failed", "reconciliation": {"total_selected_scope": 3}},
        })
        write_json(pass_run / "work/05-cangjie-skeleton/member_audit.json", {"summary": {"disposition_counts": {"slot": 2, "blocked": 1}}, "warnings": []})
        write_json(pass_run / "work/07-fragment-translation/delivery_manifest.json", {"shared_materials": {"p:1": {"has_conflict": False}}, "batches": ["B1"]})
        write_json(pass_run / "work/07-fragment-translation/symbol_lookup_audit.json", {"summary": {"total_requests": 3, "slots_with_requests": 2, "by_category": {"index_miss_not_proven_absent": 3}}})
        write_json(pass_run / "work/08-runtime-build/review-x/round_0/diagnosis.json", {
            "overall_failed": True, "action": "stop_skeleton_root_cause", "reason": "missing helper",
            "skeleton_root_causes": [{"kind": "shared_missing_declaration", "symbol": "helperX", "affected_slots": ["C001_T001"]}],
        })
        write_text(pass_run / "results/summary_report.md", "# report\n")
        write_text(pass_run / "work/08-runtime-build/build/pkg_src/z_extra.cj", "package demo\n")

        projects = ui_artifacts.discover(
            self.runs, benchmarks_dir=self.bench, projects_dir=self.projects_dir, defaults_path=self.defaults_path,
        )
        proj = projects["98-sample"]

        pre_ov = proj.with_run("run-001").overview()
        self.assertEqual(pre_ov["project"]["run_badge"], "precheck_failed")
        self.assertEqual(pre_ov["steps"][0]["status"], "failed")

        ok_proj = proj.with_run("run-002")
        ov = ok_proj.overview()
        self.assertTrue(ov["project"]["executed_all_passed"])
        self.assertEqual(ov["project"]["run_badge"], "partial_pass")
        self.assertEqual(ov["project"]["total_tokens"], 50000)
        self.assertAlmostEqual(ov["project"]["full_scope_pass_rate"], 2 / 3)
        by_key = {s["key"]: s["status"] for s in ov["steps"]}
        self.assertEqual(by_key["05_cangjie_skeleton"], "partial")
        self.assertEqual(by_key["08_runtime_validation"], "partial")
        self.assertEqual(by_key["09_feedback"], "partial")
        self.assertEqual(ov["diagnosis"]["action"], "stop_skeleton_root_cause")
        self.assertEqual(ov["audits"]["symbol_lookup_audit"]["summary"]["total_requests"], 3)
        self.assertEqual([m["key"] for m in ov["stage_metrics"]], ["project_materials", "07_batch"])

        snap = ui_workbench.snapshot(ok_proj)
        self.assertEqual(snap["diagnosis"]["action"], "stop_skeleton_root_cause")
        self.assertIn("live_progress", snap)

        stage8_files = ui_workbench.files_for_stage(ok_proj, "08_runtime_validation")
        self.assertTrue(stage8_files[0]["featured"], "关键报告应优先排在中间文件前")
        self.assertFalse(stage8_files[-1]["featured"])

        wb_js = (UI_DIR / "static/workbench.js").read_text(encoding="utf-8")
        app_js = (UI_DIR / "static/app.js").read_text(encoding="utf-8")
        self.assertIn('data-live-cmd="check"', wb_js)
        self.assertIn("PAGE_STEP", wb_js)
        self.assertIn("实跑全过", wb_js)
        # 严格 CSP (default-src 'self') 下禁止前端拼装内联 style 属性。
        self.assertNotIn('style="', app_js)
        self.assertNotIn('style="', wb_js)

        # 项目列表排序：通过的项目优先排在最前，全未运行时按可通性优先（03/05 排在 01 前）。
        sample_rows = [
            {"id": "01-jsoup", "run_badge": "new", "pass_rate": None},
            {"id": "02-aho-corasick", "run_badge": "new", "pass_rate": None},
            {"id": "03-jmustache", "run_badge": "new", "pass_rate": None},
            {"id": "05-diff-utils", "run_badge": "new", "pass_rate": None},
            {"id": "06-caverphone", "run_badge": "new", "pass_rate": None},
            {"id": "10-rebound", "run_badge": "new", "pass_rate": None},
        ]
        sample_rows.sort(key=ui_server.project_sort_key)
        self.assertEqual([r["id"] for r in sample_rows], [
            "03-jmustache", "05-diff-utils", "02-aho-corasick", "10-rebound", "01-jsoup", "06-caverphone",
        ])

        mixed_rows = [
            {"id": "01-a", "run_badge": "new", "pass_rate": None},
            {"id": "02-b", "run_badge": "compile_failed", "pass_rate": None},
            {"id": "05-e", "run_badge": "partial_pass", "pass_rate": 0.72},
            {"id": "03-c", "run_badge": "partial_pass", "pass_rate": 0.99},
            {"id": "04-d", "run_badge": "precheck_failed", "pass_rate": None},
            {"id": "06-f", "run_badge": "passed", "pass_rate": 1.0},
        ]
        mixed_rows.sort(key=ui_server.project_sort_key)
        self.assertEqual([r["id"] for r in mixed_rows], ["06-f", "03-c", "05-e", "02-b", "04-d", "01-a"])

        # 前端分页、自定义轮次名与新建轮次清空旧态回归检查。
        self.assertIn("wb-custom-run", wb_js)
        self.assertIn("blankNewRunSnapshot", wb_js)
        self.assertIn("data-wb-page", wb_js)
        self.assertIn("blankNewRunData", app_js)

        # 每步墙钟耗时过滤：小于 5 秒的步骤不展示，>=5 秒步骤按顺序保留。
        write_json(pass_run / "results/reports/summary.json", {
            **read_json(pass_run / "results/reports/summary.json"),
            "timing_and_cost": {
                **read_json(pass_run / "results/reports/summary.json")["timing_and_cost"],
                "stages_timing": {
                    "01_test_scope": {"wall_clock_sec": 0.2},
                    "prepare": {"wall_clock_sec": 120.5},
                    "05_cangjie_skeleton": {"wall_clock_sec": 35.0},
                    "07_fragment_translation": {"wall_clock_sec": 0.1},
                    "verification": {"wall_clock_sec": 8.4},
                },
            },
        })
        timings, _ = ok_proj.step_timings()
        self.assertEqual([t["stage"] for t in timings], ["prepare", "05_cangjie_skeleton", "verification"])

    def test_custom_new_run_name_creates_named_dir_and_rejects_duplicate(self):
        projects = ui_artifacts.discover(
            self.runs, benchmarks_dir=self.bench, projects_dir=self.projects_dir, defaults_path=self.defaults_path,
        )
        project = projects["98-sample"]
        mock_orch = self.root / "mock_custom_orch.py"
        write_text(
            mock_orch,
            "\n".join([
                "import argparse, json, sys",
                "from pathlib import Path",
                f"sys.path.insert(0, {str(ORCH_DIR)!r})",
                "from common import load_task_and_env",
                "p = argparse.ArgumentParser()",
                "p.add_argument('cmd')",
                "p.add_argument('--config', type=Path, required=True)",
                "a = p.parse_args()",
                "task, _, root = load_task_and_env(a.config, fresh=(a.cmd == 'run'))",
                "print(json.dumps({'run_name': root.name}))",
            ]) + "\n",
        )
        jobs = Jobs(self.runs, ui_server.prepare_job, Path(sys.executable), mock_orch)
        job, accepted = jobs.submit(project, "run", "new", None, custom_run_name="demo-baseline-v1")
        self.assertTrue(accepted)
        job.thread.join(15)
        self.assertTrue(job.done)
        self.assertEqual(job.project.run.name, "demo-baseline-v1")
        done_payload = [payload for _, name, payload in job.events if name == "done"][-1]
        self.assertEqual(done_payload["exit_code"], 0, job.events)
        self.assertTrue((self.runs / "98-sample/demo-baseline-v1/work/task_config.snapshot.json").is_file())

        # 同名重复创建应明确拒绝。
        with self.assertRaises(ValueError):
            jobs.submit(project, "run", "new", None, custom_run_name="demo-baseline-v1")

    def test_trash_run_dir_moves_run_to_trash_cleans_empty_parent_and_guards_paths(self):
        run_dir = self.runs / "98-sample/run-001"
        write_json(run_dir / "work/state.json", {"project_id": "98-sample", "stages": {}, "slots": {}})

        dest = ui_server.trash_run_dir(self.runs, "98-sample", "run-001")
        self.assertFalse(run_dir.exists())
        self.assertTrue((dest / "work/state.json").is_file())
        self.assertTrue(dest.is_relative_to(self.runs / ".trash/98-sample"))
        self.assertFalse((self.runs / "98-sample").exists(), "空项目目录应自动清理以恢复未运行态")

        projects = ui_artifacts.discover(
            self.runs, benchmarks_dir=self.bench, projects_dir=self.projects_dir, defaults_path=self.defaults_path,
        )
        self.assertEqual(projects["98-sample"].run_names(), [])
        self.assertEqual(projects["98-sample"].listing()["status"], "new")

        # 拒绝非法轮次名、系统保留目录与不存在的轮次。
        for bad in ("new", "_ui_cache", ".trash", "../escape", "run-999"):
            with self.assertRaises(ValueError):
                ui_server.trash_run_dir(self.runs, "98-sample", bad)


if __name__ == "__main__":
    unittest.main()
