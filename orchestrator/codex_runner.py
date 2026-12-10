"""[Missing Tool 4] Stateless Codex SubAgent runner (`codex exec` worker pool + Desktop handoff)."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import shutil
import sys
import time
from typing import Any

from common import RunLayout, append_jsonl, now_iso, run_cmd, write_json, write_text


def resolve_codex_command(env_profile: dict[str, Any]) -> list[str]:
    configured = env_profile.get("codex_bin", "codex")
    if sys.platform == "win32":
        cand = Path(configured)
        if cand.suffix.lower() == ".ps1":
            alt = cand.with_suffix(".cmd")
            if alt.is_file():
                return [str(alt)]
            return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(cand)]
        found_cmd = shutil.which(configured + ".cmd") if not configured.endswith(".cmd") else shutil.which(configured)
        if found_cmd:
            return [found_cmd]
    found = shutil.which(configured)
    return [found] if found else [configured]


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
    max_retries: int = 2,
) -> dict[str, Any]:
    """Execute one stateless read-only Codex CLI call with strict JSON Schema output."""
    cmd = [
        *resolve_codex_command(env_profile),
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "--sandbox", "read-only",
        "--color", "never",
        "-C", str(run_dir),
        "--output-schema", str(schema_path),
        "-o", str(response_path),
    ]
    if model:
        cmd += ["-m", model]
    cmd.append("-")

    layout = RunLayout(run_dir)
    prompt_text = packet_path.read_text(encoding="utf-8")
    response_path.parent.mkdir(parents=True, exist_ok=True)
    log_path = layout.codex_logs_dir / f"{response_path.stem}.codex.log"

    for attempt in range(1, max_retries + 1):
        t0 = time.monotonic()
        proc = run_cmd(
            cmd,
            cwd=run_dir,
            env=dict(os.environ),
            stdin_text=prompt_text,
            log_file=log_path,
            timeout=timeout_sec,
        )
        elapsed = round(time.monotonic() - t0, 2)
        ok = proc.returncode == 0 and response_path.is_file() and response_path.stat().st_size > 2
        append_jsonl(
            layout.agent_metrics,
            {
                "timestamp": now_iso(),
                "stage": stage_label,
                "packet": packet_path.name,
                "packet_bytes": len(prompt_text.encode("utf-8")),
                "attempt": attempt,
                "elapsed_sec": elapsed,
                "exit_code": proc.returncode,
                "status": "ok" if ok else "retry_or_fail",
                "model": model or "default",
            },
        )
        if ok:
            return {
                "status": "ok",
                "packet": str(packet_path),
                "response": str(response_path),
                "elapsed_sec": elapsed,
                "attempts": attempt,
            }
        if attempt < max_retries:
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
) -> dict[str, Any]:
    codex_cfg = task_config.get("codex", {})
    mode = codex_cfg.get("mode", "cli")
    concurrency = max(1, int(codex_cfg.get("concurrency", 2)))
    timeout_sec = int(codex_cfg.get("timeout_sec", 300))
    model = codex_cfg.get("fix_model" if use_fix_model else "draft_model")

    pending = [
        j for j in jobs
        if not Path(j["response"]).is_file() or Path(j["response"]).stat().st_size <= 2
    ]
    if not pending:
        return {"mode": mode, "stage": stage_label, "total": len(jobs), "executed": 0, "failed": []}

    if mode == "chat_handoff":
        handoff_dir = RunLayout(run_dir).handoff_dir
        prompts: list[dict[str, str]] = []
        for idx, job in enumerate(pending, 1):
            pkt = Path(job["packet"]).as_posix()
            rsp = Path(job["response"]).as_posix()
            instruction = (
                f"你是 Java→仓颉测试迁移子智能体（{stage_label} #{idx}）。\n"
                f"1. 仅读取唯一输入文件：{pkt}\n"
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
                timeout_sec=timeout_sec,
            ): job
            for job in pending
        }
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            if res["status"] != "ok":
                failed.append(res)

    return {"mode": "cli", "stage": stage_label, "total": len(jobs), "executed": len(results), "failed": failed}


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
