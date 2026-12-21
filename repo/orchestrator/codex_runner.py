"""Stateless Codex SubAgent runner (`codex exec` worker pool + Desktop handoff)."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
import json
import os
from pathlib import Path
import platform
import re
import shutil
from threading import Event
import subprocess
import sys
import time
from typing import Any, Callable

from common import CommandTimeout, RunLayout, append_jsonl, now_iso, read_json, run_cmd, write_json, write_text


REASONING_EFFORT = "medium"


def resolve_codex_command(env_profile: dict[str, Any]) -> list[str]:
    configured = env_profile.get("codex_bin", "codex")
    if sys.platform == "win32":
        cand = Path(configured)
        if cand.suffix.lower() == ".exe":
            return [shutil.which(configured) or configured]
        name = str(cand.with_suffix(".cmd")) if cand.suffix.lower() == ".ps1" else configured
        wrapper = shutil.which(name if name.lower().endswith(".cmd") else name + ".cmd")
        if wrapper:
            npm = Path(wrapper).parent / "node_modules" / "@openai"
            arch = "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x64"
            triple = "aarch64" if arch == "arm64" else "x86_64"
            for root in (npm / "codex" / "node_modules" / "@openai", npm):
                vendor = root / f"codex-win32-{arch}" / "vendor" / f"{triple}-pc-windows-msvc"
                for subdir in ("bin", "codex"):
                    binary = vendor / subdir / "codex.exe"
                    if binary.is_file():
                        return [str(binary)]
        exe = shutil.which(str(cand.with_suffix(".exe")) if cand.suffix else configured + ".exe")
        if exe:
            return [exe]
        if wrapper:
            return [wrapper]
        if cand.suffix.lower() == ".ps1":
            return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(cand)]
    found = shutil.which(configured)
    return [found] if found else [configured]


@lru_cache(maxsize=16)
def _load_schema(path: Path, mtime_ns: int) -> dict[str, Any]:
    return read_json(path)


def _satisfies(value: Any, spec: dict[str, Any], definitions=None) -> bool:
    if definitions is None:
        definitions = spec.get("$defs", {})
    if "$ref" in spec:
        ref = spec["$ref"]
        key = ref.removeprefix("#/$defs/")
        return key in definitions and _satisfies(value, definitions[key], definitions)
    if "anyOf" in spec:
        return any(_satisfies(value, option, definitions) for option in spec["anyOf"])
    # The bundled response schemas use this JSON Schema subset.
    expected = spec.get("type", ())
    if isinstance(expected, str):
        expected = (expected,)
    types = {"object": dict, "array": list, "string": str, "null": type(None),
             "integer": int, "boolean": bool, "number": (int, float)}
    if expected and not any((type(value) in allowed if isinstance(allowed, tuple) else type(value) is allowed)
                            for kind in expected if (allowed := types.get(kind))):
        return False
    if "enum" in spec and not any(type(value) is type(option) and value == option for option in spec["enum"]):
        return False
    if isinstance(value, dict):
        props = spec.get("properties", {})
        if not set(spec.get("required", ())) <= value.keys():
            return False
        if spec.get("additionalProperties") is False and value.keys() - props.keys():
            return False
        return all(_satisfies(value[key], rule, definitions) for key, rule in props.items() if key in value)
    if isinstance(value, list):
        return len(value) >= spec.get("minItems", 0) and all(
            _satisfies(item, spec.get("items", {}), definitions) for item in value)
    return not isinstance(value, str) or len(value) >= spec.get("minLength", 0)


def _unique_keys(pairs):
    data = dict(pairs)
    if len(pairs) != len(data):
        raise ValueError("duplicate JSON fields")
    return data


def response_ready(path: Path, schema_path: Path | None = None) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
        if not isinstance(data, dict) or not data:
            return False
        if schema_path is None:
            return True
        schema = _load_schema(schema_path, schema_path.stat().st_mtime_ns)
        if not _satisfies(data, schema):
            return False
        if "cangjie_skeleton" in data:
            return bool(data["cangjie_skeleton"].strip() and data["target_file"].strip())
        return True
    except (OSError, ValueError, TypeError, KeyError):
        return False


def _promote_response(staged: Path, ready: Path, schema: Path) -> bool:
    if not response_ready(staged, schema) or response_ready(ready, schema):
        return False
    staged.replace(ready)
    return True


def _wait_for_stable_response(path: Path, schema: Path, grace: float = 10) -> None:
    due = time.monotonic() + grace
    previous = None
    while time.monotonic() < due:
        try:
            info = path.stat()
            current = (info.st_size, info.st_mtime_ns)
            if current == previous and response_ready(path, schema):
                # Ensure the writer did not replace the file while it was parsed.
                after = path.stat()
                if (after.st_size, after.st_mtime_ns) == current:
                    return
            previous = current
        except OSError:
            previous = None
        time.sleep(min(.2, max(0, due - time.monotonic())))


def _usage(layout):
    if not layout.agent_metrics.exists():
        return 0
    rows = [json.loads(line) for line in layout.agent_metrics.read_text(encoding="utf-8").splitlines()]
    if any(row.get("attempt") and not row.get("tokens_used") for row in rows):
        raise RuntimeError("存在未计量的模型请求，停止调度")
    return sum(row.get("tokens_used") or 0 for row in rows)


def _metric(layout, packet, stage, attempt, timeout, model=None, **fields):
    append_jsonl(layout.agent_metrics, {
        "timestamp": now_iso(), "stage": stage, "packet": packet.name, "packet_bytes": packet.stat().st_size,
        "attempt": attempt, "mode": "cli", "timeout_sec": timeout, "model": model or "default",
        "reasoning_effort": REASONING_EFFORT, "timed_out": False, "model_elapsed_sec": 0.0,
        "grace_elapsed_sec": 0.0, "cleanup_elapsed_sec": 0.0, "elapsed_sec": 0.0,
        "output_bytes": 0, "rescued": False, **fields,
    })


def invoke_codex_one(
    *,
    packet_path: Path,
    response_path: Path,
    schema_path: Path,
    run_dir: Path,
    env_profile: dict[str, Any],
    stage_label: str = "batch",
    model: str | None = None,
    timeout_sec: int = 300,
    max_retries: int = 1,
    stop=None, limits=None,
) -> dict[str, Any]:
    """Execute one stateless read-only Codex CLI call with strict JSON Schema output."""
    staged_response = response_path.with_suffix(".partial.json")
    cmd = [
        *resolve_codex_command(env_profile),
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "--sandbox", "read-only",
        "--color", "never",
        "-C", str(run_dir),
        # PMTool content is an open JSON object. Its native schema is checked by merge.
        *([] if schema_path.name == "analysis_contribution.schema.json" else ["--output-schema", str(schema_path)]),
        "-o", str(staged_response),
    ]
    if model:
        cmd += ["-m", model]
    cmd += ["-c", f"model_reasoning_effort={json.dumps(REASONING_EFFORT)}"]
    cmd.append("-")

    layout = RunLayout(run_dir)
    prompt_text = packet_path.read_text(encoding="utf-8")
    if schema_path.name == "analysis_contribution.schema.json":
        prompt_text += "\n只返回 JSON，不加代码围栏。贡献格式如下。\n" + schema_path.read_text(encoding="utf-8")
    response_path.parent.mkdir(parents=True, exist_ok=True)
    log_path = layout.codex_logs_dir / f"{response_path.stem}.codex.log"

    for attempt in range(1, max_retries + 1):
        if stop is not None and stop.is_set():
            raise RuntimeError("已停止后续模型请求")
        if limits:
            used = _usage(layout)
            if used + limits["per_call"] > limits["total"]:
                if stop is not None:
                    stop.set()
                raise RuntimeError(f"余量不足一次请求，已用 {used}，预留 {limits['per_call']}")
        t0 = time.monotonic()
        if _promote_response(staged_response, response_path, schema_path):
            _metric(layout, packet_path, stage_label, 0, timeout_sec, model,
                    status="ok_rescued", exit_code=None, output_bytes=response_path.stat().st_size,
                    rescued=True, rescue_source="cached_partial")
            return {"status": "ok", "packet": str(packet_path), "response": str(response_path),
                    "elapsed_sec": 0.0, "attempts": 0, "rescued": True}
        staged_response.unlink(missing_ok=True)
        timeout_error = None
        try:
            proc = run_cmd(
                cmd, cwd=run_dir, env=dict(os.environ), stdin_text=prompt_text,
                log_file=log_path, timeout=timeout_sec,
                timeout_grace=lambda: _wait_for_stable_response(staged_response, schema_path),
            )
            exit_code = proc.returncode
        except CommandTimeout as error:
            timeout_error = error
            exit_code = -1
        except OSError as error:
            write_text(log_path, str(error) + "\n")
            exit_code = -1
        elapsed = round(time.monotonic() - t0, 2)
        output_bytes = staged_response.stat().st_size if staged_response.is_file() else 0
        ok = _promote_response(staged_response, response_path, schema_path)
        rescued = ok and exit_code != 0
        log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        usage = re.findall(r"(?m)^tokens used\s+([\d,]+)", log)
        tokens = int(usage[-1].replace(",", "")) if usage else None
        _metric(layout, packet_path, stage_label, attempt, timeout_sec, model,
                tokens_used=tokens, elapsed_sec=elapsed, exit_code=exit_code, output_bytes=output_bytes,
                timed_out=timeout_error is not None,
                model_elapsed_sec=round(timeout_error.model_elapsed_sec, 2) if timeout_error else elapsed,
                grace_elapsed_sec=round(timeout_error.grace_elapsed_sec, 2) if timeout_error else 0.0,
                cleanup_elapsed_sec=round(timeout_error.cleanup_elapsed_sec, 2) if timeout_error else 0.0,
                status="ok_rescued" if rescued else "ok" if ok else "retry_or_fail",
                rescued=rescued)
        reason = None
        if re.search(r"(?im)^ERROR: .*(hit your usage limit|insufficient_quota|quota exceeded)", log):
            reason = "模型额度不足"
        elif limits:
            if not tokens or tokens > limits["per_call"]:
                reason = f"用量缺失或单次超限 {tokens}"
            else:
                total = _usage(layout)
                if total >= limits["total"]:
                    reason = f"本轮模型用量达到停止线 {total}"
        if reason:
            if stop is not None:
                stop.set()
            raise RuntimeError(f"{stage_label} 停止调度，{reason}")
        if ok:
            return {
                "status": "ok",
                "packet": str(packet_path),
                "response": str(response_path),
                "elapsed_sec": elapsed,
                "attempts": attempt,
                "rescued": rescued,
            }
        if attempt < max_retries:
            if log_path.is_file():
                shutil.copy2(log_path, log_path.with_suffix(f".attempt{attempt}.log"))
            time.sleep(5 * attempt)

    return {
        "status": "failed",
        "packet": str(packet_path),
        "response": str(response_path),
        "log": str(log_path),
    }


def dispatch_codex_jobs(
    jobs: list[dict[str, Any]],
    *,
    schema_path: Path,
    run_dir: Path,
    env_profile: dict[str, Any],
    task_config: dict[str, Any],
    stage_label: str,
    use_fix_model: bool = False,
    translation: bool = False,
    on_response: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    codex_cfg = task_config.get("codex", {})
    mode = codex_cfg.get("mode", "cli")
    concurrency = max(1, int(codex_cfg.get("concurrency", 2)))
    timeout_sec = int(codex_cfg.get("timeout_sec", 300))
    model = codex_cfg.get("fix_model" if use_fix_model else "draft_model")
    if stage_label == "05_skeleton":
        model = codex_cfg.get("skeleton_model") or model
    if translation:
        model = codex_cfg.get("translation_model") or model

    if not translation:
        concurrency = 1

    def budget(job):
        if stage_label in codex_cfg.get("stage_timeouts", {}):
            return int(codex_cfg["stage_timeouts"][stage_label])
        return max(timeout_sec, min(480, 120 + int(job.get("item_count", 0)) * 5))

    layout = RunLayout(run_dir)
    pending = []
    for job in jobs:
        ready = Path(job["response"])
        if response_ready(ready, schema_path):
            continue
        staged = ready.with_suffix(".partial.json")
        if mode == "cli" and _promote_response(staged, ready, schema_path):
            _metric(layout, Path(job["packet"]), stage_label, 0, budget(job), model,
                    status="ok_rescued", exit_code=None, output_bytes=ready.stat().st_size, rescued=True,
                    rescue_source="cached_partial")
        else:
            pending.append(job)
    if not pending:
        if on_response:
            for job in jobs:
                on_response(job)
        return {"mode": mode, "stage": stage_label, "total": len(jobs), "executed": 0, "failed": []}

    if mode == "chat_handoff":
        handoff_dir = RunLayout(run_dir).handoff_dir
        prompts: list[dict[str, str]] = []
        for idx, job in enumerate(pending, 1):
            pkt = Path(job["packet"]).as_posix()
            rsp = Path(job["response"]).as_posix()
            read_scope = ("读取输入包及包中指定的本地证据" if job.get("read_packet_evidence")
                          else "仅读取唯一输入文件")
            instruction = (
                f"你是 Java→仓颉测试迁移子智能体（{stage_label} #{idx}）。\n"
                f"1. {read_scope}：{pkt}\n"
                f"2. 严禁扫描其他目录、严禁修改其他文件、严禁运行编译或测试命令。\n"
                f"3. 严格按输入文件与 Schema（{schema_path.as_posix()}）的 JSON 格式写入：{rsp}\n"
                f"4. 写完立即回复 DONE。\n"
            )
            prompts.append({"packet": pkt, "response": rsp, "subagent_prompt": instruction})
        handoff_file = handoff_dir / f"{stage_label}_handoff.json"
        write_json(handoff_file, {"stage": stage_label, "pending_count": len(pending), "tasks": prompts})
        write_text(
            handoff_dir / f"{stage_label}_handoff.md",
            "\n\n---\n\n".join(f"### Task {i+1}\n```text\n{p['subagent_prompt']}```" for i, p in enumerate(prompts)),
        )
        return {
            "mode": "chat_handoff",
            "stage": stage_label,
            "pending": len(pending),
            "handoff_file": str(handoff_file),
        }

    if on_response:
        pending_paths = {Path(job["response"]) for job in pending}
        for job in jobs:
            if Path(job["response"]) not in pending_paths:
                on_response(job)
    limits = codex_cfg.get("usage_limits")
    if limits:
        if any(not isinstance(limits.get(k), int) or limits[k] <= 0 for k in ("packet_bytes", "per_call", "total")):
            raise ValueError("usage_limits 中的三项上限都必须为正整数")
        concurrency = 1  # 严控预算时不让多个请求同时占用最后一份余量。
        for job in pending:
            packet = Path(job["packet"])
            if packet.stat().st_size > limits["packet_bytes"]:
                raise ValueError(f"输入包过大，停止调度 {packet}")
    stop = Event()
    results, failed = [], []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = {
            pool.submit(
                invoke_codex_one,
                packet_path=Path(job["packet"]),
                response_path=Path(job["response"]),
                schema_path=schema_path,
                run_dir=run_dir,
                env_profile=env_profile,
                stage_label=stage_label,
                model=model,
                timeout_sec=budget(job), stop=stop, limits=limits,
            ): job
            for job in pending
        }
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            if res["status"] != "ok":
                failed.append(res)
            elif on_response:
                on_response(futs[fut])

    return {"mode": "cli", "stage": stage_label, "total": len(jobs), "executed": len(results), "failed": failed}


def dispatch_single_group(stage, jobs, schema, dispatch):
    """骨架和修复工具保留各自的分片协议，一轮只发一个模型请求。"""
    folder = Path(jobs[0]["packet"]).parent
    packet = folder / f"{stage}_group.md"
    response = folder / f"{stage}_group.json"
    group_schema = folder / f"{stage}_schema.json"
    item = read_json(schema)
    item.pop("$schema", None)
    keys = [f"part_{i}" for i in range(1, len(jobs) + 1)]
    write_json(group_schema, dict(type="object", required=keys, additionalProperties=False,
                                  properties=dict.fromkeys(keys, item)))
    parts = ["统一处理以下全部分片。输出一个 JSON 对象，每个 part_N 对应同名分片的完整响应。"
             "保持跨片命名及类型一致，各片独占的成员和编号不得挪用。"]
    for key, job in zip(keys, jobs):
        parts.extend([f"## {key}", Path(job["packet"]).read_text(encoding="utf-8")])
    content = "\n".join(parts)
    if packet.exists() and packet.read_text(encoding="utf-8") != content and response.exists():
        raise ValueError(f"输入分片已变更，拒绝复用旧响应 {response}")
    write_text(packet, content)
    group = dict(packet=packet, response=response, item_count=sum(j.get("item_count", 1) for j in jobs))
    result = dispatch([group], group_schema)
    if not result.get("pending") and not result.get("failed"):
        data = read_json(response)
        for key, job in zip(keys, jobs):
            for field in ("slot_id", "target_file"):
                if field in job and data[key].get(field) != job[field]:
                    raise ValueError(f"{key} 响应与输入的 {field} 不一致")
        for key, job in zip(keys, jobs):
            write_json(Path(job["response"]), data[key])
    return result


def agent_dispatcher(root, task, env):
    """绑定本轮配置，工具只需交付任务包、响应格式及任务类型。"""
    def dispatch(stage, jobs, schema, **options):
        def send(batch, response_schema):
            return dispatch_codex_jobs(batch, schema_path=response_schema, run_dir=root,
                                       task_config=task, env_profile=env, stage_label=stage, **options)
        if len(jobs) > 1 and (stage == "05_skeleton" or options.get("use_fix_model")):
            return dispatch_single_group(stage, jobs, schema, send)
        return send(jobs, schema)
    return dispatch


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="无状态 Codex SubAgent 单次调用入口")
    ap.add_argument("--packet", required=True, type=Path)
    ap.add_argument("--response", required=True, type=Path)
    ap.add_argument("--schema", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--codex-bin", default="codex")
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    res = invoke_codex_one(
        packet_path=args.packet.resolve(),
        response_path=args.response.resolve(),
        schema_path=args.schema.resolve(),
        run_dir=args.run_dir.resolve(),
        env_profile={"codex_bin": args.codex_bin},
        model=args.model,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
