"""Loopback-only HTTP and SSE controller for the local defense console."""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from artifacts import CONFIGS, ENV, IDENTIFIER, LOG_FILES, REPO, RUN_NAME, RUNS, WORKSPACE
from artifacts import bounded, discover, read_json, tail_log
from common import load_existing_run, resolve_task_config
from live_jobs import Jobs
import tool_adapters as tools
from workbench import files_for_stage, preview_file, snapshot


STATIC = (Path(__file__).resolve().parent / "static").resolve()
ASSETS = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/styles.css": ("styles.css", "text/css"), "/app.js": ("app.js", "application/javascript"),
          "/workbench.js": ("workbench.js", "application/javascript")}
COMMANDS = frozenset({"check", "run", "discover", "prepare", "skeleton", "translate", "assemble", "verify", "mutate"})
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


def prepare_job(runs, project, command, batch_max_methods, *, is_new_run=False, job_id=None):
    """复用 02/03 配置解析与快照语义准备执行配置；临时配置写到独立暂存区，严禁提前写入新运行目录。"""
    runs_root = Path(runs).resolve()
    explicit_overrides = {}
    if batch_max_methods is not None:
        explicit_overrides["batching"] = {"max_methods": batch_max_methods}

    snapshot_file = project.run / "work/task_config.snapshot.json"
    continuing = (not is_new_run) and command not in {"run", "check"} and snapshot_file.is_file()

    if continuing:
        # 继续已有轮次时严格沿用冻结原快照，禁止静默套用新的全局模型配置。
        task, resolved, _ = load_existing_run(
            project.run,
            expected_project_id=project.id,
            readonly=False,
        )
        task = json.loads(json.dumps(task))
        if batch_max_methods is not None:
            task.setdefault("batching", {})["max_methods"] = batch_max_methods
    else:
        # 新任务或预检查统一复用 02 的纯配置合并，绝不继承过期历史快照参数。
        if command != "check":
            explicit_overrides.setdefault("paths", {})["run_dir"] = str(project.run)
        task, resolved = resolve_task_config(
            project.id,
            overrides=explicit_overrides or None,
            defaults_path=project.defaults_path,
            projects_dir=project.projects_dir,
            benchmarks_dir=project.benchmarks_dir,
            runs_dir=runs_root,
        )

    sdk = Path(resolved["cangjie_home"]).resolve()
    allowed_sdk_roots = [ENV, WORKSPACE]
    env_cj = ENV / "cangjie"
    if env_cj.exists():
        # 兼容 Windows 下 env/cangjie 通过目录联接复用共享工具链目录的场景。
        allowed_sdk_roots.append(env_cj.resolve())
    if not any(sdk.is_relative_to(root) for root in allowed_sdk_roots):
        raise ValueError("SDK 路径超出工作区及只读环境")

    staging = bounded(runs_root, f"_ui_cache/jobs/{job_id or uuid4().hex}")
    scratch = bounded(staging, "temp")
    scratch.mkdir(parents=True, exist_ok=True)

    isolated = local_sdk(runs_root, sdk) if command in {"run", "verify", "mutate", "check"} else sdk
    if isolated != sdk:
        # 仅在 Windows 需要隔离 SDK 副本时生成独立的 env_profile，并落在持久缓存中保证后续续跑可用。
        isolated_env = dict(resolved)
        isolated_env["cangjie_home"] = str(isolated)
        profile_path = bounded(runs_root, "_ui_cache/env_profile.json")
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(json.dumps(isolated_env, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        task["env_profile"] = str(profile_path)
        resolved = isolated_env

    config_path = bounded(staging, "task_config.json")
    config_path.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 仅在继续已有轮次时保留原始验证历史，新轮次保持完全为空以通过空目录检查。
    if continuing:
        history = bounded(project.run, "work/08-runtime-build/verification_history.json")
        archive = bounded(project.run, "work/ui/original_verification_history.json")
        if history.is_file() and not archive.exists():
            archive.parent.mkdir(parents=True, exist_ok=True)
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


# 全未运行时的初始展示优先级：已验证可端到端全通过 → 预检通过适合跨项目试跑 → 其他新项目 → 大体量/失衡项目 → 当前缺依赖/旧SDK项目。
INITIAL_PROJECT_PRIORITY = {
    "03-jmustache": 10,
    "05-diff-utils": 11,
    "02-aho-corasick": 20,
    "10-rebound": 21,
    "11-dd-plist": 22,
    "01-jsoup": 60,
    "08-base32": 61,
    "13-priorityblockingqueue": 62,
    "14-concurrentlinkeddeque": 63,
    "12-threeten-extra": 80,
    "09-thumbnailator": 81,
    "04-chardet": 82,
    "07-levenshtein": 83,
    "06-caverphone": 84,
}


def project_sort_key(row: dict) -> tuple:
    """按通过状态优先排序：全量通过 > 实跑全过 > 已对账 > 运行中 > 待修复/部分 > 预检未过 > 未运行；未运行时按可通性优先。"""
    rank = {
        "passed": 0,
        "partial_pass": 1,
        "ran": 2,
        "running": 3,
        "compile_failed": 4,
        "partial": 4,
        "precheck_failed": 5,
        "new": 6,
    }.get(row.get("run_badge"), 6)
    rate = row.get("pass_rate")
    pid = row.get("id", "")
    init_order = INITIAL_PROJECT_PRIORITY.get(pid, 40)
    return (rank, -(rate if isinstance(rate, (int, float)) else -1.0), init_order, pid)


def trash_run_dir(runs_root: Path, project_id: str, run_name: str) -> Path:
    """安全删除运行轮次：移入 runs/.trash/ 回收站，不触碰 _ui_cache 或基准源码。"""
    root = Path(runs_root).resolve()
    if not IDENTIFIER.fullmatch(project_id):
        raise ValueError("项目标识不合法")
    if not RUN_NAME.fullmatch(run_name) or run_name in {"new", "_ui_cache"} or run_name.startswith("."):
        raise ValueError("轮次名不合法")
    target = bounded(root, Path(project_id) / run_name)
    if not target.is_dir():
        raise ValueError("运行轮次不存在")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    trash_parent = bounded(root, Path(".trash") / project_id)
    trash_parent.mkdir(parents=True, exist_ok=True)
    dest = bounded(trash_parent, f"{run_name}_{stamp}")
    suffix = 1
    while dest.exists():
        dest = bounded(trash_parent, f"{run_name}_{stamp}_{suffix}")
        suffix += 1
    shutil.move(str(target), str(dest))
    # 若该项目下已无剩余轮次目录，顺手清理空目录使其恢复干净的“未运行”状态。
    proj_dir = target.parent
    try:
        if proj_dir.is_dir() and not any(proj_dir.iterdir()):
            proj_dir.rmdir()
    except OSError:
        pass
    return dest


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
            data.sort(key=project_sort_key)
            default = data[0]["id"] if data else None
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
                if len(segments) == 5 and action == "precheck":
                    task, env_cfg = resolve_task_config(
                        project.id,
                        defaults_path=project.defaults_path,
                        projects_dir=project.projects_dir,
                        benchmarks_dir=project.benchmarks_dir,
                        runs_dir=self.server.runs,
                    )
                    self.respond(200, tools.run_project_precheck(task, env_cfg))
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
        if len(segments) == 7 and segments[:3] == ["", "api", "projects"] and segments[4] == "runs" and segments[6] == "delete":
            project_id, run_name = segments[3], segments[5]
            try:
                project = self.project(project_id, run_name)
            except ValueError as exc:
                self.respond(404, {"error": str(exc)})
                return
            if not project:
                self.respond(404, {"error": "项目或轮次不存在"})
                return
            if self.server.jobs.active_for(project):
                self.respond(409, {"error": "该轮次正在运行，请先停止任务后再删除"})
                return
            try:
                dest = trash_run_dir(self.server.runs, project.id, project.run.name)
            except ValueError as exc:
                self.respond(400, {"error": str(exc)})
                return
            except OSError as exc:
                self.respond(500, {"error": f"移入回收站失败：{exc}"})
                return
            self.respond(200, {
                "deleted": True,
                "project_id": project.id,
                "run_name": run_name,
                "trash_path": dest.relative_to(self.server.runs).as_posix(),
            })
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
            custom_run_name = data.get("custom_run_name")
            batch = data.get("batch_max_methods")
            if not isinstance(command, str) or command not in COMMANDS:
                raise ValueError("命令不在允许列表")
            if run_name is not None and (not isinstance(run_name, str) or
                    (run_name != "new" and not RUN_NAME.fullmatch(run_name))):
                raise ValueError("轮次名不合法，应为已有轮次名或 new")
            if custom_run_name is not None:
                if not isinstance(custom_run_name, str):
                    raise ValueError("自定义轮次名应为字符串")
                custom_run_name = custom_run_name.strip() or None
                if custom_run_name is not None:
                    if custom_run_name in {"new", "_ui_cache"} or custom_run_name.startswith(".") or not RUN_NAME.fullmatch(custom_run_name):
                        raise ValueError("自定义轮次名不合法：仅允许字母/数字开头，包含字母、数字、点、下划线或短横线")
            if batch is not None and (type(batch) is not int or not 1 <= batch <= 100):
                raise ValueError("批量粒度应为 1 至 100 的整数")
            job, accepted = self.server.jobs.submit(project, command, run_name, batch, custom_run_name=custom_run_name)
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
