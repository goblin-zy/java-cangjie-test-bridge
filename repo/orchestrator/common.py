"""Common utilities: portable config loading, atomic I/O, hashing, process execution, and state.json."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import shutil
import subprocess
import sys
import tempfile
from threading import Lock
import time
from typing import Any, Callable

ORCHESTRATOR_DIR = Path(__file__).resolve().parent
REPO_ROOT = ORCHESTRATOR_DIR.parent
TOOLS_DIR = REPO_ROOT / "tools"
TOOL_PYTHON_DIRS = (
    TOOLS_DIR / "translation" / "project-materials",
    TOOLS_DIR / "translation" / "java-skeleton-extractor",
    TOOLS_DIR / "translation" / "context-tool",
    TOOLS_DIR / "translation" / "cangjie-skeleton-translator",
    TOOLS_DIR / "translation" / "fragment-translation",
    TOOLS_DIR / "validation" / "runtime-validation",
    TOOLS_DIR / "support" / "feedback-retranslator",
)


def ensure_repo_import_paths() -> None:
    """Register orchestrator and Python tool directories on sys.path for unified or standalone runs."""
    for folder in (ORCHESTRATOR_DIR, *TOOL_PYTHON_DIRS):
        raw = str(folder)
        if folder.is_dir() and raw not in sys.path:
            sys.path.append(raw)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf-8", newline="\n"
    ) as tmp:
        tmp_path = Path(tmp.name)
        tmp.write(content)
    try:
        tmp_path.replace(path)
    finally:
        tmp_path.unlink(missing_ok=True)


def write_json(path: Path, data: Any) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


_JSONL_LOCK = Lock()


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _JSONL_LOCK, path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def emit_event(run_dir: Path, event_type: str, **payload: Any) -> None:
    append_jsonl(run_dir / "logs" / "events.jsonl", {
        **payload, "timestamp": datetime.now().astimezone().isoformat(timespec="milliseconds"), "type": event_type,
    })


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def resolve_rel(base_dir: Path, raw: str | Path) -> Path:
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (base_dir / p).resolve()


def ensure_ascii_path(path: Path, label: str = "run_dir") -> None:
    raw = str(path)
    if any(ord(ch) > 127 for ch in raw):
        raise ValueError(f"{label} 必须为纯 ASCII 路径以兼容 cjc/cjpm，当前为: {raw}")


class RunLayout:
    """Directory layout for results, agent materials, work files and logs."""

    def __init__(self, run_dir: Path) -> None:
        self.root = run_dir.resolve()

        # 1. Final deliverables (results/)
        self.results = self.root / "results"
        self.results_tests = self.results / "tests"
        self.results_reports = self.results / "reports"
        self.summary_report = self.results / "summary_report.md"

        self.comparison_report = self.results_reports / "comparison_report.json"
        self.compile_report = self.results_reports / "compile_report.json"
        self.cangjie_run_report = self.results_reports / "cangjie_run.json"
        self.java_baseline_report = self.results_reports / "java_baseline.json"
        self.slot_status_report = self.results_reports / "slot_status.json"
        self.mutation_report = self.results_reports / "mutation_report.json"

        # 2. Intermediate workspace & checkpoints (work/)
        #    Passes `--run <work>` to untouched check_skeleton.py / fragment_tool.py for 100% compatibility.
        self.work = self.root / "work"
        self.state_file = self.work / "state.json"
        self.task_snapshot = self.work / "task_config.snapshot.json"
        self.translation_config = self.work / "translation_config.json"
        self.scope_dir = self.work / "01-test-scope"
        self.java_skeleton_dir = self.work / "02-java-skeleton"
        self.context_dir = self.work / "03-context"
        self.cangjie_skeleton_dir = self.work / "05-cangjie-skeleton"
        self.fragment_dir = self.work / "07-fragment-translation"
        self.runtime_build_dir = self.work / "08-runtime-build"
        self.java_baseline_dir = self.runtime_build_dir / "java"
        self.materials = self.root / "materials"
        self.handoff_dir = self.work / "handoff_prompts"
        self.tool_cache_dir = self.work / ".tool_cache"

        # 3. Runtime logs & agent cost audit (logs/)
        self.logs = self.root / "logs"
        self.agent_metrics = self.logs / "agent_metrics.jsonl"
        self.java_skeleton_log = self.logs / "02-java-skeleton.log"
        self.java_javac_log = self.logs / "java_javac.log"
        self.java_junit_log = self.logs / "java_junit.log"
        self.cjc_compile_log = self.logs / "cjc_compile.log"
        self.cangjie_run_log = self.logs / "cangjie_run.log"
        self.codex_logs_dir = self.logs / "codex"

    def ensure_base_dirs(self) -> None:
        for d in (self.results, self.results_tests, self.results_reports, self.materials, self.work, self.logs):
            d.mkdir(parents=True, exist_ok=True)


def load_task_and_env(config_path: Path, *, fresh=False, readonly=False) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """Load task_config.json and env_profile.json, resolving all relative paths portably."""
    cfg_file = config_path.resolve()
    cfg_dir = cfg_file.parent
    task_cfg = read_json(cfg_file)
    task_cfg.setdefault("policy", {}).setdefault("context_static_only", True)

    env_file = resolve_rel(cfg_dir, task_cfg["env_profile"])
    env_dir = env_file.parent
    raw_env = read_json(env_file)
    env_cfg: dict[str, Any] = {}
    for k, v in raw_env.items():
        if k in {"schema_version", "codex_bin"} or not isinstance(v, str):
            env_cfg[k] = v
        else:
            env_cfg[k] = str(resolve_rel(env_dir, v))

    paths = task_cfg["paths"]
    paths["java_project"] = str(resolve_rel(cfg_dir, paths["java_project"]))
    paths["cangjie_business"] = str(resolve_rel(cfg_dir, paths["cangjie_business"]))
    paths["run_dir"] = str(resolve_rel(cfg_dir, paths["run_dir"]))
    paths["cangjie_extra_deps"] = [
        str(resolve_rel(cfg_dir, p)) for p in paths.get("cangjie_extra_deps", [])
    ]
    paths["java_extra_jars"] = [
        str(resolve_rel(cfg_dir, p)) for p in paths.get("java_extra_jars", [])
    ]

    run_dir = Path(paths["run_dir"])
    ensure_ascii_path(run_dir, "paths.run_dir")
    if fresh and run_dir.exists() and any(run_dir.iterdir()):
        raise ValueError(f"完整运行需要空目录，请为 paths.run_dir 指定新目录，保留已有结果 {run_dir}")
    layout = RunLayout(run_dir)
    if not readonly:
        layout.ensure_base_dirs()
        write_json(layout.task_snapshot, task_cfg)
    return task_cfg, env_cfg, run_dir


def java_classpath(task, env):
    """编译与两处静态分析共用同一份有序依赖，排除覆盖率工具。"""
    entries = [env["junit_console_jar"], *task["paths"].get("java_extra_jars", [])]
    if env.get("extra_test_jars_dir"):
        excluded = {Path(env[k]).resolve() for k in ("jacoco_agent_jar", "jacoco_cli_jar") if env.get(k)}
        entries.extend(p for p in sorted(Path(env["extra_test_jars_dir"]).glob("*.jar"))
                       if p.resolve() not in excluded)
    paths = dict.fromkeys(Path(p).resolve() for p in entries)
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"Java 依赖不存在 {path}")
    return [str(p) for p in paths]


def build_runtime_env(env_profile: dict[str, Any]) -> dict[str, str]:
    env = dict(os.environ)
    java_home = Path(env_profile["java_home"])
    cj_home = Path(env_profile["cangjie_home"])
    stdx = Path(env_profile["cangjie_stdx_path"])
    env["JAVA_HOME"] = str(java_home)
    env["CANGJIE_HOME"] = str(cj_home)
    env["CANGJIE_STDX_PATH"] = str(stdx)
    env["PYTHONIOENCODING"] = "utf-8"
    prepend = [
        str(java_home / "bin"),
        str(cj_home / "bin"),
        str(cj_home / "tools" / "bin"),
        str(cj_home / "tools" / "lib"),
        str(cj_home / "lib" / "windows_x86_64_cjnative"),
        str(cj_home / "runtime" / "lib" / "windows_x86_64_cjnative"),
        str(stdx / "windows_x86_64_cjnative" / "dynamic" / "stdx"),
    ]
    existing = [p for p in prepend if Path(p).exists()]
    env["PATH"] = os.pathsep.join(existing + [env.get("PATH", "")])
    return env


def stage_windows_cangjie_runtime(directory: Path, env_profile: dict[str, Any]) -> None:
    """Place SDK DLLs beside the executable for the Windows loader."""
    if sys.platform != "win32":
        return
    platform = "windows_x86_64_cjnative"
    sdk = Path(env_profile["cangjie_home"])
    stdx = Path(env_profile["cangjie_stdx_path"]) / platform / "dynamic" / "stdx"
    directory.mkdir(parents=True, exist_ok=True)
    for source in (sdk / "runtime" / "lib" / platform, stdx):
        for dll in source.glob("*.dll"):
            target = directory / dll.name
            info = dll.stat()
            if not target.is_file() or (target.stat().st_size, target.stat().st_mtime_ns) != (info.st_size, info.st_mtime_ns):
                shutil.copy2(dll, target)


class CommandTimeout(subprocess.TimeoutExpired):
    def __init__(self, cmd, timeout, stdout, stderr, model_elapsed, grace_elapsed, cleanup_elapsed):
        super().__init__(cmd, timeout, output=stdout, stderr=stderr)
        self.model_elapsed_sec = model_elapsed
        self.grace_elapsed_sec = grace_elapsed
        self.cleanup_elapsed_sec = cleanup_elapsed


def _stop_timed_out_process(process: subprocess.Popen) -> None:
    """Terminate the Windows wrapper and its descendants within a bounded wait."""
    deadline = time.monotonic() + 4
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
        try:
            subprocess.run([str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=3, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if process.poll() is None:
        try:
            process.kill()
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except (ProcessLookupError, subprocess.TimeoutExpired):
            pass


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
    log_file: Path | None = None,
    timeout: int = 300,
    timeout_grace: Callable[[], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    # File-backed streams retain diagnostics without waiting for inherited pipe
    # handles to close after a .cmd wrapper or one of its children is killed.
    scratch = log_file.parent if log_file is not None else None
    if scratch:
        scratch.mkdir(parents=True, exist_ok=True)
    failure = None
    with (tempfile.TemporaryFile(dir=scratch) as stdin,
          tempfile.TemporaryFile(dir=scratch) as stdout,
          tempfile.TemporaryFile(dir=scratch) as stderr):
        if stdin_text is not None:
            stdin.write(stdin_text.encode("utf-8"))
            stdin.seek(0)
        started = time.monotonic()
        process = subprocess.Popen(cmd, cwd=cwd, env=env,
                                   stdin=stdin if stdin_text is not None else subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr)
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            model_elapsed = time.monotonic() - started
            grace_started = time.monotonic()
            try:
                if timeout_grace is not None:
                    timeout_grace()
            finally:
                cleanup_started = time.monotonic()
                _stop_timed_out_process(process)
            failure = (model_elapsed, cleanup_started - grace_started, time.monotonic() - cleanup_started)
        except BaseException:
            _stop_timed_out_process(process)
            raise
        stdout.seek(0)
        stderr.seek(0)
        output = stdout.read().decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        errors = stderr.read().decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")

    proc = subprocess.CompletedProcess(cmd, process.returncode, output, errors)
    if log_file is not None:
        body = (
            f"$ {' '.join(cmd)}\n"
            f"[cwd] {cwd or Path.cwd()}\n"
            f"[exit_code] {proc.returncode}\n"
            + (f"[timeout] {timeout}s; model={failure[0]:.2f}s; grace={failure[1]:.2f}s; cleanup={failure[2]:.2f}s\n"
               if failure else "")
            +
            f"--- stdout ---\n{proc.stdout}\n"
            f"--- stderr ---\n{proc.stderr}\n"
        )
        write_text(log_file, body)
    if failure:
        raise CommandTimeout(cmd, timeout, output, errors, *failure)
    return proc


class StateStore:
    """Atomic checkpoint manager persisted at <RUN_DIR>/work/state.json."""

    def __init__(self, run_dir: Path, project_id: str) -> None:
        self.run_dir = run_dir
        self._lock = Lock()
        self.path = RunLayout(run_dir).state_file
        if self.path.is_file():
            self.data = read_json(self.path)
        else:
            self.data = {
                "schema_version": "1.0",
                "project_id": project_id,
                "created_at": now_iso(),
                "updated_at": now_iso(),
                "stages": {},
                "slots": {},
            }

    def save(self) -> None:
        self.data["updated_at"] = now_iso()
        write_json(self.path, self.data)

    def stage_done(self, stage: str) -> bool:
        return self.data["stages"].get(stage, {}).get("status") == "done"

    def mark_stage(self, stage: str, status: str, **meta: Any) -> None:
        # 项目材料和 Java 提取可同时上报进度。
        with self._lock:
            self._mark_stage(stage, status, **meta)

    def _mark_stage(self, stage, status, **meta):
        self.data["stages"][stage] = {"status": status, "updated_at": now_iso(), **meta}
        self.save()
        event_type = {"running": "stage_start", "done": "stage_done", "failed": "stage_failed",
                      "waiting": "stage_waiting"}.get(status)
        if event_type:
            emit_event(self.run_dir, event_type, stage=stage, status=status, **meta)

    def update_slot(self, slot_id: str, **fields: Any) -> None:
        slot = self.data["slots"].setdefault(slot_id, {})
        slot.update(fields)
        slot["updated_at"] = now_iso()
        self.save()


def write_results_summary(run_dir: Path, state: StateStore) -> None:
    """Publish clean `results/reports/slot_status.json` and `results/summary_report.md`."""
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()

    slots = state.data.get("slots", {})
    status_counts: dict[str, int] = {}
    slot_rows: list[dict[str, Any]] = []
    for sid, info in sorted(slots.items()):
        st = info.get("status", "unknown")
        status_counts[st] = status_counts.get(st, 0) + 1
        slot_rows.append({
            "slot_id": sid,
            "status": st,
            "weak_assertion_flag": bool(info.get("weak_assertion_flag", False)),
            "fix_rounds": int(info.get("fix_rounds", 0)),
            "note": info.get("note", ""),
            "updated_at": info.get("updated_at", ""),
        })

    write_json(
        layout.slot_status_report,
        {
            "project_id": state.data["project_id"],
            "updated_at": state.data["updated_at"],
            "total_slots": len(slot_rows),
            "status_counts": status_counts,
            "slots": slot_rows,
        },
    )

    compile_rep = read_json(layout.compile_report) if layout.compile_report.is_file() else {}
    comp_rep = read_json(layout.comparison_report) if layout.comparison_report.is_file() else {}
    if compile_rep.get("status") != "ok":
        comp_rep = {}
    java_rep = read_json(layout.java_baseline_report) if layout.java_baseline_report.is_file() else {}
    mut_rep = read_json(layout.mutation_report) if layout.mutation_report.is_file() else {}

    test_files = sorted(p.name for p in layout.results_tests.glob("*.cj"))
    tiers = comp_rep.get("tier_counts", {})

    agent_calls, agent_sec = 0, 0.0
    if layout.agent_metrics.is_file():
        for line in layout.agent_metrics.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                agent_calls += 1
                agent_sec += float(rec.get("elapsed_sec", 0.0))
            except ValueError:
                pass

    lines = [
        f"# 迁移与验证汇总报告 (`{state.data['project_id']}`)",
        "",
        f"- 更新时间：`{state.data['updated_at']}`",
        f"- 最终测试文件（`results/tests/`）：`{', '.join(test_files) if test_files else '(尚未生成)'}`",
        f"- 原 Java 基准：`{json.dumps(java_rep.get('counts', {}), ensure_ascii=False) if java_rep else '(未运行)'}`",
        f"- 仓颉编译状态：`{compile_rep.get('status', '(未运行)')}`",
        f"- 运行对账 7 档分级：`{json.dumps(tiers, ensure_ascii=False)}`",
        f"- 跟踪槽位状态分布（共 {len(slot_rows)} 项）：`{json.dumps(status_counts, ensure_ascii=False)}`",
    ]
    if check := state.data["stages"].get("verification"):
        lines.append(f"- 综合结论 {check['status']}，运行 {check.get('runtime')}，静态 {check.get('static')}")
        lines.extend(f"- {issue}" for issue in check.get("issues", []))
    if rate := comp_rep.get("migratable_pass_rate"):
        percentage = f"{rate['rate']:.2%}" if rate["rate"] is not None else "无可迁移方法"
        lines.append(
            f"- 可迁移测试通过率 {rate['passed_methods']}/{rate['eligible_methods']}（{percentage}）"
            f"，明确受阻 {tiers.get('BLOCKED_UNSUPPORTED', 0)}，意外数量差异 {tiers.get('COUNT_MISMATCH', 0)}"
        )
    batch_history = layout.fragment_dir / "batch_history.json"
    if batch_history.is_file():
        batches = list(read_json(batch_history).values())
        if batches:
            sizes = [batch["packet_bytes"] for batch in batches]
            lines.append(
                f"- Batch 共 {len(batches)} 包，基建 {sum(b['kind'] == 'infra' for b in batches)} 包，"
                f"包体最小 / 中位 / 最大 {min(sizes)} / {statistics.median(sizes):g} / {max(sizes)} 字节，"
                f"每包最多 {max(len(b['slot_ids']) for b in batches)} 个槽位、"
                f"{max(b.get('source_lines', 0) for b in batches)} 行 Java 代码"
            )
    verification_history = layout.runtime_build_dir / "verification_history.json"
    if verification_history.is_file():
        attempts = read_json(verification_history)["attempts"]
        errors = [
            sum(d["severity"] == "error" for d in attempt["outcome"]["compile"]["diagnostics"])
            for attempt in attempts
        ]
        if errors:
            lines.append(f"- 编译诊断错误数（初轮及反馈重译后）{' → '.join(map(str, errors))}")
    if comp_rep:
        confirmed_diffs = sum(bool(item.get("target_behavior_diff")) for item in comp_rep["items"])
        lines.append(f"- 运行结果差异中已确认的目标业务行为差异 {confirmed_diffs} 项")
    if mut_rep:
        lines.append(
            f"- 轻量变异检出：`killed={mut_rep.get('killed')}/{mut_rep.get('valid_mutants')}, score={mut_rep.get('mutation_score')}`"
        )
    if agent_calls:
        lines.append(f"- Codex SubAgent 调用统计：`{agent_calls} 次，累计耗时 {round(agent_sec, 1)}s`")
    lines += [
        "",
        "## 交付文件索引（`results/`）",
        "- 最终仓颉测试代码：`results/tests/`",
        "- 结构化验收报告：`results/reports/`（`comparison_report.json` / `compile_report.json` / `cangjie_run.json` / `java_baseline.json` / `slot_status.json` / `mutation_report.json`）",
        "",
        "## 各阶段执行记录",
        *[f"- **{k}**: `{json.dumps(v, ensure_ascii=False)}`" for k, v in state.data["stages"].items()],
    ]
    write_text(layout.summary_report, "\n".join(lines) + "\n")
