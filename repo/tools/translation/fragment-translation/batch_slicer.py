"""确定片段翻译单元，处理响应并装配测试。材料包由 SA 统一生成。"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[3] / "orchestrator"
for _p in (_ORCH_DIR, Path(__file__).resolve().parents[2] / "support"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from common import RunLayout, StateStore, emit_event, load_task_and_env, read_json, sha256_text, write_json, write_text
from cangjie_text import CJ_ASSERT_RE, clean_imports


JAVA_ASSERT_RE = re.compile(
    r"\b(?:assert\w+|fail|expect|assertThat)\s*\(|@Test\s*\([^)]*expected\s*="
)


def callback_adapters(index):
    """为简单测试回调生成实现。支持无父接口或仅继承 Hashable/Equatable<Self> 的公开单参数抽象接口。"""
    result = {}
    types = index.get("types", [])
    for interface in types:
        if interface.get("kind") != "interface" or "public" not in interface.get("modifiers", []):
            continue
        owner = interface["qualified_name"]
        iface_name = interface["name"]
        cls = "TestAdapter" + iface_name
        if any(x["name"] == cls for x in types):
            continue
        header = (interface.get("header") or interface.get("signature") or "").split("{", 1)[0]
        supers: list[str] = []
        if "<:" in header:
            raw_supers = header.split("<:", 1)[1]
            supers = [re.sub(r"\s+", "", part) for part in raw_supers.split("&") if part.strip()]
        supported_supers = {"Hashable", f"Equatable<{iface_name}>"}
        if any(sup not in supported_supers for sup in supers):
            # 存在其他父接口约束（未知抽象方法）时，不生成残缺适配器避免引入编译错误。
            continue
        need_hash = "Hashable" in supers
        need_eq = f"Equatable<{iface_name}>" in supers

        methods = sorted((m for m in index.get("callables", []) if m.get("owner") == owner),
                         key=lambda m: m.get("line", 0))
        handlers, bodies, names = [], [], set()
        for method in methods:
            source = method.get("excerpt", "")
            if method.get("kind") != "method" or not source:
                break
            if "{" in source:
                continue  # 保留接口默认行为
            match = re.fullmatch(r"func (\w+)\((\w+): (\w+)\): (\w+)", source)
            if not match or match[1] in names:
                break
            name, arg, param, ret = match.groups()
            names.add(name)
            arg = "value" if arg == "_" else arg
            callback = "on_" + name
            handlers.append(f"private let {callback}: ({param}) -> {ret}")
            bodies.append(f"    public func {name}({arg}: {param}): {ret} {{ return this.{callback}({arg}) }}")
        else:
            if handlers:
                lines = [f"class {cls} <: {iface_name} {{"]
                if need_hash or need_eq:
                    lines.append("    private static var _nextAdapterId: Int64 = 0")
                    lines.append("    private var _adapterId: Int64 = 0")
                    lines.append(
                        f"    public {cls}({', '.join(handlers)}) {{ _nextAdapterId += 1; this._adapterId = _nextAdapterId }}"
                    )
                else:
                    lines.append(f"    public {cls}({', '.join(handlers)}) {{}}")
                lines.extend(bodies)
                if need_hash:
                    lines.append("    public func hashCode(): Int64 { return this._adapterId }")
                if need_eq:
                    lines.append(
                        f"    public operator func ==(other: {iface_name}): Bool {{ match (other) {{ case rhs: {cls} => this._adapterId == rhs._adapterId; case _ => false }} }}"
                    )
                lines.append("}")
                result[owner] = (cls, "\n".join(lines))
    return result


def fragment_units(task_config, state, results_dir, members_table, mappings, target_evidence):
    """按类先翻译基建，再按方法数和源码行数切分测试。"""
    batch_cfg = task_config.get("batching", {})
    max_methods = int(batch_cfg.get("max_methods", 12))
    max_lines = int(batch_cfg.get("max_lines", 250))

    member_by_id = {m["id"]: m for m in members_table.get("members", [])}
    helpers = [m for m in member_by_id.values() if m.get("role") == "helper" and m.get("original_body")]
    evidence_id = sha256_text(target_evidence) if target_evidence else None

    by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in mappings:
        if row.get("status") == "blocked":
            if row.get("source_member_id"):
                member_key = f"{row.get('source_execution_class', '')}::{row['source_member_id']}"
                state.update_slot(member_key, status="blocked", note=row.get("adaptation", "skeleton blocked"))
            continue
        if row.get("status") == "mapped" and row.get("fill_slot") in {"body", "initializer"} and row.get("slot_id"):
            sid = row["slot_id"]
            slot = state.data["slots"].get(sid, {})
            st = slot.get("status")
            if evidence_id and st in (None, "pending") and slot.get("target_evidence_revision") != evidence_id:
                state.update_slot(sid, target_evidence_revision=evidence_id)
            if (evidence_id and st in {"need_context", "deferred"} and slot.get("queries")
                    and slot.get("target_evidence_revision") != evidence_id):
                state.update_slot(sid, status="pending", context_rounds=0,
                                  target_evidence_revision=evidence_id,
                                  note="新增目标 SDK 实测接口证据，重新派发待补查槽位")
                st = "pending"
            # Resume only when the source member table supplies the previously
            # missing definitions and they were not used for an earlier retry.
            if st == "deferred" and slot.get("queries"):
                known = []
                for query in slot["queries"]:
                    key = query.split("(", 1)[0].replace("#", ".")
                    matches = [m for m in helpers if key in {m["name"], f"{m['owner']}.{m['name']}"}]
                    if len(matches) != 1:
                        break
                    known.extend(matches)
                else:
                    evidence = sha256_text("\n".join(m["id"] + m["original_body"] for m in known))
                    if evidence != slot.get("recovered_context"):
                        state.update_slot(sid, status="pending", context_rounds=0,
                                          recovered_context=evidence, note="已补齐此前缺失的 Java 辅助方法定义")
                        st = "pending"
            if (results_dir / f"{sid}.json").is_file() or st in {"deferred", "blocked", "unsupported", "target_behavior_diff"}:
                continue
            by_target[row["target_file"]].append(row)

    units = {}
    for target_file, rows in sorted(by_target.items()):
        infra_rows, test_rows = [], []
        for row in rows:
            member = member_by_id[row["source_member_id"]]
            (test_rows if member["role"].startswith("test") else infra_rows).append(row)

        # Translate fixtures before generating this class's test packets.
        kind, ready = ("infra", infra_rows) if infra_rows else ("test", test_rows)
        chunks = []
        current, line_count = [], 0
        for row in ready:
            member = member_by_id[row["source_member_id"]]
            source = member.get("original_body" if row["fill_slot"] == "body" else "initializer") or ""
            size = max(1, len(source.splitlines()))
            if current and (len(current) >= max_methods or line_count + size > max_lines):
                chunks.append((kind, current, line_count))
                current, line_count = [], 0
            current.append(row)
            line_count += size
        if current:
            chunks.append((kind, current, line_count))

        units[target_file] = chunks
    return units


def pack_and_slice_batches(run_dir, task, state, request):
    inputs = request("fragment_inputs", project_id=task["project_id"])
    frag_dir = RunLayout(run_dir).fragment_dir
    units = fragment_units(task, state, frag_dir / "results", **inputs)
    manifest = request("fragment_packets", units=units, state=state, **inputs) if units else []
    write_json(frag_dir / "batch_manifest.json", manifest)
    history_path = frag_dir / "batch_history.json"
    history = read_json(history_path) if history_path.is_file() else {}
    history.update({batch["batch_id"]: batch for batch in manifest})
    write_json(history_path, history)
    return manifest


def _clean_code_body(code: str, fill_slot: str) -> str:
    cleaned = code.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[A-Za-z0-9_]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    # 方法体允许以局部函数开头，禁止猜测外层包装并截断原文。
    return cleaned


def process_batch_responses(
    run_dir: Path, manifest: list[dict[str, Any]], state: StateStore
) -> dict[str, Any]:
    """Ingest SubAgent JSON responses through the 5-stage deterministic validation pipeline."""
    layout = RunLayout(run_dir)
    members_table = read_json(layout.java_skeleton_dir / "members.json")
    member_by_id = {m["id"]: m for m in members_table.get("members", [])}
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    map_by_slot = {r["slot_id"]: r for r in mappings if r.get("slot_id")}
    results_dir = layout.fragment_dir / "results"

    summary: dict[str, Any] = {
        "accepted": [],
        "missing_slots": [],
        "rejected": [],
        "need_context": {},
        "blocked": [],
    }

    for batch in manifest:
        resp_path = Path(batch["response"])
        expected = set(batch["slot_ids"])
        if not resp_path.is_file():
            summary["missing_slots"].extend(sorted(expected))
            continue
        try:
            payload = read_json(resp_path)
            items = payload.get("items", [])
        except Exception as exc:
            summary["rejected"].append({"batch_id": batch["batch_id"], "reason": f"非法 JSON: {exc}"})
            summary["missing_slots"].extend(sorted(expected))
            continue

        seen: set[str] = set()
        for item in items:
            sid = item.get("slot_id", "")
            if sid not in expected or sid not in map_by_slot:
                continue
            if sid in seen:
                continue
            row = map_by_slot[sid]
            sm = member_by_id.get(row["source_member_id"], {})
            status = item.get("status")

            if status == "ok":
                code = _clean_code_body(item.get("code", ""), row["fill_slot"])
                if not code or any(tok in code for tok in ("FRAGMENT_", "SKELETON_PLACEHOLDER")):
                    summary["rejected"].append({"slot_id": sid, "reason": "代码为空或残留占位符"})
                    continue
                imports, bad_imps = clean_imports(item.get("imports", []))
                if bad_imps:
                    summary["rejected"].append({"slot_id": sid, "reason": f"非法导入: {bad_imps}"})
                    continue
                jorig = sm.get("original_body") or ""
                weak_flag = bool(
                    row["fill_slot"] == "body"
                    and str(sm.get("role", "")).startswith("test")
                    and JAVA_ASSERT_RE.search(jorig)
                    and not CJ_ASSERT_RE.search(code)
                )
                write_json(
                    results_dir / f"{sid}.json",
                    {
                        "slot_id": sid,
                        "source_member_id": row["source_member_id"],
                        "target_file": row["target_file"],
                        "code": code,
                        "imports": imports,
                        "weak_assertion_flag": weak_flag,
                        "note": item.get("note", ""),
                    },
                )
                state.update_slot(
                    sid,
                    status="translated",
                    batch_id=batch["batch_id"],
                    weak_assertion_flag=weak_flag,
                    packet_sha256=batch["packet_sha256"],
                )
                emit_event(run_dir, "slot_translated", stage="06_batch_translation",
                           slot_id=sid, source_member_id=row["source_member_id"], target_file=row["target_file"],
                           code=code, imports=imports, status="translated", note=item.get("note", ""),
                           path=(results_dir / f"{sid}.json").relative_to(run_dir).as_posix())
                summary["accepted"].append(sid)
                seen.add(sid)

            elif status == "need_context":
                seen.add(sid)
                prev_rounds = int(state.data["slots"].get(sid, {}).get("context_rounds", 0))
                queries = [q for q in item.get("queries", []) if q.strip()]
                if prev_rounds < 2 and queries:
                    state.update_slot(sid, status="need_context", context_rounds=prev_rounds + 1, queries=queries)
                    summary["need_context"][sid] = queries
                else:
                    note = item.get("note") or "补查满2轮仍缺定义"
                    state.update_slot(sid, status="deferred", context_rounds=prev_rounds, note=note)
                    emit_event(run_dir, "slot_blocked", stage="06_batch_translation", slot_id=sid,
                               source_member_id=row["source_member_id"], target_file=row["target_file"],
                               code="", imports=[], status="deferred", note=note)

            elif status == "blocked":
                seen.add(sid)
                note = item.get("note", "").strip() or "模型判定机制或目标接口不可迁移"
                slot_status = "unsupported" if item.get("note", "").strip() else "deferred"
                state.update_slot(sid, status=slot_status, note=note)
                emit_event(run_dir, "slot_blocked", stage="06_batch_translation", slot_id=sid,
                           source_member_id=row["source_member_id"], target_file=row["target_file"],
                           code="", imports=[], status=slot_status, note=note)
                summary["blocked"].append({"slot_id": sid, "note": note})

        for miss in sorted(expected - seen):
            summary["missing_slots"].append(miss)

    for sid in summary["missing_slots"]:
        attempts = int(state.data["slots"].get(sid, {}).get("batch_attempts", 0)) + 1
        if attempts >= 3:
            state.update_slot(sid, status="deferred", batch_attempts=attempts, note="Batch retries exhausted")
            row = map_by_slot[sid]
            emit_event(run_dir, "slot_blocked", stage="06_batch_translation", slot_id=sid,
                       source_member_id=row["source_member_id"], target_file=row["target_file"],
                       code="", imports=[], status="deferred", note="Batch retries exhausted")
        else:
            state.update_slot(sid, status="pending", batch_attempts=attempts)

    return summary


def assemble_cangjie_tests(run_dir: Path) -> dict[str, Any]:
    """Assemble translated slots with preserved indentation, isolate blocked slots, emit slot_lines.json, and publish clean tests into `results/tests/`."""
    layout = RunLayout(run_dir)
    layout.ensure_base_dirs()
    skel_dir = layout.cangjie_skeleton_dir
    frag_dir = layout.fragment_dir
    results_dir = frag_dir / "results"
    test_out_dir = frag_dir / "test"
    results_tests_dir = layout.results_tests
    for stale in [*results_tests_dir.glob("*.cj"), *test_out_dir.glob("*.cj")]:
        stale.unlink(missing_ok=True)
    mappings = read_json(skel_dir / "member_mapping.json")
    slot_states = read_json(layout.state_file).get("slots", {}) if layout.state_file.is_file() else {}

    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in mappings:
        if row.get("target_file") and row.get("slot_id"):
            by_file[row["target_file"]].append(row)

    slot_lines: dict[str, dict[str, Any]] = {}
    import_origins: dict[str, dict[str, list[str]]] = {}
    generated_files: list[str] = []
    isolated_slots: list[dict[str, str]] = []

    signature_file = layout.materials / "target_signatures.json"
    adapters = callback_adapters(read_json(signature_file)) if signature_file.exists() else {}
    emitted = set()
    for target_file, rows in sorted(by_file.items()):
        # 局部复验不应编译完全没有译文的空壳类，仍逐项计入隔离报告。
        available = {row["slot_id"] for row in rows
                     if slot_states.get(row["slot_id"], {}).get("status") not in {"blocked", "deferred", "unsupported"}
                     and (results_dir / (row["slot_id"] + ".json")).is_file()}
        if not available:
            isolated_slots.extend({"slot_id": row["slot_id"], "file": target_file} for row in rows)
            continue
        source = (skel_dir / target_file).read_text(encoding="utf-8-sig")
        all_imports: dict[str, list[str]] = defaultdict(list)
        edits: list[tuple[int, int, str]] = []

        for row in rows:
            sid = row["slot_id"]
            start_mk = f"/* FRAGMENT_BEGIN:{sid} */"
            end_mk = f"/* FRAGMENT_END:{sid} */"
            if start_mk not in source or end_mk not in source:
                continue
            a = source.index(start_mk)
            b = source.index(end_mk) + len(end_mk)
            res_path = results_dir / f"{sid}.json"
            if sid in available:
                res = read_json(res_path)
                for imp in res.get("imports", []):
                    all_imports[imp].append(sid)
                line_start = source.rfind("\n", 0, a) + 1
                indent_m = re.match(r"[ \t]*", source[line_start:a])
                indent = indent_m.group(0) if indent_m else "        "
                code_lines = res["code"].splitlines()
                indented = "\n".join(
                    (code_lines[0] if idx == 0 else (indent + ln if ln.strip() else ""))
                    for idx, ln in enumerate(code_lines)
                )
                wrapped = f"/* __SLOT_START__:{sid} */{indented}/* __SLOT_END__:{sid} */"
                edits.append((a, b, wrapped))
            else:
                # 隔离未完成槽位时必须连同前置测试/生命周期宏一并移除，避免遗留 @BeforeEach 等宏粘连到下一方法。
                macro_prefix = (
                    r"(?:@(?:TestCase|BeforeEach|AfterEach|BeforeAll|AfterAll|Skip|Tag|Configure|Timeout|Types|Strategy)"
                    r"(?:\s*(?:\[[^\]]*\]|\([^)]*\)))?(?:[ \t]*\r?\n[ \t]*|[ \t]+))"
                )
                method_pat = re.compile(
                    r"(?m)^[ \t]*"
                    + macro_prefix + r"*"
                    + r"(?:(?:public|private|protected|internal|open|override|static)\s+)*func\s+"
                    + re.escape(row.get("target_member", ""))
                    + r"\s*\([^)]*\)[^{]*\{[^}]*"
                    + re.escape(start_mk)
                    + r"[\s\S]*?"
                    + re.escape(end_mk)
                    + r"[^}]*\}[ \t]*\r?\n?"
                )
                m = method_pat.search(source)
                if m:
                    edits.append((m.start(), m.end(), f"    // [ISOLATED {sid}]: blocked or deferred\n"))
                    isolated_slots.append({"slot_id": sid, "file": target_file})

        for a, b, rep in sorted(edits, key=lambda x: x[0], reverse=True):
            source = source[:a] + rep + source[b:]

        new_imps = [
            f"import {imp}"
            for imp in sorted(all_imports)
            if not re.search(r"(?m)^\s*import\s+" + re.escape(imp) + r"\s*;?\s*$", source)
        ]
        if new_imps:
            pkg_m = re.search(r"(?m)^\s*package\s+[^\r\n]+", source)
            if pkg_m:
                pos = pkg_m.end()
                source = source[:pos] + "\n" + "\n".join(new_imps) + source[pos:]

        marker = re.compile(r"/\* __SLOT_(START|END)__:([A-Za-z0-9_-]+) \*/")
        active_starts: dict[str, int] = {}
        file_parts: list[str] = []
        end = 0
        line = 1
        for match in marker.finditer(source):
            chunk = source[end:match.start()]
            file_parts.append(chunk)
            line += chunk.count("\n")
            action, sid = match.groups()
            if action == "START":
                active_starts[sid] = line
            else:
                slot_lines[sid] = {
                    "file": target_file,
                    "start_line": active_starts.pop(sid),
                    "end_line": line,
                }
            end = match.end()
        file_parts.append(source[end:])

        assembled_text = "".join(file_parts).rstrip() + "\n"
        # 同一测试包内共享声明，仅在有实际调用时生成一次。
        for cls, declaration in adapters.values():
            if cls not in emitted and re.search(rf"\b{cls}\s*\(", assembled_text):
                assembled_text += "\n" + declaration + "\n"
                emitted.add(cls)
        write_text(test_out_dir / target_file, assembled_text)
        write_text(results_tests_dir / target_file, assembled_text)
        generated_files.append(target_file)
        import_origins[target_file] = dict(all_imports)

    write_json(frag_dir / "slot_lines.json", {"slots": slot_lines, "imports": import_origins})
    report = {
        "generated_files": generated_files,
        "results_tests_dir": str(results_tests_dir),
        "mapped_slot_lines": len(slot_lines),
        "isolated_slots": isolated_slots,
    }
    write_json(frag_dir / "assembly_report.json", report)
    return report


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Batch 自动装箱、切片、输出清洗与装配工具")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--action", required=True, choices=["pack", "ingest", "assemble"])
    args = ap.parse_args()
    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    layout = RunLayout(run_dir)
    state = StateStore(run_dir, task_cfg["project_id"])
    if args.action == "pack":
        from material_scheduler import MaterialScheduler
        from materials import Materials
        scheduler = MaterialScheduler(Materials(run_dir, env_cfg))
        m = pack_and_slice_batches(run_dir, task_cfg, state, scheduler.request)
        print(json.dumps({"batches": len(m)}, ensure_ascii=False, indent=2))
    elif args.action == "ingest":
        m = read_json(layout.fragment_dir / "batch_manifest.json")
        s = process_batch_responses(run_dir, m, state)
        print(json.dumps(s, ensure_ascii=False, indent=2))
    else:
        rep = assemble_cangjie_tests(run_dir)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
