"""新版 SA 统一薄入口：仅做参数解析、交互菜单、调用 02/03/04 与转发退出码。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent
ORCHESTRATOR_DIR = ROOT / "repo" / "orchestrator"
if str(ORCHESTRATOR_DIR) not in sys.path:
    sys.path.insert(0, str(ORCHESTRATOR_DIR))

from common import (  # noqa: E402
    RunLayout,
    StateStore,
    discover_benchmark_projects,
    list_numbered_runs,
    read_json,
    resolve_project_id,
    resolve_task_config,
    write_results_summary,
)
from communication import Handoff  # noqa: E402
from orchestrator import _safe_write_summary, execute, prepare_command_context, tools  # noqa: E402

MODEL_STAGES = {"run", "prepare", "skeleton", "translate", "verify"}
STAGE_COMMANDS = ("discover", "prepare", "skeleton", "translate", "assemble", "verify", "mutate", "run")


def _check_shared_env(env_cfg: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for key in ("python_bin", "java_home", "cangjie_home", "cangjie_stdx_path", "cj_ast_dump", "junit_console_jar"):
        raw = env_cfg.get(key)
        if not raw or not Path(raw).exists():
            missing.append(f"{key} ({raw})")
    return missing


def _summarize_override(override_file: str | None) -> str:
    if not override_file:
        return "默认"
    try:
        data = read_json(Path(override_file))
    except (OSError, ValueError):
        return Path(override_file).name
    notes: list[str] = []
    scope = data.get("scope") or {}
    if "java_release" in scope:
        notes.append(f"Java {scope['java_release']}")
    if scope.get("exclude_add"):
        notes.append(f"额外排除 {len(scope['exclude_add'])} 项")
    paths = data.get("paths") or {}
    if paths.get("cangjie_extra_deps"):
        notes.append(f"额外仓颉依赖 {len(paths['cangjie_extra_deps'])} 项")
    if paths.get("java_extra_jars"):
        notes.append(f"额外 JAR {len(paths['java_extra_jars'])} 项")
    policy = data.get("policy") or {}
    if "coverage_workers" in policy:
        notes.append(f"coverage_workers={policy['coverage_workers']}")
    return "，".join(notes) if notes else Path(override_file).name


def _print_pre_run_notice(action: str, task: dict[str, Any]) -> None:
    paths = task.get("paths") or {}
    codex = task.get("codex") or {}
    print(f"=== 即将执行：{action} ({task.get('project_id')}) ===")
    print(f"  Java 工程  : {paths.get('java_project')}")
    print(f"  仓颉业务   : {paths.get('cangjie_business')}")
    print(f"  运行模式   : {codex.get('mode', 'cli')} | 修复轮次上限={codex.get('max_fix_rounds', 2)}")
    print(
        f"  模型配置   : 约定={codex.get('draft_model')} | 骨架={codex.get('skeleton_model')} "
        f"| 片段={codex.get('translation_model')} | 修复={codex.get('fix_model')}"
    )
    if action in MODEL_STAGES and codex.get("mode", "cli") == "cli":
        print("  [费用提示] 本阶段会向模型发送所选源码与材料并消耗账户额度，请确认 5 小时剩余额度充足（建议保留 ≥15%）。")


def _print_status_report(project_id: str, run_dir: Path, state_data: dict[str, Any]) -> None:
    layout = RunLayout(run_dir)
    print(f"项目：{project_id}")
    print(f"轮次：{run_dir.name}  ({run_dir})")
    print(f"更新时间：{state_data.get('updated_at', '未知')}")
    stages = state_data.get("stages") or {}
    if not stages:
        print("阶段进度：尚未写入阶段记录")
    else:
        print("阶段进度：")
        for name, info in stages.items():
            status = info.get("status", "unknown") if isinstance(info, dict) else str(info)
            extra = f" ({info['reason'].splitlines()[0][:120]})" if isinstance(info, dict) and info.get("reason") else ""
            print(f"  - {name:24s}: {status}{extra}")
    print("报告位置：")
    for label, path in (
        ("汇总报告", layout.summary_report),
        ("对账报告", layout.comparison_report),
        ("编译报告", layout.compile_report),
        ("综合校验", layout.results_reports / "verification.json"),
        ("槽位台账", layout.slot_status_report),
        ("配置快照", layout.task_snapshot),
    ):
        flag = "已生成" if path.is_file() else "未生成"
        print(f"  - {label} [{flag}]: {path}")


def dispatch_action(
    action: str,
    project: str | None = None,
    *,
    run: str | None = None,
    runs_dir: Path | None = None,
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
    defaults_path: Path | None = None,
) -> int:
    """命令行与交互菜单共用的唯一业务分发函数，返回标准退出码。"""
    try:
        if action == "list":
            rows = discover_benchmark_projects(benchmarks_dir=benchmarks_dir, projects_dir=projects_dir)
            if not rows:
                print("benchmarks 下未发现任何项目目录。请确认 benchmarks/<项目ID>/{java,cangjie} 已就位。")
                return 0
            print(f"{'项目 ID':22s} {'目录状态':10s} {'历史轮次':8s} 特殊配置")
            print("-" * 76)
            for row in rows:
                pid = row["project_id"]
                if row["complete"]:
                    integrity = "完整"
                elif not row["has_java"] and not row["has_cangjie"]:
                    integrity = "缺 java/cj"
                elif not row["has_java"]:
                    integrity = "缺 java"
                else:
                    integrity = "缺 cangjie"
                run_count = len(list_numbered_runs(pid, runs_dir=runs_dir))
                special = _summarize_override(row["override_file"])
                print(f"{pid:22s} {integrity:10s} {run_count:<8d} {special}")
            return 0

        if not project:
            print(f"错误：命令 {action} 需要指定项目 ID 或编号（例如 03）。运行 sa.py list 查看可用项目。", file=sys.stderr)
            return 2

        pid = resolve_project_id(project, benchmarks_dir=benchmarks_dir, projects_dir=projects_dir)

        if action == "status":
            task, _, root, _ = prepare_command_context(
                "status", project=pid, run=run, runs_dir=runs_dir,
                benchmarks_dir=benchmarks_dir, projects_dir=projects_dir, defaults_path=defaults_path,
            )
            state = StateStore(root, task["project_id"])
            _print_status_report(pid, root, state.data)
            return 0

        # 其余命令先核对共享工具链是否存在，缺失时直接给出初始化命令。
        preview_task, preview_env = resolve_task_config(
            pid, defaults_path=defaults_path, projects_dir=projects_dir,
            benchmarks_dir=benchmarks_dir, runs_dir=runs_dir,
        )
        missing_env = _check_shared_env(preview_env)
        if missing_env:
            print("错误：缺少本地共享运行环境：", file=sys.stderr)
            for item in missing_env:
                print(f"  - {item}", file=sys.stderr)
            print("请先运行根目录「初始化环境.bat」或：powershell -File setup.ps1 -Install", file=sys.stderr)
            return 1

        if action == "check":
            report = tools.run_project_precheck(preview_task, preview_env)
            print(f"项目预检查：{pid} -> {report['status'].upper()}")
            for item in report["checks"]:
                tag = {"passed": "PASS", "failed": "FAIL", "skipped": "SKIP"}.get(item["status"], item["status"])
                print(f"  [{tag}] {item['name']}: {item['reason']}")
                if item["status"] == "failed":
                    if item.get("path"):
                        print(f"         路径: {item['path']}")
                    if item.get("suggestion"):
                        print(f"         建议: {item['suggestion']}")
                    if item.get("log"):
                        print(f"         日志: {item['log']}")
            return 0 if report["status"] == "passed" else 1

        if action not in STAGE_COMMANDS:
            print(f"错误：不支持的命令 {action}", file=sys.stderr)
            return 2

        if action in MODEL_STAGES:
            _print_pre_run_notice(action, preview_task)

        task, env, root, cleanup = prepare_command_context(
            action, project=pid, run=run, runs_dir=runs_dir,
            benchmarks_dir=benchmarks_dir, projects_dir=projects_dir, defaults_path=defaults_path,
        )
        try:
            if action in {"run", "prepare"}:
                print(f"已分配运行轮次：{root.name} ({root})")
            state = StateStore(root, task["project_id"])
            try:
                result = execute(action, task, env, root, state)
            except Handoff as waiting:
                state.mark_stage(waiting.result["stage"], "waiting", pending=waiting.result["pending"])
                if cleanup is None:
                    _safe_write_summary(root, state, interruption={
                        "stage": waiting.result["stage"],
                        "reason": "等待人工交接（chat_handoff）",
                    })
                print(json.dumps(waiting.result, ensure_ascii=False, default=str, indent=2))
                return 2
            except Exception as exc:
                running_stage = action
                for name, stage in list(state.data["stages"].items()):
                    if stage.get("status") == "running":
                        running_stage = name
                        state.mark_stage(name, "failed", reason=str(exc))
                state.mark_stage(action, "failed", reason=str(exc))
                if cleanup is None:
                    _safe_write_summary(root, state, interruption={
                        "stage": running_stage,
                        "reason": str(exc) or type(exc).__name__,
                    })
                print(f"执行失败（{action}）：{exc}", file=sys.stderr)
                return 1
            if cleanup is None:
                _safe_write_summary(root, state)
            print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
            if isinstance(result, dict):
                return {"failed": 1, "incomplete": 2, "skipped": 1}.get(result.get("status"), 0)
            return 0
        finally:
            if cleanup is not None:
                cleanup.cleanup()
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"提示：{exc}", file=sys.stderr)
        return 1


def interactive_menu(
    *,
    runs_dir: Path | None = None,
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
    defaults_path: Path | None = None,
) -> int:
    """交互菜单与 CLI 严格复用 dispatch_action。"""
    kwargs = dict(runs_dir=runs_dir, benchmarks_dir=benchmarks_dir,
                  projects_dir=projects_dir, defaults_path=defaults_path)
    while True:
        print("\n=== Java → 仓颉测试迁移 · 新版 SA ===")
        print("  1. 列出项目 (list)")
        print("  2. 项目预检查 (check，零模型消耗)")
        print("  3. 查看运行状态 (status，只读)")
        print("  4. 完整运行 (run，新建轮次并调模型)")
        print("  5. 分阶段准备 (prepare，新建轮次)")
        print("  6. 指定轮次继续执行 (skeleton / translate / assemble / verify)")
        print("  0. 退出")
        try:
            choice = input("请选择操作编号: ").strip()
        except EOFError:
            return 0
        if choice in {"0", "q", "exit"}:
            return 0
        if choice == "1":
            dispatch_action("list", **kwargs)
        elif choice == "2":
            pid = input("输入项目编号或 ID（如 03）: ").strip()
            dispatch_action("check", pid, **kwargs)
        elif choice == "3":
            pid = input("输入项目编号或 ID（如 03）: ").strip()
            run_ref = input("输入轮次（留空查最新）: ").strip() or None
            dispatch_action("status", pid, run=run_ref, **kwargs)
        elif choice == "4":
            pid = input("输入项目编号或 ID（如 03）: ").strip()
            dispatch_action("run", pid, **kwargs)
        elif choice == "5":
            pid = input("输入项目编号或 ID（如 03）: ").strip()
            dispatch_action("prepare", pid, **kwargs)
        elif choice == "6":
            stage = input("输入阶段名 (skeleton/translate/assemble/verify/mutate): ").strip()
            pid = input("输入项目编号或 ID（如 03）: ").strip()
            run_ref = input("输入已有轮次（如 001）: ").strip() or None
            dispatch_action(stage, pid, run=run_ref, **kwargs)
        else:
            print("无效选项，请输入 0-6。")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sa.py",
        description="Java → 仓颉测试迁移新版 SA 统一入口（不传参数进入交互菜单）",
    )
    sub = parser.add_subparsers(dest="action")

    sub.add_parser("list", help="列出 benchmarks 下项目 ID、目录完整性和特殊配置")
    for cmd, desc in (
        ("check", "项目预检查（零模型消耗，不占正式轮次）"),
        ("run", "新建轮次并完整运行"),
        ("discover", "只检查测试范围（默认临时目录）"),
        ("prepare", "新开或继续分阶段准备任务"),
        ("skeleton", "在指定轮次生成并检查仓颉骨架"),
        ("translate", "在指定轮次分批翻译测试方法体"),
        ("assemble", "在指定轮次装配仓颉测试"),
        ("verify", "在指定轮次执行 Java/仓颉验证与修复"),
        ("mutate", "在指定轮次执行轻量变异检查"),
        ("status", "只读查看进度与报告位置（默认最新轮次）"),
    ):
        sp = sub.add_parser(cmd, help=desc)
        sp.add_argument("project", help="项目 ID 或唯一编号前缀（如 03 或 03-jmustache）")
        if cmd not in {"check", "run"}:
            sp.add_argument("--run", default=None, help="轮次编号或目录名（如 001 或 run-001）")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if not args.action:
        return interactive_menu()
    return dispatch_action(
        args.action,
        getattr(args, "project", None),
        run=getattr(args, "run", None),
    )


if __name__ == "__main__":
    raise SystemExit(main())
