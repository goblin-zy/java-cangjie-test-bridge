"""Java → 仓颉测试翻译。主流程只组织工具间依赖和复验循环。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from tempfile import mkdtemp
from pathlib import Path

from common import (ORCHESTRATOR_DIR, RunLayout, StateStore, java_classpath, load_task_and_env,
                    read_json, write_json, write_results_summary)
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
    write_json(layout.translation_config, {
        "project_root": paths["java_project"], "output_dir": str(layout.work),
        "test_files": selected["selected_test_files"],
        "test_support_files": selected["test_support_files"],
        "target_sources": [paths["cangjie_business"]],
        "target_package": task_cfg.get("scope", {}).get("target_package"),
        "exclude": task_cfg.get("scope", {}).get("exclude", []), "unresolved": [],
    })
    state.mark_stage("01_test_scope", "done", artifacts=["work/01-test-scope/selected_tests.json",
                     "work/translation_config.json"], **selected["counts"])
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
        selected = do_discover(self.task, self.root, self.state)
        mark = self.state.mark_stage
        mark("prepare", "running")
        # 上下文先解析原始源码，直到关联成员时才等待已发布的 members.json。
        signal = self.layout.work / "members_ready.json"
        signal.unlink(missing_ok=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            project = pool.submit(call, tools.generate_project, self.layout, self.task, self.env,
                                  selected, self.channel, tools.run_pmtool)
            context = pool.submit(call, tools.run_context_tool, self.java, selected,
                                  self.layout.java_skeleton_dir / "members.json", self.env, self.root, signal,
                                  classpath=java_classpath(self.task, self.env))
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
        return (self.task.get("policy", {}).get("diagnose_partial", False)
                and report.get("status") == "partial" and report.get("errors") == []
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
            history.append({"round": number, "directory": str(folder), "outcome": outcome, "static": review, **verdict})
            write_json(self.layout.runtime_build_dir / "verification_history.json", {"attempts": history})
            write_json(self.layout.results_reports / "verification.json", history[-1])
            if not verdict["needs_fix"] or number == limit:
                break
            jobs = call(tools.build_fix_packets, self.root, self.channel.request_material,
                        self.state, round_no=number + 1, include_weak_warnings=weak,
                        static_issues=review.get("issues", []), fix_dir=folder / "fix_packets")
            if not jobs:
                break
            self.channel.request_agents(f"09_fix_r{number+1}", jobs,
                                        ORCHESTRATOR_DIR / "schemas/fix_response.schema.json", use_fix_model=True)
            if not call(tools.apply_fix_responses, self.root, jobs, self.state):
                break
            self.assemble()
        mark("verification", verdict["status"], rounds=number, static=review["status"],
             runtime=verdict["runtime"], issues=verdict["unresolved"])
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


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cmd", choices="discover prepare skeleton translate assemble verify mutate run status".split())
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    task, env, root = load_task_and_env(args.config, fresh=args.cmd == "run", readonly=args.cmd == "status")
    state = StateStore(root, task["project_id"])
    try:
        result = execute(args.cmd, task, env, root, state)
    except Handoff as waiting:
        state.mark_stage(waiting.result["stage"], "waiting", pending=waiting.result["pending"])
        print(json.dumps(waiting.result, ensure_ascii=False, default=str))
        return 2
    except Exception as error:
        for name, stage in list(state.data["stages"].items()):
            if stage.get("status") == "running":
                state.mark_stage(name, "failed", reason=str(error))
        state.mark_stage(args.cmd, "failed", reason=str(error))
        raise
    if args.cmd in {"translate", "assemble", "verify", "run", "mutate"}:
        write_results_summary(root, state)
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
    return {"failed": 1, "incomplete": 2, "skipped": 1}.get(result.get("status"), 0)


if __name__ == "__main__":
    raise SystemExit(main())
