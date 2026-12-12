"""[Missing Tool 5] Runtime verification & lightweight mutation testing tool (第13周.md 一.1).

1. Compiles and executes Java baseline via JUnit Console (`java_run.json`).
2. Compiles Cangjie business (+ optional extra deps like charset4cj) + translated tests in pure-ASCII `RUN_DIR`.
3. Maps `cjc` compiler error lines back to exact `slot_id` via `slot_lines.json`.
4. Aligns Cangjie test outcomes 1-to-1 against Java baseline into 6 deterministic tiers.
5. Optional lightweight mutation checker (`--with-mutation`) to detect weak/vacuous assertions.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[2] / "orchestrator"
if str(_ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(_ORCH_DIR))

from common import (
    RunLayout, StateStore, build_runtime_env, emit_event, load_task_and_env, read_json, run_cmd,
    stage_windows_cangjie_runtime, write_json, write_text,
)

CJC_ERR_RE = re.compile(r"([A-Za-z0-9_.-]+\.cj):(\d+):(\d+):\s*(error|warning):\s*(.+)")
CJC_ARROW_RE = re.compile(r"(?m)^(error|warning): (.+)\n[ \t]*==>[^\r\n]*?([^/\\:\r\n]+\.cj):(\d+):(\d+):")
ANSI_RE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[78])")
CJ_CASE_RE = re.compile(r"(?m)^[ \t]*\[\s*(PASSED|FAILED|ERROR|SKIPPED)\s*\]\s*CASE:\s*([^\s(]+)")
CJ_TIER_NAMES = ("PASS_VERIFIED", "PASS_WEAK_WARNING", "COMPILE_FAIL", "EXEC_MISMATCH", "ENV_OR_CRASH", "COUNT_MISMATCH", "BLOCKED_UNSUPPORTED")


def _parse_cj_cases(output: str) -> dict[str, str]:
    result = {}
    suite = ""
    for line in ANSI_RE.sub("", output).splitlines():
        if match := re.match(r"\s*TCS:\s*([^,]+),\s*time elapsed:", line):
            suite = match[1].strip()
        elif match := CJ_CASE_RE.match(line):
            name = f"{suite}.{match[2]}" if suite else match[2]
            result[name] = match[1].lower()
    return result


def run_java_baseline(
    java_root: Path,
    selected: dict[str, Any],
    task_config: dict[str, Any],
    env_profile: dict[str, Any],
    run_dir: Path,
) -> dict[str, Any]:
    layout = RunLayout(run_dir)
    base_dir = layout.java_baseline_dir
    classes_dir = base_dir / "classes"
    junit_dir = base_dir / "junit"
    classes_dir.mkdir(parents=True, exist_ok=True)
    junit_dir.mkdir(parents=True, exist_ok=True)

    java_home = Path(env_profile["java_home"])
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    junit_jar = Path(env_profile["junit_console_jar"])
    extra_jars = [str(Path(p)) for p in task_config["paths"].get("java_extra_jars", [])]
    env_jars = [str(p) for p in Path(env_profile.get("extra_test_jars_dir", "")).glob("*.jar")] if env_profile.get("extra_test_jars_dir") else []
    cp_entries = [str(junit_jar), *extra_jars, *env_jars]

    release = int(task_config.get("scope", {}).get("java_release", 17))
    main_sources: list[str] = []
    if (java_root / "src" / "main" / "java").is_dir():
        for p in (java_root / "src" / "main" / "java").rglob("*.java"):
            # The JUnit baseline compiles and runs on the classpath. Including
            # the descriptor would put tests in the application's named module.
            if p.name == "module-info.java":
                continue
            main_sources.append(str(p))

    test_rels = selected["selected_test_files"] + selected["test_support_files"]
    test_sources = [str(java_root / rel) for rel in test_rels if (java_root / rel).is_file()]
    all_sources = main_sources + test_sources

    if not all_sources:
        rep = {"status": "skipped", "reason": "no_java_sources", "cases": {}}
        write_json(layout.java_baseline_report, rep)
        return rep

    argfile = base_dir / "sources.txt"
    write_text(argfile, "\n".join(f'"{Path(s).as_posix()}"' for s in all_sources))
    cproc = run_cmd(
        [
            str(javac_bin), "-J-Dfile.encoding=UTF-8", "-encoding", "UTF-8", "--release", str(release),
            "-cp", os.pathsep.join(cp_entries), "-d", str(classes_dir), f"@{argfile}",
        ],
        log_file=layout.java_javac_log,
        timeout=300,
    )
    if cproc.returncode != 0:
        rep = {"status": "compile_failed", "log": str(layout.java_javac_log), "cases": {}}
        write_json(layout.java_baseline_report, rep)
        return rep

    run_cp = [str(classes_dir)]
    for res_rel in ("src/main/resources", "src/test/resources"):
        if (java_root / res_rel).is_dir():
            run_cp.append(str(java_root / res_rel))
    run_cp.extend(cp_entries)

    select_args: list[str] = []
    for rel in selected["selected_test_files"]:
        p = java_root / rel
        if p.is_file():
            m = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", p.read_text(encoding="utf-8", errors="replace"))
            fqcn = f"{m.group(1)}.{p.stem}" if m else p.stem
            select_args += ["--select-class", fqcn]

    jproc = run_cmd(
        [
            str(java_bin), "-Dfile.encoding=UTF-8", "-ea", "-jar", str(junit_jar), "execute",
            "--class-path", os.pathsep.join(run_cp),
            *select_args,
            "--reports-dir", str(junit_dir),
            "--disable-ansi-colors",
        ],
        cwd=base_dir,
        log_file=layout.java_junit_log,
        timeout=300,
    )

    cases: dict[str, dict[str, Any]] = {}
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    for xml_file in junit_dir.glob("*.xml"):
        for tc in ET.parse(xml_file).getroot().iter("testcase"):
            cls = tc.get("classname", "")
            base_m = (tc.get("name", "")).split("(")[0].split("[")[0].strip()
            key = f"{cls}#{base_m}"
            entry = cases.setdefault(key, {"instances": 0, "status": "passed", "failures": []})
            if tc.find("skipped") is not None:
                if entry["instances"] == 0:
                    entry["status"] = "skipped"
                counts["skipped"] += 1
                continue
            entry["instances"] += 1
            fail_node = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
            if fail_node is not None:
                entry["status"] = "failed"
                entry["failures"].append({
                    "type": fail_node.get("type", ""),
                    "message": (fail_node.get("message") or "")[:300],
                })
                counts["failed"] += 1
            else:
                counts["passed"] += 1

    rep = {
        "status": "ok" if jproc.returncode in (0, 1) else "runner_error",
        "exit_code": jproc.returncode,
        "counts": counts,
        "cases": cases,
    }
    write_json(layout.java_baseline_report, rep)
    return rep


def _map_error_to_slot(file_name: str, line_no: int, msg: str, slot_lines_data: dict[str, Any]) -> str | None:
    for sid, loc in slot_lines_data.get("slots", {}).items():
        if Path(loc["file"]).name == file_name and loc["start_line"] <= line_no <= loc["end_line"]:
            return sid
    for imp, sids in slot_lines_data.get("imports", {}).get(file_name, {}).items():
        if imp in msg and sids:
            return sids[0]
    return None


def _collect_business_cj_files(root: Path) -> list[Path]:
    src = root / "src" if (root / "src").is_dir() else root
    return [
        p for p in sorted(src.rglob("*.cj"))
        if not ({"test", "tests"} & {x.lower() for x in p.relative_to(root).parts})
        and not p.name.endswith("_test.cj")
    ]


def _stdx_flags(stdx_dir: Path, sources: list[Path]) -> list[str]:
    if not stdx_dir.is_dir():
        return []
    flags = ["--import-path", str(stdx_dir), "-L", str(stdx_dir)]
    if sys.platform != "win32":
        return flags
    # CJO lookup is sufficient for type checking. The Windows linker also
    # needs the matching native DLL inputs for imported stdx packages.
    libraries = set()
    for source in sources:
        text = source.read_text(encoding="utf-8-sig")
        for name in re.findall(r"(?m)^\s*import\s+(stdx(?:\.\w+)+)", text):
            while name.startswith("stdx."):
                library = f"lib{name}.dll"
                if (stdx_dir / library).is_file():
                    libraries.add(library)
                    break
                name = name.rpartition(".")[0]
    return flags + [f"-l:{library}" for library in sorted(libraries)]


def _build_extra_cangjie_deps(
    extra_deps: list[Path],
    build_dir: Path,
    cjc_bin: Path,
    stdx_dir: Path,
    env: dict[str, str],
) -> list[str]:
    """Precompile local Cangjie dependency packages (e.g. 04-chardet's charset4cj) into static libs."""
    dep_lib_dir = build_dir / "dep_libs"
    dep_lib_dir.mkdir(parents=True, exist_ok=True)
    extra_flags: list[str] = []
    for idx, dep_root in enumerate(extra_deps):
        files = _collect_business_cj_files(dep_root)
        if not files:
            continue
        stage = build_dir / f"dep_stage_{idx}"
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        names = []
        for fi, fp in enumerate(files):
            dst = stage / f"d{fi:03d}_{fp.name}"
            dst.write_bytes(fp.read_bytes())
            names.append(dst.name)
        cmd = [str(cjc_bin), "--output-type=staticlib"]
        if stdx_dir.is_dir():
            cmd += ["--import-path", str(stdx_dir)]
        cmd += [*names, "--output-dir", str(dep_lib_dir)]
        run_cmd(cmd, cwd=stage, env=env, log_file=dep_lib_dir / f"dep_{idx}.log", timeout=180)
    if any(dep_lib_dir.iterdir()):
        extra_flags += ["--import-path", str(dep_lib_dir), "-L", str(dep_lib_dir)]
        for lib_file in sorted(dep_lib_dir.glob("lib*.a")):
            lib_short = lib_file.stem[3:] if lib_file.stem.startswith("lib") else lib_file.stem
            extra_flags += [f"-l{lib_short}"]
    return extra_flags


def compile_and_run_cangjie(
    cangjie_root: Path,
    extra_deps: list[Path],
    env_profile: dict[str, Any],
    run_dir: Path,
    state: StateStore,
) -> dict[str, Any]:
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()
    rt_dir = layout.runtime_build_dir
    build_dir = rt_dir / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    env = build_runtime_env(env_profile)
    cjc_bin = Path(env_profile["cangjie_home"]) / "bin" / ("cjc.exe" if sys.platform == "win32" else "cjc")
    stdx_dir = Path(env_profile["cangjie_stdx_path"]) / "windows_x86_64_cjnative" / "dynamic" / "stdx"

    dep_flags = _build_extra_cangjie_deps(extra_deps, build_dir, cjc_bin, stdx_dir, env) if extra_deps else []
    bus_files = _collect_business_cj_files(cangjie_root)
    test_files = sorted(layout.results_tests.rglob("*.cj")) or sorted((layout.fragment_dir / "test").rglob("*.cj"))
    slot_lines_path = layout.fragment_dir / "slot_lines.json"
    slot_lines_data = read_json(slot_lines_path) if slot_lines_path.is_file() else {"slots": {}, "imports": {}}

    pkg_stage = build_dir / "pkg_src"
    if pkg_stage.exists():
        shutil.rmtree(pkg_stage)
    pkg_stage.mkdir(parents=True)

    staged: list[str] = []
    for idx, bf in enumerate(bus_files):
        dst = pkg_stage / f"bus_{idx:03d}_{bf.name}"
        dst.write_bytes(bf.read_bytes())
        staged.append(dst.name)
    for tf in test_files:
        dst = pkg_stage / tf.name
        dst.write_bytes(tf.read_bytes())
        staged.append(dst.name)

    exe_path = build_dir / ("test_runner.exe" if sys.platform == "win32" else "test_runner")
    exe_path.unlink(missing_ok=True)
    cmd = [str(cjc_bin), "--test"]
    cmd += _stdx_flags(stdx_dir, [*bus_files, *test_files])
    cmd += [*dep_flags, *staged, "-o", str(exe_path)]

    stage_windows_cangjie_runtime(pkg_stage, env_profile)
    cproc = run_cmd(cmd, cwd=pkg_stage, env=env, log_file=layout.cjc_compile_log, timeout=300)
    raw_diag = ANSI_RE.sub("", cproc.stdout + "\n" + cproc.stderr)
    diagnostics: list[dict[str, Any]] = []
    failed_slots: set[str] = set()
    diagnostic_rows = [m.groups() for m in CJC_ERR_RE.finditer(raw_diag)]
    diagnostic_rows.extend(
        (m[3].strip(), m[4], m[5], m[1], m[2]) for m in CJC_ARROW_RE.finditer(raw_diag)
    )
    for fname, ln_s, col_s, sev, msg in diagnostic_rows:
        ln = int(ln_s)
        sid = _map_error_to_slot(Path(fname).name, ln, msg, slot_lines_data) if sev == "error" else None
        if sid:
            failed_slots.add(sid)
        diagnostics.append({
            "file": Path(fname).name,
            "line": ln,
            "column": int(col_s),
            "severity": sev,
            "message": msg.strip(),
            "slot_id": sid,
        })

    compile_rep = {
        "status": "ok" if cproc.returncode == 0 and exe_path.is_file() else "compile_failed",
        "exit_code": cproc.returncode,
        "failed_slots": sorted(failed_slots),
        "diagnostics": diagnostics,
    }
    write_json(layout.compile_report, compile_rep)
    emit_event(run_dir, "compile_done", stage="08_runtime_validation", **compile_rep,
               path=layout.compile_report.relative_to(run_dir).as_posix())
    if compile_rep["status"] != "ok":
        for sid in failed_slots:
            state.update_slot(sid, status="compile_fail")
        return {"compile": compile_rep, "execution": None, "comparison": None}

    stage_windows_cangjie_runtime(build_dir, env_profile)
    rproc = run_cmd([str(exe_path)], cwd=build_dir, env=env, log_file=layout.cangjie_run_log, timeout=300)
    cj_cases = _parse_cj_cases(rproc.stdout + "\n" + rproc.stderr)
    cj_run = {"exit_code": rproc.returncode, "discovered_cases": len(cj_cases), "cases": cj_cases}
    write_json(layout.cangjie_run_report, cj_run)

    java_run_path = layout.java_baseline_report
    java_cases = read_json(java_run_path).get("cases", {}) if java_run_path.is_file() else {}
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    results_dir = layout.fragment_dir / "results"

    comparisons: list[dict[str, Any]] = []
    tier_counts = dict.fromkeys(CJ_TIER_NAMES, 0)
    mismatch_slots: list[str] = []
    weak_slots: list[str] = []

    java_members = read_json(layout.java_skeleton_dir / "members.json")["members"]
    source_roles = {member["id"]: member["role"] for member in java_members}
    compared_java = set()
    for row in mappings:
        sid = row.get("slot_id")
        src_id = row.get("source_member_id") or ""
        if not src_id or not source_roles.get(src_id, "").startswith("test"):
            continue
        cj_name = row.get("target_member", "")
        owner, method = src_id.split("::", 1)[-1].split("(", 1)[0].split("#", 1)
        suite = (row.get("target_class") or Path(row.get("target_file") or "").stem.removesuffix("_test")).rsplit(".", 1)[-1]
        execution_owner = row.get("source_execution_class", owner)
        java_key = f"{execution_owner}#{method}"
        if java_key not in java_cases:
            java_key = f"{owner}#{method}"
        j_info = java_cases.get(java_key)
        if j_info:
            compared_java.add(java_key)
        cj_st = cj_cases.get(f"{suite}.{cj_name}") or cj_cases.get(cj_name)
        res_path = results_dir / f"{sid}.json"
        res_obj = read_json(res_path) if sid and res_path.is_file() else {}

        slot_state = state.data["slots"].get(sid, {})
        blocked_note = (
            (row.get("adaptation") or "").strip() if row["status"] == "blocked" else
            (slot_state.get("note") or "").strip() if slot_state.get("status") == "unsupported" else ""
        )
        if j_info and cj_st is None and blocked_note:
            tier = "BLOCKED_UNSUPPORTED"
        elif not cj_cases and rproc.returncode:
            tier = "ENV_OR_CRASH"
        elif cj_st is None or j_info is None:
            tier = "COUNT_MISMATCH"
        elif cj_st == "passed" and j_info["status"] == "passed":
            if res_obj.get("weak_assertion_flag"):
                tier = "PASS_WEAK_WARNING"
                weak_slots.append(sid)
            else:
                tier = "PASS_VERIFIED"
        else:
            tier = "EXEC_MISMATCH"
            if sid:
                mismatch_slots.append(sid)

        tier_counts[tier] = tier_counts.get(tier, 0) + 1
        if sid and state.data["slots"].get(sid, {}).get("status") not in {"blocked", "unsupported", "deferred", "target_behavior_diff"}:
            state.update_slot(sid, status=tier.lower())
        comparisons.append({
            "slot_id": sid,
            "source_member_id": src_id,
            "cangjie_case": cj_name,
            "cangjie_suite": suite,
            "java_case": java_key,
            "java_instances": j_info["instances"] if j_info else 0,
            "java_status": j_info["status"] if j_info else "not_recorded",
            "cangjie_status": cj_st or "not_found",
            "verdict": tier,
            **({"note": blocked_note or slot_state.get("note", "")}
               if blocked_note or slot_state.get("status") in {"deferred", "blocked"} else {}),
            **({"target_behavior_diff": slot_state["note"]} if slot_state.get("status") == "target_behavior_diff" else {}),
        })

    for missing in sorted(java_cases.keys() - compared_java):
        tier_counts["COUNT_MISMATCH"] += 1
        comparisons.append({
            "java_case": missing, "java_status": java_cases[missing]["status"],
            "cangjie_status": "not_found", "verdict": "COUNT_MISMATCH",
        })
    eligible = len(java_cases) - tier_counts["BLOCKED_UNSUPPORTED"]
    passed = tier_counts["PASS_VERIFIED"] + tier_counts["PASS_WEAK_WARNING"]
    comp_rep = {
        "migratable_pass_rate": {
            "passed_methods": passed, "eligible_methods": eligible,
            "rate": round(passed / eligible, 6) if eligible > 0 else None,
        },
        "tier_counts": tier_counts,
        "mismatch_slots": mismatch_slots,
        "weak_warning_slots": weak_slots,
        "items": comparisons,
    }
    write_json(layout.comparison_report, comp_rep)
    emit_event(run_dir, "verify_done", stage="08_runtime_validation",
               path=layout.comparison_report.relative_to(run_dir).as_posix(),
               tier_counts=comp_rep["tier_counts"], items=comp_rep["items"])
    return {"compile": compile_rep, "execution": cj_run, "comparison": comp_rep}


def run_lightweight_mutation_check(
    cangjie_root: Path,
    extra_deps: list[Path],
    env_profile: dict[str, Any],
    run_dir: Path,
    max_mutants: int = 5,
) -> dict[str, Any]:
    """Inject up to N safe single-point mutations in temporary copies of Cangjie business code to measure fault detection."""
    layout = RunLayout(run_dir)
    rt_dir = layout.runtime_build_dir
    pkg_stage = rt_dir / "build" / "pkg_src"
    if not all((pkg_stage.is_dir(), layout.compile_report.is_file(), layout.cangjie_run_report.is_file())):
        return {"status": "skipped", "reason": "baseline_build_missing"}
    if read_json(layout.compile_report)["status"] != "ok":
        return {"status": "skipped", "reason": "baseline_compile_failed"}
    baseline = read_json(layout.cangjie_run_report)
    passed_cases = {name for name, status in baseline["cases"].items() if status == "passed"}
    if baseline["exit_code"] not in (0, 1) or not passed_cases:
        return {"status": "skipped", "reason": "baseline_has_no_passing_tests"}

    env = build_runtime_env(env_profile)
    cjc_bin = Path(env_profile["cangjie_home"]) / "bin" / ("cjc.exe" if sys.platform == "win32" else "cjc")
    stdx_dir = Path(env_profile["cangjie_stdx_path"]) / "windows_x86_64_cjnative" / "dynamic" / "stdx"
    dep_lib_dir = rt_dir / "build" / "dep_libs"

    bus_copies = sorted(pkg_stage.glob("bus_*.cj"))
    all_names = [p.name for p in sorted(pkg_stage.glob("*.cj"))]
    mutation_ops = [(" == ", " != "), (" != ", " == "), (" + 1", " + 2"), ("true", "false")]

    rewrite_call = re.compile(r"^([ \t]*)(\w+)[ \t]*=[ \t]*\w+\(\2,[^\r\n]+\)[ \t]*;?[ \t]*$")
    candidates: list[tuple[Path, int, str, str]] = []
    for bf in bus_copies:
        lines = bf.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("package ") or stripped.startswith("import "):
                continue
            for old_op, new_op in mutation_ops:
                if old_op in line:
                    candidates.append((bf, idx, old_op, new_op))
                    break
            else:
                if match := rewrite_call.fullmatch(line):
                    candidates.append((bf, idx, line, f"{match[1]}{match[2]} = {match[2]}"))
            if len(candidates) >= max_mutants:
                break
        if len(candidates) >= max_mutants:
            break

    mutants_dir = rt_dir / "mutants"
    killed, survived, invalid, execution_invalid = 0, 0, 0, 0
    records: list[dict[str, Any]] = []

    for m_id, (bf, line_idx, old_op, new_op) in enumerate(candidates[:max_mutants], 1):
        m_work = mutants_dir / f"M{m_id:02d}"
        if m_work.exists():
            shutil.rmtree(m_work)
        shutil.copytree(pkg_stage, m_work)
        target_f = m_work / bf.name
        lines = target_f.read_text(encoding="utf-8", errors="replace").splitlines()
        orig_line = lines[line_idx]
        lines[line_idx] = orig_line.replace(old_op, new_op, 1)
        target_f.write_text("\n".join(lines) + "\n", encoding="utf-8")

        exe = mutants_dir / (f"M{m_id:02d}_runner.exe" if sys.platform == "win32" else f"M{m_id:02d}_runner")
        cmd = [str(cjc_bin), "--test"]
        cmd += _stdx_flags(stdx_dir, sorted(m_work.glob("*.cj")))
        if dep_lib_dir.is_dir() and any(dep_lib_dir.iterdir()):
            cmd += ["--import-path", str(dep_lib_dir), "-L", str(dep_lib_dir)]
            for lf in sorted(dep_lib_dir.glob("lib*.a")):
                cmd += [f"-l{lf.stem[3:] if lf.stem.startswith('lib') else lf.stem}"]
        cmd += [*all_names, "-o", str(exe)]

        cp = run_cmd(cmd, cwd=m_work, env=env, timeout=180,
                     log_file=layout.logs / "mutants" / f"M{m_id:02d}_compile.log")
        if cp.returncode != 0 or not exe.is_file():
            invalid += 1
            status = "compile_invalid"
        else:
            stage_windows_cangjie_runtime(mutants_dir, env_profile)
            rp = run_cmd([str(exe)], cwd=m_work, env=env, timeout=120,
                         log_file=layout.logs / "mutants" / f"M{m_id:02d}_run.log")
            mutant_cases = _parse_cj_cases(rp.stdout + "\n" + rp.stderr)
            detected_by = sorted(name for name in passed_cases if mutant_cases.get(name) in {"failed", "error"})
            if detected_by:
                killed += 1
                status = "killed"
            elif rp.returncode not in (0, 1) or not all(mutant_cases.get(name) == "passed" for name in passed_cases):
                execution_invalid += 1
                status = "execution_invalid"
            else:
                survived += 1
                status = "survived"
        records.append({
            "mutant_id": f"M{m_id:02d}",
            "file": bf.name,
            "line": line_idx + 1,
            "mutation": f"{old_op.strip()} -> {new_op.strip()}",
            "status": status,
            **({"detected_by": detected_by} if status == "killed" else {}),
        })

    valid = killed + survived
    report = {
        "total_mutants": len(records),
        "valid_mutants": valid,
        "killed": killed,
        "survived": survived,
        "compile_invalid": invalid,
        "execution_invalid": execution_invalid,
        "mutation_score": round(killed / valid, 4) if valid else None,
        "baseline_passing_cases": len(passed_cases),
        "mutants": records,
    }
    write_json(layout.mutation_report, report)
    emit_event(run_dir, "mutate_done", stage="08b_mutation",
               path=layout.mutation_report.relative_to(run_dir).as_posix(), **report)
    return report


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="运行验证与轻量变异检出工具")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--with-mutation", action="store_true", help="附加运行轻量变异故障检出测试")
    args = ap.parse_args()
    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    state = StateStore(run_dir, task_cfg["project_id"])
    cj_root = Path(task_cfg["paths"]["cangjie_business"])
    deps = [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]]
    res = compile_and_run_cangjie(cj_root, deps, env_cfg, run_dir, state)
    if args.with_mutation and res["compile"]["status"] == "ok":
        res["mutation"] = run_lightweight_mutation_check(cj_root, deps, env_cfg, run_dir)
    print(json.dumps({
        "compile": res["compile"]["status"],
        "tiers": (res.get("comparison") or {}).get("tier_counts"),
        "mutation_score": (res.get("mutation") or {}).get("mutation_score"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
