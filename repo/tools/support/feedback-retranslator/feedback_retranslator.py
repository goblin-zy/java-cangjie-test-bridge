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


def _read_optional_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def _latest_raw_batch_items(run_dir: Path) -> dict[str, dict[str, Any]]:
    """从原始批次响应（responses/*_response.json）索引每个槽位最近一次 status=ok 的原始译文。"""
    responses_dir = RunLayout(run_dir).fragment_dir / "responses"
    if not responses_dir.is_dir():
        return {}
    by_slot: dict[str, dict[str, Any]] = {}
    for resp_file in sorted(responses_dir.glob("*_response.json"), key=lambda p: (p.stat().st_mtime_ns, p.name)):
        payload = _read_optional_json(resp_file)
        if not isinstance(payload, dict):
            continue
        for item in payload.get("items", []):
            if not isinstance(item, dict):
                continue
            sid = item.get("slot_id")
            if sid and item.get("status") == "ok" and isinstance(item.get("code"), str) and item["code"].strip():
                by_slot[sid] = {**item, "_response_file": resp_file.name}
    return by_slot


def _clean_code_body_compat(code: str, fill_slot: str) -> str:
    """复用 batch_slicer 的无损清洗逻辑，避免破坏以局部函数开头的方法体。"""
    cleaned = code.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[A-Za-z0-9_]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    return cleaned


def recover_slots_from_raw_responses(run_dir: Path, slot_ids: list[str], state: StateStore) -> int:
    """当原始模型响应正确但清洗/装配产物损坏或丢失代码时，离线重洗并回写 results/<slot>.json（零模型调用）。"""
    layout = RunLayout(run_dir)
    raw_items = _latest_raw_batch_items(run_dir)
    mappings = _read_optional_json(layout.cangjie_skeleton_dir / "member_mapping.json") or []
    map_by_slot = {r["slot_id"]: r for r in mappings if isinstance(r, dict) and r.get("slot_id")}
    results_dir = layout.fragment_dir / "results"
    recovered = 0
    for sid in dict.fromkeys(slot_ids):
        raw = raw_items.get(sid)
        row = map_by_slot.get(sid)
        if not raw or not row:
            continue
        cleaned = _clean_code_body_compat(raw["code"], row.get("fill_slot", "body"))
        if not cleaned or any(tok in cleaned for tok in ("FRAGMENT_", "SKELETON_PLACEHOLDER")):
            continue
        imports, bad = clean_imports(raw.get("imports", []))
        if bad:
            continue
        res_path = results_dir / f"{sid}.json"
        cur = _read_optional_json(res_path) or {}
        if cur.get("code") == cleaned and cur.get("imports", []) == imports:
            # 即使 results/<sid>.json 已与原响应一致，后续仍可触发离线重装配修复装配源码漂移。
            recovered += 1
            continue
        updated = {
            "slot_id": sid,
            "source_member_id": cur.get("source_member_id") or row.get("source_member_id"),
            "target_file": cur.get("target_file") or row.get("target_file"),
            "code": cleaned,
            "imports": imports,
            "weak_assertion_flag": bool(cur.get("weak_assertion_flag", False) and not CJ_ASSERT_RE.search(cleaned)),
            "note": cur.get("note") or raw.get("note", ""),
        }
        write_json(res_path, updated)
        state.update_slot(sid, status="translated", note="已由原始模型响应离线重洗恢复（0 模型调用）")
        recovered += 1
    return recovered


_ENV_OR_DEP_PATTERNS = (
    "cannot find package",
    "unable to find library",
    "no such file or directory",
    "not recognized as an internal or external command",
    "failed to execute",
    "compiler not found",
)
_SHARED_DECL_RE = re.compile(r"undeclared identifier '([^']+)'|unknown type name '([^']+)'|cannot find symbol '([^']+)'", re.IGNORECASE)


def diagnose_verification_failure(
    run_dir: Path,
    outcome: dict[str, Any],
    review: dict[str, Any],
    state: StateStore,
    *,
    include_weak_warnings: bool = False,
    allow_offline_reassemble: bool = True,
) -> dict[str, Any]:
    """在发起重翻译之前先定位失败责任环节，将“总体验证失败”与“存在可定点修复槽位”分开判断。"""
    layout = RunLayout(run_dir)
    compile_rep = outcome.get("compile") or {}
    comparison = outcome.get("comparison") or {}
    execution = outcome.get("execution") or {}
    tiers = comparison.get("tier_counts", {})
    diagnostics = compile_rep.get("diagnostics", [])
    error_diags = [d for d in diagnostics if d.get("severity") == "error"]
    java_rep = _read_optional_json(layout.java_baseline_report) or {}

    responsibilities: list[str] = []
    reassemble_slots: list[str] = []
    skeleton_root_causes: list[dict[str, Any]] = []
    scope_or_deferred_slots: list[str] = []

    # 1. 环境 / Java 基线 / 编译器或依赖缺失 -> 04 项目检查（不重译）
    if java_rep and java_rep.get("status") not in {"ok", None}:
        return {
            "overall_failed": True,
            "can_repair_locally": False,
            "action": "stop_env_or_precheck",
            "should_retranslate": False,
            "responsibilities": ["04_precheck"],
            "reassemble_slots": [],
            "skeleton_root_causes": [],
            "retranslate_slots": [],
            "scope_or_deferred_slots": [],
            "reason": f"Java 基线失败（{java_rep.get('status')}），应回到 04 项目检查而非发起重翻译",
        }
    compile_status = compile_rep.get("status")
    all_err_text = "\n".join(str(d.get("message") or "") for d in error_diags).lower()
    if (
        compile_status in {"env_error", "runner_error", "missing_compiler"}
        or tiers.get("ENV_OR_CRASH", 0) > 0
        or (compile_status != "ok" and any(pat in all_err_text for pat in _ENV_OR_DEP_PATTERNS))
    ):
        return {
            "overall_failed": True,
            "can_repair_locally": False,
            "action": "stop_env_or_precheck",
            "should_retranslate": False,
            "responsibilities": ["04_precheck"],
            "reassemble_slots": [],
            "skeleton_root_causes": [],
            "retranslate_slots": [],
            "scope_or_deferred_slots": [],
            "reason": "检测到编译器、依赖包或运行环境异常，应先通过 04 项目预检查修复环境，不发起重翻译",
        }

    # 2. 原始响应正确但清洗或装配丢代码 -> 优先离线重装配（0 模型调用）
    if compile_status != "ok" and allow_offline_reassemble:
        raw_items = _latest_raw_batch_items(run_dir)
        slot_lines = (_read_optional_json(layout.fragment_dir / "slot_lines.json") or {}).get("slots", {})
        mappings = _read_optional_json(layout.cangjie_skeleton_dir / "member_mapping.json") or []
        map_by_slot = {r["slot_id"]: r for r in mappings if isinstance(r, dict) and r.get("slot_id")}
        slot_states_pre = state.data.get("slots", {})
        candidate_sids = list(dict.fromkeys([
            *(compile_rep.get("failed_slots") or []),
            *(d["slot_id"] for d in error_diags if d.get("slot_id")),
        ]))
        for sid in candidate_sids:
            # 已经进入过修复轮次的槽位，results/<sid>.json 存的是最新修复译文，不能拿旧批次初始响应倒退覆盖。
            if (slot_states_pre.get(sid) or {}).get("fix_rounds", 0) > 0:
                continue
            raw = raw_items.get(sid)
            res = _read_optional_json(layout.fragment_dir / "results" / f"{sid}.json")
            if not raw or not res:
                continue
            expected_clean = _clean_code_body_compat(raw["code"], (map_by_slot.get(sid) or {}).get("fill_slot", "body"))
            assembled_mismatch = False
            loc = slot_lines.get(sid)
            if loc and loc.get("file"):
                asm_file = layout.results_tests / loc["file"]
                if asm_file.is_file():
                    asm_lines = asm_file.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                    s_ln, e_ln = int(loc.get("start_line", 0)), int(loc.get("end_line", 0))
                    if 1 <= s_ln <= e_ln <= len(asm_lines):
                        # 行内骨架槽位（如 `func f(): Unit { /* FRAGMENT_BEGIN:... */ ... }` 或字段初值）
                        # 装配后首尾行会包含外层声明前后缀，因此检查清洗正文是否完整落在装配切片内，而非整行严格相等。
                        asm_slice = "\n".join(line.strip() for line in asm_lines[s_ln - 1:e_ln] if line.strip())
                        exp_slice = "\n".join(line.strip() for line in expected_clean.splitlines() if line.strip())
                        if exp_slice and exp_slice not in asm_slice:
                            assembled_mismatch = True
            if (res.get("code") or "").strip() != expected_clean.strip() or assembled_mismatch:
                reassemble_slots.append(sid)

        if reassemble_slots:
            return {
                "overall_failed": True,
                "can_repair_locally": True,
                "action": "offline_reassemble",
                "should_retranslate": False,
                "responsibilities": ["assembly_or_clean"],
                "reassemble_slots": reassemble_slots,
                "skeleton_root_causes": [],
                "retranslate_slots": [],
                "scope_or_deferred_slots": [],
                "reason": f"检测到原始响应与清洗/装配结果不一致（{', '.join(reassemble_slots)}），优先离线重洗并重装配，不消耗模型额度",
            }

    # 3. 目标声明缺失 / 槽位外骨架报错 / 多槽位共用字段声明错误 -> 07 骨架及映射先定位共因
    unmapped_errors = [d for d in error_diags if not d.get("slot_id")]
    if unmapped_errors:
        responsibilities.append("07_skeleton")
        skeleton_root_causes.append({
            "kind": "unmapped_skeleton_compile_error",
            "count": len(unmapped_errors),
            "samples": [f"{d.get('file')}:{d.get('line')}: {d.get('message')}" for d in unmapped_errors[:5]],
        })

    member_audit = _read_optional_json(layout.cangjie_skeleton_dir / "member_audit.json") or {}
    pending_skeleton_names = {
        row.get("name") for row in member_audit.get("members", [])
        if row.get("disposition") in {"pending_review", "missing_required"} and row.get("name")
    }
    # 收集测试源码与骨架映射中真实存在的成员/类型名：只有缺失符号有证据指向测试骨架声明时，
    # 才归因为 07_skeleton 共因；同批次多个槽位同时拼错外部/标准库 API（如 ByteBufferStream）
    # 属于方法体译文错误，应放行进入 09_fix 定点修复，不能仅凭 len(sids) >= 2 误杀。
    known_skeleton_names: set[str] = set(pending_skeleton_names)
    for row in member_audit.get("members", []):
        if isinstance(row, dict):
            if row.get("name"):
                known_skeleton_names.add(str(row["name"]))
            for tm in row.get("target_members") or []:
                if tm:
                    known_skeleton_names.add(str(tm))
    members_doc = _read_optional_json(layout.java_skeleton_dir / "members.json") or {}
    for row in members_doc.get("members", []):
        if isinstance(row, dict) and row.get("name"):
            known_skeleton_names.add(str(row["name"]))
    for cls in members_doc.get("classes", []):
        if isinstance(cls, dict):
            if cls.get("name"):
                known_skeleton_names.add(str(cls["name"]))
            qn = str(cls.get("qualified_name") or "")
            if qn:
                known_skeleton_names.add(qn.rsplit(".", 1)[-1].rsplit("$", 1)[-1])
    for row in (_read_optional_json(layout.cangjie_skeleton_dir / "member_mapping.json") or []):
        if isinstance(row, dict):
            for key in ("target_member", "target_class"):
                if row.get(key):
                    known_skeleton_names.add(str(row[key]))

    sym_slots: dict[str, set[str]] = {}
    for d in error_diags:
        sid = d.get("slot_id")
        if not sid:
            continue
        m = _SHARED_DECL_RE.search(str(d.get("message") or ""))
        if m:
            sym = next((g for g in m.groups() if g), None)
            if sym:
                sym_slots.setdefault(sym, set()).add(sid)

    shared_root_slots: set[str] = set()
    for sym, sids in sorted(sym_slots.items()):
        in_pending = sym in pending_skeleton_names
        in_skeleton = sym in known_skeleton_names
        if in_pending or (len(sids) >= 2 and in_skeleton):
            shared_root_slots.update(sids)
            if "07_skeleton" not in responsibilities:
                responsibilities.append("07_skeleton")
            skeleton_root_causes.append({
                "kind": "shared_missing_declaration",
                "symbol": sym,
                "affected_slots": sorted(sids),
                "in_member_audit_pending": in_pending,
                "in_skeleton_symbols": in_skeleton,
            })

    # 4. 可靠定位到具体槽位方法体的错误 -> 定点修复
    raw_targets = select_slots_for_retranslation(run_dir, include_weak_warnings=include_weak_warnings)
    static_issues = review.get("issues", []) if isinstance(review, dict) else []
    runtime_ids = {sid for sid, _ in raw_targets}
    for item in static_issues:
        if item.get("slot_id") and item.get("message") and item["slot_id"] not in runtime_ids:
            raw_targets.append((item["slot_id"], "STATIC"))

    slot_states = state.data.get("slots", {})
    retranslate_slots: list[tuple[str, str]] = []
    for sid, trigger in raw_targets:
        if sid in shared_root_slots:
            continue
        if slot_states.get(sid, {}).get("status") in {"blocked", "unsupported", "target_behavior_diff", "deferred"}:
            scope_or_deferred_slots.append(sid)
            continue
        retranslate_slots.append((sid, trigger))

    if retranslate_slots:
        responsibilities.append("slot_body_error")
        return {
            "overall_failed": True,
            "can_repair_locally": True,
            "action": "targeted_retranslate",
            "should_retranslate": True,
            "responsibilities": list(dict.fromkeys(responsibilities)),
            "reassemble_slots": [],
            "skeleton_root_causes": skeleton_root_causes,
            "retranslate_slots": [{"slot_id": sid, "trigger": trig} for sid, trig in retranslate_slots],
            "scope_or_deferred_slots": scope_or_deferred_slots,
            "reason": f"已可靠定位 {len(retranslate_slots)} 个槽位方法体错误，进入定点重翻译",
        }

    if skeleton_root_causes:
        return {
            "overall_failed": True,
            "can_repair_locally": False,
            "action": "stop_skeleton_root_cause",
            "should_retranslate": False,
            "responsibilities": list(dict.fromkeys(responsibilities)),
            "reassemble_slots": [],
            "skeleton_root_causes": skeleton_root_causes,
            "retranslate_slots": [],
            "scope_or_deferred_slots": scope_or_deferred_slots,
            "reason": "编译失败源于槽位外骨架声明缺失或多槽位共用字段错误，先按 07 骨架审计定位共因，不盲目逐槽位重译",
        }

    # 5. 数量不一致或已隔离但无有效译文 -> 归因 06/07/10，不凭计数批量重译
    blocked_or_deferred = [
        sid for sid, row in slot_states.items()
        if row.get("status") in {"deferred", "blocked", "unsupported", "target_behavior_diff"}
    ]
    isolated = state.data.get("stages", {}).get("07_fragment_translation", {}).get("isolated_slots") or []
    scope_or_deferred_slots = sorted(set([
        *scope_or_deferred_slots,
        *blocked_or_deferred,
        *(item["slot_id"] for item in isolated if isinstance(item, dict) and item.get("slot_id")),
    ]))
    if tiers.get("COUNT_MISMATCH", 0) > 0 or tiers.get("BLOCKED_UNSUPPORTED", 0) > 0 or scope_or_deferred_slots:
        return {
            "overall_failed": True,
            "can_repair_locally": False,
            "action": "stop_scope_or_deferred",
            "should_retranslate": False,
            "responsibilities": ["06_07_10_scope_or_deferred"],
            "reassemble_slots": [],
            "skeleton_root_causes": [],
            "retranslate_slots": [],
            "scope_or_deferred_slots": scope_or_deferred_slots,
            "reason": "当前仅余数量不一致、已隔离或无有效译文的受阻/暂缓槽位，归因 06/07/10，不凭计数批量重译",
        }

    return {
        "overall_failed": compile_status != "ok" or execution.get("exit_code") not in (0, None),
        "can_repair_locally": False,
        "action": "none",
        "should_retranslate": False,
        "responsibilities": [],
        "reassemble_slots": [],
        "skeleton_root_causes": [],
        "retranslate_slots": [],
        "scope_or_deferred_slots": [],
        "reason": "无可定位的待修复槽位，安全停止",
    }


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
    allowed_slots: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    if allowed_slots is not None:
        targets = [(item["slot_id"], item["trigger"]) for item in allowed_slots if item.get("slot_id")]
    else:
        targets = select_slots_for_retranslation(run_dir, include_weak_warnings=include_weak_warnings)
        problems = {item["slot_id"]: item["message"] for item in static_issues
                    if item.get("slot_id") and item.get("message")}
        runtime_ids = {sid for sid, _ in targets}
        targets.extend((sid, "STATIC") for sid in problems if sid not in runtime_ids)
    problems = {item["slot_id"]: item["message"] for item in static_issues
                if item.get("slot_id") and item.get("message")}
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
