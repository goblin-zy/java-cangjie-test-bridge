"""[Missing Tool 3] Batch auto-packer, 3-10KB context slicer, 5-stage output cleaner, and assembler."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from typing import Any

from common import RunLayout, StateStore, load_task_and_env, read_json, sha256_text, write_json, write_text

HERE = Path(__file__).resolve().parent

CJ_IMPORT_RE = re.compile(
    r"^[A-Za-z_]\w*(?:::[A-Za-z_]\w*)?(?:\.[A-Za-z_]\w*)*(?:\.\*|\.\{[^{}]+\}|\s+as\s+[A-Za-z_]\w*)?$"
)
OUTER_FUNC_RE = re.compile(
    r"^\s*(?:@TestCase\s*)?(?:public\s+|private\s+|protected\s+)?func\s+\w+\s*\([^)]*\)\s*(?::\s*[\w?<>., ]+)?\s*\{([\s\S]*)\}\s*$"
)
JAVA_ASSERT_RE = re.compile(
    r"\b(?:assert\w+|fail|expect|assertThat)\s*\(|@Test\s*\([^)]*expected\s*="
)
CJ_ASSERT_RE = re.compile(r"@(?:Assert|Expect|AssertThrows|Fail)\b|\bfail\s*\(")


def select_tagged_rules(java_snippets: str, rules_file: Path) -> list[dict[str, str]]:
    """Match 3-6 compact rules from untouched translation_rules.json by AST/syntax features."""
    data = read_json(rules_file)
    by_id = {r["id"]: r for r in data.get("rules", [])}
    picked = ["SYNTAX-01", "ASSERT-01"]
    checks = [
        (r"\bnull\b", "TYPE-03"),
        (r"\bnull\b", "ASSERT-05"),
        (r"\b(?:try|catch|assertThrows|expected)\b", "ASSERT-03"),
        (r"\b(?:try|catch|finally)\b", "EXCEPTION-01"),
        (r"\b(?:for|while)\b", "SYNTAX-02"),
        (r"\[\]", "TYPE-02"),
        (r"assertArrayEquals", "ASSERT-02"),
        (r"\b(?:double|float|Double|Float)\b", "TYPE-05"),
        (r"assertEquals\s*\([^,]+,[^,]+,[^)]+\)", "ASSERT-08"),
        (r"\b(?:BeforeEach|AfterEach|Before|After|setUp|tearDown)\b", "TEST-02"),
        (r"->", "FUNC-02"),
        (r"\bfail\s*\(", "ASSERT-06"),
    ]
    for pattern, rid in checks:
        if rid not in picked and rid in by_id and re.search(pattern, java_snippets):
            picked.append(rid)
        if len(picked) >= 6:
            break
    return [
        {"id": rid, "name": by_id[rid].get("name", ""), "target": by_id[rid].get("target", "")}
        for rid in picked
        if rid in by_id
    ]


def relevant_c03_signatures(java_snippets: str, c03: dict[str, Any], limit: int = 28) -> list[str]:
    all_items = c03.get("types", []) + c03.get("callables", [])
    if len(all_items) <= limit:
        return [
            f"[{it['kind']}] {it.get('qualified_name') or it.get('name')}: {it.get('signature')}"
            for it in all_items
        ]
    words = {w.lower() for w in re.findall(r"[A-Za-z_]\w{2,}", java_snippets)}
    scored: list[tuple[int, str]] = []
    for it in all_items:
        name = (it.get("name") or "").lower()
        owner = (it.get("owner") or "").lower().split(".")[-1]
        score = (2 if name in words else 0) + (2 if owner and owner in words else 0)
        if score > 0:
            scored.append((
                score,
                f"[{it['kind']}] {it.get('qualified_name') or it.get('name')}: {it.get('signature')}",
            ))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [line for _, line in scored[:limit]]


def build_skeleton_packets(
    run_dir: Path,
    c03: dict[str, Any],
    selected: dict[str, Any],
    prompt_file: Path | None = None,
    context_provider: str = "legacy",
    rules_file: Path | None = None,
    agent_material_profile: str = "r04",
) -> list[dict[str, Any]]:
    """Build per-class packets for Step 4 Cangjie skeleton & member_mapping generation."""
    layout = RunLayout(run_dir)
    prompt_path = prompt_file or (HERE / "prompts" / "skeleton_prompt.md")
    members_table = read_json(layout.java_skeleton_dir / "members.json")
    prompt_head = prompt_path.read_text(encoding="utf-8").strip()

    file_records = {f["source_file"]: f for f in members_table.get("files", [])}
    members_by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in members_table.get("members", []):
        orig = m.get("source_location", {}).get("file", "")
        src_rel = orig[len("original/"):] if orig.startswith("original/") else orig
        members_by_file[src_rel].append(m)

    # Also summarize inherited test invocations for subclasses (e.g., Caverphone2Test -> AbstractStringEncoderTest)
    inv_by_exec: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for inv in members_table.get("test_invocations", []):
        inv_by_exec[inv["execution_class"].rsplit(".", 1)[-1]].append(inv)

    target_pkg = (c03.get("packages") or ["translated_tests"])[0]
    packets_dir = layout.cangjie_skeleton_dir / "packets"
    tasks: list[dict[str, Any]] = []

    sources = selected["selected_test_files"] + (selected.get("test_support_files", []) if context_provider == "jtcc" else [])
    for src_rel in sources:
        if src_rel not in file_records:
            if context_provider == "jtcc":
                raise ValueError("JTCC_SKELETON_PACKET_SCOPE_MISSING:" + src_rel)
            continue
        frec = file_records[src_rel]
        skel_java = (layout.java_skeleton_dir / frec["skeleton_file"]).read_text(encoding="utf-8")
        class_short = Path(src_rel).stem
        unique = "_" + sha256_text(src_rel)[:10] if context_provider == "jtcc" else ""
        target_cj_name = f"{class_short}{unique}_test.cj"

        member_lines = [
            f"- `{m['id']}` | kind={m['kind']} | role={m['role']} | has_body={m.get('has_body', False)} | has_init={bool(m.get('initializer'))}"
            for m in members_by_file.get(src_rel, [])
        ]
        inherited = [
            inv for inv in inv_by_exec.get(class_short, [])
            if inv["declaring_class"] != inv["execution_class"]
        ]
        inh_section = ""
        if inherited:
            inh_section = "\n## 继承自测试基类的可执行测试入口（如需在本类落地请一并登记映射）\n" + "\n".join(
                f"- selector=`{iv['selector']}` -> source_member_id=`{iv['source_member_id']}`"
                for iv in inherited
            ) + "\n"

        sigs = relevant_c03_signatures(skel_java, c03, limit=35)
        body = (
            f"{prompt_head}\n\n"
            f"## 目标包名与输出文件名\n"
            f"- target_package: `{target_pkg}`\n"
            f"- target_file: `{target_cj_name}`\n"
            f"- source_members_file: `02-java-skeleton/members.json`\n\n"
            f"## 目标仓颉业务公开签名（C03）\n"
            + ("\n".join(f"- {s}" for s in sigs) or "- (无公开签名)")
            + "\n\n## 本文件源成员清单（必须全部出现在 member_mapping 中）\n"
            + ("\n".join(member_lines) or "- (本文件无直接声明成员，参见下方继承入口)")
            + inh_section
            + f"\n\n## Java 测试骨架源码（{src_rel}）\n```java\n{skel_java.strip()}\n```\n"
        )
        if context_provider == "jtcc":
            from jtcc_adapter import skeleton_assistance
            if rules_file is None:
                raise ValueError("JTCC_SKELETON_RULES_REQUIRED")
            assistance = skeleton_assistance(run_dir, src_rel)
            body += "\n## JTCC 骨架辅助上下文（不提供第二份 Java 骨架）\n"
            for item in assistance:
                content = item["content"]
                if agent_material_profile in {"exact", "task"}:
                    from skeleton_reading import build
                    from reading_verify import verify_skeleton_view
                    view, coverage = build(content)
                    result = verify_skeleton_view(content, view, coverage)
                    # Sharing overhead can exceed savings in small files; keep the original then.
                    if result["viewBytes"] < result["originalBytes"]:
                        content = view
                    else:
                        coverage = None
                    write_json(packets_dir / f"{class_short}{unique}_skeleton_coverage.json",
                               {"sourcePath": src_rel, "auxiliaryPath": item["path"], "auxiliarySha256": item["sha256"],
                                "externalSkeletonSha256": frec["skeleton_sha256"], "coverage": coverage,
                                "result": result, "selected": "SHARED" if coverage else "ORIGINAL"})
                elif agent_material_profile != "r04":
                    raise ValueError("JTCC_READING_PROFILE")
                body += "\n来源：" + item["path"] + "; SHA256=" + item["sha256"] + "\n\n" + content + "\n"
            body += "\n## 已选转换规则\n" + json.dumps(select_tagged_rules(skel_java, rules_file), ensure_ascii=False) + "\n"
        pkt_path = packets_dir / f"{class_short}{unique}_skeleton_packet.md"
        resp_path = layout.cangjie_skeleton_dir / "responses" / f"{class_short}{unique}_skeleton_response.json"
        write_text(pkt_path, body)
        tasks.append({
            "class_name": class_short,
            "source_file": src_rel,
            "target_file": target_cj_name,
            "packet": pkt_path,
            "response": resp_path,
        })
    return tasks


def apply_skeleton_responses(run_dir: Path, tasks: list[dict[str, Any]]) -> Path:
    skel_dir = RunLayout(run_dir).cangjie_skeleton_dir
    all_mappings: list[dict[str, Any]] = []
    seen_targets = set()
    for task in tasks:
        data = read_json(Path(task["response"]))
        from jtcc_adapter import safe
        safe(skel_dir, data["target_file"])
        if data["target_file"] != task["target_file"] or data["target_file"] in seen_targets:
            raise ValueError("SKELETON_RESPONSE_FILE_IDENTITY")
        seen_targets.add(data["target_file"])
        if (RunLayout(run_dir).context_dir / "jtcc/provider-state.json").is_file():
            deps = HERE.parent / "tools/jtcc/prototypes/jtcc/.deps"
            if str(deps) not in sys.path:
                sys.path.append(str(deps))
            import jsonschema
            jsonschema.validate(data, read_json(HERE / "schemas/skeleton_response.schema.json"))
            if any(r["status"] != "blocked" and r["target_file"] != data["target_file"] for r in data["member_mapping"]):
                raise ValueError("JTCC_CROSS_FILE_MAPPING")
        write_text(skel_dir / data["target_file"], data["cangjie_skeleton"].rstrip() + "\n")
        for row in data["member_mapping"]:
            row.setdefault("source_members_file", "02-java-skeleton/members.json")
            all_mappings.append(row)
    out = skel_dir / "member_mapping.json"
    write_json(out, all_mappings)
    if (RunLayout(run_dir).context_dir / "jtcc/provider-state.json").is_file():
        from jtcc_adapter import seal_target_skeleton
        seal_target_skeleton(run_dir)
    return out


def pack_and_slice_batches(
    run_dir: Path,
    task_config: dict[str, Any],
    c03: dict[str, Any],
    rules_file: Path,
    state: StateStore,
    prompt_file: Path | None = None,
    extra_context_by_slot: dict[str, list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    """Pack slots into Batch 0 (infra) + 10-12 method / 250-line batches and emit 3-10KB packets."""
    layout = RunLayout(run_dir)
    if task_config.get("context", {}).get("provider") == "jtcc":
        from jtcc_packets import pack
        return pack(run_dir, task_config, c03, rules_file, state,
                    prompt_file or HERE / "prompts/batch_translate_prompt.md",
                    relevant_c03_signatures, select_tagged_rules, extra_context_by_slot)
    batch_cfg = task_config.get("batching", {})
    max_methods = int(batch_cfg.get("max_methods", 12))
    max_lines = int(batch_cfg.get("max_lines", 250))

    members_table = read_json(layout.java_skeleton_dir / "members.json")
    member_by_id = {m["id"]: m for m in members_table.get("members", [])}
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    prompt_head = (prompt_file or (HERE / "prompts" / "batch_translate_prompt.md")).read_text(encoding="utf-8").strip()

    # Load optional on-demand coverage index if present
    cov_idx_file = layout.context_dir / "coverage_index.json"
    cov_by_sel = read_json(cov_idx_file).get("by_selector", {}) if cov_idx_file.is_file() else {}

    by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in mappings:
        if row.get("status") == "blocked":
            if row.get("source_member_id"):
                state.update_slot(row["source_member_id"], status="blocked", note=row.get("adaptation", "skeleton blocked"))
            continue
        if row.get("status") == "mapped" and row.get("fill_slot") in {"body", "initializer"} and row.get("slot_id"):
            sid = row["slot_id"]
            st = state.data["slots"].get(sid, {}).get("status")
            if st in {"translated", "pass_verified", "deferred", "blocked", "target_behavior_diff"}:
                continue
            by_target[row["target_file"]].append(row)

    frag_dir = layout.fragment_dir
    batches_dir = frag_dir / "batches"
    responses_dir = frag_dir / "responses"
    results_dir = frag_dir / "results"
    manifest: list[dict[str, Any]] = []
    batch_seq = 1

    for target_file, rows in sorted(by_target.items()):
        skel_text = (layout.cangjie_skeleton_dir / target_file).read_text(encoding="utf-8")
        pkg_m = re.search(r"(?m)^\s*package\s+([^\r\n]+)", skel_text)
        target_pkg = pkg_m.group(1).strip() if pkg_m else "default"

        infra_rows, test_rows = [], []
        total_lines = 0
        for row in rows:
            sm = member_by_id.get(row["source_member_id"], {})
            code = sm.get("original_body" if row["fill_slot"] == "body" else "initializer") or ""
            total_lines += max(1, len(code.splitlines()))
            role = str(sm.get("role", ""))
            if role == "test" or role.startswith("test_"):
                test_rows.append(row)
            else:
                infra_rows.append(row)

        chunks: list[tuple[str, list[dict[str, Any]]]] = []
        if len(rows) <= max_methods and total_lines <= 200:
            chunks.append(("all", rows))
        else:
            if infra_rows:
                chunks.append(("infra", infra_rows))
            cur, cur_lines = [], 0
            for row in test_rows:
                sm = member_by_id.get(row["source_member_id"], {})
                ln = max(1, len((sm.get("original_body") or "").splitlines()))
                if cur and (len(cur) >= max_methods or cur_lines + ln > max_lines):
                    chunks.append(("test", cur))
                    cur, cur_lines = [], 0
                cur.append(row)
                cur_lines += ln
            if cur:
                chunks.append(("test", cur))

        # Shared context from context_tool v2 shared.json + already-translated Batch 0 helpers
        class_short = target_file[:-len("_test.cj")] if target_file.endswith("_test.cj") else Path(target_file).stem
        shared_path = layout.context_dir / "suites" / class_short / "shared.json"
        shared_snippet = ""
        if shared_path.is_file():
            sh_data = read_json(shared_path)
            fields_preview = [str(x)[:200] for x in (sh_data.get("fields") or sh_data.get("shared_members") or [])[:8]]
            if fields_preview:
                shared_snippet = "\n### 上下文工具共享成员摘要\n" + "\n".join(f"- `{fp}`" for fp in fields_preview) + "\n"

        done_helpers: list[str] = []
        for r_done in mappings:
            if r_done.get("target_file") == target_file and r_done.get("slot_id"):
                rf = results_dir / f"{r_done['slot_id']}.json"
                if rf.is_file():
                    sm = member_by_id.get(r_done.get("source_member_id", ""), {})
                    if not str(sm.get("role", "")).startswith("test"):
                        ro = read_json(rf)
                        done_helpers.append(f"// {r_done['target_signature']}\n{ro['code']}")

        for kind, chunk in chunks:
            bid = f"B{batch_seq:03d}"
            batch_seq += 1
            java_concat = "\n\n".join(
                (member_by_id.get(r["source_member_id"], {}).get(
                    "original_body" if r["fill_slot"] == "body" else "initializer"
                ) or "")
                for r in chunk
            )
            c03_lines = relevant_c03_signatures(java_concat, c03)
            rules = select_tagged_rules(java_concat, rules_file)

            slot_blocks: list[str] = []
            for r in chunk:
                sid = r["slot_id"]
                sm = member_by_id.get(r["source_member_id"], {})
                jcode = sm.get("original_body" if r["fill_slot"] == "body" else "initializer") or ""
                sel_key = r["source_member_id"].split("::", 1)[-1] if "::" in r["source_member_id"] else ""
                block = (
                    f"### Slot `{sid}` | fill=`{r['fill_slot']}` | Target: `{r['target_signature']}`\n"
                    f"- Source Member: `{r['source_member_id']}` (role=`{sm.get('role')}`)\n"
                    f"```java\n{jcode.strip()}\n```"
                )
                if sel_key in cov_by_sel:
                    cov_m = ", ".join(f"{m['class']}.{m['name']}" for m in cov_by_sel[sel_key][:8])
                    block += f"\n- 按需覆盖观测到的业务方法：`{cov_m}`"
                if extra_context_by_slot and extra_context_by_slot.get(sid):
                    sup = "\n".join(
                        f"- `{c['query']}` -> `{c['id']}`:\n```java\n{c['detail']}\n```"
                        for c in extra_context_by_slot[sid]
                    )
                    block += f"\n#### 补充查询上下文（{sid}）\n{sup}"
                slot_blocks.append(block)

            packet_md = (
                f"# Batch Translation Packet: `{bid}` (`{target_file}`, kind=`{kind}`)\n\n"
                f"{prompt_head}\n\n"
                f"## 2. 所属类共享头与已定型基建\n"
                f"- batch_id: `{bid}`\n"
                f"- target_package: `package {target_pkg}`\n"
                f"- target_file: `{target_file}`\n"
                f"```cangjie\n{skel_text[:2500].strip()}\n```\n"
                + shared_snippet
                + ("\n### 已定型 Batch-0 辅助成员\n```cangjie\n" + "\n\n".join(done_helpers)[:2000] + "\n```\n" if done_helpers else "")
                + "\n## 3. 本批涉及的仓颉业务公开签名（C03）\n"
                + ("\n".join(f"- {s}" for s in c03_lines) or "- (无匹配签名，若缺失请填 status=need_context)")
                + "\n\n## 4. 本批命中的转换规则\n"
                + "\n".join(f"- **{r['id']} ({r['name']})**: {r['target']}" for r in rules)
                + "\n\n## 5. 待翻译槽位清单（必须逐一返回相同 slot_id）\n\n"
                + "\n\n".join(slot_blocks)
                + "\n"
            )
            pkt_path = batches_dir / f"{bid}_packet.md"
            resp_path = responses_dir / f"{bid}_response.json"
            write_text(pkt_path, packet_md)
            manifest.append({
                "batch_id": bid,
                "kind": kind,
                "target_file": target_file,
                "slot_ids": [r["slot_id"] for r in chunk],
                "packet": str(pkt_path),
                "packet_bytes": len(packet_md.encode("utf-8")),
                "packet_sha256": sha256_text(packet_md),
                "response": str(resp_path),
            })

    write_json(frag_dir / "batch_manifest.json", manifest)
    return manifest


def _clean_code_body(code: str, fill_slot: str) -> str:
    cleaned = code.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[A-Za-z0-9_]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    if fill_slot == "body":
        m = OUTER_FUNC_RE.match(cleaned)
        if m:
            cleaned = m.group(1).strip()
    return cleaned


def _clean_imports(raw_imports: list[str]) -> tuple[list[str], list[str]]:
    valid, bad = [], []
    for item in raw_imports:
        s = item.strip()
        if s.startswith("import "):
            s = s[len("import "):].strip()
        s = s.rstrip(";").strip()
        if not s:
            continue
        if CJ_IMPORT_RE.fullmatch(s):
            if s not in valid:
                valid.append(s)
        else:
            bad.append(item)
    return valid, bad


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
            seen.add(sid)
            row = map_by_slot[sid]
            sm = member_by_id.get(row["source_member_id"], {})
            status = item.get("status")

            if status == "ok":
                code = _clean_code_body(item.get("code", ""), row["fill_slot"])
                if not code or any(tok in code for tok in ("FRAGMENT_", "SKELETON_PLACEHOLDER")):
                    summary["rejected"].append({"slot_id": sid, "reason": "代码为空或残留占位符"})
                    continue
                imports, bad_imps = _clean_imports(item.get("imports", []))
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
                        **({"jtcc_context": {
                            "bindingContentId": batch["bindingContentId"],
                            "packetSha256": batch["packet_sha256"],
                            "packetRelativePath": batch["packetRelativePath"],
                            "resultCodeSha256": __import__("jtcc_adapter").digest(code),
                        }} if "bindingContentId" in batch else {}),
                    },
                )
                state.update_slot(
                    sid,
                    status="translated",
                    batch_id=batch["batch_id"],
                    weak_assertion_flag=weak_flag,
                    packet_sha256=batch["packet_sha256"],
                )
                summary["accepted"].append(sid)

            elif status == "need_context":
                prev_rounds = int(state.data["slots"].get(sid, {}).get("context_rounds", 0))
                queries = [q for q in item.get("queries", []) if q.strip()]
                if prev_rounds < 2 and queries:
                    state.update_slot(sid, status="need_context", context_rounds=prev_rounds + 1, queries=queries)
                    summary["need_context"][sid] = queries
                else:
                    state.update_slot(sid, status="deferred", context_rounds=prev_rounds, note=item.get("note") or "补查满2轮仍缺定义")

            elif status == "blocked":
                note = item.get("note", "").strip() or "模型判定机制或目标接口不可迁移"
                state.update_slot(sid, status="blocked", note=note)
                summary["blocked"].append({"slot_id": sid, "note": note})

        for miss in sorted(expected - seen):
            summary["missing_slots"].append(miss)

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
    for stale in results_tests_dir.glob("*.cj"):
        stale.unlink(missing_ok=True)
    mappings = read_json(skel_dir / "member_mapping.json")

    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in mappings:
        if row.get("target_file") and row.get("slot_id"):
            by_file[row["target_file"]].append(row)

    slot_lines: dict[str, dict[str, Any]] = {}
    import_origins: dict[str, dict[str, list[str]]] = {}
    generated_files: list[str] = []
    isolated_slots: list[dict[str, str]] = []

    for target_file, rows in sorted(by_file.items()):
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

            if res_path.is_file():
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
                wrapped = f"// __SLOT_START__:{sid}\n{indent}{indented}\n{indent}// __SLOT_END__:{sid}"
                edits.append((a, b, wrapped))
            else:
                method_pat = re.compile(
                    r"(?m)^[ \t]*(?:@TestCase\s*\r?\n[ \t]*)?(?:public\s+|private\s+|protected\s+)?func\s+"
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

        final_lines: list[str] = []
        active_starts: dict[str, int] = {}
        for raw_ln in source.splitlines():
            s_m = re.search(r"// __SLOT_START__:([A-Za-z0-9_-]+)", raw_ln)
            e_m = re.search(r"// __SLOT_END__:([A-Za-z0-9_-]+)", raw_ln)
            if s_m:
                active_starts[s_m.group(1)] = len(final_lines) + 1
                continue
            if e_m:
                sid = e_m.group(1)
                start_ln = active_starts.pop(sid, len(final_lines))
                slot_lines[sid] = {
                    "file": target_file,
                    "start_line": start_ln,
                    "end_line": max(start_ln, len(final_lines)),
                }
                continue
            final_lines.append(raw_ln)

        assembled_text = "\n".join(final_lines) + "\n"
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
    if task_cfg.get("context", {}).get("provider") == "jtcc":
        from jtcc_adapter import lock_static_inputs
        from jtcc_packets import verify_packets
        lock_static_inputs(task_cfg, env_cfg, run_dir)
        if args.action == "ingest":
            verify_packets(run_dir, read_json(layout.fragment_dir / "batch_manifest.json"))
    if args.action == "pack":
        c03 = read_json(layout.preflight_dir / "cangjie_symbols.json")
        m = pack_and_slice_batches(run_dir, task_cfg, c03, Path(env_cfg["rules_file"]), state)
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
