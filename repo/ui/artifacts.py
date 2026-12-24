"""Read the migration controller's artifacts for the local dashboard."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re
import sys


REPO = Path(__file__).resolve().parents[1]
ORCHESTRATOR_DIR = REPO / "orchestrator"
if str(ORCHESTRATOR_DIR) not in sys.path:
    sys.path.insert(0, str(ORCHESTRATOR_DIR))

from common import (
    _AUTO_RUN_RE,
    _SAFE_RUN_NAME_RE,
    discover_benchmark_projects,
    find_latest_run,
    resolve_task_config,
)

WORKSPACE = REPO.parent
RUNS = (WORKSPACE / "runs").resolve()
BENCHMARKS = (
    (WORKSPACE / "benchmarks")
    if (WORKSPACE / "benchmarks").is_dir()
    else (WORKSPACE.parent / "cj-platform" / "benchmarks")
).resolve()
ENV = (
    (WORKSPACE / "env")
    if (WORKSPACE / "env").is_dir()
    else (BENCHMARKS.parent / "env")
).resolve()
CONFIGS = (REPO / "configs").resolve()
TIERS = ("PASS_VERIFIED", "PASS_WEAK_WARNING", "COMPILE_FAIL", "EXEC_MISMATCH",
         "ENV_OR_CRASH", "COUNT_MISMATCH", "BLOCKED_UNSUPPORTED")
LOG_FILES = {
    "cjc_compile.log": "仓颉编译",
    "cangjie_run.log": "仓颉实跑",
    "java_junit.log": "Java 基准",
    "java_javac.log": "Java 编译",
    "context_build.log": "静态上下文",
    "check_skeleton.log": "骨架校验",
    "agent_metrics.jsonl": "SubAgent 调用",
    "verification/round_0_compile.log": "首轮编译",
    "verification/round_1_compile.log": "修复后编译",
    "verification/round_1_run.log": "修复后实跑",
    "verification/round_2_run.log": "最终实跑",
}
ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[()][A-Za-z0-9]|[@-_]|[78])")
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}")
# 与 common.normalize_run_name 对齐，同时兼容 run-001 编号轮次与自定义轮次名（如 trial-* / run-optimized）。
RUN_NAME = _SAFE_RUN_NAME_RE
STEP_INFO = (
    ("测试发现", "program", "01_test_scope", "识别 Java 测试与辅助文件"),
    ("Java 骨架", "program", "02_java_skeleton", "提取 Java 成员、测试入口与源位置"),
    ("上下文索引", "program", "03_context", "索引源代码并按需收集覆盖"),
    ("材料整理", "agent", "context", "整理项目约定与影响翻译的测试上下文"),
    ("仓颉骨架", "agent", "05_cangjie_skeleton", "由独立 SubAgent 生成骨架并做结构校验"),
    ("Batch 装箱", "program", "05_batch_packing", "先装配基建，再按槽位数与代码行数切片"),
    ("片段翻译", "agent", "06_batch_translation", "无状态 SubAgent 按 Batch 返回槽位译文"),
    ("译文装配", "program", "07_fragment_translation", "清洗译文，生成测试与行号反查表"),
    ("编译实跑", "program", "08_runtime_validation", "运行 Java 基准和仓颉测试并逐例对账"),
    ("单槽位反馈", "feedback", "09_feedback", "将编译与运行诊断定位到具体槽位"),
)


def bounded(root: Path, name: str | Path) -> Path:
    resolved = (root / name).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("路径超出允许的目录")
    return resolved


def read_text(root: Path, name: str | Path) -> str:
    path = bounded(root, name)
    return path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""


def read_json(root: Path, name: str | Path, default=None):
    text = read_text(root, name)
    if text:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # The controller may still be publishing an artifact.
            pass
    return default


def strip_ansi(text: str) -> str:
    return ANSI.sub("", text).replace("\r", "")


def tail_log(path: Path, limit: int = 300_000) -> tuple[str, bool]:
    with path.open("rb") as stream:
        length = stream.seek(0, 2)
        stream.seek(max(0, length - limit))
        content = stream.read().decode("utf-8-sig", errors="replace")
    truncated = length > limit
    return strip_ansi(content.partition("\n")[2] if truncated else content), truncated


@lru_cache(maxsize=64)
def file_count(root: Path, extension: str) -> int:
    return sum(path.is_file() and path.resolve().is_relative_to(root)
               for path in root.rglob(f"*{extension}"))


@dataclass(frozen=True)
class Project:
    id: str
    config: Path | None
    task: dict
    run: Path
    java: Path
    cangjie: Path
    defaults_path: Path | None = None
    projects_dir: Path | None = None
    benchmarks_dir: Path | None = None

    def run_names(self):
        root = self.run.parent
        if not root.is_dir():
            return []
        candidates = []
        for path in root.iterdir():
            if not path.is_dir() or path.name.startswith(".") or path.name == "_ui_cache":
                continue
            if not RUN_NAME.fullmatch(path.name) or path.resolve().parent != root.resolve():
                continue
            match = _AUTO_RUN_RE.fullmatch(path.name)
            if match:
                # 编号轮次按序号升序排在后面，确保默认最新轮次优先选编号递增轮次。
                candidates.append(((1, int(match.group(1)), path.name), path.name))
            else:
                try:
                    mtime = path.stat().st_mtime_ns
                except OSError:
                    mtime = 0
                candidates.append(((0, mtime, path.name), path.name))
        candidates.sort(key=lambda item: item[0])
        return [name for _, name in candidates]

    def with_run(self, name):
        if not RUN_NAME.fullmatch(name) or name not in self.run_names():
            raise ValueError("运行轮次不存在")
        return replace(self, run=bounded(self.run.parent, name))

    def read(self, name, default=None):
        return read_json(self.run, name, default)

    def report(self, name):
        return self.read(f"results/reports/{name}.json", {})

    def mappings(self):
        table = self.read("work/05-cangjie-skeleton/member_mapping.json", [])
        return table if isinstance(table, list) else table.get("member_mapping", [])

    def batches(self):
        folder = "work/07-fragment-translation"
        history = self.read(f"{folder}/batch_history.json", {})
        by_id = dict(history)
        for row in self.read(f"{folder}/batch_manifest.json", []):
            by_id.setdefault(row["batch_id"], row)
        # Early controller versions replaced the manifest after processing.
        packets = bounded(self.run, f"{folder}/batches")
        for file in sorted(packets.glob("*_packet.md")):
            batch_id = file.stem.removesuffix("_packet")
            if batch_id in by_id:
                continue
            text = read_text(packets, file.name)
            slots = re.findall(r"(?m)^### Slot \x60([^\x60]+)\x60", text)
            header = re.search(r"\x60([^()\x60]+\.cj)\x60, kind=\x60([^()]+)\x60", text.partition("\n")[0])
            blocks = re.findall(r"(?ms)^### Slot [^\n]+\n.*?^\x60{3}java\n(.*?)^\x60{3}", text)
            by_id[batch_id] = {
                "batch_id": batch_id, "packet_bytes": len(text.encode("utf-8")),
                "slot_ids": slots, "source_lines": sum(len(block.splitlines()) for block in blocks),
                "target_file": header[1] if header else None, "kind": header[2] if header else None,
            }
        return [{
            **{key: batch.get(key) for key in ("batch_id", "kind", "target_file", "packet_bytes", "source_lines", "slot_ids")},
            "has_response": bounded(self.run, f"{folder}/responses/{batch_id}_response.json").is_file(),
        } for batch_id, batch in by_id.items()]

    def metrics(self):
        items = []
        for line in read_text(self.run, "logs/agent_metrics.jsonl").splitlines():
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return items

    def case_rows(self, comparison=None):
        comparison = self.report("comparison_report") if comparison is None else comparison
        mappings = self.mappings()
        by_slot = {row["slot_id"]: row for row in mappings if row.get("slot_id")}
        by_java = {}
        for row in mappings:
            member = (row.get("source_member_id") or "").partition("::")[2].split("(", 1)[0]
            owner, sep, method = member.partition("#")
            if sep:
                by_java[f"{row.get('source_execution_class') or owner}#{method}"] = row
        state = self.read("work/state.json", {}).get("slots", {})
        result = []
        for index, original in enumerate(comparison.get("items", [])):
            row = dict(original)
            sid = row.get("slot_id")
            mapping = by_slot.get(sid) or by_java.get(row.get("java_case"), {})
            slot = state.get(sid, {})
            note = row.get("note") or mapping.get("adaptation") or slot.get("note") or ""
            row["recorded_verdict"] = row.get("verdict")
            if (row["recorded_verdict"] == "COUNT_MISMATCH" and note and
                    (mapping.get("status") == "blocked" or slot.get("status") == "unsupported")):
                row["verdict"] = "BLOCKED_UNSUPPORTED"
            row.update(id=sid or str(index), note=note, class_name=(row.get("java_case") or "").split("#")[0],
                       method=(row.get("java_case") or "").rpartition("#")[2] or row.get("cangjie_case"),
                       source_member_id=row.get("source_member_id") or mapping.get("source_member_id"))
            result.append(row)
        return result

    def summary_data(self):
        return self.report("summary") or {}

    def precheck_report(self):
        return self.read("work/00-precheck/precheck_report.json", {}) or {}

    def latest_diagnosis(self):
        ver = self.report("verification") or {}
        if isinstance(ver.get("diagnosis"), dict) and ver["diagnosis"]:
            return ver["diagnosis"]
        history = self.read("work/08-runtime-build/verification_history.json", {}).get("attempts", [])
        for entry in reversed(history):
            if isinstance(entry.get("diagnosis"), dict) and entry["diagnosis"]:
                return entry["diagnosis"]
        base = bounded(self.run, "work/08-runtime-build")
        if base.is_dir():
            files = sorted(base.glob("review-*/round_*/diagnosis.json"), key=lambda p: p.stat().st_mtime_ns)
            if files:
                return read_json(files[-1].parent, files[-1].name, {}) or {}
        return {}

    def stage_metrics(self, metrics=None):
        metrics = self.metrics() if metrics is None else metrics
        summary = self.summary_data()
        rows = summary.get("timing_and_cost", {}).get("by_stage_and_attempt")
        grouped = {}
        order = ("project_materials", "05_skeleton", "07_batch", "09_fix", "other")
        labels = {
            "project_materials": "材料整理",
            "05_skeleton": "仓颉骨架",
            "07_batch": "片段翻译",
            "09_fix": "反馈修复",
            "other": "其他调用",
        }
        def bucket(stage_name: str) -> str:
            if stage_name == "project_materials":
                return "project_materials"
            if stage_name == "05_skeleton":
                return "05_skeleton"
            if stage_name.startswith("07_batch"):
                return "07_batch"
            if stage_name.startswith("09_fix"):
                return "09_fix"
            return "other"

        source_rows = rows if isinstance(rows, list) and rows else [
            {
                "stage": r.get("stage", "other"),
                "calls": 1,
                "ok_calls": 1 if str(r.get("status", "")).startswith("ok") else 0,
                "cumulative_elapsed_sec": r.get("elapsed_sec") or 0.0,
                "tokens_used": r.get("tokens_used") or 0,
                "models": [r["model"]] if r.get("model") else [],
            }
            for r in metrics
        ]
        for row in source_rows:
            key = bucket(str(row.get("stage", "other")))
            slot = grouped.setdefault(key, {
                "key": key, "label": labels[key], "calls": 0, "ok_calls": 0,
                "elapsed_sec": 0.0, "tokens_used": 0, "models": [],
            })
            slot["calls"] += int(row.get("calls") or 0)
            slot["ok_calls"] += int(row.get("ok_calls") or 0)
            slot["elapsed_sec"] = round(slot["elapsed_sec"] + float(row.get("cumulative_elapsed_sec") or 0.0), 2)
            slot["tokens_used"] += int(row.get("tokens_used") or 0)
            for m in row.get("models") or []:
                if m and m not in slot["models"]:
                    slot["models"].append(m)
        return [grouped[k] for k in order if k in grouped]

    def audit_summaries(self):
        candidate = self.read("work/01-test-scope/candidate_audit.json", {}) or {}
        member_audit = self.read("work/05-cangjie-skeleton/member_audit.json", {}) or {}
        skeleton_check = self.read("work/05-cangjie-skeleton/skeleton_check.json", {}) or {}
        delivery = self.read("work/07-fragment-translation/delivery_manifest.json", {}) or {}
        symbol_lookup = self.read("work/07-fragment-translation/symbol_lookup_audit.json", {}) or {}

        shared = delivery.get("shared_materials") or {}
        shared_items = list(shared.values()) if isinstance(shared, dict) else []
        delivery_batches = delivery.get("batches")
        delivery_summary = {}
        if delivery:
            delivery_summary = {
                "shared_materials": len(shared_items),
                "conflict_materials": sum(1 for item in shared_items if isinstance(item, dict) and item.get("has_conflict")),
                "needs_confirmation": sum(1 for item in shared_items if isinstance(item, dict) and item.get("needs_confirmation")),
                "batches": len(delivery_batches) if isinstance(delivery_batches, (list, dict)) else 0,
            }

        return {
            "candidate_audit": {
                "present": bool(candidate),
                "counts": candidate.get("counts", {}),
                "audit_summary": candidate.get("audit_summary", {}),
                "candidates_total": len(candidate.get("candidates", []) or []),
            },
            "member_audit": {
                "present": bool(member_audit) or bool(skeleton_check),
                "summary": member_audit.get("summary", {}),
                "warning_samples": (member_audit.get("warnings") or [])[:15],
                "skeleton_check": {
                    "status": skeleton_check.get("status"),
                    "slots": skeleton_check.get("slots"),
                    "errors": len(skeleton_check.get("errors") or []),
                    "blocked": len(skeleton_check.get("blocked") or []),
                } if skeleton_check else {},
            },
            "delivery_manifest": {
                "present": bool(delivery),
                "summary": delivery_summary,
            },
            "symbol_lookup_audit": {
                "present": bool(symbol_lookup),
                "summary": symbol_lookup.get("summary", {}),
            },
        }

    def step_timings(self, summary=None, min_sec: float = 5.0):
        """提取每步真实墙钟耗时（自动忽略过短的 < min_sec 步骤），优先读 summary.json，运行中回退解析 events.jsonl。"""
        summary = self.summary_data() if summary is None else summary
        stage_meta = (
            ("00_precheck", "01_test_scope", "预检查"),
            ("01_test_scope", "01_test_scope", "测试发现"),
            ("02_java_skeleton", "02_java_skeleton", "Java骨架"),
            ("03_context", "03_context", "上下文"),
            ("prepare", "context", "材料整理"),
            ("05_cangjie_skeleton", "05_cangjie_skeleton", "仓颉骨架"),
            ("06_batch_translation", "06_batch_translation", "片段翻译"),
            ("07_fragment_translation", "07_fragment_translation", "译文装配"),
            ("verification", "08_runtime_validation", "编译实跑"),
        )
        raw_timing = (summary.get("timing_and_cost") or {}).get("stages_timing") or {}
        by_stage = {}
        for k, row in raw_timing.items():
            if isinstance(row, dict) and isinstance(row.get("wall_clock_sec"), (int, float)):
                by_stage[k] = round(float(row["wall_clock_sec"]), 2)

        wall_from_events = None
        if not by_stage or (summary.get("timing_and_cost") or {}).get("wall_clock_sec") is None:
            events_text = read_text(self.run, "logs/events.jsonl")
            if events_text:
                starts = {}
                first_ts = last_ts = None
                for line in events_text.splitlines():
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    ts_raw = ev.get("timestamp")
                    if not ts_raw:
                        continue
                    try:
                        ts = datetime.fromisoformat(ts_raw)
                    except ValueError:
                        continue
                    if first_ts is None:
                        first_ts = ts
                    last_ts = ts
                    stg = ev.get("stage")
                    et = ev.get("type")
                    if stg and et == "stage_start":
                        starts[stg] = ts
                    elif stg and et in {"stage_done", "stage_failed"} and stg in starts and stg not in by_stage:
                        by_stage[stg] = round(max(0.0, (ts - starts[stg]).total_seconds()), 2)
                if first_ts and last_ts:
                    wall_from_events = round(max(0.0, (last_ts - first_ts).total_seconds()), 2)

        # 若存在 prepare 整体耗时，则不重复列出嵌套在其内的子步骤（除非单独存在）。
        items = []
        for raw_key, step_key, label in stage_meta:
            if raw_key in {"02_java_skeleton", "03_context"} and "prepare" in by_stage:
                continue
            sec = by_stage.get(raw_key)
            if sec is not None and sec >= min_sec:
                items.append({"stage": raw_key, "step_key": step_key, "label": label, "wall_clock_sec": sec})
        return items, wall_from_events

    def live_progress(self, metrics=None, batches=None):
        metrics = self.metrics() if metrics is None else metrics
        batches = self.batches() if batches is None else batches
        pm_dir = bounded(self.run, "work/project_materials")
        pm_packets = len(list(pm_dir.glob("analysis_*.md"))) if pm_dir.is_dir() else 0
        pm_done = sum(1 for m in metrics if m.get("stage") == "project_materials" and str(m.get("status", "")).startswith("ok"))
        skel_dir = bounded(self.run, "work/05-cangjie-skeleton/packets")
        skel_parts = len([p for p in skel_dir.glob("*_skeleton_packet.md")]) if skel_dir.is_dir() else 0
        last_metric = metrics[-1] if metrics else None
        return {
            "pm_shards_done": pm_done,
            "pm_shards_total": pm_packets,
            "skeleton_parts": skel_parts,
            "batches_done": sum(1 for b in batches if b.get("has_response")),
            "batches_total": len(batches),
            "total_calls": len(metrics),
            "total_tokens": sum(int(m.get("tokens_used") or 0) for m in metrics),
            "last_call": {
                "stage": last_metric.get("stage"),
                "packet": last_metric.get("packet"),
                "model": last_metric.get("model"),
                "elapsed_sec": last_metric.get("elapsed_sec"),
                "tokens_used": last_metric.get("tokens_used"),
                "status": last_metric.get("status"),
                "timestamp": last_metric.get("timestamp"),
            } if last_metric else None,
        }

    def rollup(self):
        comparison = self.report("comparison_report")
        java = self.report("java_baseline")
        cj = self.report("cangjie_run")
        compilation = self.report("compile_report")
        selection = self.read("work/01-test-scope/selected_tests.json", {}).get("counts", {})
        mutation = self.report("mutation_report")
        summary = self.summary_data()
        precheck = self.precheck_report()
        diagnosis = self.latest_diagnosis()
        state = self.read("work/state.json", {})
        assembly = self.read("work/07-fragment-translation/assembly_report.json", {})
        metrics = self.metrics()

        distribution = dict.fromkeys(TIERS, 0)
        distribution.update(comparison.get("tier_counts", {}))
        normalized = self.case_rows(comparison) if comparison and "BLOCKED_UNSUPPORTED" not in comparison.get("tier_counts", {}) else []
        converted = sum(row["recorded_verdict"] != row["verdict"] for row in normalized)
        distribution["BLOCKED_UNSUPPORTED"] += converted
        distribution["COUNT_MISMATCH"] -= converted
        passed = distribution["PASS_VERIFIED"] + distribution["PASS_WEAK_WARNING"]
        eligible = len(java.get("cases", {})) - distribution["BLOCKED_UNSUPPORTED"] if comparison else None
        rate = comparison.get("migratable_pass_rate", {})

        cj_passed = sum(value == "passed" for value in cj.get("cases", {}).values()) if cj else None
        cj_total = cj.get("discovered_cases")
        compile_status = compilation.get("status")
        compile_errors = sum(d.get("severity") == "error" for d in compilation.get("diagnostics", [])) if compilation else None
        executed_all_passed = bool(
            compile_status == "ok"
            and cj_total and cj_total > 0
            and cj_passed == cj_total
            and not (
                distribution.get("COMPILE_FAIL")
                or distribution.get("EXEC_MISMATCH")
                or distribution.get("ENV_OR_CRASH")
            )
        )

        timing = summary.get("timing_and_cost", {})
        pc = summary.get("pipeline_counts", {})
        ver_summary = summary.get("verification", {})
        recon = ver_summary.get("reconciliation", {})
        full_scope_total = recon.get("total_selected_scope") or pc.get("execution_entries") or (len(java.get("cases", {})) or None)
        full_scope_pass_rate = (passed / full_scope_total) if (comparison and full_scope_total and full_scope_total > 0) else None
        total_tokens = timing.get("total_tokens")
        if total_tokens is None and metrics:
            total_tokens = sum(int(m.get("tokens_used") or 0) for m in metrics)
        step_timings, wall_from_events = self.step_timings(summary)
        wall_clock_sec = timing.get("wall_clock_sec")
        if wall_clock_sec is None:
            wall_clock_sec = wall_from_events
        agent_calls = timing.get("agent_calls") if timing.get("agent_calls") is not None else (len(metrics) if metrics else None)
        agent_seconds = timing.get("agent_cumulative_elapsed_sec")
        if agent_seconds is None and metrics:
            agent_seconds = round(sum(float(m.get("elapsed_sec") or 0) for m in metrics), 2)

        stages = state.get("stages", {})
        precheck_status = precheck.get("status") or stages.get("00_precheck", {}).get("status")
        precheck_failed = precheck.get("failed_checks") or stages.get("00_precheck", {}).get("failed_checks") or []
        verification_status = stages.get("verification", {}).get("status") or ver_summary.get("overall_status")
        slot_counts = pc.get("slot_status_counts")
        if not slot_counts and state.get("slots"):
            slot_counts = dict(Counter(row.get("status", "unknown") for row in state.get("slots", {}).values()))
        isolated_slots = len(assembly.get("isolated_slots", [])) if isinstance(assembly.get("isolated_slots"), list) else pc.get("isolated_slots")

        if precheck_status == "failed":
            run_badge = "precheck_failed"
        elif executed_all_passed and verification_status in {"passed", "done"}:
            run_badge = "passed"
        elif executed_all_passed:
            run_badge = "partial_pass"
        elif compile_status == "compile_failed":
            run_badge = "compile_failed"
        elif any(isinstance(s, dict) and s.get("status") == "running" for s in stages.values()):
            run_badge = "running"
        elif comparison:
            run_badge = "ran"
        elif state:
            run_badge = "partial"
        else:
            run_badge = "new"

        return {
            "has_comparison": bool(comparison), "distribution": distribution,
            "reported_distribution": comparison.get("tier_counts", {}), "legacy_blocked_reclassified": converted,
            "eligible": rate.get("eligible_methods", eligible), "passing_methods": rate.get("passed_methods", passed),
            "pass_rate": rate.get("rate", passed / eligible if eligible and eligible > 0 else None),
            "full_scope_total": full_scope_total, "full_scope_pass_rate": full_scope_pass_rate,
            "java_passed": java.get("counts", {}).get("passed"), "java_counts": java.get("counts", {}),
            "cj_passed": cj_passed, "cj_total": cj_total,
            "compile_status": compile_status, "compile_final_errors": compile_errors,
            "executed_all_passed": executed_all_passed, "run_badge": run_badge,
            "test_classes": selection.get("selected_tests") or pc.get("selected_test_files"),
            "support_files": selection.get("support_files") or pc.get("support_files"),
            "mutation_score": mutation.get("mutation_score"),
            "mutation_killed": mutation.get("killed"), "mutation_valid": mutation.get("valid_mutants"),
            "total_tokens": total_tokens, "wall_clock_sec": wall_clock_sec,
            "agent_calls": agent_calls, "agent_seconds": agent_seconds,
            "precheck_status": precheck_status, "precheck_failed": precheck_failed,
            "verification_status": verification_status,
            "diagnosis_action": (diagnosis.get("action") if diagnosis else None) or stages.get("verification", {}).get("diagnosis_action"),
            "diagnosis_reason": diagnosis.get("reason") if diagnosis else None,
            "slot_status_counts": slot_counts or {}, "isolated_slots": isolated_slots,
            "code_version": summary.get("identity", {}).get("code_version"),
            "configured_models": summary.get("identity", {}).get("configured_models") or {},
            "cost_scope": timing.get("cost_scope"),
        }

    def listing(self):
        result = self.rollup()
        state = self.read("work/state.json", {})
        result.update(id=self.id, run_name=self.run.name, status="ran" if result["has_comparison"] else "partial" if state else "new",
                      java_files=file_count(self.java, ".java"), cj_files=file_count(self.cangjie, ".cj"),
                      mode=self.read("work/task_config.snapshot.json", self.task).get("codex", {}).get("mode"),
                      updated_at=state.get("updated_at"), runs=self.run_names(), default_run=self.run.name)
        return result

    def logs(self):
        return [{"name": name, "label": label} for name, label in LOG_FILES.items()
                if bounded(self.run, f"logs/{name}").is_file()]

    def overview(self):
        kpi = self.listing()
        symbols = self.read("materials/target_signatures.json", {})
        selection = self.read("work/01-test-scope/selected_tests.json", {})
        reports = {name: self.report(name) for name in (
            "comparison_report", "compile_report", "cangjie_run", "java_baseline", "slot_status", "mutation_report")}
        state = self.read("work/state.json", {})
        members = self.read("work/02-java-skeleton/members.json", {}).get("summary", {})
        assembly = self.read("work/07-fragment-translation/assembly_report.json", {})
        batches = self.batches()
        metrics = self.metrics()
        history_base = "work/08-runtime-build"
        history = self.read(f"{history_base}/verification_history.json", {}).get("attempts", [])
        prior = self.read(f"{history_base}/previous_verification_history.json", {}).get("attempts", [])
        # Keep the original feedback run visible after a live re-verification.
        original = self.read("work/ui/original_verification_history.json", {}).get("attempts", [])
        evidence = max((history, prior, original), key=len)
        rounds = []
        for entry in evidence:
            outcome = entry.get("outcome", {})
            report = outcome.get("compile", {})
            diag = entry.get("diagnosis") or {}
            rounds.append({"round": entry["round"], "status": report.get("status"),
                           "errors": sum(d.get("severity") == "error" for d in report.get("diagnostics", [])),
                           "failed_slots": report.get("failed_slots", []),
                           "distribution": (outcome.get("comparison") or {}).get("tier_counts", {}),
                           "diagnosis_action": diag.get("action"), "diagnosis_reason": diag.get("reason")})
        compile_report = reports["compile_report"]
        final_errors = sum(d.get("severity") == "error" for d in compile_report.get("diagnostics", [])) if compile_report else None
        responses = self.fix_responses()
        fixed = sum(row[1].get("verdict") == "fixed" for row in responses)
        diffs = sum(row[1].get("verdict") == "target_behavior_diff" for row in responses)
        kpi.update(batch_count=len(batches) if batches or assembly else None,
                   batch_slots=sum(len(batch.get("slot_ids") or []) for batch in batches),
                   compile_first_errors=rounds[0]["errors"] if rounds else None, compile_final_errors=final_errors,
                   agent_calls=len(metrics) if metrics else kpi.get("agent_calls"),
                   agent_seconds=round(sum(row.get("elapsed_sec") or 0 for row in metrics), 2) if metrics else kpi.get("agent_seconds"),
                   feedback_fixed=fixed, target_diffs=diffs)
        summary_json = self.summary_data()
        precheck = self.precheck_report()
        diagnosis = self.latest_diagnosis()
        audits = self.audit_summaries()
        stage_metrics = self.stage_metrics(metrics)
        step_timings, _ = self.step_timings(summary_json)
        step_sec_by_key = {row["step_key"]: row["wall_clock_sec"] for row in step_timings}
        live_progress = self.live_progress(metrics, batches)
        stage_by_key = {row["key"]: row for row in stage_metrics}
        pm_items = self.read("materials/project_materials.json", {}) or {}
        pm_item_list = pm_items.get("items") if isinstance(pm_items, dict) else []
        pm_issue_list = pm_items.get("issues") if isinstance(pm_items, dict) else []

        statuses = state.get("stages", {})
        skeleton_plan = self.read("work/05-cangjie-skeleton/skeleton_manifest.json", {})
        skeleton_parts = skeleton_plan.get("parts", [])
        precheck_state = statuses.get("00_precheck", {})
        prepare_state = statuses.get("prepare", {})
        verify_state = statuses.get("verification", {})
        skel_state = statuses.get("05_cangjie_skeleton", {})
        skel_check = audits["member_audit"]["skeleton_check"]
        skel_blocked = skel_state.get("blocked")
        skel_blocked_count = len(skel_blocked) if isinstance(skel_blocked, list) else (
            skel_check.get("blocked") if skel_check else (skel_blocked if isinstance(skel_blocked, int) else 0)
        )
        pm_metric = stage_by_key.get("project_materials", {})
        skel_metric = stage_by_key.get("05_skeleton", {})
        batch_metric = stage_by_key.get("07_batch", {})
        fix_metric = stage_by_key.get("09_fix", {})

        grouped = {
            0: {
                "counts": selection.get("counts", {}),
                "symbols": len(symbols.get("types", [])) + len(symbols.get("callables", [])),
                "precheck": precheck or precheck_state,
                "candidate_audit": audits["candidate_audit"],
            },
            1: members,
            2: {
                **(statuses.get("03_context", {}).get("coverage") or {}),
                "static_index": self.read("work/03-context/index/context_manifest.json", {}).get("summary"),
            },
            3: {
                "project_materials": statuses.get("project_materials", {}),
                "context": statuses.get("context", {}),
                "prepare": prepare_state,
                "shards": pm_metric.get("calls") or live_progress["pm_shards_total"],
                "items": len(pm_item_list) if isinstance(pm_item_list, list) else 0,
                "issues": len(pm_issue_list) if isinstance(pm_issue_list, list) else 0,
                "signatures": len(symbols.get("types", [])) + len(symbols.get("callables", [])),
                "tokens_used": pm_metric.get("tokens_used"),
                "elapsed_sec": pm_metric.get("elapsed_sec"),
            },
            4: {
                **skel_state,
                "parts": skeleton_parts,
                "parts_count": len(skeleton_parts) or live_progress["skeleton_parts"],
                "slots": skel_check.get("slots") or audits["member_audit"]["summary"].get("disposition_counts", {}).get("slot"),
                "blocked_count": skel_blocked_count,
                "errors": skel_check.get("errors", 0),
                "member_audit": audits["member_audit"],
                "tokens_used": skel_metric.get("tokens_used"),
                "elapsed_sec": skel_metric.get("elapsed_sec"),
            },
            5: {"batches": len(batches), "slots": kpi["batch_slots"]},
            6: {
                "batches_with_response": sum(row["has_response"] for row in batches),
                "batches_total": len(batches),
                "agent_calls": kpi["agent_calls"],
                "tokens_used": batch_metric.get("tokens_used") or kpi["total_tokens"],
                "elapsed_sec": batch_metric.get("elapsed_sec"),
                "delivery_manifest": audits["delivery_manifest"],
                "symbol_lookup_audit": audits["symbol_lookup_audit"],
            },
            7: {
                "published_tests": assembly.get("generated_files", []),
                "slot_lines": assembly.get("mapped_slot_lines"),
                "isolated_slots": assembly.get("isolated_slots", []),
            },
            8: {
                "discovered": kpi["cj_total"],
                "passed": kpi["cj_passed"],
                "java_counts": kpi["java_counts"],
                "compile_status": kpi["compile_status"],
                "compile_errors": kpi["compile_final_errors"],
                "executed_all_passed": kpi["executed_all_passed"],
                "mutation_score": kpi["mutation_score"],
                "verification": verify_state,
                "diagnosis": diagnosis,
            },
            9: {
                "fixed": fixed,
                "target_behavior_diff": diffs,
                "rounds": len(rounds),
                "verification": verify_state,
                "diagnosis": diagnosis,
                "tokens_used": fix_metric.get("tokens_used"),
                "elapsed_sec": fix_metric.get("elapsed_sec"),
            },
        }
        derived = {5: bool(batches), 6: bool(batches) and all(b["has_response"] for b in batches), 9: bool(responses)}

        def _stage_status(index: int, key: str) -> str:
            if key == "01_test_scope" and key not in statuses and precheck_state.get("status") == "failed":
                return "failed"
            if key in statuses and statuses[key].get("status"):
                return statuses[key]["status"]
            # 对齐新版总控阶段键名 prepare / verification。
            if key == "context" and prepare_state.get("status"):
                return prepare_state["status"]
            if key == "08_runtime_validation" and verify_state.get("status"):
                if verify_state.get("runtime") == "passed":
                    return "done"
                if kpi["executed_all_passed"]:
                    return "partial"
                return verify_state["status"]
            if key == "09_feedback" and verify_state.get("status"):
                if responses or (verify_state.get("rounds") or 0) > 0:
                    if verify_state.get("status") in {"passed", "incomplete", "done"}:
                        return "done"
                    if kpi["executed_all_passed"]:
                        return "partial"
                    return verify_state["status"]
            return "done" if derived.get(index) else "pending"

        steps = [{"step": i, "key": key, "name": name, "kind": kind, "description": desc,
                  "status": _stage_status(i, key),
                  "wall_clock_sec": step_sec_by_key.get(key),
                  "details": grouped[i]}
                 for i, (name, kind, key, desc) in enumerate(STEP_INFO)]
        return {"project": kpi, "steps": steps, "batches": batches, "metrics": metrics, "rounds": rounds,
                "selection": selection, "symbols": symbols, "mutation": reports["mutation_report"],
                "reports": reports, "state": state, "logs": self.logs(),
                "summary": read_text(self.run, "results/summary_report.md"),
                "summary_json": summary_json, "precheck": precheck, "diagnosis": diagnosis,
                "audits": audits, "stage_metrics": stage_metrics, "step_timings": step_timings,
                "live_progress": live_progress}

    def cases(self):
        source_dir = bounded(self.run, "work/02-java-skeleton")
        members = {item["id"]: item for item in self.read("work/02-java-skeleton/members.json", {}).get("members", [])}
        slots = self.read("work/07-fragment-translation/slot_lines.json", {}).get("slots", {})
        results = bounded(self.run, "results/tests")
        output = self.case_rows()
        for row in output:
            member = members.get(row.get("source_member_id"), {})
            location = member.get("source_location", {})
            java = None
            if location.get("file"):
                java = excerpt(source_dir, location["file"], location["start_line"], location["end_line"])
                if java:
                    java["file"] = java["file"].removeprefix("original/")
            if not java and member.get("original_body"):
                java = {"file": location.get("file"), "start_line": location.get("start_line", 1),
                        "end_line": location.get("end_line"),
                        "text": member.get("signature_source", "") + member["original_body"]}
            cj = None
            slot = slots.get(row.get("slot_id"))
            if slot:
                lines = read_text(results, slot["file"]).splitlines()
                start, end = slot["start_line"], slot["end_line"]
                if not 1 <= start <= end <= len(lines):
                    row.update(java=java, cangjie=None)
                    continue
                display_start, display_end = start, end
                method = row.get("cangjie_case")
                if method:
                    for line in range(start - 1, max(1, start - 12) - 1, -1):
                        if re.search(rf"\bfunc\s+{re.escape(method)}\s*\(", lines[line - 1]):
                            display_start = line - 1 if line > 1 and lines[line - 2].strip().startswith("@TestCase") else line
                            display_end = end + 1 if end < len(lines) and lines[end].strip() == "}" else end
                            break
                cj = excerpt(results, slot["file"], display_start, display_end)
                if cj:
                    cj.update(slot_start_line=start, slot_end_line=end)
            row.update(java=java, cangjie=cj)
        return output

    def _fix_response_records(self):
        """同时兼容旧版 fix_packets/ 与新版 review-*/round_*/fix_packets/。"""
        base = bounded(self.run, "work/08-runtime-build")
        directories = []
        legacy = base / "fix_packets"
        if legacy.is_dir():
            directories.append(legacy)
        for folder in sorted(base.glob("review-*/round_*/fix_packets")):
            if folder.is_dir() and folder.resolve().is_relative_to(base):
                directories.append(folder)
        records = []
        seen = set()
        for directory in directories:
            for file in sorted(directory.glob("R*_response.json")):
                key = file.name.removesuffix("_response.json")
                data = read_json(directory, file.name)
                if not data:
                    continue
                unique = (directory.relative_to(base).as_posix(), key)
                if unique in seen:
                    continue
                seen.add(unique)
                records.append((key, data, directory))
        return records

    def fix_responses(self):
        return [(key, data) for key, data, _ in self._fix_response_records()]

    def highlights(self):
        cases = {row.get("slot_id"): row for row in self.case_rows() if row.get("slot_id")}
        findings = {"fixed": [], "target_behavior_diff": []}
        for key, response, directory in self._fix_response_records():
            verdict = response.get("verdict")
            if verdict not in findings:
                continue
            packet = read_text(directory, f"{key}_packet.md")
            sid = response.get("slot_id") or key.partition("_")[2]
            trigger = re.search(r"Trigger:\s*\x60([^\x60]+)\x60", packet)
            slot_case = cases.get(sid, {})
            explanation = response.get("explanation") or ""
            round_match = re.match(r"R(\d+)_", key)
            findings[verdict].append({
                "id": key, "round": int(round_match.group(1)) if round_match else 0, "slot_id": sid,
                "case": slot_case.get("java_case"), "trigger": trigger[1] if trigger else None,
                "evidence": section_code(packet, "验证反馈证据"), "before": section_code(packet, "当前仓颉译文"),
                "after": response.get("code") or "", "explanation": explanation,
                "target_sources": source_refs(self.cangjie, explanation) if verdict == "target_behavior_diff" else [],
            })
        return findings


def excerpt(root: Path, file: str, start: int, end: int, margin: int = 0):
    lines = read_text(root, file).splitlines()
    if not lines or not 1 <= start <= end <= len(lines):
        return None
    first, last = max(1, start - margin), min(len(lines), end + margin)
    return {"file": file, "start_line": first, "end_line": last, "text": "\n".join(lines[first - 1:last]),
            "highlight_start": start, "highlight_end": end}


def section_code(packet: str, title: str) -> str:
    header = re.search(rf"(?m)^##\s+{re.escape(title)}[^\n]*\n", packet)
    if not header:
        return ""
    section = re.split(r"(?m)^## ", packet[header.end():], maxsplit=1)[0]
    block = re.search(r"(?ms)^\x60{3}[^\n]*\n(.*?)^\x60{3}", section)
    return strip_ansi(block[1].rstrip()) if block else ""


def source_refs(cangjie: Path, explanation: str):
    source = bounded(cangjie, "src")
    if not source.is_dir():
        source = cangjie
    citations = []
    pattern = r"([\w.-]+\.cj)(?:\s*:\s*|\s+(?:near |around )?lines?\s+|[：]\s*|\s+第\s*)(\d+(?:\s*[-–—~]\s*\d+)?(?:\s*,\s*\d+\s*[-–—~]\s*\d+)*)"
    for match in re.finditer(pattern, explanation, re.IGNORECASE):
        filename = match[1]
        for item in match[2].split(","):
            values = [int(x) for x in re.findall(r"\d+", item)]
            citations.append((filename, values[0], values[-1]))
    for match in re.finditer(r"lines?\s+(\d+)(?:[-–—](\d+))?\s+of\s+([\w.-]+\.cj)", explanation, re.IGNORECASE):
        citations.append((match[3], int(match[1]), int(match[2] or match[1])))
    result = []
    for filename, first, last in dict.fromkeys(citations):
        files = [file for file in source.rglob(filename) if file.resolve().is_relative_to(source)]
        if len(files) == 1 and last - first < 60:
            snippet = excerpt(source, files[0].relative_to(source).as_posix(), first, last, margin=3)
            if snippet:
                result.append(snippet)
    return result


def discover(
    runs: Path,
    *,
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
    defaults_path: Path | None = None,
) -> dict[str, Project]:
    """与 CLI 复用 02 的项目发现与纯配置解析，不扫描旧 task_*.json 也不创建运行目录。"""
    bdir = (benchmarks_dir or BENCHMARKS).resolve()
    pdir = (projects_dir or (CONFIGS / "projects")).resolve()
    dpath = (defaults_path or (CONFIGS / "defaults.json")).resolve()
    runs_root = runs.resolve()
    projects = {}
    for row in discover_benchmark_projects(benchmarks_dir=bdir, projects_dir=pdir):
        pid = row["project_id"]
        if not row["complete"] or not IDENTIFIER.fullmatch(pid):
            continue
        try:
            task, _ = resolve_task_config(
                pid,
                defaults_path=dpath,
                projects_dir=pdir,
                benchmarks_dir=bdir,
                runs_dir=runs_root,
            )
            java = bounded(bdir, task["paths"]["java_project"])
            cj = bounded(bdir, task["paths"]["cangjie_business"])
            latest = find_latest_run(pid, runs_dir=runs_root)
            default_run = bounded(runs_root, latest if latest is not None else Path(pid, "run-001"))
        except (ValueError, OSError, KeyError):
            continue
        override_path = Path(row["override_file"]) if row.get("override_file") else None
        project = Project(
            pid,
            override_path,
            task,
            default_run,
            java,
            cj,
            defaults_path=dpath,
            projects_dir=pdir,
            benchmarks_dir=bdir,
        )
        names = project.run_names()
        if latest is not None and latest.name in names:
            projects[pid] = project.with_run(latest.name)
        elif names:
            projects[pid] = project.with_run(names[-1])
        else:
            projects[pid] = project
    return projects
