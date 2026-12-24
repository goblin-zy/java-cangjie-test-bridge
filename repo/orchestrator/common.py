"""Common utilities: portable config loading, atomic I/O, hashing, process execution, and state.json."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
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
WORKSPACE_ROOT = REPO_ROOT.parent
CONFIGS_DIR = REPO_ROOT / "configs"
BENCHMARKS_DIR = WORKSPACE_ROOT / "benchmarks"
RUNS_DIR = WORKSPACE_ROOT / "runs"
TOOLS_DIR = REPO_ROOT / "tools"
TOOL_PYTHON_DIRS = (
    TOOLS_DIR / "translation" / "project-materials",
    TOOLS_DIR / "translation" / "java-skeleton-extractor",
    TOOLS_DIR / "translation" / "context-tool",
    TOOLS_DIR / "translation" / "cangjie-skeleton-translator",
    TOOLS_DIR / "translation" / "fragment-translation",
    TOOLS_DIR / "validation" / "runtime-validation",
    TOOLS_DIR / "support",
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
        # Windows 下并发读取（如前端工作台轮询 state.json）可能瞬时触发 WinError 5，短退避重试避免误中断。
        for attempt in range(10):
            try:
                tmp_path.replace(path)
                return
            except PermissionError:
                if sys.platform != "win32" or attempt == 9:
                    raise
                time.sleep(0.02 * (attempt + 1))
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
        self.summary_json = self.results_reports / "summary.json"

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


_SCALAR_PATH_KEYS = ("java_project", "cangjie_business", "run_dir")
_LIST_PATH_KEYS = ("cangjie_extra_deps", "java_extra_jars")


def discover_benchmark_projects(
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """纯只读扫描 benchmarks 下的候选项目，不创建目录、不写文件。"""
    bdir = (benchmarks_dir or BENCHMARKS_DIR).resolve()
    pdir = (projects_dir or (CONFIGS_DIR / "projects")).resolve()
    if not bdir.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for entry in sorted(bdir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        java_dir = entry / "java"
        cj_dir = entry / "cangjie"
        has_java, has_cj = java_dir.is_dir(), cj_dir.is_dir()
        override = pdir / f"{entry.name}.json"
        found.append({
            "project_id": entry.name,
            "root": str(entry.resolve()),
            "java_project": str(java_dir.resolve()),
            "cangjie_business": str(cj_dir.resolve()),
            "has_java": has_java,
            "has_cangjie": has_cj,
            "complete": has_java and has_cj,
            "override_file": str(override.resolve()) if override.is_file() else None,
        })
    return found


def resolve_project_id(
    project_ref: str,
    *,
    benchmarks_dir: Path | None = None,
    projects_dir: Path | None = None,
) -> str:
    """支持完整项目 ID 或唯一前缀（如 03 → 03-jmustache），未知或歧义时明确报错。"""
    ref = project_ref.strip()
    if not ref:
        raise ValueError("项目标识不能为空")
    projects = discover_benchmark_projects(benchmarks_dir=benchmarks_dir, projects_dir=projects_dir)
    ids = [row["project_id"] for row in projects]
    if ref in ids:
        return ref
    matches = [pid for pid in ids if pid.startswith(ref + "-") or pid.startswith(ref)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(f"项目编号存在多个匹配 {ref}: {', '.join(matches)}")
    raise ValueError(f"未找到项目 {ref}，可用项目: {', '.join(ids) or '(空)'}")


def resolve_env_profile(env_profile_path: Path) -> dict[str, Any]:
    """纯函数：按 env_profile.json 所在目录解析工具链路径。"""
    env_file = env_profile_path.resolve()
    env_dir = env_file.parent
    raw_env = read_json(env_file)
    env_cfg: dict[str, Any] = {}
    for k, v in raw_env.items():
        if k in {"schema_version", "codex_bin"} or not isinstance(v, str):
            env_cfg[k] = v
        else:
            env_cfg[k] = str(resolve_rel(env_dir, v))
    return env_cfg


def _resolve_layer_paths(layer: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    """按各配置来源自身位置先行解析相对路径，防止跨目录合并后基准错位。"""
    data = copy.deepcopy(layer)
    if isinstance(data.get("env_profile"), str):
        data["env_profile"] = str(resolve_rel(base_dir, data["env_profile"]))
    paths = data.get("paths")
    if isinstance(paths, dict):
        for key in _SCALAR_PATH_KEYS:
            if key in paths and isinstance(paths[key], str):
                paths[key] = str(resolve_rel(base_dir, paths[key]))
        for key in _LIST_PATH_KEYS:
            if key in paths and isinstance(paths[key], list):
                paths[key] = [str(resolve_rel(base_dir, item)) for item in paths[key]]
    policy = data.get("policy")
    if isinstance(policy, dict) and isinstance(policy.get("reviewed_project_dir"), str):
        policy["reviewed_project_dir"] = str(resolve_rel(base_dir, policy["reviewed_project_dir"]))
    return data


def _merge_dict(base: dict[str, Any], override: dict[str, Any], *, is_scope: bool = False) -> dict[str, Any]:
    """字段级合并嵌套对象；列表默认整体替换；scope.exclude_add 去重追加且不残留到最终结果。"""
    merged = copy.deepcopy(base)
    if is_scope and "exclude" in override:
        merged["exclude"] = copy.deepcopy(override["exclude"])
    for key, value in override.items():
        if is_scope and key in {"exclude", "exclude_add"}:
            continue
        if isinstance(value, dict) and (isinstance(merged.get(key), dict) or key == "scope"):
            base_sub = merged[key] if isinstance(merged.get(key), dict) else {}
            merged[key] = _merge_dict(base_sub, value, is_scope=(key == "scope"))
        else:
            # 显式保留 False、0、空列表等假值，不做 truthy 兜底。
            merged[key] = copy.deepcopy(value)
    if is_scope and "exclude_add" in override:
        existing = list(merged.get("exclude", []))
        merged["exclude"] = list(dict.fromkeys([*existing, *override["exclude_add"]]))
    if is_scope:
        merged.pop("exclude_add", None)
    return merged


def merge_task_layers(*layers: dict[str, Any]) -> dict[str, Any]:
    """按优先级从低到高纯合并配置层（默认值 → 标准输入 → 项目差异 → 用户显式覆盖）。"""
    result: dict[str, Any] = {}
    for layer in layers:
        if layer:
            result = _merge_dict(result, layer)
    return result


def resolve_task_config(
    project_id: str,
    *,
    overrides: dict[str, Any] | None = None,
    override_base_dir: Path | None = None,
    defaults_path: Path | None = None,
    projects_dir: Path | None = None,
    benchmarks_dir: Path | None = None,
    runs_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """纯函数：按默认值 + 标准目录 + 项目差异 + 显式覆盖计算最终任务与环境，不建目录、不写文件。"""
    def_file = (defaults_path or (CONFIGS_DIR / "defaults.json")).resolve()
    pdir = (projects_dir or (def_file.parent / "projects")).resolve()
    bdir = (benchmarks_dir or BENCHMARKS_DIR).resolve()
    rdir = (runs_dir or RUNS_DIR).resolve()

    defaults_layer = _resolve_layer_paths(read_json(def_file), def_file.parent)
    standard_layer = {
        "project_id": project_id,
        "paths": {
            "java_project": str((bdir / project_id / "java").resolve()),
            "cangjie_business": str((bdir / project_id / "cangjie").resolve()),
            "run_dir": str((rdir / project_id / "run-optimized").resolve()),
        },
    }
    diff_file = pdir / f"{project_id}.json"
    diff_layer = _resolve_layer_paths(read_json(diff_file), diff_file.parent) if diff_file.is_file() else {}
    user_layer = _resolve_layer_paths(overrides, (override_base_dir or Path.cwd()).resolve()) if overrides else {}

    task_cfg = merge_task_layers(defaults_layer, standard_layer, diff_layer, user_layer)
    task_cfg.setdefault("policy", {}).setdefault("context_static_only", True)
    task_cfg.setdefault("paths", {}).setdefault("cangjie_extra_deps", [])
    task_cfg["paths"].setdefault("java_extra_jars", [])
    env_cfg = resolve_env_profile(Path(task_cfg["env_profile"]))
    return task_cfg, env_cfg


def resolve_legacy_task_config(
    config_path: Path,
    *,
    overrides: dict[str, Any] | None = None,
    override_base_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """纯函数：兼容旧 --config 任务文件，按原文件位置解析路径，不建目录、不写文件。"""
    cfg_file = config_path.resolve()
    base_layer = _resolve_layer_paths(read_json(cfg_file), cfg_file.parent)
    user_layer = _resolve_layer_paths(overrides, (override_base_dir or Path.cwd()).resolve()) if overrides else {}
    task_cfg = merge_task_layers(base_layer, user_layer)
    task_cfg.setdefault("policy", {}).setdefault("context_static_only", True)
    task_cfg.setdefault("paths", {}).setdefault("cangjie_extra_deps", [])
    task_cfg["paths"].setdefault("java_extra_jars", [])
    env_cfg = resolve_env_profile(Path(task_cfg["env_profile"]))
    return task_cfg, env_cfg


_AUTO_RUN_RE = re.compile(r"^run-(\d+)$")
_SAFE_RUN_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_STAGE_PREREQUISITES: dict[str, tuple[str, ...]] = {
    "skeleton": (
        "work/01-test-scope/selected_tests.json",
        "work/02-java-skeleton/members.json",
        "materials/project_materials.json",
        "materials/target_signatures.json",
        "materials/context.json",
    ),
    "translate": (
        "work/02-java-skeleton/members.json",
        "work/05-cangjie-skeleton/member_mapping.json",
        "work/05-cangjie-skeleton/skeleton_check.json",
        "materials/project_materials.json",
        "materials/target_signatures.json",
        "materials/context.json",
    ),
    "assemble": (
        "work/05-cangjie-skeleton/member_mapping.json",
        "work/07-fragment-translation/results",
    ),
    "verify": (
        "work/01-test-scope/selected_tests.json",
        "work/02-java-skeleton/members.json",
        "work/05-cangjie-skeleton/member_mapping.json",
        "results/tests",
    ),
    "mutate": (
        "results/tests",
    ),
}


def list_numbered_runs(
    project_id: str,
    *,
    runs_dir: Path | None = None,
) -> list[tuple[int, Path]]:
    """纯只读列出 runs/<project_id>/run-NNN，自动忽略 run-optimized 等历史名称。"""
    project_runs = (runs_dir or RUNS_DIR).resolve() / project_id
    if not project_runs.is_dir():
        return []
    found: list[tuple[int, Path]] = []
    for entry in project_runs.iterdir():
        if not entry.is_dir():
            continue
        match = _AUTO_RUN_RE.fullmatch(entry.name)
        if match:
            found.append((int(match.group(1)), entry.resolve()))
    found.sort(key=lambda item: (item[0], item[1].name))
    return found


def normalize_run_name(run_ref: str) -> str:
    """将 005 / 5 规范为 run-005，保留合法目录名，拒绝路径穿越。"""
    raw = run_ref.strip()
    if not raw or ".." in raw or "/" in raw or "\\" in raw:
        raise ValueError(f"非法轮次名称：{run_ref}")
    if raw.isdigit():
        return f"run-{int(raw):03d}"
    if not _SAFE_RUN_NAME_RE.fullmatch(raw):
        raise ValueError(f"非法轮次名称：{run_ref}")
    return raw


def find_latest_run(
    project_id: str,
    *,
    runs_dir: Path | None = None,
) -> Path | None:
    """只读查找最新有效轮次目录，不创建任何目录或文件。"""
    numbered = list_numbered_runs(project_id, runs_dir=runs_dir)
    for _, candidate in reversed(numbered):
        layout = RunLayout(candidate)
        if layout.task_snapshot.is_file() or layout.state_file.is_file():
            return candidate
    return numbered[-1][1] if numbered else None


def resolve_existing_run_dir(
    project_id: str,
    run_ref: str | None = None,
    *,
    runs_dir: Path | None = None,
    allow_latest: bool = False,
) -> Path:
    """只读解析已有轮次目录。写入续跑必须显式指定轮次，仅只读 status 允许默认最新。"""
    rdir = (runs_dir or RUNS_DIR).resolve()
    if run_ref is not None:
        name = normalize_run_name(run_ref)
        target = (rdir / project_id / name).resolve()
        if not target.is_dir():
            raise FileNotFoundError(f"轮次不存在：{target}")
        return target
    if not allow_latest:
        raise ValueError("继续执行写入阶段必须明确指定轮次（--run）")
    latest = find_latest_run(project_id, runs_dir=rdir)
    if latest is None:
        raise FileNotFoundError(f"项目 {project_id} 尚无历史轮次")
    return latest


def allocate_run_dir(
    project_id: str,
    *,
    runs_dir: Path | None = None,
) -> Path:
    """按 runs/<project_id>/run-001 递增原子占位，并发冲突时自动顺延下一号。"""
    project_runs = (runs_dir or RUNS_DIR).resolve() / project_id
    ensure_ascii_path(project_runs, "runs_dir")
    project_runs.mkdir(parents=True, exist_ok=True)
    next_num = max((num for num, _ in list_numbered_runs(project_id, runs_dir=runs_dir)), default=0) + 1
    while True:
        candidate = project_runs / f"run-{next_num:03d}"
        try:
            candidate.mkdir(exist_ok=False)
            return candidate.resolve()
        except FileExistsError:
            next_num += 1


def _read_git_head_short(workspace_root: Path = WORKSPACE_ROOT) -> str:
    """只读读取本地 .git/HEAD 获取短提交号，不启动子进程，不访问凭据。"""
    git_dir = workspace_root / ".git"
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        return "unknown"
    try:
        head = head_file.read_text(encoding="utf-8").strip()
        if head.startswith("ref:"):
            ref_path = git_dir / head.split(":", 1)[1].strip()
            if ref_path.is_file():
                head = ref_path.read_text(encoding="utf-8").strip()
        return head[:7] if re.fullmatch(r"[0-9a-fA-F]{7,40}", head) else "unknown"
    except OSError:
        return "unknown"


def collect_safe_env_versions(env_cfg: dict[str, Any]) -> dict[str, Any]:
    """记录必要环境版本元信息，严禁写入环境变量或账户凭据。"""
    info: dict[str, Any] = {
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "git_commit": _read_git_head_short(),
    }
    for key, label in (
        ("java_home", "java_home_name"),
        ("cangjie_home", "cangjie_home_name"),
        ("cangjie_stdx_path", "cangjie_stdx_name"),
    ):
        val = env_cfg.get(key)
        if isinstance(val, str) and val:
            info[label] = Path(val).name
    return info


def save_run_snapshot(
    run_dir: Path,
    task_cfg: dict[str, Any],
    env_cfg: dict[str, Any],
    *,
    overwrite: bool = False,
) -> Path:
    """将冻结后的任务配置与安全环境信息写入 work/task_config.snapshot.json，默认禁止覆盖历史快照。"""
    target_dir = run_dir.resolve()
    ensure_ascii_path(target_dir, "paths.run_dir")
    layout = RunLayout(target_dir)
    if layout.task_snapshot.exists() and not overwrite:
        raise FileExistsError(f"运行快照已存在，禁止覆盖历史配置：{layout.task_snapshot}")
    snapshot = copy.deepcopy(task_cfg)
    snapshot.setdefault("paths", {})["run_dir"] = str(target_dir)
    snapshot["run_meta"] = {
        "created_at": now_iso(),
        "run_name": target_dir.name,
        "environment": collect_safe_env_versions(env_cfg),
    }
    layout.ensure_base_dirs()
    write_json(layout.task_snapshot, snapshot)
    return layout.task_snapshot


def create_new_run(
    project_id: str,
    *,
    overrides: dict[str, Any] | None = None,
    override_base_dir: Path | None = None,
    defaults_path: Path | None = None,
    projects_dir: Path | None = None,
    benchmarks_dir: Path | None = None,
    runs_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """分离三步：纯计算配置 → 原子分配新轮次目录 → 冻结写入快照。"""
    task_cfg, env_cfg = resolve_task_config(
        project_id,
        overrides=overrides,
        override_base_dir=override_base_dir,
        defaults_path=defaults_path,
        projects_dir=projects_dir,
        benchmarks_dir=benchmarks_dir,
        runs_dir=runs_dir,
    )
    explicit_run = isinstance(overrides, dict) and isinstance(overrides.get("paths"), dict) and "run_dir" in overrides["paths"]
    if explicit_run:
        run_dir = Path(task_cfg["paths"]["run_dir"]).resolve()
        ensure_ascii_path(run_dir, "paths.run_dir")
        if run_dir.exists() and any(run_dir.iterdir()):
            raise ValueError(f"完整运行需要空目录，请指定新目录以保留已有结果：{run_dir}")
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir = allocate_run_dir(project_id, runs_dir=runs_dir)
    task_cfg["paths"]["run_dir"] = str(run_dir)
    save_run_snapshot(run_dir, task_cfg, env_cfg, overwrite=False)
    return read_json(RunLayout(run_dir).task_snapshot), env_cfg, run_dir


def validate_continuation_prerequisites(
    run_dir: Path,
    stage: str,
    *,
    require_prepared_for_skeleton: bool = False,
) -> None:
    """继续执行指定阶段前校验关键前置产物是否存在，缺失时直接给出清晰清单。"""
    if stage == "skeleton" and not require_prepared_for_skeleton:
        return
    required = _STAGE_PREREQUISITES.get(stage, ())
    if not required:
        return
    root = run_dir.resolve()
    missing = [rel for rel in required if not (root / rel).exists()]
    if missing:
        raise FileNotFoundError(
            f"无法在 {root.name} 继续执行 {stage}，缺少前置关键文件：{', '.join(missing)}"
        )


def load_existing_run(
    run_dir: Path,
    *,
    expected_project_id: str | None = None,
    stage: str | None = None,
    readonly: bool = False,
    require_prepared_for_skeleton: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """只读加载已有轮次的冻结快照并校验项目与前置文件，严禁改写快照或默默替换全局模型配置。"""
    target_dir = run_dir.resolve()
    if not target_dir.is_dir():
        raise FileNotFoundError(f"运行目录不存在：{target_dir}")
    layout = RunLayout(target_dir)
    if not layout.task_snapshot.is_file():
        raise FileNotFoundError(f"缺少运行配置快照，无法确认原配置：{layout.task_snapshot}")
    snapshot = read_json(layout.task_snapshot)
    actual_pid = snapshot.get("project_id")
    if expected_project_id and actual_pid != expected_project_id:
        raise ValueError(f"轮次项目不匹配：期望 {expected_project_id}，快照为 {actual_pid}")
    if layout.state_file.is_file():
        state_pid = read_json(layout.state_file).get("project_id")
        if state_pid and actual_pid and state_pid != actual_pid:
            raise ValueError(f"轮次状态与快照项目不一致：state={state_pid}, snapshot={actual_pid}")
    snapshot.setdefault("paths", {})["run_dir"] = str(target_dir)
    snapshot.setdefault("policy", {}).setdefault("context_static_only", True)
    snapshot["paths"].setdefault("cangjie_extra_deps", [])
    snapshot["paths"].setdefault("java_extra_jars", [])

    raw_env = snapshot.get("env_profile")
    if not isinstance(raw_env, str) or not raw_env:
        raise ValueError(f"快照缺少 env_profile：{layout.task_snapshot}")
    env_path = Path(raw_env) if Path(raw_env).is_absolute() else resolve_rel(CONFIGS_DIR, raw_env)
    env_cfg = resolve_env_profile(env_path)
    if stage and not readonly:
        validate_continuation_prerequisites(
            target_dir,
            stage,
            require_prepared_for_skeleton=require_prepared_for_skeleton,
        )
    return snapshot, env_cfg, target_dir


def load_task_and_env(config_path: Path, *, fresh=False, readonly=False) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """兼容旧 --config 入口：完整运行要求空目录；续跑已有轮次优先读取原快照，禁止静默覆盖。"""
    task_cfg, env_cfg = resolve_legacy_task_config(config_path)
    run_dir = Path(task_cfg["paths"]["run_dir"])
    ensure_ascii_path(run_dir, "paths.run_dir")
    layout = RunLayout(run_dir)
    if fresh:
        if run_dir.exists() and any(run_dir.iterdir()):
            raise ValueError(f"完整运行需要空目录，请为 paths.run_dir 指定新目录，保留已有结果 {run_dir}")
        save_run_snapshot(run_dir, task_cfg, env_cfg, overwrite=False)
        return read_json(layout.task_snapshot), env_cfg, run_dir
    if readonly:
        if layout.task_snapshot.is_file():
            return load_existing_run(run_dir, expected_project_id=task_cfg.get("project_id"), readonly=True)
        return task_cfg, env_cfg, run_dir
    # 写入型继续阶段：若快照已存在则沿用原快照，禁止改写历史配置。
    if layout.task_snapshot.is_file():
        return load_existing_run(run_dir, expected_project_id=task_cfg.get("project_id"), readonly=False)
    save_run_snapshot(run_dir, task_cfg, env_cfg, overwrite=False)
    return read_json(layout.task_snapshot), env_cfg, run_dir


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


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _read_optional_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                rows.append(item)
        except ValueError:
            continue
    return rows


def build_results_summary(
    run_dir: Path,
    state: StateStore | None = None,
    *,
    interruption: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """纯只读汇总本轮全量结构化报告（同时驱动 JSON 与 Markdown），缺失日志不填 0，支持中断/部分阶段/历史归档。"""
    root = run_dir.resolve()
    layout = RunLayout(root)

    state_data = state.data if state is not None else (_read_optional_json(layout.state_file) or {})
    stages = state_data.get("stages", {}) if isinstance(state_data, dict) else {}
    slots = state_data.get("slots", {}) if isinstance(state_data, dict) else {}

    snapshot = _read_optional_json(layout.task_snapshot)
    snapshot_rel = "work/task_config.snapshot.json" if snapshot is not None else None
    if snapshot is None:
        alt_task = root / "task.json"
        snapshot = _read_optional_json(alt_task)
        if snapshot is not None:
            snapshot_rel = "task.json"

    project_id = (
        state_data.get("project_id")
        or (snapshot.get("project_id") if isinstance(snapshot, dict) else None)
        or "unknown"
    )
    run_meta = snapshot.get("run_meta", {}) if isinstance(snapshot, dict) else {}
    env_meta = run_meta.get("environment", {}) if isinstance(run_meta, dict) else {}
    code_version = env_meta.get("git_commit") or "unknown"

    # 解析日志：区分“无日志文件(None)”与“日志存在且计为 0”。
    events_path = layout.logs / "events.jsonl"
    events_present = events_path.is_file()
    events = _read_jsonl(events_path) if events_present else []

    metrics_present = layout.agent_metrics.is_file()
    metrics = _read_jsonl(layout.agent_metrics) if metrics_present else []

    event_times = [dt for row in events if (dt := _parse_iso_dt(row.get("timestamp"))) is not None]
    wall_clock_sec = (
        round((max(event_times) - min(event_times)).total_seconds(), 2)
        if len(event_times) >= 2 else None
    )

    stages_timing: dict[str, dict[str, Any]] = {}
    for row in events:
        stg = row.get("stage")
        etype = row.get("type")
        ts = row.get("timestamp")
        if not isinstance(stg, str) or etype not in {"stage_start", "stage_done", "stage_failed", "stage_waiting"}:
            continue
        rec = stages_timing.setdefault(stg, {"started_at": None, "finished_at": None, "wall_clock_sec": None, "status": None})
        if etype == "stage_start" and rec["started_at"] is None:
            rec["started_at"] = ts
        if etype in {"stage_done", "stage_failed", "stage_waiting"}:
            rec["finished_at"] = ts
        rec["status"] = row.get("status") or etype.removeprefix("stage_")
    for stg, meta in stages.items():
        rec = stages_timing.setdefault(stg, {"started_at": None, "finished_at": None, "wall_clock_sec": None, "status": None})
        if isinstance(meta, dict):
            rec["status"] = meta.get("status") or rec["status"]
            if rec["finished_at"] is None and meta.get("updated_at"):
                rec["finished_at"] = meta.get("updated_at")
    for rec in stages_timing.values():
        t0, t1 = _parse_iso_dt(rec["started_at"]), _parse_iso_dt(rec["finished_at"])
        if t0 and t1 and t1 >= t0:
            rec["wall_clock_sec"] = round((t1 - t0).total_seconds(), 2)

    by_stage_attempt_map: dict[tuple[str, int], dict[str, Any]] = {}
    total_tokens: int | None = None
    missing_token_calls = 0
    cumulative_elapsed: float | None = None
    observed_models: set[str] = set()
    if metrics_present:
        cumulative_elapsed = 0.0
        token_sum = 0
        has_any_token = False
        for row in metrics:
            stg = str(row.get("stage") or "unknown")
            att = int(row.get("attempt") or 0)
            elapsed = float(row.get("elapsed_sec") or 0.0)
            cumulative_elapsed += elapsed
            tok = row.get("tokens_used")
            if isinstance(tok, (int, float)):
                token_sum += int(tok)
                has_any_token = True
            else:
                missing_token_calls += 1
            model = row.get("model")
            if isinstance(model, str) and model:
                observed_models.add(model)
            bucket = by_stage_attempt_map.setdefault((stg, att), {
                "stage": stg,
                "attempt": att,
                "calls": 0,
                "ok_calls": 0,
                "rescued_calls": 0,
                "failed_calls": 0,
                "cumulative_elapsed_sec": 0.0,
                "tokens_used": 0,
                "missing_token_calls": 0,
                "models": set(),
            })
            bucket["calls"] += 1
            status_val = str(row.get("status") or "")
            if status_val == "ok_rescued" or row.get("rescued"):
                bucket["rescued_calls"] += 1
                bucket["ok_calls"] += 1
            elif status_val == "ok":
                bucket["ok_calls"] += 1
            else:
                bucket["failed_calls"] += 1
            bucket["cumulative_elapsed_sec"] = round(bucket["cumulative_elapsed_sec"] + elapsed, 2)
            if isinstance(tok, (int, float)):
                bucket["tokens_used"] += int(tok)
            else:
                bucket["missing_token_calls"] += 1
            if isinstance(model, str) and model:
                bucket["models"].add(model)
        cumulative_elapsed = round(cumulative_elapsed, 2)
        total_tokens = token_sum if has_any_token else None

    by_stage_attempt = [
        {
            **row,
            "tokens_used": None if row["missing_token_calls"] == row["calls"] else row["tokens_used"],
            "models": sorted(row["models"]),
        }
        for _, row in sorted(by_stage_attempt_map.items())
    ]

    # 检测是否复用历史材料/译文，防止将增量复验 Token 误作从零运行总成本。
    metric_stages = {str(r.get("stage") or "") for r in metrics}
    metric_times = [dt for r in metrics if (dt := _parse_iso_dt(r.get("timestamp"))) is not None]
    slot_times = [dt for row in slots.values() if isinstance(row, dict) and (dt := _parse_iso_dt(row.get("updated_at"))) is not None]
    reused_reasons: list[str] = []
    if isinstance(snapshot, dict) and (snapshot.get("policy") or {}).get("reviewed_project_dir"):
        reused_reasons.append("配置指定了 policy.reviewed_project_dir 复用历史项目材料")
    if isinstance(run_meta, dict) and run_meta.get("reused_history") is True:
        reused_reasons.append("run_meta 标记复用历史材料")
    if metrics_present and metrics:
        if stages.get("prepare", {}).get("status") == "done" and "project_materials" not in metric_stages:
            reused_reasons.append("prepare 已完成但本轮 agent_metrics.jsonl 无 project_materials 调用记录")
        if stages.get("05_cangjie_skeleton", {}).get("status") == "done" and "05_skeleton" not in metric_stages:
            reused_reasons.append("05_cangjie_skeleton 已完成但本轮 agent_metrics.jsonl 无 05_skeleton 调用记录")
        if metric_times and slot_times and (min(metric_times) - min(slot_times)).total_seconds() > 60:
            reused_reasons.append("存在早于本轮首个模型调用的已译槽位时间戳，属复用历史译文")

    if reused_reasons:
        reused_history = "yes"
        cost_scope = "incremental_reused"
        cost_note = "本轮复用了历史材料或译文，以下 Token/调用数仅为增量消耗，不可当作从零运行总成本。"
    elif metrics_present and "project_materials" in metric_stages and "05_skeleton" in metric_stages:
        reused_history = "no"
        cost_scope = "full_from_scratch" if stages.get("verification") else "partial_from_scratch"
        cost_note = "本轮包含项目约定与骨架调用记录。"
    else:
        reused_history = "unknown"
        cost_scope = "partial_or_unknown"
        cost_note = "无法从当前产物确认是否从零运行（部分阶段未执行或日志不全）。"

    handoff_files = sorted(p.name for p in layout.handoff_dir.glob("*_handoff.json")) if layout.handoff_dir.is_dir() else []
    manual_intervention = (
        run_meta.get("manual_intervention")
        if isinstance(run_meta, dict) and "manual_intervention" in run_meta
        else ("possible_chat_handoff" if handoff_files else "unknown")
    )

    codex_cfg = snapshot.get("codex", {}) if isinstance(snapshot, dict) else {}
    configured_models = {
        k: codex_cfg.get(k)
        for k in ("draft_model", "skeleton_model", "translation_model", "fix_model")
        if codex_cfg.get(k)
    }

    # 输入到译文统计 + 06~10 清单链接
    cand_audit_path = layout.scope_dir / "candidate_audit.json"
    selected_path = layout.scope_dir / "selected_tests.json"
    members_path = layout.java_skeleton_dir / "members.json"
    mapping_path = layout.cangjie_skeleton_dir / "member_mapping.json"
    member_audit_path = layout.cangjie_skeleton_dir / "member_audit.json"
    delivery_path = layout.fragment_dir / "delivery_manifest.json"
    lookup_audit_path = layout.fragment_dir / "symbol_lookup_audit.json"
    extra_ctx_path = layout.fragment_dir / "extra_context.json"
    assembly_path = layout.fragment_dir / "assembly_report.json"

    cand_audit = _read_optional_json(cand_audit_path) or {}
    selected = _read_optional_json(selected_path) or {}
    trans_cfg = _read_optional_json(layout.translation_config) or {}
    members_doc = _read_optional_json(members_path) or {}
    mapping_doc = _read_optional_json(mapping_path)
    member_audit = _read_optional_json(member_audit_path) or {}
    assembly_doc = _read_optional_json(assembly_path) or {}

    compile_rep = _read_optional_json(layout.compile_report) or {}
    cj_run_rep = _read_optional_json(layout.cangjie_run_report) or {}
    raw_comp_rep = _read_optional_json(layout.comparison_report) or {}
    comp_rep = raw_comp_rep if (not compile_rep or compile_rep.get("status") == "ok") else {}
    java_rep = _read_optional_json(layout.java_baseline_report) or {}
    mut_rep = _read_optional_json(layout.mutation_report) or {}
    verif_rep = _read_optional_json(layout.results_reports / "verification.json") or {}
    verif_hist = _read_optional_json(layout.runtime_build_dir / "verification_history.json") or {}

    status_counts: dict[str, int] = {}
    for info in slots.values():
        if isinstance(info, dict):
            st = info.get("status", "unknown")
            status_counts[st] = status_counts.get(st, 0) + 1

    # 若存在已保存的 slot_status.json 而 state.json 缺失 slots，作为只读兜底。
    saved_slot_status = _read_optional_json(layout.slot_status_report) or {}
    if not status_counts and saved_slot_status.get("status_counts"):
        status_counts = dict(saved_slot_status["status_counts"])

    selected_test_count = (
        selected.get("counts", {}).get("selected_tests")
        if selected else (
            len(trans_cfg["test_files"]) if isinstance(trans_cfg.get("test_files"), list)
            else stages.get("01_test_scope", {}).get("selected_tests")
        )
    )
    support_file_count = (
        selected.get("counts", {}).get("support_files")
        if selected else (
            len(trans_cfg["test_support_files"]) if isinstance(trans_cfg.get("test_support_files"), list)
            else stages.get("01_test_scope", {}).get("support_files")
        )
    )
    source_member_count = (
        members_doc.get("summary", {}).get("members")
        or member_audit.get("summary", {}).get("source_members")
        or stages.get("02_java_skeleton", {}).get("members")
    )
    execution_entries = (
        member_audit.get("summary", {}).get("invocations", {}).get("total")
        or (len(members_doc["test_invocations"]) if members_doc.get("test_invocations") else None)
        or (len(java_rep["cases"]) if java_rep.get("cases") else None)
        or (len(raw_comp_rep["items"]) if raw_comp_rep.get("items") else None)
    )

    helper_slots: int | None = None
    if isinstance(mapping_doc, list) and members_doc.get("members"):
        role_by_mid = {m["id"]: m.get("role", "") for m in members_doc["members"]}
        helper_slots = sum(
            1 for row in mapping_doc
            if row.get("slot_id") and not str(role_by_mid.get(row.get("source_member_id"), "")).startswith("test")
        )

    isolated_raw = (
        assembly_doc.get("isolated_slots")
        if "isolated_slots" in assembly_doc
        else stages.get("07_fragment_translation", {}).get("isolated_slots")
    )
    isolated_count = len(isolated_raw) if isinstance(isolated_raw, list) else (int(isolated_raw) if isinstance(isolated_raw, int) else None)
    completed_slots = sum(status_counts.get(k, 0) for k in ("translated", "pass_verified", "pass_weak_warning"))
    total_slots = len(slots) if slots else saved_slot_status.get("total_slots")

    # 验证结果：严格区分“未运行”与“失败”。
    java_counts = java_rep.get("counts", {}) if java_rep else None
    if not java_rep:
        java_state = "not_run"
    elif java_rep.get("status") == "ok" and (java_counts or {}).get("failed", 0) == 0:
        java_state = "passed"
    else:
        java_state = str(java_rep.get("status") or "failed")

    if not compile_rep:
        compile_state = "not_run"
        compile_errors = None
    else:
        compile_state = str(compile_rep.get("status") or "unknown")
        compile_errors = sum(1 for d in compile_rep.get("diagnostics", []) if d.get("severity") == "error")

    if not cj_run_rep or compile_state not in {"ok", "not_run"}:
        cj_exec_state = "not_run"
        cj_executed_total = None
        cj_executed_passed = None
    else:
        cj_cases = cj_run_rep.get("cases", {})
        cj_executed_total = cj_run_rep.get("discovered_cases") if cj_run_rep.get("discovered_cases") is not None else len(cj_cases)
        cj_executed_passed = sum(1 for v in cj_cases.values() if v == "passed")
        cj_exec_state = "passed" if (cj_run_rep.get("exit_code") == 0 and cj_executed_total and cj_executed_passed == cj_executed_total) else "failed"

    tiers = comp_rep.get("tier_counts") if comp_rep else None
    rate = comp_rep.get("migratable_pass_rate") if comp_rep else None
    scope_passed = (
        (tiers.get("PASS_VERIFIED", 0) + tiers.get("PASS_WEAK_WARNING", 0))
        if isinstance(tiers, dict) else None
    )
    total_selected_scope = (
        len(java_rep["cases"]) if java_rep.get("cases")
        else (len(comp_rep["items"]) if comp_rep.get("items") else execution_entries)
    )
    deferred_count = status_counts.get("deferred", 0) if status_counts else None
    unsupported_count = (
        status_counts.get("unsupported", 0)
        if "unsupported" in status_counts
        else (tiers.get("BLOCKED_UNSUPPORTED") if isinstance(tiers, dict) else None)
    )

    attempts = verif_hist.get("attempts", []) if isinstance(verif_hist, dict) else []
    compile_error_progression = [
        sum(1 for d in (a.get("outcome") or {}).get("compile", {}).get("diagnostics", []) if d.get("severity") == "error")
        for a in attempts
    ] if attempts else None

    verify_stage = stages.get("verification", {})
    fix_rounds = (
        verify_stage.get("rounds")
        if "rounds" in verify_stage
        else (verif_rep.get("round") if "round" in verif_rep else (max(0, len(attempts) - 1) if attempts else None))
    )

    runtime_status = verify_stage.get("runtime") or verif_rep.get("runtime") or ("not_run" if compile_state == "not_run" else ("passed" if cj_exec_state == "passed" else "failed"))
    static_status = verify_stage.get("static") or verif_rep.get("static") or "not_run"
    unresolved_reasons = list(verify_stage.get("issues") or verif_rep.get("unresolved") or [])

    if interruption:
        overall_status = "interrupted"
        reason_text = interruption.get("reason") or interruption.get("message") or "执行中断"
        if reason_text not in unresolved_reasons:
            unresolved_reasons.append(f"中断（{interruption.get('stage', 'unknown')}）：{reason_text}")
    elif verify_stage.get("status"):
        overall_status = str(verify_stage["status"])
    elif verif_rep.get("status"):
        overall_status = str(verif_rep["status"])
    elif any(isinstance(v, dict) and v.get("status") == "failed" for v in stages.values()):
        overall_status = "failed"
    elif any(isinstance(v, dict) and v.get("status") in {"running", "waiting"} for v in stages.values()):
        overall_status = "interrupted"
    elif stages:
        overall_status = "partial"
    else:
        overall_status = "not_verified"

    if overall_status == "incomplete" and runtime_status == "passed" and static_status in {"unavailable", "incomplete"}:
        exit_semantics = "运行验证全部通过，但静态验证未启用或未完成，总状态按既有口径记为 incomplete（CLI 返回码 2），不可仅凭退出码判定翻译失败。"
    elif overall_status == "interrupted":
        exit_semantics = "任务在完成全部阶段前中断、失败或等待交接；本报告反映截至中断时刻的真实进度与消耗。"
    elif overall_status == "passed":
        exit_semantics = "运行验证与静态验证均通过（CLI 返回码 0）。"
    elif overall_status == "failed":
        exit_semantics = "存在未解决的编译/运行/受阻/隔离问题（CLI 返回码 1），详见未完成原因列表。"
    else:
        exit_semantics = "仅执行了部分阶段，尚未进入完整验证。"

    batch_history = _read_optional_json(layout.fragment_dir / "batch_history.json") or {}
    batch_stats = None
    if isinstance(batch_history, dict) and batch_history:
        batches = list(batch_history.values())
        sizes = [int(b.get("packet_bytes") or 0) for b in batches]
        batch_stats = {
            "total_batches": len(batches),
            "infra_batches": sum(1 for b in batches if b.get("kind") == "infra"),
            "min_bytes": min(sizes),
            "median_bytes": statistics.median(sizes),
            "max_bytes": max(sizes),
            "max_slots_per_batch": max((len(b.get("slot_ids") or []) for b in batches), default=0),
            "max_source_lines_per_batch": max((int(b.get("source_lines") or 0) for b in batches), default=0),
        }

    test_files = sorted(p.name for p in layout.results_tests.glob("*.cj")) if layout.results_tests.is_dir() else []

    def _rel_if_exists(path: Path) -> str | None:
        return path.relative_to(root).as_posix() if path.exists() else None

    return {
        "schema_version": "1.0",
        "identity": {
            "project_id": project_id,
            "run_name": root.name,
            "code_version": code_version,
            "snapshot_path": snapshot_rel,
            "configured_models": configured_models or "unknown",
            "observed_models": sorted(observed_models) if observed_models else None,
            "reused_history": reused_history,
            "reused_reasons": reused_reasons,
            "manual_intervention": manual_intervention,
            "updated_at": state_data.get("updated_at") or now_iso(),
        },
        "timing_and_cost": {
            "events_log_present": events_present,
            "metrics_log_present": metrics_present,
            "wall_clock_sec": wall_clock_sec,
            "agent_calls": len(metrics) if metrics_present else None,
            "agent_cumulative_elapsed_sec": cumulative_elapsed,
            "total_tokens": total_tokens,
            "missing_token_calls": missing_token_calls if metrics_present else None,
            "cost_scope": cost_scope,
            "cost_note": cost_note,
            "stages_timing": stages_timing,
            "by_stage_and_attempt": by_stage_attempt,
        },
        "pipeline_counts": {
            "candidate_files": cand_audit.get("audit_summary", {}).get("total_candidates") if cand_audit else None,
            "selected_test_files": selected_test_count,
            "support_files": support_file_count,
            "execution_entries": execution_entries,
            "source_members": source_member_count,
            "total_slots": total_slots,
            "helper_slots": helper_slots,
            "completed_slots": completed_slots if status_counts else None,
            "isolated_slots": isolated_count,
            "slot_status_counts": status_counts,
            "published_test_files": test_files,
            "batch_stats": batch_stats,
            "manifests": {
                "candidate_audit": _rel_if_exists(cand_audit_path),
                "member_audit": _rel_if_exists(member_audit_path),
                "delivery_manifest": _rel_if_exists(delivery_path),
                "symbol_lookup_audit": _rel_if_exists(lookup_audit_path),
                "extra_context": _rel_if_exists(extra_ctx_path),
                "slot_status": _rel_if_exists(layout.slot_status_report),
                "materials_index": _rel_if_exists(layout.materials / "index.json"),
            },
        },
        "verification": {
            "overall_status": overall_status,
            "runtime_status": runtime_status,
            "static_status": static_status,
            "exit_code_semantics": exit_semantics,
            "unresolved_reasons": unresolved_reasons,
            "interruption": interruption,
            "java_baseline": {
                "state": java_state,
                "counts": java_counts,
                "total_cases": len(java_rep["cases"]) if java_rep.get("cases") else None,
            },
            "cangjie_compile": {
                "state": compile_state,
                "error_count": compile_errors,
                "failed_slots": compile_rep.get("failed_slots", []) if compile_rep else None,
            },
            "cangjie_execution": {
                "state": cj_exec_state,
                "executed_passed": cj_executed_passed,
                "executed_total": cj_executed_total,
            },
            "reconciliation": {
                "scope_passed": scope_passed,
                "total_selected_scope": total_selected_scope,
                "eligible_methods": rate.get("eligible_methods") if isinstance(rate, dict) else None,
                "migratable_pass_rate": rate.get("rate") if isinstance(rate, dict) else None,
                "tier_counts": tiers,
                "deferred_count": deferred_count,
                "unsupported_count": unsupported_count,
                "confirmed_target_behavior_diffs": (
                    sum(1 for item in comp_rep.get("items", []) if item.get("target_behavior_diff"))
                    if comp_rep else None
                ),
            },
            "fix_rounds": fix_rounds,
            "compile_error_progression": compile_error_progression,
            "mutation": {
                "state": "ok" if mut_rep else "not_run",
                "killed": mut_rep.get("killed") if mut_rep else None,
                "valid_mutants": mut_rep.get("valid_mutants") if mut_rep else None,
                "score": mut_rep.get("mutation_score") if mut_rep else None,
            },
        },
        "stages": stages,
    }


def render_summary_markdown(summary: dict[str, Any]) -> str:
    """由同一份结构化汇总渲染 Markdown 报告，保留缺失数据的真实语义。"""
    ident = summary["identity"]
    cost = summary["timing_and_cost"]
    counts = summary["pipeline_counts"]
    verif = summary["verification"]
    rec = verif["reconciliation"]

    def _fmt(val: Any, suffix: str = "") -> str:
        return f"{val}{suffix}" if val is not None else "未知 / 缺失"

    lines = [
        f"# 迁移与验证汇总报告 (`{ident['project_id']}` · `{ident['run_name']}`)",
        "",
        "## 1. 实验身份",
        f"- 项目与轮次：`{ident['project_id']}` / `{ident['run_name']}`（更新时间：`{ident['updated_at']}`）",
        f"- 代码版本：`{ident['code_version']}`；配置快照：`{ident['snapshot_path'] or '缺失'}`",
        f"- 模型配置：`{json.dumps(ident['configured_models'], ensure_ascii=False)}`",
        f"- 历史材料复用：`{ident['reused_history']}`；人工干预：`{ident['manual_intervention']}`",
    ]
    if ident["reused_reasons"]:
        lines.append(f"- 复用依据：{'；'.join(ident['reused_reasons'])}")

    lines += [
        "",
        "## 2. 时间与消耗",
        f"- 墙钟总耗时（来自 `logs/events.jsonl`）：`{_fmt(cost['wall_clock_sec'], 's')}`",
        f"- 并发调用累计耗时（来自 `logs/agent_metrics.jsonl`）：`{_fmt(cost['agent_cumulative_elapsed_sec'], 's')}`（调用次数：`{_fmt(cost['agent_calls'])}`）",
        f"- CLI Token 统计：`{_fmt(cost['total_tokens'])}`（口径：`{cost['cost_scope']}`）",
        f"- 成本说明：{cost['cost_note']}",
    ]
    if cost["by_stage_and_attempt"]:
        lines.append("- 分阶段与尝试统计：")
        for row in cost["by_stage_and_attempt"]:
            lines.append(
                f"  - `{row['stage']}` (attempt={row['attempt']}): calls={row['calls']}, ok={row['ok_calls']}, "
                f"elapsed={row['cumulative_elapsed_sec']}s, tokens={_fmt(row['tokens_used'])}, models={row['models']}"
            )

    lines += [
        "",
        "## 3. 输入到译文规模与可追溯清单",
        f"- 候选文件：`{_fmt(counts['candidate_files'])}`；选中测试文件：`{_fmt(counts['selected_test_files'])}`；支持文件：`{_fmt(counts['support_files'])}`",
        f"- 执行入口：`{_fmt(counts['execution_entries'])}`；源成员：`{_fmt(counts['source_members'])}`；总槽位：`{_fmt(counts['total_slots'])}`；辅助槽位：`{_fmt(counts['helper_slots'])}`",
        f"- 已完成槽位：`{_fmt(counts['completed_slots'])}`；装配隔离槽位：`{_fmt(counts['isolated_slots'])}`",
        f"- 槽位状态分布：`{json.dumps(counts['slot_status_counts'], ensure_ascii=False)}`",
        f"- 最终测试文件（`results/tests/`）：`{', '.join(counts['published_test_files']) if counts['published_test_files'] else '(尚未生成)'}`",
    ]
    if counts["batch_stats"]:
        bs = counts["batch_stats"]
        lines.append(
            f"- Batch 共 {bs['total_batches']} 包，基建 {bs['infra_batches']} 包，"
            f"包体最小 / 中位 / 最大 {bs['min_bytes']} / {bs['median_bytes']:g} / {bs['max_bytes']} 字节，"
            f"每包最多 {bs['max_slots_per_batch']} 个槽位、{bs['max_source_lines_per_batch']} 行 Java 代码"
        )
    lines.append("- 可追溯清单链接：")
    for name, rel in counts["manifests"].items():
        lines.append(f"  - `{name}`: `{rel or '(未生成)'}`")

    lines += [
        "",
        "## 4. 验证结果与状态语义",
        f"- 综合结论：`{verif['overall_status']}`（运行：`{verif['runtime_status']}`，静态：`{verif['static_status']}`）",
        f"- 退出码与状态说明：{verif['exit_code_semantics']}",
        f"- Java 基线：`{verif['java_baseline']['state']}`（counts=`{json.dumps(verif['java_baseline']['counts'], ensure_ascii=False) if verif['java_baseline']['counts'] is not None else '未运行'}`）",
        f"- 仓颉编译：`{verif['cangjie_compile']['state']}`（错误数：`{_fmt(verif['cangjie_compile']['error_count'])}`）",
        f"- 仓颉实际执行：`{verif['cangjie_execution']['state']}`（已执行通过：`{_fmt(verif['cangjie_execution']['executed_passed'])}/{_fmt(verif['cangjie_execution']['executed_total'])}`）",
        f"- 原选中范围对账：`{_fmt(rec['scope_passed'])}/{_fmt(rec['total_selected_scope'])}`（暂缓：`{_fmt(rec['deferred_count'])}`，模型判不支持：`{_fmt(rec['unsupported_count'])}`）",
    ]
    if rec["eligible_methods"] is not None:
        pct = f"{rec['migratable_pass_rate']:.2%}" if rec["migratable_pass_rate"] is not None else "无可迁移方法"
        lines.append(f"- 可迁移测试通过率：`{rec['scope_passed']}/{rec['eligible_methods']}`（{pct}）")
    if rec["tier_counts"] is not None:
        lines.append(f"- 运行对账 7 档分级：`{json.dumps(rec['tier_counts'], ensure_ascii=False)}`")
    if verif["fix_rounds"] is not None:
        lines.append(f"- 修复轮数：`{verif['fix_rounds']}`")
    if verif["compile_error_progression"]:
        lines.append(f"- 编译诊断错误数（初轮及反馈重译后）：`{' → '.join(map(str, verif['compile_error_progression']))}`")
    if rec["confirmed_target_behavior_diffs"] is not None:
        lines.append(f"- 运行结果差异中已确认的目标业务行为差异：`{rec['confirmed_target_behavior_diffs']}` 项")
    if verif["mutation"]["state"] == "ok":
        mut = verif["mutation"]
        lines.append(f"- 轻量变异检出：`killed={mut['killed']}/{mut['valid_mutants']}, score={mut['score']}`")
    else:
        lines.append("- 轻量变异检出：`未运行`")
    if verif["unresolved_reasons"]:
        lines.append("- 未完成 / 阻塞原因：")
        lines.extend(f"  - {item}" for item in verif["unresolved_reasons"])

    lines += [
        "",
        "## 5. 各阶段执行记录",
        *([f"- **{k}**: `{json.dumps(v, ensure_ascii=False)}`" for k, v in summary["stages"].items()] or ["- (暂无阶段记录)"]),
    ]
    return "\n".join(lines) + "\n"


def write_results_summary(
    run_dir: Path,
    state: StateStore | None = None,
    *,
    interruption: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish `results/reports/slot_status.json`, `results/reports/summary.json`, and `results/summary_report.md`."""
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()

    state_data = state.data if state is not None else (_read_optional_json(layout.state_file) or {"project_id": "unknown", "updated_at": now_iso(), "stages": {}, "slots": {}})
    slots = state_data.get("slots", {})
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
            "project_id": state_data.get("project_id", "unknown"),
            "updated_at": state_data.get("updated_at", now_iso()),
            "total_slots": len(slot_rows),
            "status_counts": status_counts,
            "slots": slot_rows,
        },
    )

    summary = build_results_summary(run_dir, state=state, interruption=interruption)
    write_json(layout.summary_json, summary)
    write_text(layout.summary_report, render_summary_markdown(summary))
    return summary
