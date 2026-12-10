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

from common import RunLayout, StateStore, build_runtime_env, load_task_and_env, read_json, run_cmd, write_json, write_text

CJC_ERR_RE = re.compile(r"([A-Za-z0-9_.-]+\.cj):(\d+):(\d+):\s*(error|warning):\s*(.+)")
CJ_CASE_RE = re.compile(r"\[\s*(PASSED|FAILED|ERROR|SKIPPED)\s*\]\s*CASE:\s*([A-Za-z0-9_]+)")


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
            if release < 9 and p.name == "module-info.java":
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
            str(javac_bin), "-encoding", "UTF-8", "--release", str(release),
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
            str(java_bin), "-jar", str(junit_jar), "execute",
            "--class-path", os.pathsep.join(run_cp),
            *select_args,
            "--reports-dir", str(junit_dir),
            "--disable-ansi-colors",
        ],
        cwd=java_root,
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
    cmd = [str(cjc_bin), "--test"]
    if stdx_dir.is_dir():
        cmd += ["--import-path", str(stdx_dir), "-L", str(stdx_dir)]
    cmd += [*dep_flags, *staged, "-o", str(exe_path)]

    cproc = run_cmd(cmd, cwd=pkg_stage, env=env, log_file=layout.cjc_compile_log, timeout=300)
    raw_diag = cproc.stdout + "\n" + cproc.stderr
    diagnostics: list[dict[str, Any]] = []
    failed_slots: set[str] = set()
    for m in CJC_ERR_RE.finditer(raw_diag):
        fname, ln_s, col_s, sev, msg = m.groups()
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
    if compile_rep["status"] != "ok":
        for sid in failed_slots:
            state.update_slot(sid, status="compile_fail")
        return {"compile": compile_rep, "execution": None, "comparison": None}

    rproc = run_cmd([str(exe_path)], cwd=build_dir, env=env, log_file=layout.cangjie_run_log, timeout=300)
    cj_cases = {name: st.lower() for st, name in CJ_CASE_RE.findall(rproc.stdout + "\n" + rproc.stderr)}
    cj_run = {"exit_code": rproc.returncode, "discovered_cases": len(cj_cases), "cases": cj_cases}
    write_json(layout.cangjie_run_report, cj_run)

    java_run_path = layout.java_baseline_report
    java_cases = read_json(java_run_path).get("cases", {}) if java_run_path.is_file() else {}
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    results_dir = layout.fragment_dir / "results"

    comparisons: list[dict[str, Any]] = []
    tier_counts: dict[str, int] = {}
    mismatch_slots: list[str] = []
    weak_slots: list[str] = []

    for row in mappings:
        sid = row.get("slot_id")
        if not sid or row.get("fill_slot") != "body" or not (results_dir / f"{sid}.json").is_file():
            continue
        res_obj = read_json(results_dir / f"{sid}.json")
        cj_name = row.get("target_member", "")
        src_id = row.get("source_member_id", "")
        java_key = src_id.split("::", 1)[-1].split("(", 1)[0] if "::" in src_id else ""
        j_info = java_cases.get(java_key)
        cj_st = cj_cases.get(cj_name)

        if rproc.returncode not in (0, 1) and not cj_cases:
            tier = "ENV_OR_CRASH"
        elif cj_st is None:
            tier = "COUNT_MISMATCH"
        elif cj_st == "passed" and (not j_info or j_info["status"] == "passed"):
            if res_obj.get("weak_assertion_flag"):
                tier = "PASS_WEAK_WARNING"
                weak_slots.append(sid)
            else:
                tier = "PASS_VERIFIED"
        else:
            tier = "EXEC_MISMATCH"
            mismatch_slots.append(sid)

        tier_counts[tier] = tier_counts.get(tier, 0) + 1
        state.update_slot(sid, status=tier.lower())
        comparisons.append({
            "slot_id": sid,
            "source_member_id": src_id,
            "cangjie_case": cj_name,
            "java_status": j_info["status"] if j_info else "not_recorded",
            "cangjie_status": cj_st or "not_found",
            "verdict": tier,
        })

    comp_rep = {
        "tier_counts": tier_counts,
        "mismatch_slots": mismatch_slots,
        "weak_warning_slots": weak_slots,
        "items": comparisons,
    }
    write_json(layout.comparison_report, comp_rep)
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
    if not pkg_stage.is_dir():
        return {"status": "skipped", "reason": "baseline_build_missing"}

    env = build_runtime_env(env_profile)
    cjc_bin = Path(env_profile["cangjie_home"]) / "bin" / ("cjc.exe" if sys.platform == "win32" else "cjc")
    stdx_dir = Path(env_profile["cangjie_stdx_path"]) / "windows_x86_64_cjnative" / "dynamic" / "stdx"
    dep_lib_dir = rt_dir / "build" / "dep_libs"

    bus_copies = sorted(pkg_stage.glob("bus_*.cj"))
    all_names = [p.name for p in sorted(pkg_stage.glob("*.cj"))]
    mutation_ops = [(" == ", " != "), (" != ", " == "), (" + 1", " + 2"), ("true", "false")]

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
            if len(candidates) >= max_mutants:
                break
        if len(candidates) >= max_mutants:
            break

    mutants_dir = rt_dir / "mutants"
    killed, survived, invalid = 0, 0, 0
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

        exe = m_work / ("mut_runner.exe" if sys.platform == "win32" else "mut_runner")
        cmd = [str(cjc_bin), "--test"]
        if stdx_dir.is_dir():
            cmd += ["--import-path", str(stdx_dir), "-L", str(stdx_dir)]
        if dep_lib_dir.is_dir() and any(dep_lib_dir.iterdir()):
            cmd += ["--import-path", str(dep_lib_dir), "-L", str(dep_lib_dir)]
            for lf in sorted(dep_lib_dir.glob("lib*.a")):
                cmd += [f"-l{lf.stem[3:] if lf.stem.startswith('lib') else lf.stem}"]
        cmd += [*all_names, "-o", str(exe)]

        cp = run_cmd(cmd, cwd=m_work, env=env, timeout=180)
        if cp.returncode != 0 or not exe.is_file():
            invalid += 1
            status = "compile_invalid"
        else:
            rp = run_cmd([str(exe)], cwd=m_work, env=env, timeout=120)
            if rp.returncode != 0 or "[ FAILED ]" in rp.stdout or "[ ERROR ]" in rp.stdout:
                killed += 1
                status = "killed"
            else:
                survived += 1
                status = "survived"
        records.append({
            "mutant_id": f"M{m_id:02d}",
            "file": bf.name,
            "line": line_idx + 1,
            "mutation": f"{old_op.strip()} -> {new_op.strip()}",
            "status": status,
        })

    valid = killed + survived
    report = {
        "total_mutants": len(records),
        "valid_mutants": valid,
        "killed": killed,
        "survived": survived,
        "compile_invalid": invalid,
        "mutation_score": round(killed / valid, 4) if valid else None,
        "mutants": records,
    }
    write_json(layout.mutation_report, report)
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
