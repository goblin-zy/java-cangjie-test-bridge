"""[Missing Tool 2] On-demand Java coverage wrapper with JSONL incremental output.

Solves the two bottlenecks of untouched coverage_tool.py without modifying it:
1. Only runs JaCoCo on unresolved/polymorphic test selectors instead of 100% of tests.
2. Appends each selector result to `03-context/coverage.jsonl` (O(1) per record instead of O(N^2) 57 MiB rewrite)
   and supports multi-instance @ParameterizedTest selectors.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[2] / "orchestrator"
if str(_ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(_ORCH_DIR))

from common import RunLayout, append_jsonl, load_task_and_env, read_json, run_cmd, write_json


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
    task_cfg: dict[str, Any],
    env_cfg: dict[str, Any],
    run_dir: Path,
) -> dict[str, Any]:
    """Collect JaCoCo method coverage only for specified selectors and write JSONL + index."""
    layout = RunLayout(run_dir)
    ctx_dir = layout.context_dir
    jsonl_path = ctx_dir / "coverage.jsonl"
    index_path = ctx_dir / "coverage_index.json"
    if not selectors:
        summary = {"mode": "on_demand", "requested": 0, "collected": 0, "file": None}
        write_json(index_path, summary)
        return summary

    classes_dir = layout.java_baseline_dir / "classes"
    if not classes_dir.is_dir():
        summary = {"mode": "on_demand", "requested": len(selectors), "collected": 0, "reason": "java_baseline_classes_missing"}
        write_json(index_path, summary)
        return summary

    java_root = Path(task_cfg["paths"]["java_project"])
    java_bin = Path(env_cfg["java_home"]) / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    junit_jar = Path(env_cfg["junit_console_jar"])
    agent_jar = Path(env_cfg["jacoco_agent_jar"])
    cli_jar = Path(env_cfg["jacoco_cli_jar"])
    extra_jars = [str(Path(p)) for p in task_cfg["paths"].get("java_extra_jars", [])]
    env_jars = [str(p) for p in Path(env_cfg.get("extra_test_jars_dir", "")).glob("*.jar")] if env_cfg.get("extra_test_jars_dir") else []

    classpath = [str(classes_dir)]
    for res_rel in ("src/main/resources", "src/test/resources"):
        if (java_root / res_rel).is_dir():
            classpath.append(str(java_root / res_rel))
    classpath.extend([str(junit_jar), *extra_jars, *env_jars])

    if jsonl_path.exists():
        jsonl_path.unlink()
    work_dir = ctx_dir / "coverage_work"
    collected = 0
    by_selector: dict[str, list[dict[str, Any]]] = {}

    for selector in selectors:
        key = hashlib.sha256(selector.encode("utf-8")).hexdigest()[:12]
        slot_dir = work_dir / key
        slot_dir.mkdir(parents=True, exist_ok=True)
        exec_file = slot_dir / "jacoco.exec"
        xml_file = slot_dir / "jacoco.xml"
        junit_out = slot_dir / "junit"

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
                collected += 1

        rec = {"selector": selector, "status": status, "executed_methods": methods}
        append_jsonl(jsonl_path, rec)
        if methods:
            by_selector[selector] = methods

    summary = {
        "mode": "on_demand",
        "requested": len(selectors),
        "collected": collected,
        "jsonl_file": str(jsonl_path),
        "by_selector": by_selector,
    }
    write_json(index_path, summary)
    return summary


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="按需覆盖率补采与 JSONL 增量落盘工具")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--selector", action="append", default=[], help="显式指定方法选择器；省略则自动扫描 unresolved")
    args = ap.parse_args()
    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    sels = args.selector or find_unresolved_selectors(run_dir)
    res = collect_on_demand_coverage(sels, task_cfg, env_cfg, run_dir)
    print(json.dumps({k: v for k, v in res.items() if k != "by_selector"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
