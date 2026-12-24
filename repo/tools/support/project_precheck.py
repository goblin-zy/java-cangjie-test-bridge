"""项目级预检查：在首次模型调用之前验证路径、可写性、依赖与双端预编译。"""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[2] / "orchestrator"
if str(_ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(_ORCH_DIR))

from common import ensure_ascii_path, ensure_repo_import_paths, java_classpath

ensure_repo_import_paths()

from java_test_build import build_java_tests
from runtime_verifier import _collect_business_cj_files, precompile_cangjie_business
from test_scope import discover_tests


def _entry(
    name: str,
    status: str,
    *,
    path: str | Path | None = None,
    reason: str = "",
    suggestion: str = "",
    log: str | Path | None = None,
    blocking: bool = True,
) -> dict[str, Any]:
    return {
        "name": name,
        "status": status,
        "blocking": blocking,
        "path": str(path) if path is not None else None,
        "reason": reason,
        "suggestion": suggestion,
        "log": str(log) if log is not None else None,
    }


def _nearest_existing_parent(target: Path) -> Path | None:
    current = target.resolve()
    while not current.exists():
        parent = current.parent
        if parent == current:
            return None
        current = parent
    return current if current.is_dir() else current.parent


def _probe_writable(target: Path) -> tuple[bool, Path | None, str]:
    probe_dir = _nearest_existing_parent(target)
    if probe_dir is None:
        return False, target, "目标父目录不存在，无法检查写入权限"
    try:
        with tempfile.NamedTemporaryFile(dir=probe_dir, prefix=".sa_write_probe_", delete=True) as probe:
            probe.write(b"ok")
            probe.flush()
        return True, probe_dir, ""
    except OSError as exc:
        return False, probe_dir, str(exc)


def _first_log_error(log_file: Path) -> str:
    if not log_file.is_file():
        return ""
    text = log_file.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if "error:" in line.lower() or "错误:" in line:
            return line.strip()[:300]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0][:300] if lines else ""


def run_project_precheck(
    task_cfg: dict[str, Any],
    env_cfg: dict[str, Any],
    *,
    work_dir: Path | None = None,
    check_writable_dir: Path | None = None,
) -> dict[str, Any]:
    """在独立临时区或指定工作区完成项目预检查，零模型请求，不修改输入工程。"""
    project_id = str(task_cfg.get("project_id") or "unknown")
    paths = task_cfg.get("paths") or {}
    java_root = Path(paths.get("java_project") or "")
    cj_root = Path(paths.get("cangjie_business") or "")
    run_dir_raw = paths.get("run_dir")
    extra_deps = [Path(p) for p in paths.get("cangjie_extra_deps", [])]

    checks: list[dict[str, Any]] = []
    selected: dict[str, Any] | None = None
    temp_holder: tempfile.TemporaryDirectory[str] | None = None

    def skipped(name: str, dep_reason: str = "前置阻塞项未通过，未执行") -> None:
        checks.append(_entry(name, "skipped", reason=dep_reason))

    # 1. 路径存在性与纯 ASCII 要求（cjc/cjpm 约束）
    path_errors: list[tuple[Path, str, str]] = []
    if not java_root.is_dir():
        path_errors.append((java_root, "Java 工程目录不存在", "请检查 benchmarks/<项目>/java 或配置中的 paths.java_project"))
    if not cj_root.is_dir():
        path_errors.append((cj_root, "仓颉业务目录不存在", "请检查 benchmarks/<项目>/cangjie 或配置中的 paths.cangjie_business"))
    for label, candidate in (("paths.cangjie_business", cj_root), ("paths.run_dir", Path(run_dir_raw) if run_dir_raw else None)):
        if candidate is None:
            continue
        try:
            ensure_ascii_path(candidate, label)
        except ValueError as exc:
            path_errors.append((candidate, str(exc), "请将仓库或运行目录放到纯英文 ASCII 短路径下"))
    if path_errors:
        bad_path, reason, suggestion = path_errors[0]
        checks.append(_entry("paths", "failed", path=bad_path, reason=reason, suggestion=suggestion))
        paths_ok = False
    else:
        checks.append(_entry("paths", "passed", path=java_root, reason="Java 与仓颉输入目录均存在且路径合法"))
        paths_ok = True

    # 2. 目标可写性（只用瞬时探针文件，不占用正式轮次）
    writable_target = check_writable_dir or work_dir or (Path(run_dir_raw).parent if run_dir_raw else Path.cwd())
    can_write, probed_dir, write_err = _probe_writable(writable_target)
    if can_write:
        checks.append(_entry("writable", "passed", path=probed_dir, reason="输出父目录可写"))
    else:
        checks.append(_entry(
            "writable", "failed", path=probed_dir,
            reason=f"目录不可写：{write_err}",
            suggestion="请检查目录权限或更换可写的输出路径",
        ))

    # 3. 业务与测试源文件检查（隔离仓颉参考测试）
    java_sources_ok = False
    cj_sources_ok = False
    if not paths_ok:
        skipped("sources")
    else:
        java_files = list(java_root.rglob("*.java"))
        cj_files = _collect_business_cj_files(cj_root)
        if not java_files:
            checks.append(_entry(
                "sources", "failed", path=java_root,
                reason="Java 目录下未发现任何 .java 源文件",
                suggestion="请确认基准工程已正确检出并包含 src/ 源码",
            ))
        elif not cj_files:
            checks.append(_entry(
                "sources", "failed", path=cj_root,
                reason="仓颉业务目录下未发现可用的非测试 .cj 业务源文件",
                suggestion="请确认仓颉业务目录包含业务 .cj 文件（测试文件会被隔离）",
            ))
        else:
            java_sources_ok = True
            cj_sources_ok = True
            checks.append(_entry(
                "sources", "passed", path=java_root,
                reason=f"检测到 {len(java_files)} 个 Java 源文件与 {len(cj_files)} 个仓颉业务源文件",
            ))

    # 4. 测试范围发现
    scope_ok = False
    if not (paths_ok and java_sources_ok):
        skipped("test_scope")
    else:
        try:
            selected = discover_tests(java_root, task_cfg.get("scope", {}))
            if not selected.get("selected_test_files"):
                checks.append(_entry(
                    "test_scope", "failed", path=java_root,
                    reason="未发现符合条件的 Java 测试文件",
                    suggestion="请核对 scope.test_files 与 scope.exclude 规则",
                ))
            else:
                scope_ok = True
                counts = selected["counts"]
                checks.append(_entry(
                    "test_scope", "passed", path=java_root,
                    reason=f"选中 {counts['selected_tests']} 个测试文件与 {counts['support_files']} 个支持文件",
                ))
        except (OSError, ValueError, RuntimeError) as exc:
            checks.append(_entry(
                "test_scope", "failed", path=java_root,
                reason=f"测试范围解析失败：{exc}",
                suggestion="请检查 scope.test_files / test_support_files 路径配置",
            ))

    # 5. Java JAR 依赖（与编译/分析共用 common.java_classpath；仅在开启 on_demand 覆盖率时强校验 JaCoCo JAR）
    jars_ok = False
    if not paths_ok:
        skipped("java_jars")
    else:
        try:
            cp = java_classpath(task_cfg, env_cfg)
            coverage_mode = (task_cfg.get("policy") or {}).get("coverage_mode", "off")
            if coverage_mode == "on_demand":
                for cov_key in ("jacoco_agent_jar", "jacoco_cli_jar"):
                    raw_cov = env_cfg.get(cov_key)
                    if not raw_cov or not Path(raw_cov).is_file():
                        raise FileNotFoundError(f"覆盖率依赖不存在 {cov_key}={raw_cov}")
            jars_ok = True
            checks.append(_entry("java_jars", "passed", reason=f"已核对 {len(cp)} 项 Java 依赖 JAR"))
        except (FileNotFoundError, KeyError, ValueError) as exc:
            missing_jar = str(exc).split(" ", 1)[-1] if "不存在 " in str(exc) else None
            checks.append(_entry(
                "java_jars", "failed", path=missing_jar,
                reason=str(exc),
                suggestion="请补充缺失的 JAR 到 env/jars 或核对 paths.java_extra_jars（若未启用动态覆盖率可将 policy.coverage_mode 设为 off）",
            ))

    # 6. 仓颉额外依赖目录（如 04-chardet 的 charset4cj）
    cj_deps_ok = False
    if not paths_ok:
        skipped("cangjie_deps")
    else:
        dep_issue = None
        for dep in extra_deps:
            if not dep.is_dir():
                dep_issue = (
                    dep,
                    f"仓颉额外依赖目录不存在：{dep}",
                    "请确认并补充对应版本的仓颉依赖源码目录，勿直接删除配置绕过检查",
                )
                break
            if not _collect_business_cj_files(dep):
                dep_issue = (
                    dep,
                    f"仓颉额外依赖目录中无可用 .cj 源码：{dep}",
                    "请检查依赖目录布局是否完整",
                )
                break
        if dep_issue:
            checks.append(_entry("cangjie_deps", "failed", path=dep_issue[0], reason=dep_issue[1], suggestion=dep_issue[2]))
        else:
            cj_deps_ok = True
            checks.append(_entry(
                "cangjie_deps", "passed",
                reason=f"已核对 {len(extra_deps)} 项仓颉额外依赖" if extra_deps else "无额外仓颉依赖",
            ))

    # 7 & 8. 独立工作区预编译 Java 业务/选中测试与仓颉业务（前置全部阻塞项通过才执行）
    has_blocker = any(item["status"] == "failed" and item["blocking"] for item in checks)
    if has_blocker:
        skipped("java_precompile")
        skipped("cangjie_precompile")
    else:
        if work_dir is None:
            temp_holder = tempfile.TemporaryDirectory(prefix=f"sa-precheck-{project_id}-")
            effective_work = Path(temp_holder.name).resolve()
        else:
            effective_work = work_dir.resolve()
            effective_work.mkdir(parents=True, exist_ok=True)
        try:
            java_build = effective_work / "java"
            java_log = effective_work / "java_precompile.log"
            _, java_err = build_java_tests(java_root, selected, task_cfg, env_cfg, java_build, java_log)
            if java_err:
                detail = _first_log_error(java_log) or java_err.get("reason") or java_err.get("status", "compile_failed")
                checks.append(_entry(
                    "java_precompile", "failed", path=java_root,
                    reason=f"Java 业务及选中测试预编译失败：{detail}",
                    suggestion="请先修复损坏的 Java 源码、调整 scope.java_release 或补充缺失 JAR",
                    log=java_log if work_dir is not None else None,
                ))
                skipped("cangjie_precompile")
            else:
                checks.append(_entry(
                    "java_precompile", "passed", path=java_root,
                    reason="Java 业务与选中测试预编译通过",
                    log=java_log if work_dir is not None else None,
                ))
                cj_build = effective_work / "cangjie"
                cj_log = effective_work / "cangjie_precompile.log"
                cj_res = precompile_cangjie_business(cj_root, extra_deps, env_cfg, cj_build, cj_log)
                if cj_res["status"] != "passed":
                    checks.append(_entry(
                        "cangjie_precompile", "failed", path=cj_root,
                        reason=f"仓颉业务预编译失败：{cj_res.get('reason', '')}",
                        suggestion="请检查仓颉业务源码、SDK/stdx 版本及 cangjie_extra_deps",
                        log=cj_res.get("log") if work_dir is not None else None,
                    ))
                else:
                    checks.append(_entry(
                        "cangjie_precompile", "passed", path=cj_root,
                        reason=f"仓颉业务预编译通过（{cj_res.get('files', 0)} 个业务文件，已隔离参考测试）",
                        log=cj_log if work_dir is not None else None,
                    ))
        finally:
            if temp_holder is not None:
                temp_holder.cleanup()

    failed_names = [item["name"] for item in checks if item["status"] == "failed"]
    return {
        "status": "passed" if not failed_names else "failed",
        "project_id": project_id,
        "failed_checks": failed_names,
        "checks": checks,
        "selected": selected["counts"] if selected else None,
    }
