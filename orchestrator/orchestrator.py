"""Master CLI entry point (`orchestrator.py`) for the unified Java -> Cangjie test platform.

Subcommands:
  preflight  Step 0: C03 target AST extraction + unsupported test class filter
  prepare    Steps 0-3: preflight + untouched Java skeleton + context_tool v2 + on-demand coverage + Java baseline
  skeleton   Step 4: Codex SubAgent Cangjie skeleton generation + untouched check_skeleton.py
  translate  Steps 5-7: Batch auto-packing (10-12/batch), 3-10KB slicing, Codex SubAgent, 5-stage ingest & assembly
  assemble   Step 7 only: Re-assemble translated slots into .cj files & refresh slot_lines.json
  verify     Steps 8-9: Pure-ASCII cjc compile & run + Java comparison + <=2 rounds single-slot feedback retranslation
  mutate     Optional: Run lightweight mutation fault-detection check on compiled Cangjie package
  run        End-to-end execution with automatic checkpoint resume
  status     Inspect <RUN_DIR>/work/state.json progress
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from batch_slicer import (
    apply_skeleton_responses,
    assemble_cangjie_tests,
    build_skeleton_packets,
    pack_and_slice_batches,
    process_batch_responses,
)
from codex_runner import dispatch_codex_jobs
from common import RunLayout, StateStore, load_task_and_env, read_json, write_json, write_text
from feedback_retranslator import apply_fix_responses, build_fix_packets
from on_demand_coverage import collect_on_demand_coverage, find_unresolved_selectors
from preflight_c03 import (
    extract_cangjie_c03,
    preflight_select_tests,
    query_untouched_context_symbols,
    run_untouched_context_v2,
    run_untouched_skeleton_checker,
    run_untouched_skeleton_extractor,
)
from runtime_verifier import (
    compile_and_run_cangjie,
    run_java_baseline,
    run_lightweight_mutation_check,
)

HERE = Path(__file__).resolve().parent


def write_results_summary(run_dir: Path, state: StateStore) -> None:
    """Publish clean `results/reports/slot_status.json` and `results/summary_report.md`."""
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()

    slots = state.data.get("slots", {})
    status_counts: dict[str, int] = {}
    slot_rows: list[dict[str, Any]] = []
    for sid, info in sorted(slots.items()):
        st = info.get("status", "unknown")
        status_counts[st] = status_counts.get(st, 0) + 1
        slot_rows.append({
            "slot_id": sid,
            "status": st,
            "weak_assertion_flag": bool(info.get("weak_assertion_flag", False)),
            "fix_rounds": int(info.get("fix_rounds", 0)),
            "note": info.get("note", ""),
            "updated_at": info.get("updated_at", ""),
        })

    write_json(
        layout.slot_status_report,
        {
            "project_id": state.data["project_id"],
            "updated_at": state.data["updated_at"],
            "total_slots": len(slot_rows),
            "status_counts": status_counts,
            "slots": slot_rows,
        },
    )

    compile_rep = read_json(layout.compile_report) if layout.compile_report.is_file() else {}
    comp_rep = read_json(layout.comparison_report) if layout.comparison_report.is_file() else {}
    java_rep = read_json(layout.java_baseline_report) if layout.java_baseline_report.is_file() else {}
    mut_rep = read_json(layout.mutation_report) if layout.mutation_report.is_file() else {}

    test_files = sorted(p.name for p in layout.results_tests.glob("*.cj"))
    tiers = comp_rep.get("tier_counts", {})

    agent_calls, agent_sec = 0, 0.0
    if layout.agent_metrics.is_file():
        for line in layout.agent_metrics.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                agent_calls += 1
                agent_sec += float(rec.get("elapsed_sec", 0.0))
            except ValueError:
                pass

    lines = [
        f"# 迁移与验证汇总报告 (`{state.data['project_id']}`)",
        "",
        f"- 更新时间：`{state.data['updated_at']}`",
        f"- 最终测试文件（`results/tests/`）：`{', '.join(test_files) if test_files else '(尚未生成)'}`",
        f"- 原 Java 基准：`{json.dumps(java_rep.get('counts', {}), ensure_ascii=False) if java_rep else '(未运行)'}`",
        f"- 仓颉编译状态：`{compile_rep.get('status', '(未运行)')}`",
        f"- 运行对账 6 档分级：`{json.dumps(tiers, ensure_ascii=False)}`",
        f"- 跟踪槽位状态分布（共 {len(slot_rows)} 项）：`{json.dumps(status_counts, ensure_ascii=False)}`",
    ]
    if mut_rep:
        lines.append(
            f"- 轻量变异检出：`killed={mut_rep.get('killed')}/{mut_rep.get('valid_mutants')}, score={mut_rep.get('mutation_score')}`"
        )
    if agent_calls:
        lines.append(f"- Codex SubAgent 调用统计：`{agent_calls} 次，累计耗时 {round(agent_sec, 1)}s`")
    lines += [
        "",
        "## 交付文件索引（`results/`）",
        "- 最终仓颉测试代码：`results/tests/`",
        "- 结构化验收报告：`results/reports/`（`comparison_report.json` / `compile_report.json` / `cangjie_run.json` / `java_baseline.json` / `slot_status.json` / `mutation_report.json`）",
        "",
        "## 各阶段执行记录",
        *[f"- **{k}**: `{json.dumps(v, ensure_ascii=False)}`" for k, v in state.data["stages"].items()],
    ]
    write_text(layout.summary_report, "\n".join(lines) + "\n")


def do_preflight(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> tuple[dict[str, Any], dict[str, Any]]:
    layout = RunLayout(run_dir)
    pre_dir = layout.preflight_dir
    java_root = Path(task_cfg["paths"]["java_project"])
    cj_root = Path(task_cfg["paths"]["cangjie_business"])
    extra_deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]

    if state.stage_done("00_preflight") and (pre_dir / "cangjie_symbols.json").is_file():
        return read_json(pre_dir / "cangjie_symbols.json"), read_json(pre_dir / "selected_tests.json")

    c03 = extract_cangjie_c03(cj_root, extra_deps, env_cfg, pre_dir)
    selected = preflight_select_tests(java_root, task_cfg, c03, pre_dir)
    if not selected["selected_test_files"]:
        raise RuntimeError("前置门控未匹配到可迁移测试文件；请核对 task_config.json 的 scope.test_files")

    compat_cfg = {
        "project_root": str(java_root),
        "output_dir": str(layout.work),
        "test_files": selected["selected_test_files"],
        "test_support_files": selected["test_support_files"],
        "target_sources": [str(cj_root)],
        "target_package": (c03.get("packages") or [None])[0],
        "exclude": task_cfg.get("scope", {}).get("exclude", []),
        "unresolved": [],
    }
    write_json(layout.translation_config, compat_cfg)
    state.mark_stage("00_preflight", "done", c03_callables=len(c03["callables"]), **selected["counts"])
    return c03, selected


def do_prepare(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> None:
    if task_cfg.get("context", {}).get("provider") == "jtcc":
        do_prepare_static(task_cfg, env_cfg, run_dir, state)
        # Full prepare/run keeps the existing orchestrator's baseline responsibility.
        # The dedicated prepare-static entry never calls this branch.
        layout = RunLayout(run_dir)
        if not state.stage_done("01_java_baseline"):
            selected = read_json(layout.preflight_dir / "selected_tests.json")
            baseline = run_java_baseline(Path(task_cfg["paths"]["java_project"]), selected, task_cfg, env_cfg, run_dir)
            state.mark_stage("01_java_baseline", "done", baseline_status=baseline["status"], counts=baseline.get("counts"))
        return
    layout = RunLayout(run_dir)
    _, selected = do_preflight(task_cfg, env_cfg, run_dir, state)
    java_root = Path(task_cfg["paths"]["java_project"])

    if not state.stage_done("02_java_skeleton"):
        members_path = run_untouched_skeleton_extractor(java_root, selected, env_cfg, run_dir)
        state.mark_stage("02_java_skeleton", "done", members=len(read_json(members_path).get("members", [])))
    else:
        members_path = layout.java_skeleton_dir / "members.json"

    if not state.stage_done("03_context"):
        run_untouched_context_v2(java_root, selected, members_path, env_cfg, run_dir)
        state.mark_stage("03_context", "done")

    if not state.stage_done("01_java_baseline"):
        base_rep = run_java_baseline(java_root, selected, task_cfg, env_cfg, run_dir)
        state.mark_stage("01_java_baseline", "done", baseline_status=base_rep["status"], counts=base_rep.get("counts"))

    cov_mode = task_cfg.get("policy", {}).get("coverage_mode", "on_demand")
    if cov_mode == "on_demand" and not state.stage_done("03b_on_demand_coverage"):
        unresolved = find_unresolved_selectors(run_dir)
        cov_rep = collect_on_demand_coverage(unresolved, task_cfg, env_cfg, run_dir)
        state.mark_stage("03b_on_demand_coverage", "done", requested=cov_rep["requested"], collected=cov_rep["collected"])


def do_prepare_static(task_cfg, env_cfg, run_dir, state):
    from jtcc_adapter import lock_static_inputs, prepare_context, provider
    if not provider(task_cfg):
        raise ValueError("prepare-static requires context.provider=jtcc")
    layout = RunLayout(run_dir)
    if state.data["stages"] and not (layout.context_dir / "jtcc/input-lock.json").is_file():
        raise ValueError("JTCC_NEW_RUN_DIR_REQUIRED_FOR_PROVIDER_SWITCH")
    lock_static_inputs(task_cfg, env_cfg, run_dir)
    c03, selected = do_preflight(task_cfg, env_cfg, run_dir, state)
    if c03.get("issues"):
        raise ValueError("JTCC_C03_STATIC_EXTRACTION_FAILED")
    if not state.stage_done("02_java_skeleton"):
        catalog = run_untouched_skeleton_extractor(Path(task_cfg["paths"]["java_project"]), selected, env_cfg, run_dir)
        state.mark_stage("02_java_skeleton", "done", members=len(read_json(catalog)["members"]))
    supplied = prepare_context(task_cfg, env_cfg, selected, run_dir)
    tasks = build_skeleton_packets(run_dir, c03, selected, context_provider="jtcc", rules_file=Path(env_cfg["rules_file"]),
        agent_material_profile=task_cfg.get("batching", {}).get("agent_material_profile", "r04"))
    write_json(layout.context_dir / "jtcc/skeleton-packet-tasks.json",
               [{k: str(v) if isinstance(v, Path) else v for k, v in task.items()} for task in tasks])
    state.mark_stage("03_context", "done", context_provider="jtcc", cache=supplied["cache"])
    state.mark_stage("04_skeleton_packets", "done", packets=len(tasks), model="NOT_RUN")
    report = {"status": "PASS_REAL_ORCHESTRATOR_STATIC_PREPARATION", "provider": supplied,
              "skeletonPackets": len(tasks), "modelUsage": None, "javaBusinessTests": "NOT_RUN", "cangjieTests": "NOT_RUN"}
    write_json(layout.results_reports / "jtcc-static-preparation.json", report)
    return report


def do_skeleton(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    if task_cfg.get("context", {}).get("provider") == "jtcc":
        if state.data.get("protocol_fixture"):
            raise ValueError("JTCC_PROTOCOL_FIXTURE_IS_NOT_MODEL_TRANSLATION_USE_NEW_RUN")
        do_prepare_static(task_cfg, env_cfg, run_dir, state)
    layout = RunLayout(run_dir)
    c03, selected = do_preflight(task_cfg, env_cfg, run_dir, state)
    if state.stage_done("05_cangjie_skeleton"):
        if task_cfg.get("context", {}).get("provider") == "jtcc":
            from jtcc_adapter import bind_target_slots
            bind_target_slots(run_dir)
        return read_json(layout.cangjie_skeleton_dir / "skeleton_check.json")

    tasks = build_skeleton_packets(run_dir, c03, selected,
        context_provider=task_cfg.get("context", {}).get("provider", "legacy"), rules_file=Path(env_cfg["rules_file"]),
        agent_material_profile=task_cfg.get("batching", {}).get("agent_material_profile", "r04"))
    res = dispatch_codex_jobs(
        tasks,
        schema_path=HERE / "schemas" / "skeleton_response.schema.json",
        run_dir=run_dir,
        env_profile=env_cfg,
        task_config=task_cfg,
        stage_label="05_skeleton",
    )
    if res["mode"] == "chat_handoff":
        return res
    if res["failed"]:
        raise RuntimeError(f"骨架 SubAgent 调用失败: {res['failed']}")

    apply_skeleton_responses(run_dir, tasks)
    check_rep = run_untouched_skeleton_checker(run_dir, Path(task_cfg["paths"]["cangjie_business"]), env_cfg)
    if check_rep["exit_code"] not in (0, 2):
        raise RuntimeError(f"check_skeleton.py 校验未通过: {check_rep.get('errors')}")
    state.mark_stage(
        "05_cangjie_skeleton",
        "done",
        check_status=check_rep.get("status"),
        slots=check_rep.get("slots", 0),
        blocked=len(check_rep.get("blocked", [])),
    )
    return check_rep


def do_translate(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    jtcc_mode = task_cfg.get("context", {}).get("provider") == "jtcc"
    if jtcc_mode:
        from jtcc_adapter import lock_static_inputs, bind_target_slots
        lock_static_inputs(task_cfg, env_cfg, run_dir)
        if state.data.get("protocol_fixture") or bind_target_slots(run_dir)['origin'] == 'PROTOCOL_FIXTURE':
            raise ValueError("JTCC_PROTOCOL_FIXTURE_IS_NOT_MODEL_TRANSLATION_USE_NEW_RUN")
    c03, _ = do_preflight(task_cfg, env_cfg, run_dir, state)
    rules_file = Path(env_cfg["rules_file"])
    extra_ctx: dict[str, list[dict[str, Any]]] = {}

    max_rounds = len(read_json(RunLayout(run_dir).cangjie_skeleton_dir / "member_mapping.json")) + 3 if jtcc_mode else 3
    for round_idx in range(1, max_rounds + 1):
        manifest = pack_and_slice_batches(
            run_dir, task_cfg, c03, rules_file, state, extra_context_by_slot=extra_ctx
        )
        if not manifest:
            break
        jobs = [b for b in manifest if not b.get("depends_on")] if jtcc_mode else manifest
        if not jobs:
            raise ValueError("JTCC_BATCH_DEPENDENCY_BLOCKED")
        dres = dispatch_codex_jobs(
            jobs,
            schema_path=HERE / "schemas" / "batch_response.schema.json",
            run_dir=run_dir,
            env_profile=env_cfg,
            task_config=task_cfg,
            stage_label=f"07_batch_r{round_idx}",
        )
        if dres["mode"] == "chat_handoff":
            return dres

        summary = process_batch_responses(run_dir, jobs, state)
        if not summary["need_context"] and not summary["missing_slots"]:
            if jtcc_mode and len(jobs) < len(manifest):
                continue
            break
        index_dir = RunLayout(run_dir).context_dir / "index"
        for sid, queries in summary["need_context"].items():
            extra_ctx[sid] = ([{"query": q, "id": "QUERY_UNSUPPORTED", "detail": "JTCC source-side supplementary query is deferred; existing required materials remain mandatory."} for q in queries]
                             if jtcc_mode else query_untouched_context_symbols(index_dir, queries, env_cfg))

    asm = assemble_cangjie_tests(run_dir)
    state.mark_stage("07_fragment_translation", "done", **asm)
    write_results_summary(run_dir, state)
    return asm


def do_verify(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    c03, _ = do_preflight(task_cfg, env_cfg, run_dir, state)
    cj_root = Path(task_cfg["paths"]["cangjie_business"])
    deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]
    max_rounds = int(task_cfg.get("codex", {}).get("max_fix_rounds", 2))
    include_weak = task_cfg.get("policy", {}).get("retranslate_weak_warnings", False)

    outcome = compile_and_run_cangjie(cj_root, deps, env_cfg, run_dir, state)
    for rno in range(1, max_rounds + 1):
        fix_jobs = build_fix_packets(run_dir, c03, state, round_no=rno, include_weak_warnings=include_weak)
        if not fix_jobs:
            break
        dres = dispatch_codex_jobs(
            fix_jobs,
            schema_path=HERE / "schemas" / "fix_response.schema.json",
            run_dir=run_dir,
            env_profile=env_cfg,
            task_config=task_cfg,
            stage_label=f"09_fix_r{rno}",
            use_fix_model=True,
        )
        if dres["mode"] == "chat_handoff":
            return dres
        if apply_fix_responses(run_dir, fix_jobs, state) == 0:
            break
        assemble_cangjie_tests(run_dir)
        outcome = compile_and_run_cangjie(cj_root, deps, env_cfg, run_dir, state)

    state.mark_stage(
        "08_runtime_validation",
        "done",
        compile_status=outcome["compile"]["status"],
        tiers=(outcome.get("comparison") or {}).get("tier_counts", {}),
    )
    write_results_summary(run_dir, state)
    return outcome


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("preflight", "prepare", "prepare-static", "batch-static", "skeleton", "translate", "assemble", "verify", "mutate", "run", "status"):
        sp = sub.add_parser(name)
        sp.add_argument("--config", required=True, type=Path, help="task_config.json 路径")
        if name == "batch-static":
            sp.add_argument("--responses", type=Path)
            sp.add_argument("--response-origin", choices=["PROTOCOL_FIXTURE", "EXTERNAL_RESPONSE"], default="EXTERNAL_RESPONSE")
    args = p.parse_args()

    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    state = StateStore(run_dir, task_cfg["project_id"])

    if args.cmd in {"prepare-static", "batch-static"}:
        try:
            result = do_prepare_static(task_cfg, env_cfg, run_dir, state)
            if args.cmd == "batch-static":
                from jtcc_adapter import safe, seal_target_skeleton
                from jtcc_packets import verify_packets
                layout = RunLayout(run_dir)
                if args.responses:
                    tasks = read_json(layout.context_dir / "jtcc/skeleton-packet-tasks.json")
                    for task in tasks:
                        task["response"] = safe(args.responses, Path(task["response"]).name)
                    apply_skeleton_responses(run_dir, tasks)
                    seal_target_skeleton(run_dir, args.response_origin)
                    if args.response_origin == "PROTOCOL_FIXTURE":
                        state.data["protocol_fixture"] = True
                        state.save()
                c03 = read_json(layout.preflight_dir / "cangjie_symbols.json")
                batches = pack_and_slice_batches(run_dir, task_cfg, c03, Path(env_cfg["rules_file"]), state)
                result = verify_packets(run_dir, batches)
                result.update(responseOrigin=read_json(layout.cangjie_skeleton_dir / "target-skeleton-identity.json")["origin"],
                              modelUsage=None, translation="NOT_RUN")
                state.mark_stage("06_static_batch_packets", "done", verification_status=result["status"],
                                 **{k: v for k, v in result.items() if k != "status"})
                write_json(layout.results_reports / "jtcc-static-batches.json", result)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        except Exception as error:
            state.mark_stage("jtcc_static_gate", "failed", command=args.cmd, error=str(error))
            print(json.dumps({"status": "BLOCKED_STATIC_PREPARATION", "error": str(error)}, ensure_ascii=False))
            return 2

    if args.cmd == "status":
        print(json.dumps(state.data, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "preflight":
        _, sel = do_preflight(task_cfg, env_cfg, run_dir, state)
        print(json.dumps(sel["counts"], ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "prepare":
        do_prepare(task_cfg, env_cfg, run_dir, state)
        print(json.dumps(state.data["stages"], ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "skeleton":
        print(json.dumps(do_skeleton(task_cfg, env_cfg, run_dir, state), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "translate":
        print(json.dumps(do_translate(task_cfg, env_cfg, run_dir, state), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "assemble":
        print(json.dumps(assemble_cangjie_tests(run_dir), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "verify":
        vf = do_verify(task_cfg, env_cfg, run_dir, state)
        print(json.dumps({"compile": vf["compile"]["status"], "tiers": (vf.get("comparison") or {}).get("tier_counts")}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "mutate":
        cj_root = Path(task_cfg["paths"]["cangjie_business"])
        deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]
        mut_rep = run_lightweight_mutation_check(cj_root, deps, env_cfg, run_dir)
        state.mark_stage("08b_mutation", "done", mutation_score=mut_rep.get("mutation_score"), killed=mut_rep.get("killed"), valid=mut_rep.get("valid_mutants"))
        write_results_summary(run_dir, state)
        print(json.dumps(mut_rep, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "run":
        do_prepare(task_cfg, env_cfg, run_dir, state)
        sk = do_skeleton(task_cfg, env_cfg, run_dir, state)
        if sk.get("mode") == "chat_handoff":
            print(json.dumps(sk, ensure_ascii=False, indent=2))
            return 0
        tr = do_translate(task_cfg, env_cfg, run_dir, state)
        if tr.get("mode") == "chat_handoff":
            print(json.dumps(tr, ensure_ascii=False, indent=2))
            return 0
        vf = do_verify(task_cfg, env_cfg, run_dir, state)
        print(json.dumps({
            "compile": vf.get("compile", {}).get("status"),
            "tiers": (vf.get("comparison") or {}).get("tier_counts"),
            "results_dir": str(RunLayout(run_dir).results),
            "summary": str(RunLayout(run_dir).summary_report),
        }, ensure_ascii=False, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
