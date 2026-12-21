"""Read the migration controller's artifacts for the local dashboard."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path
import re


REPO = Path(__file__).resolve().parents[1]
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
RUN_NAME = re.compile(r"run-(\d{2,8})")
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
    config: Path
    task: dict
    run: Path
    java: Path
    cangjie: Path

    def run_names(self):
        root = self.run.parent
        return sorted(
            (path.name for path in root.glob("run-*") if RUN_NAME.fullmatch(path.name)
             and path.is_dir() and path.resolve().parent == root),
            key=lambda name: int(name[4:]),
        )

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

    def rollup(self):
        comparison = self.report("comparison_report")
        java = self.report("java_baseline")
        cj = self.report("cangjie_run")
        compilation = self.report("compile_report")
        selection = self.read("work/01-test-scope/selected_tests.json", {}).get("counts", {})
        mutation = self.report("mutation_report")
        distribution = dict.fromkeys(TIERS, 0)
        distribution.update(comparison.get("tier_counts", {}))
        normalized = self.case_rows(comparison) if comparison and "BLOCKED_UNSUPPORTED" not in comparison.get("tier_counts", {}) else []
        converted = sum(row["recorded_verdict"] != row["verdict"] for row in normalized)
        distribution["BLOCKED_UNSUPPORTED"] += converted
        distribution["COUNT_MISMATCH"] -= converted
        passed = distribution["PASS_VERIFIED"] + distribution["PASS_WEAK_WARNING"]
        eligible = len(java.get("cases", {})) - distribution["BLOCKED_UNSUPPORTED"] if comparison else None
        rate = comparison.get("migratable_pass_rate", {})
        return {
            "has_comparison": bool(comparison), "distribution": distribution,
            "reported_distribution": comparison.get("tier_counts", {}), "legacy_blocked_reclassified": converted,
            "eligible": rate.get("eligible_methods", eligible), "passing_methods": rate.get("passed_methods", passed),
            "pass_rate": rate.get("rate", passed / eligible if eligible and eligible > 0 else None),
            "java_passed": java.get("counts", {}).get("passed"), "java_counts": java.get("counts", {}),
            "cj_passed": sum(value == "passed" for value in cj.get("cases", {}).values()) if cj else None,
            "cj_total": cj.get("discovered_cases"), "compile_status": compilation.get("status"),
            "test_classes": selection.get("selected_tests"),
            "support_files": selection.get("support_files"), "mutation_score": mutation.get("mutation_score"),
            "mutation_killed": mutation.get("killed"), "mutation_valid": mutation.get("valid_mutants"),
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
            rounds.append({"round": entry["round"], "status": report.get("status"),
                           "errors": sum(d.get("severity") == "error" for d in report.get("diagnostics", [])),
                           "failed_slots": report.get("failed_slots", []),
                           "distribution": (outcome.get("comparison") or {}).get("tier_counts", {})})
        compile_report = reports["compile_report"]
        final_errors = sum(d.get("severity") == "error" for d in compile_report.get("diagnostics", [])) if compile_report else None
        responses = self.fix_responses()
        fixed = sum(row[1].get("verdict") == "fixed" for row in responses)
        diffs = sum(row[1].get("verdict") == "target_behavior_diff" for row in responses)
        kpi.update(batch_count=len(batches) if batches or assembly else None,
                   batch_slots=sum(len(batch.get("slot_ids") or []) for batch in batches),
                   compile_first_errors=rounds[0]["errors"] if rounds else None, compile_final_errors=final_errors,
                   agent_calls=len(metrics) if metrics else None,
                   agent_seconds=round(sum(row.get("elapsed_sec") or 0 for row in metrics), 2) if metrics else None,
                   feedback_fixed=fixed, target_diffs=diffs)
        statuses = state.get("stages", {})
        skeleton_plan = self.read("work/05-cangjie-skeleton/skeleton_manifest.json", {})
        skeleton_parts = skeleton_plan.get("parts", [])
        grouped = {
            0: {"counts": selection.get("counts", {}), "symbols": len(symbols.get("types", [])) + len(symbols.get("callables", []))},
            1: members,
            2: statuses.get("03_context", {}).get("coverage", {}),
            3: {"project_materials": statuses.get("project_materials", {}), "context": statuses.get("context", {})},
            4: {**statuses.get("05_cangjie_skeleton", {}), "parts": skeleton_parts},
            5: {"batches": len(batches), "slots": kpi["batch_slots"]},
            6: {"batches_with_response": sum(row["has_response"] for row in batches), "agent_calls": kpi["agent_calls"]},
            7: {"published_tests": assembly.get("generated_files", []), "slot_lines": assembly.get("mapped_slot_lines")},
            8: {"discovered": kpi["cj_total"], "passed": kpi["cj_passed"], "mutation_score": kpi["mutation_score"]},
            9: {"fixed": fixed, "target_behavior_diff": diffs, "rounds": len(rounds)},
        }
        derived = {5: bool(batches), 6: bool(batches) and all(b["has_response"] for b in batches), 9: bool(responses)}
        steps = [{"step": i, "key": key, "name": name, "kind": kind, "description": desc,
                  "status": statuses.get(key, {}).get("status", "done" if derived.get(i) else "pending"),
                  "details": grouped[i]}
                 for i, (name, kind, key, desc) in enumerate(STEP_INFO)]
        return {"project": kpi, "steps": steps, "batches": batches, "metrics": metrics, "rounds": rounds,
                "selection": selection, "symbols": symbols, "mutation": reports["mutation_report"],
                "reports": reports, "state": state, "logs": self.logs(),
                "summary": read_text(self.run, "results/summary_report.md")}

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

    def fix_responses(self):
        directory = bounded(self.run, "work/08-runtime-build/fix_packets")
        return [(file.name.removesuffix("_response.json"), data)
                for file in sorted(directory.glob("R*_response.json"))
                if (data := read_json(directory, file.name))]

    def highlights(self):
        directory = bounded(self.run, "work/08-runtime-build/fix_packets")
        cases = {row.get("slot_id"): row for row in self.case_rows() if row.get("slot_id")}
        findings = {"fixed": [], "target_behavior_diff": []}
        for key, response in self.fix_responses():
            verdict = response.get("verdict")
            if verdict not in findings:
                continue
            packet = read_text(directory, f"{key}_packet.md")
            sid = response.get("slot_id") or key.partition("_")[2]
            trigger = re.search(r"Trigger:\s*\x60([^\x60]+)\x60", packet)
            slot_case = cases.get(sid, {})
            explanation = response.get("explanation") or ""
            findings[verdict].append({
                "id": key, "round": int(key[1:].split("_", 1)[0]), "slot_id": sid,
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


def discover(runs: Path) -> dict[str, Project]:
    projects = {}
    for config in sorted(CONFIGS.glob("task_*.json")):
        task = read_json(CONFIGS, config.name, {})
        pid = task.get("project_id", "")
        if not IDENTIFIER.fullmatch(pid):
            continue
        paths = task["paths"]
        try:
            java = bounded(BENCHMARKS, CONFIGS / paths["java_project"])
            cj = bounded(BENCHMARKS, CONFIGS / paths["cangjie_business"])
            configured_run = (CONFIGS / paths["run_dir"]).resolve()
            suffix = configured_run.relative_to(RUNS) if configured_run.is_relative_to(RUNS) else Path(pid, "run-01")
            run = bounded(runs, suffix)
        except ValueError:
            continue
        project = Project(pid, config, task, run, java, cj)
        names = project.run_names()
        projects[pid] = project.with_run(names[-1]) if names else project
    return projects
