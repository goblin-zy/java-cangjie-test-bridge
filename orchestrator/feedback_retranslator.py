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
import sys
from typing import Any

from codex_runner import dispatch_codex_jobs
from common import RunLayout, StateStore, load_task_and_env, read_json, write_json, write_text

HERE = Path(__file__).resolve().parent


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
    c03: dict[str, Any],
    state: StateStore,
    round_no: int,
    include_weak_warnings: bool = False,
    prompt_file: Path | None = None,
) -> list[dict[str, Any]]:
    targets = select_slots_for_retranslation(run_dir, include_weak_warnings=include_weak_warnings)
    if not targets:
        return []

    layout = RunLayout(run_dir)
    compile_rep = read_json(layout.compile_report) if layout.compile_report.is_file() else {}
    cj_log = layout.cangjie_run_log.read_text(encoding="utf-8", errors="replace")[-3000:] if layout.cangjie_run_log.is_file() else ""

    members_table = read_json(layout.java_skeleton_dir / "members.json")
    member_by_id = {m["id"]: m for m in members_table.get("members", [])}
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    map_by_slot = {r["slot_id"]: r for r in mappings if r.get("slot_id")}
    results_dir = layout.fragment_dir / "results"
    prompt_head = (prompt_file or (HERE / "prompts" / "slot_fix_prompt.md")).read_text(encoding="utf-8").strip()

    sigs = "\n".join(
        f"- [{it['kind']}] {it.get('qualified_name') or it.get('name')}: {it.get('signature')}"
        for it in (c03.get("types", []) + c03.get("callables", []))[:40]
    )

    jobs: list[dict[str, Any]] = []
    fix_dir = layout.runtime_build_dir / "fix_packets"
    for sid, trigger in targets:
        slot_state = state.data["slots"].get(sid, {})
        if slot_state.get("status") in {"blocked", "target_behavior_diff"}:
            continue

        diags = [d for d in compile_rep.get("diagnostics", []) if d.get("slot_id") == sid]
        if diags:
            err_text = "\n".join(f"Line {d['line']}: {d['message']}" for d in diags)
        elif trigger == "PASS_WEAK_WARNING":
            err_text = "辅助静态检查警告：原 Java 测试包含断言，但当前仓颉译文未检测到断言宏，请补齐等价断言。"
        else:
            err_text = f"运行时结果与原 Java 测试不一致（{trigger}）。测试输出尾部摘要：\n{cj_log}"

        err_sig = f"{trigger}:{err_text[:220]}"
        if slot_state.get("last_error_sig") == err_sig:
            state.update_slot(sid, status="blocked", note=f"连续相同错误熔断: {err_sig[:160]}")
            continue

        state.update_slot(sid, fix_rounds=round_no, last_error_sig=err_sig)
        row = map_by_slot[sid]
        sm = member_by_id.get(row["source_member_id"], {})
        jcode = sm.get("original_body" if row["fill_slot"] == "body" else "initializer") or ""
        cur_cj = read_json(results_dir / f"{sid}.json")

        pkt = (
            f"# Single-Slot Feedback Retranslation: `{sid}` (Round {round_no}, Trigger: `{trigger}`)\n\n"
            f"{prompt_head}\n\n"
            f"## 槽位元信息\n"
            f"- slot_id: `{sid}`\n"
            f"- trigger: `{trigger}`\n"
            f"- target_signature: `{row['target_signature']}`\n"
            f"- source_member_id: `{row['source_member_id']}`\n\n"
            f"## Java 原测试代码\n```java\n{jcode.strip()}\n```\n\n"
            f"## 当前仓颉译文\n"
            f"- imports: `{cur_cj.get('imports', [])}`\n"
            f"```cangjie\n{cur_cj['code']}\n```\n\n"
            f"## 验证反馈证据（以运行验证为主、静态检查为辅）\n```text\n{err_text}\n```\n\n"
            f"## 目标仓颉业务公开签名（C03）\n{sigs}\n"
        )
        pkt_path = fix_dir / f"R{round_no}_{sid}_packet.md"
        rsp_path = fix_dir / f"R{round_no}_{sid}_response.json"
        write_text(pkt_path, pkt)
        jobs.append({"slot_id": sid, "trigger": trigger, "packet": pkt_path, "response": rsp_path})
    return jobs


def apply_fix_responses(run_dir: Path, jobs: list[dict[str, Any]], state: StateStore) -> int:
    results_dir = RunLayout(run_dir).fragment_dir / "results"
    updated = 0
    for job in jobs:
        sid = job["slot_id"]
        rsp_path = Path(job["response"])
        if not rsp_path.is_file():
            continue
        data = read_json(rsp_path)
        verdict = data.get("verdict")
        if verdict == "fixed" and data.get("code", "").strip():
            cur = read_json(results_dir / f"{sid}.json")
            cur["code"] = data["code"].strip()
            cur["imports"] = [i.replace("import ", "").rstrip(";").strip() for i in data.get("imports", []) if i.strip()]
            cur["weak_assertion_flag"] = False
            cur["note"] = data.get("explanation", "")
            write_json(results_dir / f"{sid}.json", cur)
            state.update_slot(sid, status="translated", note=cur["note"])
            updated += 1
        elif verdict == "target_behavior_diff":
            state.update_slot(sid, status="target_behavior_diff", note=data.get("explanation", ""))
        else:
            state.update_slot(sid, status="blocked", note=data.get("explanation", "无法修复"))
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
    c03 = read_json(RunLayout(run_dir).preflight_dir / "cangjie_symbols.json")
    jobs = build_fix_packets(run_dir, c03, state, round_no=args.round, include_weak_warnings=args.include_weak_warnings)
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
