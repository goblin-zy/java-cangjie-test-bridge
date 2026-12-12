"""Common utilities: portable config loading, atomic I/O, hashing, process execution, and state.json."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any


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


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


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
    """Standard 3-partition directory layout under <RUN_DIR> (`results/`, `work/`, `logs/`)."""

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
        self.preflight_dir = self.work / "00-preflight"
        self.java_baseline_dir = self.work / "01-java-baseline"
        self.java_skeleton_dir = self.work / "02-java-skeleton"
        self.context_dir = self.work / "03-context"
        self.cangjie_skeleton_dir = self.work / "05-cangjie-skeleton"
        self.fragment_dir = self.work / "07-fragment-translation"
        self.runtime_build_dir = self.work / "08-runtime-build"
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
        for d in (self.results, self.results_tests, self.results_reports, self.work, self.logs):
            d.mkdir(parents=True, exist_ok=True)


def load_task_and_env(config_path: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """Load task_config.json and env_profile.json, resolving all relative paths portably."""
    cfg_file = config_path.resolve()
    cfg_dir = cfg_file.parent
    task_cfg = read_json(cfg_file)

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
    for key in ("jtcc_index", "jtcc_source_links", "jtcc_release"):
        if paths.get(key):
            paths[key] = str(resolve_rel(cfg_dir, paths[key]))

    run_dir = Path(paths["run_dir"])
    ensure_ascii_path(run_dir, "paths.run_dir")
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()
    write_json(layout.task_snapshot, task_cfg)
    return task_cfg, env_cfg, run_dir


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


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
    log_file: Path | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        input=stdin_text,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
    )
    if log_file is not None:
        body = (
            f"$ {' '.join(cmd)}\n"
            f"[cwd] {cwd or Path.cwd()}\n"
            f"[exit_code] {proc.returncode}\n"
            f"--- stdout ---\n{proc.stdout}\n"
            f"--- stderr ---\n{proc.stderr}\n"
        )
        write_text(log_file, body)
    return proc


class StateStore:
    """Atomic checkpoint manager persisted at <RUN_DIR>/work/state.json."""

    def __init__(self, run_dir: Path, project_id: str) -> None:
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
        self.data["stages"][stage] = {"status": status, "updated_at": now_iso(), **meta}
        self.save()

    def update_slot(self, slot_id: str, **fields: Any) -> None:
        slot = self.data["slots"].setdefault(slot_id, {})
        slot.update(fields)
        slot["updated_at"] = now_iso()
        self.save()
