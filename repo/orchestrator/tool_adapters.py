"""统一业务工具入口，保留函数调用和命令行调用两种形式。"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
from typing import Any

from common import (
    RunLayout, ensure_repo_import_paths,
    build_runtime_env,
    read_json,
    run_cmd,
    write_json,
)


ensure_repo_import_paths()

# 直接复用函数入口，命令行工具在下方封装参数和退出码。
from skeleton_translator import build_skeleton_packets, apply_skeleton_responses, render_plain_test_parts
from batch_slicer import assemble_cangjie_tests
from fragment_workflow import translate_fragments
from feedback_retranslator import (
    apply_fix_responses,
    build_fix_packets,
    diagnose_verification_failure,
    recover_slots_from_raw_responses,
)
from runtime_verifier import compile_and_run_cangjie, run_java_baseline, run_lightweight_mutation_check
from test_scope import discover_junit_instances, discover_tests
from project_precheck import run_project_precheck
from project_workflow import generate_project
from context_workflow import match_symbols, summarize_context


def call(tool, *args, **kwargs):
    try:
        return tool(*args, **kwargs)
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(f"{tool.__name__} 执行失败，{exc}") from exc


def run_skeleton_extractor(
    java_root: Path,
    selected: dict[str, Any],
    env_profile: dict[str, Any],
    run_dir: Path,
) -> Path:
    """Invoke `tools/translation/java-skeleton-extractor/src/JavaTestSkeletonExtractor.java` with incremental javac cache."""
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
    members_ready: Path | None = None,
    *, classpath: list[str],
    scope: dict[str, Any] | None = None,
) -> Path:
    """Invoke `tools/translation/context-tool/context_tool.py` (`build` + per-selected-class `suite`)."""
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
        *(["--members-ready", str(members_ready)] if members_ready else []),
    ]
    # 仅在显式配置了非空目录时透传给 context_tool，未配置项目保持原命令零变化。
    if scope:
        for rel in scope.get("java_main_dirs") or []:
            if rel:
                cmd += ["--business-root", Path(rel).as_posix()]
        for rel in scope.get("java_test_dirs") or []:
            if rel:
                cmd += ["--test-root", Path(rel).as_posix()]
    for rel in selected["selected_test_files"] + selected["test_support_files"]:
        cmd += ["--test-scope", rel]

    for jar in classpath:
        cmd.extend(["--classpath", jar])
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


def enrich_context_with_coverage(selected, task_config, env_profile, run_dir):
    """Add coverage evidence to the context output when enabled (lazy-import when disabled)."""
    mode = task_config.get("policy", {}).get("coverage_mode", "off")
    if mode != "on_demand":
        context_dir = RunLayout(run_dir).context_dir
        (context_dir / "coverage_index.json").unlink(missing_ok=True)
        (context_dir / "coverage.jsonl").unlink(missing_ok=True)
        return {"requested": 0, "collected": 0, "reason": "disabled"}
    # 仅在显式开启按需覆盖率时延迟导入 dynamic_coverage，关闭态零额外导入与依赖耦合。
    from dynamic_coverage import collect_on_demand_coverage, find_unresolved_selectors

    report = collect_on_demand_coverage(find_unresolved_selectors(run_dir), selected,
                                        task_config, env_profile, run_dir)
    return {key: report[key] for key in ("requested", "collected", "reason") if key in report}


def query_context_symbols(
    index_dir: Path, queries: list[str], env_profile: dict[str, Any]
) -> list[dict[str, Any]]:
    """调用原工具搜索全部同名候选，按所属类及重载签名消歧后再取正文。"""
    index = index_dir / "project_schema.json" if index_dir.is_dir() else index_dir
    command = [str(env_profile.get("python_bin") or sys.executable), str(env_profile["context_tool_v2_py"])]
    env = build_runtime_env(env_profile)

    def query_tool(action, *args):
        proc = run_cmd([*command, action, "--index", str(index), *args], env=env, timeout=60)
        if proc.returncode:
            raise RuntimeError(f"上下文 {action} 失败：{(proc.stderr or proc.stdout)[-500:]}")
        return json.loads(proc.stdout)

    results = []
    for query in queries:
        name = query.partition("(")[0].strip().replace("#", ".").split(".")[-1]
        if not name:
            continue
        rows, offset = [], 0
        while offset is not None:
            page = query_tool("search", "--name", name, "--limit", "500", "--offset", str(offset))
            rows.extend(page["records"])
            offset = page["next_offset"]
        hits = match_symbols(query, rows)
        if not hits:
            continue
        if len(hits) > 1:
            # 同名或重载未消歧，返回完整候选名，允许下一轮精确补查。
            detail = "存在多个候选，请指定完整签名：" + "、".join(h["id"] for h in hits)
            results.append(dict(query=query, id=query, detail=detail))
            continue
        hit = hits[0]
        data = query_tool("read", "--id", hit["key"])
        if data.get("content"):
            results.append(dict(query=query, id=hit["id"], detail=data["content"]))
        else:
            results.append(dict(query=query, id=hit["id"], detail=f"未取得正文：{data['status']}"))
    return results


def run_skeleton_checker(
    run_dir: Path, cangjie_root: Path, env_profile: dict[str, Any]
) -> dict[str, Any]:
    """Invoke `tools/translation/skeleton-checker/check_skeleton.py` using `<RUN_DIR>/work` as `--run` root."""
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


PM_ROOT = Path(__file__).resolve().parents[1] / "tools/translation/project-materials/src"


def run_pmtool(env, directory, operation, *args):
    command = [env.get("python_bin") or sys.executable, str(PM_ROOT / "pmtool.py"),
               operation, *map(str, args)]
    log = directory / (operation + ".log")
    result = run_cmd(command, env=build_runtime_env(env), cwd=PM_ROOT, log_file=log, timeout=1800)
    if result.returncode:
        raise RuntimeError(f"pmtool {operation} failed ({log}): {(result.stderr or result.stdout)[-1200:]}")
    return result.stdout




def static_review(inputs, env, folder):
    """当前 verify_tool.py 需要分侧会话，不能直接当成一键验证器。"""
    folder.mkdir(parents=True, exist_ok=True)
    request = folder / "request.json"
    write_json(request, {key: str(path) for key, path in inputs.items()})
    driver = env.get("static_driver_py")
    if not driver:
        return {"status": "unavailable", "reason": "仓颉上下文及静态验证驱动未接入", "issues": []}
    output = folder / "response.json"
    proc = run_cmd([env.get("python_bin") or sys.executable, driver, str(request), str(output)],
                   env=build_runtime_env(env), log_file=folder / "driver.log", timeout=1800)
    if proc.returncode or not output.is_file():
        raise RuntimeError(f"静态验证失败，详见 {folder}")
    result = read_json(output)
    if not isinstance(result, dict) or result.get("status") not in {"passed", "failed", "incomplete"}:
        raise ValueError("静态验证状态无效")
    issues = result.get("issues", [])
    if not isinstance(issues, list) or not all(isinstance(item, dict) and isinstance(item.get("message"), str)
                                               and isinstance(item.get("slot_id", ""), str) for item in issues):
        raise ValueError("静态验证问题清单无效")
    return result
