"""Thin read-only CLI adapters from orchestrator to standalone tools under `tools/`."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
from typing import Any

from common import (
    RunLayout,
    build_runtime_env,
    read_json,
    run_cmd,
    write_json,
)


def run_skeleton_extractor(
    java_root: Path,
    selected: dict[str, Any],
    env_profile: dict[str, Any],
    run_dir: Path,
) -> Path:
    """Invoke `tools/java-skeleton-extractor/src/JavaTestSkeletonExtractor.java` with incremental javac cache."""
    extractor_src = Path(env_profile["java_skeleton_extractor_java"])
    java_home = Path(env_profile["java_home"])
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")

    layout = RunLayout(run_dir)
    cache_classes = layout.tool_cache_dir / "extractor_classes"
    cache_classes.mkdir(parents=True, exist_ok=True)
    main_cls = cache_classes / "JavaTestSkeletonExtractor.class"
    if not main_cls.is_file() or main_cls.stat().st_mtime < extractor_src.stat().st_mtime:
        proc = run_cmd(
            [str(javac_bin), "-encoding", "UTF-8", "--add-modules", "jdk.compiler", "-d", str(cache_classes), str(extractor_src)],
            log_file=layout.logs / "extractor_javac.log",
        )
        if proc.returncode != 0:
            raise RuntimeError(f"JavaTestSkeletonExtractor 编译失败: {proc.stderr}")

    stage_in = layout.tool_cache_dir / "staged_java_input"
    if stage_in.exists():
        shutil.rmtree(stage_in)
    for rel in selected["selected_test_files"] + selected["test_support_files"]:
        src = java_root / rel
        if src.is_file():
            dst = stage_in / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    out_dir = layout.java_skeleton_dir
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proc = run_cmd(
        [
            str(java_bin), "-Dfile.encoding=UTF-8", "--add-modules", "jdk.compiler",
            "-cp", str(cache_classes), "JavaTestSkeletonExtractor",
            "--input", str(stage_in), "--output", str(out_dir),
        ],
        log_file=layout.java_skeleton_log,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Java 骨架提取失败，详见 {layout.java_skeleton_log}")

    members_path = out_dir / "members.json"
    data = read_json(members_path)
    data["input_root"] = str(java_root.resolve())
    write_json(members_path, data)
    return members_path


def run_context_tool(
    java_root: Path,
    selected: dict[str, Any],
    members_json: Path,
    env_profile: dict[str, Any],
    run_dir: Path,
) -> Path:
    """Invoke `tools/context-tool/context_tool.py` (`build` + per-selected-class `suite`)."""
    ctx_py = Path(env_profile["context_tool_v2_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    java_home = Path(env_profile["java_home"])
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    env = build_runtime_env(env_profile)

    layout = RunLayout(run_dir)
    ctx_root = layout.context_dir
    index_dir = ctx_root / "index"
    if index_dir.exists():
        shutil.rmtree(index_dir)

    cmd = [
        str(py_bin), str(ctx_py), "build",
        "--project", str(java_root),
        "--output", str(index_dir),
        "--java", str(java_bin),
        "--javac", str(javac_bin),
        "--java-members", str(members_json),
    ]
    for rel in selected["selected_test_files"] + selected["test_support_files"]:
        cmd += ["--test-scope", rel]

    build_log = layout.logs / "context_build.log"
    proc = run_cmd(cmd, env=env, log_file=build_log, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"context_tool v2 建索引失败，详见 {build_log}")

    members_data = read_json(members_json)
    selected_set = set(selected["selected_test_files"])
    file_map = {f["original_file"]: f["source_file"] for f in members_data.get("files", [])}
    suites_dir = ctx_root / "suites"
    index_schema = index_dir / "project_schema.json"
    for cls in members_data.get("classes", []):
        orig = cls.get("source_location", {}).get("file", "")
        if file_map.get(orig) in selected_set and "$" not in cls["qualified_name"]:
            qname = cls["qualified_name"]
            short = qname.rsplit(".", 1)[-1]
            out_suite = suites_dir / short
            if out_suite.exists():
                shutil.rmtree(out_suite)
            log = layout.logs / f"context_suite_{short}.log"
            suite = run_cmd(
                [str(py_bin), str(ctx_py), "suite", "--index", str(index_schema),
                 "--target", qname, "--output", str(out_suite)],
                env=env,
                log_file=log,
                timeout=180,
            )
            if suite.returncode:
                raise RuntimeError(f"context_tool 未生成 {qname} 上下文，详见 {log}")
    return ctx_root


def query_context_symbols(
    index_dir: Path, queries: list[str], env_profile: dict[str, Any]
) -> list[dict[str, Any]]:
    """Query `tools/context-tool/context_tool.py` (`search` + `read`) for `need_context` symbols."""
    index_schema = index_dir / "project_schema.json" if index_dir.is_dir() else index_dir
    ctx_py = Path(env_profile["context_tool_v2_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    env = build_runtime_env(env_profile)
    results: list[dict[str, Any]] = []
    for query in queries[:5]:
        short_name = query.split(".")[-1].split("#")[-1].split("(", 1)[0]
        proc = run_cmd(
            [str(py_bin), str(ctx_py), "search", "--index", str(index_schema), "--name", short_name, "--limit", "5"],
            env=env,
            timeout=60,
        )
        if proc.returncode != 0:
            continue
        try:
            found = json.loads(proc.stdout)
        except ValueError:
            continue
        hits = found.get("records") or found.get("items") or found.get("results") or []
        for hit in hits[:2]:
            hit_id = hit.get("key") or hit.get("id")
            if not hit_id:
                continue
            rproc = run_cmd(
                [str(py_bin), str(ctx_py), "read", "--index", str(index_schema), "--id", str(hit_id), "--max-chars", "4000"],
                env=env,
                timeout=60,
            )
            if rproc.returncode == 0:
                results.append({"query": query, "id": hit_id, "detail": rproc.stdout.strip()[:4000]})
    return results


def run_skeleton_checker(
    run_dir: Path, cangjie_root: Path, env_profile: dict[str, Any]
) -> dict[str, Any]:
    """Invoke `tools/skeleton-checker/check_skeleton.py` using `<RUN_DIR>/work` as `--run` root."""
    layout = RunLayout(run_dir)
    checker_py = Path(env_profile["check_skeleton_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    target_src = cangjie_root / "src" if (cangjie_root / "src").is_dir() else cangjie_root
    report_path = layout.cangjie_skeleton_dir / "skeleton_check.json"
    proc = run_cmd(
        [str(py_bin), str(checker_py), "--run", str(layout.work), "--target-source", str(target_src), "--report", str(report_path)],
        log_file=layout.logs / "check_skeleton.log",
        timeout=60,
    )
    report = read_json(report_path) if report_path.is_file() else {"status": "failed", "errors": [proc.stderr]}
    report["exit_code"] = proc.returncode
    return report
