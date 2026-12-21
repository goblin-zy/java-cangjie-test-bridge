"""Durable snapshots and bounded artifact previews for in-progress runs."""
from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
import re

from artifacts import bounded, excerpt, read_text, strip_ansi


STAGE_FILES = {
    "01_test_scope": ("work/01-test-scope", "work/translation_config.json"),
    "02_java_skeleton": ("work/02-java-skeleton", "logs/java_skeleton.log", "logs/02-java-skeleton.log"),
    "03_context": ("work/03-context", "logs/context*.log"),
    "08_java_baseline": ("work/08-runtime-build/java", "results/reports/java_baseline.json", "logs/java_*.log"),
    "context": ("materials", "work/material_agents", "work/handoff_prompts/context*", "work/handoff_prompts/project_materials*"),
    "05_cangjie_skeleton": ("work/05-cangjie-skeleton", "work/handoff_prompts/05*", "logs/check_skeleton.log",
                            "logs/codex/*_skeleton_response.codex.log"),
    "05_batch_packing": ("work/07-fragment-translation/batches", "work/07-fragment-translation/batch_manifest.json",
                         "work/07-fragment-translation/batch_history.json"),
    "06_batch_translation": ("work/07-fragment-translation/responses", "work/07-fragment-translation/results",
                             "work/07-fragment-translation/extra_context.json", "work/handoff_prompts/07*",
                             "logs/codex/B*.codex.log", "logs/agent_metrics.jsonl"),
    "07_fragment_translation": ("results/tests", "work/07-fragment-translation/test",
                                "work/07-fragment-translation/slot_lines.json", "work/07-fragment-translation/assembly_report.json",
                                "results/reports/slot_status.json"),
    "08_runtime_validation": ("results/reports/compile_report.json", "results/reports/comparison_report.json",
                             "results/reports/cangjie_run.json", "results/reports/mutation_report.json",
                             "results/summary_report.md", "work/08-runtime-build/build",
                             "work/08-runtime-build/mutants", "logs/cjc_compile.log", "logs/cangjie_run.log",
                             "logs/mutants"),
    "09_feedback": ("work/08-runtime-build/fix_packets", "work/08-runtime-build/*verification_history.json",
                    "work/handoff_prompts/09*", "logs/codex/R*.codex.log", "logs/verification"),
}
STAGE_FILES["08b_mutation"] = ("results/reports/mutation_report.json", "work/08-runtime-build/mutants", "logs/mutants")


def files_for_stage(project, stage):
    if stage not in STAGE_FILES:
        raise ValueError("未知的流水线阶段")
    result = {}
    for pattern in STAGE_FILES[stage]:
        for match in project.run.glob(pattern):
            if not match.resolve().is_relative_to(project.run):
                continue
            candidates = match.rglob("*") if match.is_dir() else [match]
            for file in candidates:
                if not file.is_file() or not file.resolve().is_relative_to(project.run):
                    continue
                rel = file.relative_to(project.run)
                try:
                    stat = file.stat()
                except FileNotFoundError:
                    continue
                result[rel.as_posix()] = {"path": rel.as_posix(), "size": stat.st_size,
                                          "mtime": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(),
                                          "partition": rel.parts[0]}
    return [result[key] for key in sorted(result)]


def preview_file(project, requested, limit=256 * 1024):
    rel = PurePosixPath(requested.replace("\\", "/"))
    if not rel.parts or rel.parts[0] not in {"results", "work", "logs"} or ".." in rel.parts or ":" in requested:
        raise ValueError("文件必须位于本轮 results、work 或 logs 内")
    # Controller SDK copies are runtime dependencies, not migration evidence.
    if ".tool_cache" in rel.parts or "ui" in rel.parts:
        raise ValueError("该目录保存运行依赖或启动配置")
    file = bounded(project.run, rel.as_posix())
    if not file.is_file():
        raise ValueError("运行文件不存在")
    size = file.stat().st_size
    with file.open("rb") as stream:
        data = stream.read(limit)
    binary = b"\0" in data
    return {"path": rel.as_posix(), "size": size, "truncated": size > limit, "binary": binary,
            "text": strip_ansi(data.decode("utf-8-sig", errors="replace")) if not binary else "",
            "format": file.suffix.lower().removeprefix(".") or "text"}


def java_excerpt(project, member):
    loc = member.get("source_location", {})
    if not loc.get("file"):
        return None
    source = bounded(project.run, "work/02-java-skeleton")
    snippet = excerpt(source, loc["file"], loc["start_line"], loc["end_line"])
    if snippet:
        snippet["file"] = snippet["file"].removeprefix("original/")
    return snippet


def assembled_excerpt(project, line, mapping):
    results = bounded(project.run, "results/tests")
    file = line["file"]
    start, end = line["start_line"], line["end_line"]
    text = read_text(results, file).splitlines()
    if not 1 <= start <= end <= len(text):
        return None
    begin, finish = start, end
    method = mapping.get("target_member")
    if method:
        for number in range(start - 1, max(1, start - 12) - 1, -1):
            if re.search(rf"\bfunc\s+{re.escape(method)}\s*\(", text[number - 1]):
                begin = number - 1 if number > 1 and text[number - 2].strip().startswith("@TestCase") else number
                finish = end + 1 if end < len(text) and text[end].strip() == "}" else end
                break
    code = excerpt(results, file, begin, finish)
    code.update(slot_start_line=start, slot_end_line=end)
    return code


def modified_ns(project, path):
    try:
        return bounded(project.run, path).stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def workbench_cases(project, highlights, reports, state):
    member_table = project.read("work/02-java-skeleton/members.json", {})
    members = {row["id"]: row for row in member_table.get("members", [])}
    mappings = {}
    for item in project.mappings():
        source = item.get("source_member_id")
        if source:
            owner = (members.get(source) or {}).get("owner")
            mappings[source, item.get("source_execution_class") or owner] = item
    final = {item.get("java_case"): item for item in project.case_rows(reports["comparison_report"])}
    slot_lines = project.read("work/07-fragment-translation/slot_lines.json", {}).get("slots", {})
    slots = state.get("slots", {})
    fixes = {}
    for item in highlights["fixed"] + highlights["target_behavior_diff"]:
        fixes.setdefault(item["slot_id"], []).append(item)
    errors = {}
    for item in reports["compile_report"].get("diagnostics", []):
        if item.get("slot_id") and item.get("severity") == "error":
            errors.setdefault(item["slot_id"], []).append(item)
    killed = {}
    for mutant in reports["mutation_report"].get("mutants", []):
        for selector in mutant.get("detected_by", []):
            killed.setdefault(selector, []).append(mutant["mutant_id"])
    baseline = reports["java_baseline"].get("cases", {})
    comparison_time = modified_ns(project, "results/reports/comparison_report.json")
    assembly_time = modified_ns(project, "work/07-fragment-translation/slot_lines.json")
    invocations = member_table.get("test_invocations", [])
    if not invocations:
        invocations = [{"source_member_id": member["id"], "execution_class": member.get("owner"),
                        "selector": member["id"].partition("::")[2]}
                       for member in members.values() if member.get("role", "").startswith("test")]
    seen = set()
    rows = []
    for invocation in invocations:
        mid = invocation["source_member_id"]
        owner = invocation.get("execution_class") or ""
        selector = invocation["selector"]
        java_case = selector.partition("(")[0]
        member = members.get(mid, {})
        mapping = mappings.get((mid, owner), {})
        comparison = final.get(java_case, {})
        sid = mapping.get("slot_id") or comparison.get("slot_id")
        phase = slots.get(sid, {})
        waiting = "blocked" if mapping.get("status") == "blocked" else phase.get("status", "waiting")
        fragment_path = f"work/07-fragment-translation/results/{sid}.json"
        fragment = project.read(fragment_path, {}) if sid else {}
        fragment_time = modified_ns(project, fragment_path) if fragment else 0
        if fragment_time > comparison_time:
            comparison = {}
        cj = assembled_excerpt(project, slot_lines[sid], mapping) if sid in slot_lines and fragment_time <= assembly_time else None
        attached_fixes = fixes.get(sid, [])
        cj_case = ".".join(filter(None, [mapping.get("target_class"), mapping.get("target_member")]))
        rows.append({
            **comparison, "id": selector, "java_case": java_case, "source_member_id": mid,
            "class_name": owner, "method": member.get("name") or java_case.partition("#")[2],
            "slot_id": sid, "translation_status": waiting, "mapping_status": mapping.get("status"),
            "target_file": mapping.get("target_file"), "target_signature": mapping.get("target_signature"),
            "java": java_excerpt(project, member), "cangjie": cj, "fragment": fragment or None,
            "java_status": baseline.get(java_case, {}).get("status") or comparison.get("java_status"),
            "note": comparison.get("note") or phase.get("note") or mapping.get("adaptation"),
            "feedback": attached_fixes, "diagnostics": errors.get(sid, []),
            "killed_mutants": killed.get(cj_case, []),
        })
        seen.add(java_case)
    for item in final.values():
        if item["java_case"] not in seen:
            member = members.get(item.get("source_member_id"), {})
            rows.append({**item, "java": java_excerpt(project, member), "feedback": fixes.get(item.get("slot_id"), [])})
    return rows


def snapshot(project, active_job=None):
    overview = project.overview()
    highlights = project.highlights()
    steps = overview["steps"]
    for step in steps:
        step["file_count"] = len(files_for_stage(project, step["key"]))
    last = project.read("work/ui/last_job.json", {})
    if not active_job and (last.get("stopped") or last.get("exit_code")):
        for step in steps:
            if step["status"] == "running":
                step["status"] = "stopped" if last.get("stopped") else "failed"
    steps[2]["details"]["static_index"] = project.read("work/03-context/index/context_manifest.json", {}).get("summary")
    if steps[2]["status"] == "done" and not bounded(project.run, "work/03-context/suites").is_dir():
        steps[2]["details"]["coverage_status"] = "套件未生成，动态覆盖未启动"
    return {
        "project": overview["project"], "steps": steps,
        "cases": workbench_cases(project, highlights, overview["reports"], overview["state"]),
        "counts": overview["project"]["distribution"], "mutation": overview["mutation"],
        "rounds": overview["rounds"], "batch_count": len(overview["batches"]), "last_job": last,
    }
