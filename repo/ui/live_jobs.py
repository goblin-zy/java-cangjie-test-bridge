"""Run one controller process and bridge its durable events to SSE."""
from __future__ import annotations

from collections import deque
from dataclasses import replace
import json
import os
from pathlib import Path
import signal
import subprocess
import threading
import time
from uuid import uuid4

from artifacts import REPO, bounded, read_json, strip_ansi
from common import allocate_run_dir


WATCH = (
    "materials", "work/00-precheck/precheck_report.json", "work/state.json",
    "work/02-java-skeleton/members.json", "work/05-cangjie-skeleton/packets",
    "work/05-cangjie-skeleton/member_mapping.json", "work/07-fragment-translation/results",
    "work/07-fragment-translation/batch_history.json", "work/07-fragment-translation/slot_lines.json",
    "work/08-runtime-build/verification_history.json", "logs/agent_metrics.jsonl",
    "results/tests", "results/reports/compile_report.json", "results/reports/comparison_report.json",
    "results/reports/mutation_report.json", "results/reports/summary.json",
)


class Job:
    def __init__(self, project, command, batch, *, is_new_run=False):
        self.id = uuid4().hex
        self.project = project
        self.command = command
        self.batch = batch
        self.is_new_run = is_new_run
        self.started = time.monotonic()
        self.events = deque(maxlen=8000)
        self.condition = threading.Condition()
        self.sequence = 0
        self.done = False
        self.stopping = False
        self.process = None
        self.thread = None
        self.control = threading.Lock()

    def summary(self):
        return {"job_id": self.id, "project_id": self.project.id, "run_name": self.project.run.name,
                "cmd": self.command, "elapsed_sec": round(time.monotonic() - self.started, 2),
                "stopping": self.stopping, "batch_max_methods": self.batch}

    def publish(self, name, payload):
        with self.condition:
            self.sequence += 1
            self.events.append((self.sequence, name, payload))
            self.done = self.done or name == "done"
            self.condition.notify_all()

    def request_stop(self):
        with self.control:
            if self.done or self.stopping or (self.process is not None and self.process.poll() is not None):
                return False
            self.stopping = True
            self.publish("stopping", self.summary())
            try:
                if self.process:
                    process = self.process
                    if os.name == "nt":
                        command = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
                        killed = subprocess.run([str(command), "/PID", str(process.pid), "/T", "/F"],
                                                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
                                                check=False, timeout=12)
                        if killed.returncode and process.poll() is None:
                            raise OSError("Windows 无法终止任务进程树")
                    else:
                        os.killpg(process.pid, signal.SIGTERM)
            except (OSError, subprocess.TimeoutExpired):
                self.stopping = False
                raise
        return True


def file_stamp(path):
    try:
        meta = path.stat()
        return meta.st_mtime_ns, meta.st_size
    except FileNotFoundError:
        return None


def tail_events(job, path, offset, finished):
    watched = [bounded(job.project.run, item) for item in WATCH]
    stamps = [file_stamp(path) for path in watched]
    next_scan = time.monotonic() + .4
    while True:
        try:
            with path.open("rb") as stream:
                if path.stat().st_size < offset:
                    offset = 0
                stream.seek(offset)
                while line := stream.readline():
                    if not line.endswith(b"\n"):
                        break
                    offset = stream.tell()
                    try:
                        record = json.loads(line.decode("utf-8-sig"))
                    except (UnicodeError, ValueError):
                        continue
                    event = record.get("type")
                    if isinstance(event, str) and event.replace("_", "").isalnum():
                        job.publish(event, record)
        except FileNotFoundError:
            pass
        if time.monotonic() >= next_scan or finished.is_set():
            current = [file_stamp(path) for path in watched]
            changed = [str(path.relative_to(job.project.run).as_posix()) for index, path in enumerate(watched)
                       if stamps[index] != current[index]]
            if changed:
                job.publish("workspace_changed", {"artifacts": changed})
            stamps = current
            next_scan = time.monotonic() + .4
        if finished.wait(.08):
            if not path.is_file() or path.stat().st_size <= offset:
                break
            # Drain the final event records. An interrupted writer can leave
            # a trailing partial record which must never be sent as an event.
            with path.open("rb") as stream:
                stream.seek(offset)
                if not stream.readline().endswith(b"\n"):
                    break


class Jobs:
    def __init__(self, runs, prepare, python, orchestrator):
        self.runs = runs
        self.prepare = prepare
        self.python = python
        self.orchestrator = orchestrator
        self.jobs = {}
        self.active = None
        self.lock = threading.Lock()

    def submit(self, project, command, run_name, batch, *, custom_run_name=None):
        with self.lock:
            if self.active:
                return self.active, False
            is_new_run = False
            if command == "check":
                # 预检查不占用正式轮次目录。
                is_new_run = False
            elif command == "run" or run_name == "new":
                if custom_run_name:
                    run = bounded(self.runs, Path(project.id) / custom_run_name)
                    run.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        run.mkdir(parents=False, exist_ok=False)
                    except FileExistsError as exc:
                        raise ValueError(f"轮次名称已存在：{custom_run_name}，请换一个名称") from exc
                else:
                    # 与 CLI 复用 03 的原子递增轮次分配（run-001），保持目录为空。
                    run = bounded(self.runs, allocate_run_dir(project.id, runs_dir=self.runs))
                project = replace(project, run=run)
                is_new_run = True
            elif run_name:
                project = project.with_run(run_name)
            elif not project.run.is_dir():
                run = bounded(self.runs, allocate_run_dir(project.id, runs_dir=self.runs))
                project = replace(project, run=run)
                is_new_run = True
            job = Job(project, command, batch, is_new_run=is_new_run)
            self.jobs[job.id] = self.active = job
            if len(self.jobs) > 30:
                del self.jobs[next(iter(self.jobs))]
            job.thread = threading.Thread(target=self.execute, args=(job,), daemon=True)
            job.thread.start()
            return job, True

    def get(self, job_id):
        with self.lock:
            return self.jobs.get(job_id)

    def active_for(self, project):
        with self.lock:
            if self.active and self.active.project.run == project.run:
                return self.active.summary()
        return None

    def stop(self, job_id):
        job = self.get(job_id)
        return job.request_stop() if job else None

    def shutdown(self):
        with self.lock:
            job = self.active
        if job:
            try:
                job.request_stop()
            finally:
                job.thread.join(15)

    def execute(self, job):
        project = job.project
        rc = 1
        lines = deque(maxlen=100)
        finished = threading.Event()
        tail = None
        job.publish("start", job.summary())
        try:
            cfg, env = self.prepare(self.runs, project, job.command, job.batch,
                                    is_new_run=job.is_new_run, job_id=job.id)
            events = bounded(project.run, "logs/events.jsonl")
            offset = events.stat().st_size if events.is_file() else 0
            cmd = [str(self.python), "-u", str(self.orchestrator), job.command, "--config", str(cfg)]
            options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
            with job.control:
                if job.stopping:
                    return
                job.process = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=subprocess.PIPE,
                                               stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                               errors="replace", **options)
            tail = threading.Thread(target=tail_events, args=(job, events, offset, finished), daemon=True)
            tail.start()
            job.publish("output", {"line": f"$ python orchestrator/orchestrator.py {job.command} --config {cfg.name}"})
            with job.process.stdout:
                for raw in job.process.stdout:
                    line = strip_ansi(raw.rstrip("\n"))
                    lines.append(line)
                    job.publish("output", {"line": line})
            rc = job.process.wait()
        except (OSError, ValueError, KeyError) as exc:
            job.publish("output", {"line": f"启动失败 · {exc}"})
        finally:
            finished.set()
            if tail:
                tail.join(2)
            if rc or job.stopping:
                stage_state = read_json(project.run, "work/state.json", {}).get("stages", {})
                for stage, entry in stage_state.items():
                    if entry.get("status") == "running":
                        job.publish("stage_failed", {"stage": stage, "status": "stopped" if job.stopping else "failed"})
            result = {**job.summary(), "exit_code": rc, "stopped": job.stopping,
                      "handoff_pending": any('"mode": "chat_handoff"' in line for line in lines)}
            if job.command != "check" and project.run.is_dir():
                try:
                    record = bounded(project.run, "work/ui/last_job.json")
                    record.parent.mkdir(parents=True, exist_ok=True)
                    staged = record.with_name(f"last_job.{job.id}.tmp")
                    staged.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
                    staged.replace(record)
                except OSError as exc:
                    job.publish("output", {"line": f"作业状态落盘失败 · {exc}"})
            with self.lock:
                self.active = None
                job.publish("done", result)
