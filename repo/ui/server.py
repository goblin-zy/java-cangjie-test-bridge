"""Loopback-only HTTP and SSE controller for the local defense console."""
from __future__ import annotations

import argparse
import ctypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urlsplit

from artifacts import CONFIGS, ENV, IDENTIFIER, LOG_FILES, REPO, RUN_NAME, RUNS, WORKSPACE
from artifacts import bounded, discover, read_json, tail_log
from live_jobs import Jobs
from workbench import files_for_stage, preview_file, snapshot


STATIC = (Path(__file__).resolve().parent / "static").resolve()
ASSETS = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/styles.css": ("styles.css", "text/css"), "/app.js": ("app.js", "application/javascript"),
          "/workbench.js": ("workbench.js", "application/javascript")}
COMMANDS = frozenset({"run", "discover", "prepare", "skeleton", "translate", "verify", "mutate"})
PYTHON = ENV / "python" / "python.exe"
ORCHESTRATOR = REPO / "orchestrator" / "orchestrator.py"
WINDOWS_TARGET = "windows_x86_64_cjnative"


def usable_sdk(home: Path) -> bool:
    return (home / "bin/cjc.exe").is_file() and (home / "bin/libcangjie-runtime.dll").is_file()


def local_sdk(runs: Path, original: Path) -> Path:
    if os.name != "nt" or usable_sdk(original):
        return original
    # Reuse a prepared Windows SDK already used by the controller if present.
    for sdk in sorted(runs.glob("*/run-*/work/.tool_cache/cangjie-sdk")):
        if sdk.resolve().is_relative_to(runs) and usable_sdk(sdk):
            return sdk.resolve()
    sdk = bounded(runs, "_ui_cache/cangjie-sdk")
    ready = bounded(sdk, ".ui-ready")
    if not ready.is_file():
        shutil.copytree(original, sdk, dirs_exist_ok=True)
        runtime = sdk / "runtime/lib" / WINDOWS_TARGET
        for dll in runtime.glob("*.dll"):
            shutil.copy2(dll, sdk / "bin" / dll.name)
        if not usable_sdk(sdk):
            raise ValueError("隔离 SDK 缺少仓颉编译器或运行库")
        ready.touch()
    return sdk


def prepare_job(runs, project, command, batch_max_methods):
    task = dict(project.task)
    profile = bounded(CONFIGS, task["env_profile"])
    raw = read_json(CONFIGS, profile.name, {})
    resolved = {
        key: str((profile.parent / value).resolve()) if isinstance(value, str) and key not in {"schema_version", "codex_bin"}
        else value for key, value in raw.items()
    }
    sdk = Path(resolved["cangjie_home"]).resolve()
    if not (sdk.is_relative_to(ENV) or sdk.is_relative_to(WORKSPACE)):
        raise ValueError("SDK 路径超出工作区及只读环境")
    previous = project.read("work/task_config.snapshot.json", {})
    task["codex"] = {**task.get("codex", {}), **previous.get("codex", {})}
    if command in {"run", "prepare", "skeleton", "translate"}:
        task["codex"]["mode"] = "cli"
    task["codex"]["reasoning_effort"] = "medium"
    task["batching"] = {**task.get("batching", {}), **previous.get("batching", {})}
    task["batching"]["max_methods"] = batch_max_methods or task["batching"].get("max_methods", 12)
    paths = dict(task["paths"])
    paths.update(java_project=str(project.java), cangjie_business=str(project.cangjie), run_dir=str(project.run))
    for key in ("cangjie_extra_deps", "java_extra_jars"):
        paths[key] = [str((CONFIGS / item).resolve()) for item in paths.get(key, [])]
    task["paths"] = paths
    ui_dir = bounded(project.run, "work/ui")
    scratch = bounded(ui_dir, "temp")
    scratch.mkdir(parents=True, exist_ok=True)
    resolved["cangjie_home"] = str(local_sdk(runs, sdk) if command in {"run", "verify", "mutate"} else sdk)
    profile_path = bounded(ui_dir, "env_profile.json")
    task["env_profile"] = str(profile_path)
    config_path = bounded(ui_dir, "task_config.json")
    for path, document in ((profile_path, resolved), (config_path, task)):
        path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    history = bounded(project.run, "work/08-runtime-build/verification_history.json")
    archive = bounded(ui_dir, "original_verification_history.json")
    if history.is_file() and not archive.exists():
        shutil.copy2(history, archive)

    env = os.environ.copy()
    java, cj, stdx = (Path(resolved[key]) for key in ("java_home", "cangjie_home", "cangjie_stdx_path"))
    env.update(JAVA_HOME=str(java), CANGJIE_HOME=str(cj), CANGJIE_STDX_PATH=str(stdx),
               CJ_BLIND_AST=resolved["cj_ast_dump"], PYTHONHOME=str(PYTHON.parent),
               PYTHONNOUSERSITE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               TEMP=str(scratch), TMP=str(scratch))
    dirs = (PYTHON.parent, java / "bin", cj / "bin", cj / "tools/bin", cj / "tools/lib",
            cj / "lib" / WINDOWS_TARGET, cj / "runtime/lib" / WINDOWS_TARGET,
            stdx / WINDOWS_TARGET / "dynamic/stdx")
    env["PATH"] = os.pathsep.join([*(str(p) for p in dirs if p.is_dir()), env.get("PATH", "")])
    return config_path, env


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MigrationConsole"

    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def respond(self, status, data):
        self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json")

    def valid_host(self):
        host = self.headers.get("Host", "").lower()
        port = self.server.server_port
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def route(self):
        return unquote(urlsplit(self.path).path)

    def project(self, project_id, run_name=None):
        if not IDENTIFIER.fullmatch(project_id):
            return None
        project = discover(self.server.runs).get(project_id)
        if project and run_name:
            return project.with_run(run_name)
        return project

    def do_GET(self):
        try:
            self.handle_get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.respond(400 if isinstance(exc, ValueError) else 500, {"error": str(exc)})

    def handle_get(self):
        if not self.valid_host():
            self.respond(403, {"error": "仅允许本机访问"})
            return
        route = self.route()
        if route in ASSETS:
            name, content_type = ASSETS[route]
            self.send_bytes(200, bounded(STATIC, name).read_bytes(), content_type)
            return
        if route == "/api/projects":
            data = [project.listing() for project in discover(self.server.runs).values()]
            data.sort(key=lambda row: (row["status"] != "ran", row["status"] == "new", row["id"]))
            default = next((row["id"] for row in data if row["id"] == "02-aho-corasick"),
                           data[0]["id"] if data else None)
            self.respond(200, {"projects": data, "default_project": default})
            return
        query = parse_qs(urlsplit(self.path).query)
        run_name = query.get("run", [None])[0]
        segments = route.split("/")
        if len(segments) == 5 and segments[:3] == ["", "api", "jobs"] and segments[4] == "stream":
            job = self.server.jobs.get(segments[3])
            if job:
                self.stream(job)
            else:
                self.respond(404, {"error": "任务不存在"})
            return
        if len(segments) >= 5 and segments[:3] == ["", "api", "projects"]:
            project = self.project(segments[3], run_name)
            if project:
                action = segments[4]
                if len(segments) == 5 and action == "workspace":
                    active = self.server.jobs.active_for(project)
                    self.respond(200, {**snapshot(project, active), "active_job": active})
                    return
                if len(segments) == 7 and action == "stages" and segments[6] == "files":
                    self.respond(200, {"stage": segments[5], "files": files_for_stage(project, segments[5])})
                    return
                if len(segments) == 5 and action == "file":
                    self.respond(200, preview_file(project, query.get("path", [""])[0]))
                    return
                if len(segments) == 5 and action in {"overview", "cases", "highlights"}:
                    self.respond(200, getattr(project, action)())
                    return
                if action == "logs":
                    name = "/".join(segments[5:])
                    if name in LOG_FILES:
                        file = bounded(project.run, f"logs/{name}")
                        if file.is_file():
                            content, truncated = tail_log(file)
                            self.respond(200, {"name": name, "text": content, "truncated": truncated})
                            return
        self.respond(404, {"error": "资源不存在"})

    def do_POST(self):
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        if not self.valid_host() or (origin and urlsplit(origin).netloc.lower() != host) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.respond(403, {"error": "仅允许同源调用"})
            return
        segments = self.route().split("/")
        if len(segments) == 5 and segments[:3] == ["", "api", "jobs"] and segments[4] == "stop":
            self.close_connection = True
            try:
                result = self.server.jobs.stop(segments[3])
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.respond(500, {"error": str(exc)})
                return
            if result is None:
                self.respond(404, {"error": "任务不存在"})
            else:
                self.respond(202 if result else 409, {"stopping": result, "job_id": segments[3]})
            return
        if len(segments) != 5 or segments[:3] != ["", "api", "projects"] or segments[4] != "run":
            self.respond(404, {"error": "资源不存在"})
            return
        project = self.project(segments[3])
        if not project:
            self.respond(404, {"error": "项目不存在"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024 or self.headers.get_content_type() != "application/json":
                self.close_connection = True
                raise ValueError("请求应包含 JSON 命令")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("请求应为 JSON 对象")
            command = data.get("cmd")
            run_name = data.get("run_name")
            batch = data.get("batch_max_methods")
            if not isinstance(command, str) or command not in COMMANDS:
                raise ValueError("命令不在允许列表")
            if run_name is not None and (not isinstance(run_name, str) or
                    (run_name != "new" and not RUN_NAME.fullmatch(run_name))):
                raise ValueError("轮次应为 run-NN 或 new")
            if batch is not None and (type(batch) is not int or batch not in {1, 3, 12}):
                raise ValueError("批量粒度应为 1、3 或 12")
            job, accepted = self.server.jobs.submit(project, command, run_name, batch)
        except (ValueError, UnicodeError) as exc:
            self.respond(400, {"error": str(exc)})
            return
        self.respond(202 if accepted else 409, {
            **job.summary(), **({"error": "已有任务运行中"} if not accepted else {}),
        })

    def stream(self, job):
        try:
            after = max(0, int(self.headers.get("Last-Event-ID", "0")))
        except ValueError:
            after = 0
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        while True:
            with job.condition:
                job.condition.wait_for(lambda: job.sequence > after or job.done, timeout=12)
                events = [event for event in job.events if event[0] > after]
                done = job.done
            if events:
                for after, name, payload in events:
                    body = json.dumps(payload, ensure_ascii=False)
                    self.wfile.write(f"id: {after}\nevent: {name}\ndata: {body}\n\n".encode("utf-8"))
            elif not done:
                self.wfile.write(b": keepalive\n\n")
            self.wfile.flush()
            if done:
                return


def main():
    parser = argparse.ArgumentParser(description="Java → 仓颉答辩控制台")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--runs-dir", type=Path, default=RUNS)
    args = parser.parse_args()
    try:
        runs = bounded(WORKSPACE, args.runs_dir if args.runs_dir.is_absolute() else Path.cwd() / args.runs_dir)
    except ValueError as exc:
        parser.error(str(exc))
    if os.name == "nt":
        # Inherited by native child processes and their compiler/runtime descendants.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.runs = runs
        server.jobs = Jobs(runs, prepare_job, PYTHON, ORCHESTRATOR)
        print(f"答辩控制台  http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.jobs.shutdown()


if __name__ == "__main__":
    main()
