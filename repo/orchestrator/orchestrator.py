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
import hashlib
import json
import statistics
from pathlib import Path
import sys
from typing import Any

from common import (
    RunLayout,
    StateStore,
    emit_event,
    ensure_repo_import_paths,
    load_task_and_env,
    read_json,
    write_json,
    write_text,
)

ensure_repo_import_paths()

from batch_slicer import (
    apply_skeleton_responses,
    assemble_cangjie_tests,
    build_skeleton_packets,
    pack_and_slice_batches,
    process_batch_responses,
)
from codex_runner import dispatch_codex_jobs, response_ready
from feedback_retranslator import apply_fix_responses, build_fix_packets
from on_demand_coverage import collect_on_demand_coverage, find_unresolved_selectors
from preflight_c03 import extract_cangjie_c03, preflight_select_tests
from runtime_verifier import (
    compile_and_run_cangjie,
    run_java_baseline,
    run_lightweight_mutation_check,
)
from tool_adapters import (
    query_context_symbols,
    run_context_tool,
    run_skeleton_checker,
    run_skeleton_extractor,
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
        f"- 运行对账 7 档分级：`{json.dumps(tiers, ensure_ascii=False)}`",
        f"- 跟踪槽位状态分布（共 {len(slot_rows)} 项）：`{json.dumps(status_counts, ensure_ascii=False)}`",
    ]
    if rate := comp_rep.get("migratable_pass_rate"):
        percentage = f"{rate['rate']:.2%}" if rate["rate"] is not None else "无可迁移方法"
        lines.append(
            f"- 可迁移测试通过率 {rate['passed_methods']}/{rate['eligible_methods']}（{percentage}）"
            f"，明确受阻 {tiers.get('BLOCKED_UNSUPPORTED', 0)}，意外数量差异 {tiers.get('COUNT_MISMATCH', 0)}"
        )
    batch_history = layout.fragment_dir / "batch_history.json"
    if batch_history.is_file():
        batches = list(read_json(batch_history).values())
        if batches:
            sizes = [batch["packet_bytes"] for batch in batches]
            lines.append(
                f"- Batch 共 {len(batches)} 包，基建 {sum(b['kind'] == 'infra' for b in batches)} 包，"
                f"包体最小 / 中位 / 最大 {min(sizes)} / {statistics.median(sizes):g} / {max(sizes)} 字节，"
                f"每包最多 {max(len(b['slot_ids']) for b in batches)} 个槽位、"
                f"{max(b.get('source_lines', 0) for b in batches)} 行 Java 代码"
            )
    verification_history = layout.runtime_build_dir / "verification_history.json"
    if verification_history.is_file():
        attempts = read_json(verification_history)["attempts"]
        errors = [
            sum(d["severity"] == "error" for d in attempt["outcome"]["compile"]["diagnostics"])
            for attempt in attempts
        ]
        if errors:
            lines.append(f"- 编译诊断错误数（初轮及反馈重译后）{' → '.join(map(str, errors))}")
    if comp_rep:
        confirmed_diffs = sum(bool(item.get("target_behavior_diff")) for item in comp_rep["items"])
        lines.append(f"- 运行结果差异中已确认的目标业务行为差异 {confirmed_diffs} 项")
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

    if state.stage_done("00_preflight") and all(path.is_file() for path in (
            pre_dir / "cangjie_symbols.json", pre_dir / "selected_tests.json", layout.translation_config)):
        return read_json(pre_dir / "cangjie_symbols.json"), read_json(pre_dir / "selected_tests.json")

    state.mark_stage("00_preflight", "running", artifacts=["work/00-preflight"])
    c03 = extract_cangjie_c03(cj_root, extra_deps, env_cfg, pre_dir)
    if not c03["packages"] or not (c03["types"] or c03["callables"]):
        raise RuntimeError(f"C03 did not extract target signatures: {pre_dir / 'cangjie_symbols.json'}")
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
    state.mark_stage("00_preflight", "done", artifacts=["work/00-preflight"],
                     c03_callables=len(c03["callables"]), **selected["counts"])
    return c03, selected


def do_prepare(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> None:
    layout = RunLayout(run_dir)
    _, selected = do_preflight(task_cfg, env_cfg, run_dir, state)
    java_root = Path(task_cfg["paths"]["java_project"])

    if not state.stage_done("02_java_skeleton"):
        state.mark_stage("02_java_skeleton", "running", artifacts=["work/02-java-skeleton"])
        members_path = run_skeleton_extractor(java_root, selected, env_cfg, run_dir)
        table = read_json(members_path)
        emit_event(run_dir, "java_cases_ready", stage="02_java_skeleton",
                   path=members_path.relative_to(run_dir).as_posix(),
                   invocations=len(table.get("test_invocations", [])))
        state.mark_stage("02_java_skeleton", "done", members=len(table.get("members", [])),
                         artifacts=[members_path.relative_to(run_dir).as_posix()])
    else:
        members_path = layout.java_skeleton_dir / "members.json"

    suite_dir = layout.context_dir / "suites"
    if not state.stage_done("03_context") or not any(suite_dir.glob("*/tests/*.json")):
        state.mark_stage("03_context", "running", artifacts=["work/03-context"])
        run_context_tool(java_root, selected, members_path, env_cfg, run_dir)
        state.data["stages"].pop("03b_on_demand_coverage", None)
        state.mark_stage("03_context", "done", artifacts=["work/03-context/index", "work/03-context/suites"],
                         suites=len(list(suite_dir.glob("*/tests"))))

    if not state.stage_done("01_java_baseline"):
        state.mark_stage("01_java_baseline", "running", artifacts=["work/01-java-baseline"])
        base_rep = run_java_baseline(java_root, selected, task_cfg, env_cfg, run_dir)
        if base_rep["status"] != "ok" or not base_rep.get("counts", {}).get("passed"):
            raise RuntimeError(f"Java baseline did not run successfully: {layout.java_baseline_report}")
        state.mark_stage("01_java_baseline", "done", baseline_status=base_rep["status"], counts=base_rep.get("counts"),
                         artifacts=["results/reports/java_baseline.json", "logs/java_junit.log"])

    cov_mode = task_cfg.get("policy", {}).get("coverage_mode", "on_demand")
    if cov_mode == "on_demand" and not state.stage_done("03b_on_demand_coverage"):
        state.mark_stage("03b_on_demand_coverage", "running", artifacts=["work/03-context"])
        unresolved = find_unresolved_selectors(run_dir)
        cov_rep = collect_on_demand_coverage(unresolved, task_cfg, env_cfg, run_dir)
        state.mark_stage("03b_on_demand_coverage", "done", requested=cov_rep["requested"], collected=cov_rep["collected"])


def do_skeleton(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    layout = RunLayout(run_dir)
    c03, selected = do_preflight(task_cfg, env_cfg, run_dir, state)
    check_path = layout.cangjie_skeleton_dir / "skeleton_check.json"
    plan_path = layout.cangjie_skeleton_dir / "skeleton_manifest.json"
    response_dir = layout.cangjie_skeleton_dir / "responses"
    limit = int(task_cfg.get("batching", {}).get("skeleton_max_members", 25))
    schema = HERE / "schemas" / "skeleton_response.schema.json"
    if state.stage_done("05_cangjie_skeleton") and check_path.is_file():
        stamp = check_path.stat().st_mtime_ns
        previous = read_json(plan_path) if plan_path.is_file() else {}
        expected = [run_dir / item["response"] for item in previous.get("parts", [])]
        if (previous.get("skeleton_max_members", limit) == limit
                and all(path.is_file() for path in expected)
                and all(response.stat().st_mtime_ns <= stamp for response in response_dir.glob("*_response.json"))):
            return read_json(check_path)

    state.mark_stage("05_cangjie_skeleton", "running", artifacts=["work/05-cangjie-skeleton"])
    legacy = set()
    for src in selected["selected_test_files"]:
        name = Path(src).stem
        response = response_dir / f"{name}_skeleton_response.json"
        packet = layout.cangjie_skeleton_dir / "packets" / f"{name}_skeleton_packet.md"
        candidates = (response, response.with_suffix(".partial.json"))
        if packet.is_file() and any(response_ready(path, schema)
                                    and read_json(path)["target_file"] == f"{name}_test.cj" for path in candidates):
            legacy.add(name)
    tasks = build_skeleton_packets(run_dir, c03, selected, target_source=Path(task_cfg["paths"]["cangjie_business"]),
                                   skeleton_max_members=limit, legacy_classes=frozenset(legacy))
    parts = [{
        "class_name": task["class_name"], "target_file": task["target_file"],
        "part_index": task.get("part_index", 1), "part_count": task.get("part_count", 1),
        "item_count": task["item_count"], "packet": Path(task["packet"]).relative_to(run_dir).as_posix(),
        "response": Path(task["response"]).relative_to(run_dir).as_posix(),
    } for task in tasks]
    write_json(plan_path, {"skeleton_max_members": limit, "parts": parts})
    res = dispatch_codex_jobs(
        tasks,
        schema_path=schema,
        run_dir=run_dir,
        env_profile=env_cfg,
        task_config=task_cfg,
        stage_label="05_skeleton",
    )
    if res.get("pending"):
        state.mark_stage("05_cangjie_skeleton", "waiting", pending=res["pending"])
        return res
    if res["failed"]:
        raise RuntimeError(f"骨架 SubAgent 调用失败: {res['failed']}")

    apply_skeleton_responses(run_dir, tasks)
    check_rep = run_skeleton_checker(run_dir, Path(task_cfg["paths"]["cangjie_business"]), env_cfg)
    if check_rep["exit_code"] not in (0, 2):
        raise RuntimeError(f"check_skeleton.py 校验未通过: {check_rep.get('errors')}")
    emit_event(run_dir, "skeleton_ready", stage="05_cangjie_skeleton",
               path="work/05-cangjie-skeleton/member_mapping.json",
               mappings=read_json(layout.cangjie_skeleton_dir / "member_mapping.json"), parts=parts)
    state.mark_stage(
        "05_cangjie_skeleton",
        "done",
        check_status=check_rep.get("status"),
        slots=check_rep.get("slots", 0),
        blocked=len(check_rep.get("blocked", [])),
        packets=len(parts), sharded_classes=len({item["class_name"] for item in parts if item["part_count"] > 1}),
        artifacts=["work/05-cangjie-skeleton/member_mapping.json", "work/05-cangjie-skeleton/skeleton_check.json",
                   "work/05-cangjie-skeleton/skeleton_manifest.json"],
    )
    return check_rep


def do_translate(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    c03, _ = do_preflight(task_cfg, env_cfg, run_dir, state)
    rules_file = Path(env_cfg["rules_file"])
    context_file = RunLayout(run_dir).fragment_dir / "extra_context.json"
    extra_ctx = read_json(context_file) if context_file.is_file() else {}
    index_dir = RunLayout(run_dir).context_dir / "index"
    project_id = task_cfg["project_id"]
    evidence_dir = HERE / "translation_contexts"
    evidence_path = evidence_dir / f"{project_id}.md"
    target_evidence = (evidence_path.read_text(encoding="utf-8")
                       if evidence_path.resolve().parent == evidence_dir and evidence_path.is_file() else "")

    def consume(batch):
        summary = process_batch_responses(run_dir, [batch], state)
        for sid, queries in summary["need_context"].items():
            extra_ctx[sid] = query_context_symbols(index_dir, queries, env_cfg)
        if summary["need_context"]:
            write_json(context_file, extra_ctx)

    while True:
        state.mark_stage("05_batch_packing", "running", artifacts=["work/07-fragment-translation/batches"])
        manifest = pack_and_slice_batches(
            run_dir, task_cfg, c03, rules_file, state, extra_context_by_slot=extra_ctx,
            target_evidence=target_evidence,
        )
        batch_history = read_json(context_file.parent / "batch_history.json")
        state.mark_stage("05_batch_packing", "done", batches=len(batch_history),
                         artifacts=["work/07-fragment-translation/batch_history.json"])
        if not manifest:
            break
        state.mark_stage("06_batch_translation", "running", batches=len(manifest),
                         artifacts=["work/07-fragment-translation/results"])
        stage = "07_batch_" + manifest[0]["batch_id"]
        dres = dispatch_codex_jobs(
            manifest,
            schema_path=HERE / "schemas" / "batch_response.schema.json",
            run_dir=run_dir,
            env_profile=env_cfg,
            task_config=task_cfg,
            stage_label=stage,
            translation=True,
            on_response=consume,
        )
        if dres.get("pending"):
            state.mark_stage("06_batch_translation", "waiting", pending=dres["pending"])
            return dres
        if dres["failed"]:
            raise RuntimeError(f"Codex CLI 批次失败，详见 {dres['failed']}")

    state.mark_stage("06_batch_translation", "done", artifacts=["work/07-fragment-translation/results"])
    state.mark_stage("07_fragment_translation", "running", artifacts=["results/tests"])
    asm = assemble_cangjie_tests(run_dir)
    state.mark_stage("07_fragment_translation", "done", artifacts=["results/tests", "work/07-fragment-translation/slot_lines.json"], **asm)
    write_results_summary(run_dir, state)
    return asm


def do_verify(task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> dict[str, Any]:
    c03, _ = do_preflight(task_cfg, env_cfg, run_dir, state)
    cj_root = Path(task_cfg["paths"]["cangjie_business"])
    deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]
    max_rounds = int(task_cfg.get("codex", {}).get("max_fix_rounds", 2))
    include_weak = task_cfg.get("policy", {}).get("retranslate_weak_warnings", False)

    layout = RunLayout(run_dir)
    state.mark_stage("08_runtime_validation", "running", artifacts=["work/08-runtime-build", "results/reports"])
    ledger_path = layout.runtime_build_dir / "verification_history.json"

    def test_digest():
        digest = hashlib.sha256()
        for path in sorted(layout.results_tests.glob("*.cj")):
            digest.update(path.name.encode("utf-8"))
            digest.update(path.read_bytes())
        return digest.hexdigest()

    ledger = read_json(ledger_path) if ledger_path.is_file() else {"attempts": []}
    checkpoint = ledger["attempts"][-1] if ledger["attempts"] else {}

    def verify_attempt(round_no):
        result = compile_and_run_cangjie(cj_root, deps, env_cfg, run_dir, state)
        archived_logs = layout.logs / "verification"
        write_text(archived_logs / f"round_{round_no}_compile.log",
                   layout.cjc_compile_log.read_text(encoding="utf-8"))
        if result["execution"] is not None:
            write_text(archived_logs / f"round_{round_no}_run.log",
                       layout.cangjie_run_log.read_text(encoding="utf-8"))
        ledger["attempts"].append({"round": round_no, "test_digest": test_digest(), "outcome": result})
        write_json(ledger_path, ledger)
        return result

    if checkpoint.get("test_digest") == test_digest() and not ledger.get("complete"):
        outcome = checkpoint["outcome"]
        next_round = checkpoint["round"] + 1
    else:
        if ledger["attempts"]:
            write_json(ledger_path.with_name("previous_verification_history.json"), ledger)
        ledger = {"attempts": [], "complete": False}
        outcome = verify_attempt(0)
        next_round = 1

    for rno in range(next_round, min(max_rounds, 2) + 1):
        fix_jobs = build_fix_packets(run_dir, c03, state, round_no=rno, include_weak_warnings=include_weak)
        if not fix_jobs:
            break
        state.mark_stage("09_feedback", "running", round=rno, slots=len(fix_jobs),
                         artifacts=["work/08-runtime-build/fix_packets"])
        dres = dispatch_codex_jobs(
            fix_jobs,
            schema_path=HERE / "schemas" / "fix_response.schema.json",
            run_dir=run_dir,
            env_profile=env_cfg,
            task_config=task_cfg,
            stage_label=f"09_fix_r{rno}",
            use_fix_model=True,
        )
        if dres.get("pending"):
            state.mark_stage("09_feedback", "waiting", round=rno, pending=dres["pending"])
            return dres
        if dres["failed"]:
            raise RuntimeError(f"Codex CLI 反馈重译失败，详见 {dres['failed']}")
        apply_fix_responses(run_dir, fix_jobs, state)
        assemble_cangjie_tests(run_dir)
        outcome = verify_attempt(rno)

    ledger["complete"] = True
    write_json(ledger_path, ledger)
    state.mark_stage("09_feedback", "done", rounds=max(0, len(ledger["attempts"]) - 1),
                     artifacts=["work/08-runtime-build/verification_history.json"])
    state.mark_stage(
        "08_runtime_validation",
        "done" if outcome["compile"]["status"] == "ok" else "failed",
        artifacts=["results/reports/compile_report.json", "results/reports/comparison_report.json"],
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
    for name in ("preflight", "prepare", "skeleton", "translate", "assemble", "verify", "mutate", "run", "status"):
        sp = sub.add_parser(name)
        sp.add_argument("--config", required=True, type=Path, help="task_config.json 路径")
    args = p.parse_args()

    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    state = StateStore(run_dir, task_cfg["project_id"])

    try:
        return execute(args.cmd, task_cfg, env_cfg, run_dir, state)
    except Exception as exc:
        for stage, entry in list(state.data["stages"].items()):
            if entry.get("status") == "running":
                state.mark_stage(stage, "failed", reason=str(exc))
        raise


def execute(cmd: str, task_cfg: dict[str, Any], env_cfg: dict[str, Any], run_dir: Path, state: StateStore) -> int:
    if cmd == "status":
        print(json.dumps(state.data, ensure_ascii=False, indent=2))
        return 0
    if cmd == "preflight":
        _, sel = do_preflight(task_cfg, env_cfg, run_dir, state)
        print(json.dumps(sel["counts"], ensure_ascii=False, indent=2))
        return 0
    if cmd == "prepare":
        do_prepare(task_cfg, env_cfg, run_dir, state)
        print(json.dumps(state.data["stages"], ensure_ascii=False, indent=2))
        return 0
    if cmd == "skeleton":
        print(json.dumps(do_skeleton(task_cfg, env_cfg, run_dir, state), ensure_ascii=False, indent=2))
        return 0
    if cmd == "translate":
        print(json.dumps(do_translate(task_cfg, env_cfg, run_dir, state), ensure_ascii=False, indent=2))
        return 0
    if cmd == "assemble":
        print(json.dumps(assemble_cangjie_tests(run_dir), ensure_ascii=False, indent=2))
        return 0
    if cmd == "verify":
        vf = do_verify(task_cfg, env_cfg, run_dir, state)
        if vf.get("mode") == "chat_handoff":
            print(json.dumps(vf, ensure_ascii=False, indent=2))
            return 0
        print(json.dumps({"compile": vf["compile"]["status"], "tiers": (vf.get("comparison") or {}).get("tier_counts")}, ensure_ascii=False, indent=2))
        return int(vf["compile"]["status"] != "ok")
    if cmd == "mutate":
        state.mark_stage("08b_mutation", "running", artifacts=["work/08-runtime-build/mutants"])
        cj_root = Path(task_cfg["paths"]["cangjie_business"])
        deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]
        mut_rep = run_lightweight_mutation_check(cj_root, deps, env_cfg, run_dir)
        if mut_rep.get("status") == "skipped":
            state.mark_stage("08b_mutation", "failed", reason=mut_rep.get("reason"))
            print(json.dumps(mut_rep, ensure_ascii=False, indent=2))
            return 1
        state.mark_stage("08b_mutation", "done", mutation_score=mut_rep.get("mutation_score"), killed=mut_rep.get("killed"), valid=mut_rep.get("valid_mutants"))
        write_results_summary(run_dir, state)
        print(json.dumps(mut_rep, ensure_ascii=False, indent=2))
        return 0
    if cmd == "run":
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
        if vf.get("mode") == "chat_handoff":
            print(json.dumps(vf, ensure_ascii=False, indent=2))
            return 0
        print(json.dumps({
            "compile": vf.get("compile", {}).get("status"),
            "tiers": (vf.get("comparison") or {}).get("tier_counts"),
            "results_dir": str(RunLayout(run_dir).results),
            "summary": str(RunLayout(run_dir).summary_report),
        }, ensure_ascii=False, indent=2))
        return int(vf["compile"]["status"] != "ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
