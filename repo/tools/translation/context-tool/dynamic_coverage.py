"""On-demand JaCoCo evidence for unresolved context selectors."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[3] / "orchestrator"
if str(_ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(_ORCH_DIR))

from common import RunLayout, append_jsonl, read_json, run_cmd, write_json

_SUPPORT_DIR = Path(__file__).resolve().parents[2] / "support"
if str(_SUPPORT_DIR) not in sys.path:
    sys.path.insert(0, str(_SUPPORT_DIR))
from java_test_build import build_java_tests


def _extract_selectors(record: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for inv in record.get("test_invocations") or []:
        sel = inv.get("selector") or inv.get("context_selector")
        if isinstance(sel, str) and "#" in sel:
            found.append(sel)
    if not found:
        for key in ("selector", "display_id", "id"):
            val = record.get(key)
            if isinstance(val, str) and "#" in val:
                found.append(val)
                break
    return found


def find_unresolved_selectors(run_dir: Path) -> list[str]:
    """Inspect context_tool v2 suite outputs and collect test selectors that still have unresolved calls."""
    suites_dir = RunLayout(run_dir).context_dir / "suites"
    if not suites_dir.is_dir():
        return []
    selectors: list[str] = []
    for tasks_json in sorted(suites_dir.glob("*/tasks.json")):
        manifest = read_json(tasks_json)
        for entry in manifest.get("tests") or []:
            unresolved_cnt = entry.get("unresolved") or 0
            if unresolved_cnt:
                selectors.extend(_extract_selectors(entry))
    for test_json in sorted(suites_dir.glob("*/tests/*.json")):
        data = read_json(test_json)
        unresolved = data.get("unresolved") or data.get("unresolved_references") or []
        if unresolved:
            selectors.extend(_extract_selectors(data))
    return sorted(set(selectors))


def collect_on_demand_coverage(
    selectors: list[str],
    selected: dict[str, Any],
    task_cfg: dict[str, Any],
    env_cfg: dict[str, Any],
    run_dir: Path,
) -> dict[str, Any]:
    """Collect JaCoCo method coverage only for specified selectors and write JSONL + index."""
    layout = RunLayout(run_dir)
    ctx_dir = layout.context_dir
    jsonl_path = ctx_dir / "coverage.jsonl"
    index_path = ctx_dir / "coverage_index.json"
    jsonl_path.unlink(missing_ok=True)
    if not selectors:
        summary = {"mode": "on_demand", "requested": 0, "collected": 0, "file": None}
        write_json(index_path, summary)
        return summary

    work_dir = layout.work / "context-coverage"
    build_dir = work_dir / "build"
    java_root = Path(task_cfg["paths"]["java_project"])
    classpath, error = build_java_tests(java_root, selected, task_cfg, env_cfg, build_dir,
                                       layout.logs / "context_coverage_javac.log")
    if error:
        summary = {"mode": "on_demand", "requested": len(selectors), "collected": 0,
                   "reason": error.get("reason", error["status"])}
        write_json(index_path, summary)
        return summary

    classes_dir = build_dir / "classes"
    java_bin = Path(env_cfg["java_home"]) / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    junit_jar = Path(env_cfg["junit_console_jar"])
    agent_jar = Path(env_cfg["jacoco_agent_jar"])
    cli_jar = Path(env_cfg["jacoco_cli_jar"])

    collected = 0
    by_selector: dict[str, list[dict[str, Any]]] = {}

    def collect(selector):
        key = hashlib.sha256(selector.encode("utf-8")).hexdigest()[:12]
        slot_dir = work_dir / key
        slot_dir.mkdir(parents=True, exist_ok=True)
        exec_file = slot_dir / "jacoco.exec"
        xml_file = slot_dir / "jacoco.xml"
        junit_out = slot_dir / "junit"
        exec_file.unlink(missing_ok=True)
        xml_file.unlink(missing_ok=True)

        proc = run_cmd(
            [
                str(java_bin), "-ea",
                f"-javaagent:{agent_jar}=destfile={exec_file},append=false",
                "-jar", str(junit_jar), "execute",
                "--class-path", os.pathsep.join(classpath),
                "--select-method", selector,
                "--reports-dir", str(junit_out),
                "--disable-ansi-colors",
            ],
            cwd=slot_dir,
            log_file=slot_dir / "test.log",
            timeout=120,
        )
        methods: list[dict[str, Any]] = []
        status = "unavailable"
        if proc.returncode in (0, 1) and exec_file.is_file():
            rproc = run_cmd(
                [
                    str(java_bin), "-jar", str(cli_jar), "report", str(exec_file),
                    "--classfiles", str(classes_dir), "--xml", str(xml_file),
                ],
                cwd=slot_dir,
                log_file=slot_dir / "report.log",
                timeout=120,
            )
            if rproc.returncode == 0 and xml_file.is_file():
                for cls in ET.parse(xml_file).getroot().iter("class"):
                    cls_name = (cls.get("name") or "").replace("/", ".")
                    if cls_name.endswith("Test") or cls_name.endswith("Tests"):
                        continue
                    for m in cls.findall("method"):
                        hit = any(
                            c.get("type") == "INSTRUCTION" and int(c.get("covered", "0")) > 0
                            for c in m.findall("counter")
                        )
                        if hit:
                            methods.append({
                                "class": cls_name,
                                "name": m.get("name"),
                                "descriptor": m.get("desc"),
                            })
                status = "collected"

        return {"selector": selector, "status": status, "executed_methods": methods}

    # 每项使用独立目录，仅主线程按原顺序写入汇总。
    workers = max(1, int(task_cfg.get("policy", {}).get("coverage_workers", 1)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for rec in pool.map(collect, dict.fromkeys(selectors)):
            append_jsonl(jsonl_path, rec)
            collected += int(rec["status"] == "collected")
            if rec["executed_methods"]:
                by_selector[rec["selector"]] = rec["executed_methods"]

    summary = {
        "mode": "on_demand",
        "requested": len(selectors),
        "collected": collected,
        "jsonl_file": str(jsonl_path),
        "by_selector": by_selector,
    }
    write_json(index_path, summary)
    return summary

