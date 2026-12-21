"""[Missing Tool 6] Feedback re-translation tool (第13周.md 一.2).

Synthesizes runtime verification outcomes (primary: COMPILE_FAIL + EXEC_MISMATCH)
and static/weak-assertion warnings (auxiliary: PASS_WEAK_WARNING), generates single-slot
targeted fix packets, dispatches strong-model Codex SubAgents, enforces max_fix_rounds <= 2
with an identical-error circuit breaker, and protects target_behavior_diff cases.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (_REPO_ROOT / "orchestrator", _REPO_ROOT / "tools" / "support"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from cangjie_text import ANSI_RE, CJ_CASE_RE, CJ_ASSERT_RE, clean_imports
from common import ORCHESTRATOR_DIR, RunLayout, StateStore, emit_event, load_task_and_env, read_json, write_json

HERE = ORCHESTRATOR_DIR


def select_slots_for_retranslation(
    run_dir: Path, include_weak_warnings: bool = False
) -> list[tuple[str, str]]:
    """Prioritize runtime verification failures, optionally appending auxiliary weak-assertion warnings."""
    layout = RunLayout(run_dir)
    compile_rep = read_json(layout.compile_report) if layout.compile_report.is_file() else {}
    comp_rep = read_json(layout.comparison_report) if layout.comparison_report.is_file() else {}

    selected: list[tuple[str, str]] = []
    seen: set[str] = set()
    for sid in compile_rep.get("failed_slots", []):
        if sid not in seen:
            selected.append((sid, "COMPILE_FAIL"))
            seen.add(sid)
    # 编译失败时磁盘上的运行对账可能属于上一轮。
    if compile_rep.get("status") != "ok":
        return selected
    for sid in comp_rep.get("mismatch_slots", []):
        if sid not in seen:
            selected.append((sid, "EXEC_MISMATCH"))
            seen.add(sid)
    if include_weak_warnings:
        for sid in comp_rep.get("weak_warning_slots", []):
            if sid not in seen:
                selected.append((sid, "PASS_WEAK_WARNING"))
                seen.add(sid)
    return selected


def build_fix_packets(
    run_dir: Path,
    request,
    state: StateStore,
    round_no: int,
    include_weak_warnings: bool = False,
    static_issues=(),
    fix_dir: Path | None = None,
) -> list[dict[str, Any]]:
    targets = select_slots_for_retranslation(run_dir, include_weak_warnings=include_weak_warnings)
    problems = {item["slot_id"]: item["message"] for item in static_issues
                if item.get("slot_id") and item.get("message")}
    runtime_ids = {sid for sid, _ in targets}
    targets.extend((sid, "STATIC") for sid in problems if sid not in runtime_ids)
    if not targets:
        return []

    layout = RunLayout(run_dir)
    compile_rep = read_json(layout.compile_report) if layout.compile_report.is_file() else {}
    runtime_rows = (read_json(layout.comparison_report).get("items", [])
                    if compile_rep.get("status") == "ok" and layout.comparison_report.is_file() else [])
    comparison_by_slot = {row["slot_id"]: row for row in runtime_rows if row.get("slot_id")}
    cj_log = layout.cangjie_run_log.read_text(encoding="utf-8", errors="replace") if layout.cangjie_run_log.is_file() else ""
    compiler = layout.cjc_compile_log
    diagnostics = []
    if compile_rep.get("status") != "ok" and compiler.is_file():
        text = ANSI_RE.sub("", compiler.read_text(encoding="utf-8", errors="replace"))
        diagnostics = re.split(r"(?m)^(?:error|warning):", text)[1:]
    case_details: dict[tuple[str, str], list[str]] = {}
    suite = ""
    current = None
    for line in ANSI_RE.sub("", cj_log).splitlines():
        if match := re.match(r"\s*TCS:\s*([^,]+),\s*time elapsed:", line):
            suite = match[1].strip()
            current = None
        elif case := CJ_CASE_RE.match(line):
            current = case_details.setdefault((suite, case[2]), [line.strip()]) if case[1] in {"FAILED", "ERROR"} else None
        elif current is not None and len(current) < 18 and not line.startswith("Summary:"):
            current.append(line.rstrip())

    slots = {r["slot_id"] for r in read_json(layout.cangjie_skeleton_dir / "member_mapping.json") if r.get("slot_id")}
    results_dir = layout.fragment_dir / "results"
    units = []
    for sid, trigger in targets:
        if sid not in slots or not (results_dir / f"{sid}.json").is_file():
            continue
        slot_state = state.data["slots"].get(sid, {})
        if slot_state.get("status") in {"blocked", "unsupported", "target_behavior_diff"}:
            continue

        diags = [d for d in compile_rep.get("diagnostics", []) if d.get("slot_id") == sid]
        if diags:
            err_text = "\n".join(f"Line {d['line']}: {d['message']}" for d in diags)
            # 泛型限制和候选重载通常在 note 内，按文件和行号限定，避免发送完整日志。
            for block in diagnostics:
                if any(f"{d.get('file')}:{d['line']}:" in block for d in diags):
                    notes = [line.strip() for line in block.splitlines()
                             if "note:" in line and "originates in the macro" not in line]
                    if notes:
                        err_text += "\n" + "\n".join(notes)[:1200]
        elif trigger == "STATIC":
            err_text = problems[sid]
        elif trigger == "PASS_WEAK_WARNING":
            err_text = "辅助静态检查警告：原 Java 测试包含断言，但当前仓颉译文未检测到断言宏，请补齐等价断言。"
        else:
            pair = comparison_by_slot.get(sid, {})
            detail = case_details.get((pair.get("cangjie_suite", ""), pair.get("cangjie_case", "")))
            err_text = "\n".join(detail) if detail else cj_log[-3000:]

        if sid in problems and trigger != "STATIC":
            err_text += "\n静态验证补充：" + problems[sid]
        messages = "\n".join(diag["message"] for diag in diags) if diags else err_text
        err_sig = f"{trigger}:{messages[:220]}"
        if slot_state.get("last_error_sig") == err_sig and slot_state.get("fix_rounds", 0) < round_no:
            state.update_slot(sid, status="blocked", note=f"连续相同错误熔断: {err_sig[:160]}")
            continue

        state.update_slot(sid, fix_rounds=round_no, last_error_sig=err_sig)
        units.append((sid, trigger, err_text))
    return request("fix_packets", units=units, round_no=round_no, fix_dir=fix_dir) if units else []


def apply_fix_responses(run_dir: Path, jobs: list[dict[str, Any]], state: StateStore) -> int:
    results_dir = RunLayout(run_dir).fragment_dir / "results"
    updated = 0
    for job in jobs:
        sid = job["slot_id"]
        rsp_path = Path(job["response"])
        if not rsp_path.is_file():
            continue
        data = read_json(rsp_path)
        if data.get("slot_id") != sid:
            state.update_slot(sid, status="blocked", note="修复响应槽位不匹配")
            continue
        verdict = data.get("verdict")
        result = {}
        if verdict == "fixed" and data.get("code", "").strip():
            cur = read_json(results_dir / f"{sid}.json")
            code = data["code"].strip()
            if "FRAGMENT_" in code or "SKELETON_PLACEHOLDER" in code:
                continue
            imports, rejected = clean_imports(data.get("imports", []))
            if rejected:
                continue
            if code == cur["code"].strip() and imports == cur.get("imports", []):
                continue
            cur["code"] = code
            cur["imports"] = imports
            cur["weak_assertion_flag"] = bool(cur.get("weak_assertion_flag") and not CJ_ASSERT_RE.search(cur["code"]))
            cur["note"] = data.get("explanation", "")
            write_json(results_dir / f"{sid}.json", cur)
            state.update_slot(sid, status="translated", note=cur["note"])
            result = {"code": cur["code"], "imports": cur["imports"],
                      "source_member_id": cur.get("source_member_id"), "target_file": cur.get("target_file")}
            updated += 1
        elif verdict == "target_behavior_diff":
            state.update_slot(sid, status="target_behavior_diff", note=data.get("explanation", ""))
        else:
            state.update_slot(sid, status="blocked", note=data.get("explanation", "无法修复"))
        emit_event(run_dir, "slot_fixed", stage="09_feedback", slot_id=sid,
                   round=state.data["slots"].get(sid, {}).get("fix_rounds"),
                   status=verdict, note=data.get("explanation", ""),
                   path=rsp_path.relative_to(run_dir).as_posix(), **result)
    return updated


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="反馈重翻译工具（基于运行验证与静态警告筛选单槽位定点重译）")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--include-weak-warnings", action="store_true")
    args = ap.parse_args()

    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    state = StateStore(run_dir, task_cfg["project_id"])
    from codex_runner import dispatch_codex_jobs
    from material_scheduler import MaterialScheduler
    from materials import Materials
    scheduler = MaterialScheduler(Materials(run_dir, env_cfg))
    jobs = build_fix_packets(run_dir, scheduler.request, state, round_no=args.round, include_weak_warnings=args.include_weak_warnings)
    if not jobs:
        print(json.dumps({"status": "nothing_to_fix"}, ensure_ascii=False, indent=2))
        return 0
    dres = dispatch_codex_jobs(
        jobs,
        schema_path=HERE / "schemas" / "fix_response.schema.json",
        run_dir=run_dir,
        env_profile=env_cfg,
        task_config=task_cfg,
        stage_label=f"09_fix_r{args.round}",
        use_fix_model=True,
    )
    if dres["mode"] == "chat_handoff":
        print(json.dumps(dres, ensure_ascii=False, indent=2))
        return 0
    changed = apply_fix_responses(run_dir, jobs, state)
    print(json.dumps({"dispatched": len(jobs), "updated_slots": changed}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
