"""Java → 仓颉测试翻译。主流程只组织工具间依赖和复验循环。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from tempfile import TemporaryDirectory, mkdtemp
from pathlib import Path

from common import (ORCHESTRATOR_DIR, RunLayout, StateStore, create_new_run, java_classpath,
                    load_existing_run, load_task_and_env, read_json, resolve_existing_run_dir,
                    resolve_legacy_task_config, resolve_project_id, resolve_task_config, write_json,
                    write_results_summary)
from communication import Channel, Handoff
from codex_runner import agent_dispatcher
from material_scheduler import MaterialScheduler
from materials import Materials
import tool_adapters as tools
from tool_adapters import call


def do_discover(task_cfg, run_dir, state):
    layout = RunLayout(run_dir)
    paths = task_cfg["paths"]
    selected = call(tools.discover_tests, Path(paths["java_project"]), task_cfg.get("scope", {}))
    if not selected["selected_test_files"]:
        raise RuntimeError("没有找到 Java 测试，请检查 scope.test_files")
    output = layout.scope_dir / "selected_tests.json"
    write_json(output, selected)
    audit_output = layout.scope_dir / "candidate_audit.json"
    write_json(audit_output, {
        "project_id": task_cfg.get("project_id"),
        "counts": selected["counts"],
        "audit_summary": selected.get("audit_summary", {}),
        "candidates": selected.get("candidate_audit", []),
    })
    write_json(layout.translation_config, {
        "project_root": paths["java_project"], "output_dir": str(layout.work),
        "test_files": selected["selected_test_files"],
        "test_support_files": selected["test_support_files"],
        "target_sources": [paths["cangjie_business"]],
        "target_package": task_cfg.get("scope", {}).get("target_package"),
        "exclude": task_cfg.get("scope", {}).get("exclude", []), "unresolved": [],
    })
    state.mark_stage("01_test_scope", "done", artifacts=[
        "work/01-test-scope/selected_tests.json",
        "work/01-test-scope/candidate_audit.json",
        "work/translation_config.json",
    ], **selected["counts"],
        candidate_files=selected.get("audit_summary", {}).get("total_candidates", 0),
        pending_review_files=len(selected.get("audit_summary", {}).get("pending_review_files", [])))
    return selected


class Pipeline:
    def __init__(self, task, env, root, state):
        self.task, self.env, self.root, self.state = task, env, root, state
        self.layout = RunLayout(root)
        paths = task["paths"]
        self.java = Path(paths["java_project"])
        self.target = Path(paths["cangjie_business"])
        self.deps = [Path(p) for p in paths.get("cangjie_extra_deps", [])]
        self.materials = Materials(root, env)
        self.scheduler = MaterialScheduler(self.materials, lambda index, queries:
            call(tools.query_context_symbols, index, queries, env))
        self.channel = Channel(root, agent_dispatcher(root, task, env), self.scheduler.request)

    def prepare(self):
        mark = self.state.mark_stage
        precheck_dir = self.layout.work / "00-precheck"
        # 在提交并行分析与首次模型请求之前先完成项目预检查，避免缺依赖或源码损坏白耗额度。
        precheck = call(tools.run_project_precheck, self.task, self.env,
                        work_dir=precheck_dir, check_writable_dir=self.root)
        precheck_report = precheck_dir / "precheck_report.json"
        write_json(precheck_report, precheck)
        if precheck["status"] != "passed":
            mark("00_precheck", "failed", failed_checks=precheck["failed_checks"],
                 artifacts=["work/00-precheck/precheck_report.json"])
            raise RuntimeError(
                f"项目预检查未通过（{', '.join(precheck['failed_checks'])}），详见 {precheck_report}"
            )
        mark("00_precheck", "done", checks=len(precheck["checks"]),
             artifacts=["work/00-precheck/precheck_report.json"])
        selected = do_discover(self.task, self.root, self.state)
        mark("prepare", "running")
        # 上下文先解析原始源码，直到关联成员时才等待已发布的 members.json。
        signal = self.layout.work / "members_ready.json"
        signal.unlink(missing_ok=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            project = pool.submit(call, tools.generate_project, self.layout, self.task, self.env,
                                  selected, self.channel, tools.run_pmtool)
            context = pool.submit(call, tools.run_context_tool, self.java, selected,
                                  self.layout.java_skeleton_dir / "members.json", self.env, self.root, signal,
                                  classpath=java_classpath(self.task, self.env),
                                  scope=self.task.get("scope"))
            try:
                members = call(tools.run_skeleton_extractor, self.java, selected, self.env, self.root)
            except Exception:
                write_json(signal, {"ready": False})
                raise
            write_json(signal, {"ready": True})
            mark("02_java_skeleton", "done", members=len(read_json(members)["members"]))
            context.result()
            coverage = call(tools.enrich_context_with_coverage, selected, self.task, self.env, self.root)
            mark("03_context", "done", coverage=coverage)
            project.result()
        self.scheduler.prepare("members", "project", "signatures", "java_index", "rules")
        call(tools.summarize_context, self.layout, self.task, self.channel)
        self.materials.publish()
        mark("prepare", "done")

    def _allow_partial(self, report):
        # 骨架工具契约：partial = 0 结构错误，且每个 blocked 成员都写明了原因（check_skeleton 对无原因的 blocked 直接报错）。
        # 下游 batch_slicer 会把这些成员记为 blocked 槽位并保留在原范围分母里，因此默认放行，不针对任何项目写特例。
        # 需要严格门禁时显式配置 policy.skeleton_partial = "block"；旧键 diagnose_partial=True 仍视为放行。
        policy = self.task.get("policy", {})
        allowed = policy.get("skeleton_partial", "allow") != "block" or policy.get("diagnose_partial") is True
        return bool(allowed and report.get("status") == "partial" and report.get("errors") == []
                    and not report.get("missing_invocations")
                    and report.get("blocked") and report.get("slots", 0) > 0)

    def skeleton(self):
        self.state.mark_stage("05_cangjie_skeleton", "running")
        limit = self.task.get("batching", {}).get("skeleton_max_members", 25)
        jobs = self.channel.request_material("skeleton_packets", build=tools.build_skeleton_packets,
                                             target_source=self.target, skeleton_max_members=int(limit))
        pending = tools.render_plain_test_parts(jobs, self.materials.read("members"))
        self.channel.request_agents("05_skeleton", pending, ORCHESTRATOR_DIR / "schemas/skeleton_response.schema.json")
        call(tools.apply_skeleton_responses, self.root, jobs)
        report = call(tools.run_skeleton_checker, self.root, self.target, self.env)
        if report["exit_code"] == 2 and self._allow_partial(report):
            self.materials.publish()
            self.state.mark_stage("05_cangjie_skeleton", "partial", blocked=report["blocked"])
            return
        if report["exit_code"] or report.get("status") != "passed":
            raise RuntimeError(f"骨架检查未通过，详见 {self.layout.cangjie_skeleton_dir / 'skeleton_check.json'}")
        self.materials.publish()
        self.state.mark_stage("05_cangjie_skeleton", "done", packets=len(jobs))

    def translate(self):
        self.scheduler.prepare("mapping", "project", "members", "context", "rules")
        report = read_json(self.layout.cangjie_skeleton_dir / "skeleton_check.json")
        if report["status"] != "passed" and not self._allow_partial(report):
            raise RuntimeError("请先通过骨架检查")
        self.state.mark_stage("06_batch_translation", "running")
        call(tools.translate_fragments, self.root, self.task, self.state, self.channel)
        self.state.mark_stage("06_batch_translation", "done")
        return self.assemble()

    def assemble(self):
        result = call(tools.assemble_cangjie_tests, self.root)
        self.materials.publish(assembly=self.layout.fragment_dir / "assembly_report.json")
        self.state.mark_stage("07_fragment_translation", "done", **result)
        return result

    def runtime(self, number):
        if number == 0:
            baseline = call(tools.run_java_baseline, self.java, self.materials.read("scope"),
                            self.task, self.env, self.root)
            if baseline["status"] != "ok" or not baseline.get("counts", {}).get("passed"):
                raise RuntimeError(f"Java 基线无效，详见 {self.layout.java_baseline_report}")
        return call(tools.compile_and_run_cangjie, self.target, self.deps, self.env, self.root, self.state)

    def static(self, folder):
        inputs = self.scheduler.prepare("tests", "lines", "mapping", "members", "project",
                                        "context", "suites", "java_index")
        inputs.update(java=self.java, cangjie=self.target, skeleton=self.layout.cangjie_skeleton_dir,
                      config=self.layout.translation_config)
        return call(tools.static_review, inputs, self.env, folder)

    def verify(self):
        limit = max(0, int(self.task.get("codex", {}).get("max_fix_rounds", 2)))
        weak = self.task.get("policy", {}).get("retranslate_weak_warnings", False)
        history = []
        mark = self.state.mark_stage
        mark("verification", "running")
        # 独立 verify 也使用新目录，防止读到同名历史响应。
        self.layout.runtime_build_dir.mkdir(parents=True, exist_ok=True)
        review_dir = Path(mkdtemp(prefix="review-", dir=self.layout.runtime_build_dir))
        offline_recovered = False
        for number in range(limit + 1):
            # 本轮两路均结束才允许改写译文。每轮静态材料单独保存。
            folder = review_dir / f"round_{number}"
            with ThreadPoolExecutor(max_workers=2) as pool:
                disabled = self.task.get("policy", {}).get("static_validation") == "disabled"
                static = None if disabled else pool.submit(self.static, folder)
                outcome = self.runtime(number)
                try:
                    review = (static.result() if static else
                              {"status": "unavailable", "reason": "本轮未启用静态验证"})
                except (OSError, ValueError, RuntimeError) as exc:
                    review = {"status": "incomplete", "reason": str(exc)}
            verdict = assess(outcome, review, self.state, weak)
            # 先定位失败责任环节，再决定离线重装配、定点重翻译或安全停止。
            diagnosis = call(tools.diagnose_verification_failure, self.root, outcome, review,
                             self.state, include_weak_warnings=weak,
                             allow_offline_reassemble=not offline_recovered)
            folder.mkdir(parents=True, exist_ok=True)
            write_json(folder / "diagnosis.json", diagnosis)
            history.append({
                "round": number, "directory": str(folder), "outcome": outcome,
                "static": review, "diagnosis": diagnosis, **verdict,
            })
            write_json(self.layout.runtime_build_dir / "verification_history.json", {"attempts": history})
            write_json(self.layout.results_reports / "verification.json", history[-1])
            if not verdict["needs_fix"]:
                break
            if diagnosis["action"] == "offline_reassemble" and not offline_recovered:
                recovered = call(tools.recover_slots_from_raw_responses, self.root,
                                 diagnosis["reassemble_slots"], self.state)
                offline_recovered = True
                if recovered > 0:
                    self.assemble()
                    if number < limit:
                        continue
                    # 即使 max_fix_rounds=0，离线重装配不消耗模型额度，复验一次更新结果。
                    outcome = self.runtime(number + 1)
                    verdict = assess(outcome, review, self.state, weak)
                    diagnosis = call(tools.diagnose_verification_failure, self.root, outcome, review,
                                     self.state, include_weak_warnings=weak,
                                     allow_offline_reassemble=False)
                    history.append({
                        "round": number + 1, "directory": str(folder), "outcome": outcome,
                        "static": review, "diagnosis": diagnosis, **verdict,
                    })
                    write_json(self.layout.runtime_build_dir / "verification_history.json", {"attempts": history})
                    write_json(self.layout.results_reports / "verification.json", history[-1])
                    break
                # 若离线重洗未恢复任何槽位，立即关闭离线重装配并重新归因，允许当轮进入定点修复。
                diagnosis = call(tools.diagnose_verification_failure, self.root, outcome, review,
                                 self.state, include_weak_warnings=weak,
                                 allow_offline_reassemble=False)
                write_json(folder / "diagnosis.json", diagnosis)
                history[-1]["diagnosis"] = diagnosis
                write_json(self.layout.runtime_build_dir / "verification_history.json", {"attempts": history})
                write_json(self.layout.results_reports / "verification.json", history[-1])
            if number == limit or not diagnosis["should_retranslate"]:
                break
            jobs = call(tools.build_fix_packets, self.root, self.channel.request_material,
                        self.state, round_no=number + 1, include_weak_warnings=weak,
                        static_issues=review.get("issues", []), fix_dir=folder / "fix_packets",
                        allowed_slots=diagnosis["retranslate_slots"])
            if not jobs:
                break
            self.channel.request_agents(f"09_fix_r{number+1}", jobs,
                                        ORCHESTRATOR_DIR / "schemas/fix_response.schema.json", use_fix_model=True)
            if not call(tools.apply_fix_responses, self.root, jobs, self.state):
                break
            self.assemble()
        mark("verification", verdict["status"], rounds=number, static=review["status"],
             runtime=verdict["runtime"], issues=verdict["unresolved"], diagnosis_action=diagnosis["action"])
        return verdict


def assess(outcome, review, state, weak):
    comparison = outcome.get("comparison") or {}
    tiers = comparison.get("tier_counts", {})
    execution = outcome.get("execution") or {}
    failed = {k: v for k, v in tiers.items() if v and k not in {"PASS_VERIFIED", "PASS_WEAK_WARNING"}}
    runtime_ok = (outcome["compile"]["status"] == "ok" and execution.get("exit_code") == 0
                  and execution.get("discovered_cases", 0) > 0 and tiers.get("PASS_VERIFIED", 0) + tiers.get("PASS_WEAK_WARNING", 0) > 0 and not failed)
    unresolved = []
    if not runtime_ok:
        unresolved.append(f"运行验证未通过 {failed or outcome['compile']['status']}")
    if weak and tiers.get("PASS_WEAK_WARNING"):
        unresolved.append("存在弱断言警告")
    if review["status"] == "failed" or review.get("issues"):
        unresolved.append("静态验证发现问题")
    blocked = [sid for sid, row in state.data["slots"].items()
               if row.get("status") in {"deferred", "blocked", "unsupported", "target_behavior_diff"}]
    isolated = state.data.get("stages", {}).get("07_fragment_translation", {}).get("isolated_slots")
    if isolated:
        unresolved.append(f"装配隔离槽位 {isolated}")
    if blocked:
        unresolved.append(f"未解决槽位 {blocked}")
    needs_fix = bool(unresolved)
    if review["status"] in {"incomplete", "unavailable"}:
        unresolved.append(review.get("reason", "静态验证未完成"))
    return {"status": "failed" if needs_fix else "incomplete" if unresolved else "passed",
            "runtime": "passed" if runtime_ok else "failed", "static": review["status"],
            "needs_fix": needs_fix, "unresolved": unresolved}


def execute(cmd, task, env, root, state):
    if cmd == "status":
        return state.data
    if cmd == "discover":
        return do_discover(task, root, state)["counts"]
    pipeline = Pipeline(task, env, root, state)
    if cmd in {"prepare", "skeleton", "run"}:
        if cmd != "skeleton" or not state.stage_done("prepare"):
            pipeline.prepare()
        if cmd == "prepare":
            return state.data["stages"]
        pipeline.skeleton()
        if cmd == "skeleton":
            return state.data["stages"]
    if cmd in {"translate", "run"}:
        result = pipeline.translate()
        if cmd == "translate":
            return result
    if cmd == "assemble":
        return pipeline.assemble()
    if cmd == "mutate":
        return call(tools.run_lightweight_mutation_check, pipeline.target, pipeline.deps, env, root)
    return pipeline.verify()


def prepare_command_context(
    cmd: str,
    *,
    config: Path | None = None,
    project: str | None = None,
    run: str | None = None,
    runs_dir: Path | None = None,
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
    defaults_path: Path | None = None,
):
    """统一准备本轮任务与运行目录；区分新建轮次、继续已有轮次、临时 discover 与只读 status。"""
    if cmd == "check":
        if config is not None:
            if run is not None:
                raise ValueError("check 不占用正式轮次，请勿传入 --run")
            task, env = resolve_legacy_task_config(config)
            return task, env, None, None
        if not project:
            raise ValueError("必须提供 --config 或 --project")
        if run is not None:
            raise ValueError("check 不占用正式轮次，请勿传入 --run")
        pid = resolve_project_id(project, benchmarks_dir=benchmarks_dir, projects_dir=projects_dir)
        task, env = resolve_task_config(
            pid, defaults_path=defaults_path, projects_dir=projects_dir,
            benchmarks_dir=benchmarks_dir, runs_dir=runs_dir,
        )
        return task, env, None, None

    if config is not None:
        if run is not None:
            raise ValueError("使用 --config 时请通过配置文件指定路径，勿同时传入 --run")
        task, env, root = load_task_and_env(config, fresh=cmd == "run", readonly=cmd == "status")
        return task, env, root, None

    if not project:
        raise ValueError("必须提供 --config 或 --project")
    pid = resolve_project_id(project, benchmarks_dir=benchmarks_dir, projects_dir=projects_dir)

    if cmd == "status":
        run_dir = resolve_existing_run_dir(pid, run, runs_dir=runs_dir, allow_latest=True)
        task, env, root = load_existing_run(run_dir, expected_project_id=pid, readonly=True)
        return task, env, root, None

    if cmd == "run":
        if run is not None:
            raise ValueError("完整 run 总是新建轮次，不接受 --run；如需续跑请执行具体阶段命令")
        task, env, root = create_new_run(
            pid, defaults_path=defaults_path, projects_dir=projects_dir,
            benchmarks_dir=benchmarks_dir, runs_dir=runs_dir,
        )
        return task, env, root, None

    if cmd == "discover":
        if run is None:
            # 独立 discover 未指定轮次时使用临时目录，不占用正式轮次编号也不污染 runs/。
            temp = TemporaryDirectory(prefix=f"sa-discover-{pid}-")
            temp_root = Path(temp.name).resolve()
            task, env = resolve_task_config(
                pid, overrides={"paths": {"run_dir": str(temp_root)}},
                defaults_path=defaults_path, projects_dir=projects_dir,
                benchmarks_dir=benchmarks_dir, runs_dir=runs_dir,
            )
            RunLayout(temp_root).ensure_base_dirs()
            return task, env, temp_root, temp
        run_dir = resolve_existing_run_dir(pid, run, runs_dir=runs_dir, allow_latest=False)
        task, env, root = load_existing_run(run_dir, expected_project_id=pid, stage="discover", readonly=False)
        return task, env, root, None

    if cmd == "prepare":
        if run is None:
            task, env, root = create_new_run(
                pid, defaults_path=defaults_path, projects_dir=projects_dir,
                benchmarks_dir=benchmarks_dir, runs_dir=runs_dir,
            )
            return task, env, root, None
        run_dir = resolve_existing_run_dir(pid, run, runs_dir=runs_dir, allow_latest=False)
        task, env, root = load_existing_run(run_dir, expected_project_id=pid, stage="prepare", readonly=False)
        return task, env, root, None

    # 其余写入阶段必须显式指定既有轮次，沿用原快照并校验前置产物。
    run_dir = resolve_existing_run_dir(pid, run, runs_dir=runs_dir, allow_latest=False)
    task, env, root = load_existing_run(
        run_dir, expected_project_id=pid, stage=cmd, readonly=False,
        require_prepared_for_skeleton=(cmd == "skeleton"),
    )
    return task, env, root, None


def _safe_write_summary(root: Path, state: StateStore, *, interruption: dict | None = None) -> None:
    """在正常结束、部分阶段、交接等待或异常中断时输出截至当时的报告；汇总失败绝不覆盖原始异常。"""
    try:
        write_results_summary(root, state, interruption=interruption)
    except Exception as summary_err:
        print(f"[warn] 汇总报告生成失败（不影响主流程异常）：{summary_err}", file=sys.stderr)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cmd", choices="check discover prepare skeleton translate assemble verify mutate run status".split())
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--config", type=Path, help="旧版单项目任务书 JSON 路径")
    source.add_argument("--project", help="项目 ID 或唯一编号前缀（如 03 或 03-jmustache）")
    parser.add_argument("--run", default=None, help="已有轮次（如 001 或 run-001）；仅 status 可省略以查最新")
    args = parser.parse_args(argv)
    task, env, root, cleanup = prepare_command_context(
        args.cmd, config=args.config, project=args.project, run=args.run,
    )
    try:
        if args.cmd == "check":
            report = call(tools.run_project_precheck, task, env)
            print(json.dumps(report, ensure_ascii=False, default=str, indent=2))
            return 0 if report["status"] == "passed" else 1
        state = StateStore(root, task["project_id"])
        try:
            result = execute(args.cmd, task, env, root, state)
        except Handoff as waiting:
            state.mark_stage(waiting.result["stage"], "waiting", pending=waiting.result["pending"])
            _safe_write_summary(root, state, interruption={"stage": waiting.result["stage"], "reason": "等待人工交接（chat_handoff）"})
            print(json.dumps(waiting.result, ensure_ascii=False, default=str))
            return 2
        except BaseException as error:
            if args.cmd != "status":
                running_stage = args.cmd
                for name, stage in list(state.data["stages"].items()):
                    if stage.get("status") == "running":
                        running_stage = name
                        state.mark_stage(name, "failed", reason=str(error))
                state.mark_stage(args.cmd, "failed", reason=str(error))
                _safe_write_summary(root, state, interruption={"stage": running_stage, "reason": str(error) or type(error).__name__})
            raise
        if args.cmd != "status" and cleanup is None:
            _safe_write_summary(root, state)
        print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
        return {"failed": 1, "incomplete": 2, "skipped": 1}.get(result.get("status"), 0)
    finally:
        if cleanup is not None:
            cleanup.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
