"""[Missing Tool 3] Batch auto-packer, 3-10KB context slicer, 5-stage output cleaner, and assembler."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[2] / "orchestrator"
for _p in (_ORCH_DIR, Path(__file__).resolve().parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from common import ORCHESTRATOR_DIR, RunLayout, StateStore, emit_event, load_task_and_env, read_json, sha256_text, write_json, write_text
from skeleton_parts import merge_class_parts

HERE = ORCHESTRATOR_DIR

_IDENTIFIER = r"[^\W\d]\w*"
_IMPORT_PATH = rf"{_IDENTIFIER}(?:::{_IDENTIFIER})?(?:\.{_IDENTIFIER})*"
_IMPORT_MEMBER = rf"{_IDENTIFIER}(?:\.{_IDENTIFIER})*(?:[ \t]+as[ \t]+{_IDENTIFIER})?"
CJ_IMPORT_RE = re.compile(
    rf"{_IMPORT_PATH}(?:\.\*|[ \t]+as[ \t]+{_IDENTIFIER}"
    rf"|\.\{{[ \t]*{_IMPORT_MEMBER}(?:[ \t]*,[ \t]*{_IMPORT_MEMBER})*[ \t]*\}})?"
)
OUTER_FUNC_RE = re.compile(
    r"^\s*(?:@TestCase\s*)?(?:public\s+|private\s+|protected\s+)?func\s+\w+\s*\([^)]*\)\s*(?::\s*[\w?<>., ]+)?\s*\{([\s\S]*)\}\s*$"
)
JAVA_ASSERT_RE = re.compile(
    r"\b(?:assert\w+|fail|expect|assertThat)\s*\(|@Test\s*\([^)]*expected\s*="
)
CJ_ASSERT_RE = re.compile(r"@(?:Assert|Expect|AssertThrows|Fail)\b|\bfail\s*\(")


RULE_FEATURES = {
    "null_assert": (r"\bassert(?:Not)?Null\s*\(", "ASSERT-05"),
    "exception_assert": (r"\bassertThrows\w*\s*\(|@Test\s*\([^)]*\bexpected\s*=", "ASSERT-03"),
    "array_assert": (r"\bassertArrayEquals\s*\(", "ASSERT-02"),
    "tolerance": (r"\bassertEquals\s*\([^,\n]+,[^,\n]+,\s*(?:[\d.eE+-]+[fFdD]?\s*\)|(?:delta|epsilon|tolerance)\b)", "ASSERT-08"),
    "no_exception": (r"\bassertDoesNotThrow\s*\(", "ASSERT-07"),
    "fail": (r"\bfail\s*\(", "ASSERT-06"),
    "lifecycle": (r"\b(?:BeforeEach|AfterEach|Before|After|setUp|tearDown)\b", "TEST-02"),
    "null": (r"\bnull\b", "TYPE-03"),
    "exception": (r"\b(?:try|catch|finally)\b", "EXCEPTION-01"),
    "loop": (r"\b(?:for|while)\b", "SYNTAX-02"),
    "array": (r"\[\s*\]|\bnew\s+\w+\s*\[", "TYPE-02"),
    "float": (r"\b(?:double|float|Double|Float)\b", "TYPE-05"),
    "lambda": (r"->", "FUNC-02"),
    "escape": (r'\\(?:[btnfr"\\]|u[\da-fA-F]{4})', "SYNTAX-05"),
    "list": (r"\b(?:ArrayList|List)\b", "LIB-02"),
}


def select_tagged_rules(java_snippets: str, rules_file: Path) -> list[dict[str, str]]:
    rules = read_json(rules_file).get("rules", [])
    by_id = {rule["id"]: rule for rule in rules}
    picked = []
    for tag, (pattern, legacy_id) in RULE_FEATURES.items():
        if re.search(pattern, java_snippets):
            matches = [rule["id"] for rule in rules if tag in rule.get("tags", [])]
            picked.extend(matches or [legacy_id])
    defaults = ["SYNTAX-01", "ASSERT-01", "TEST-01"]
    for rule in rules:
        if "baseline" in rule.get("tags", []):
            defaults.append(rule["id"])
    picked = list(dict.fromkeys(rid for rid in picked if rid in by_id))[:4]
    picked.extend(rid for rid in dict.fromkeys(defaults[:2]) if rid in by_id and rid not in picked)
    for rid in [*defaults, *by_id]:
        if len(picked) >= 3:
            break
        if rid in by_id and rid not in picked:
            picked.append(rid)
    return [by_id[rid] for rid in picked]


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
    *,
    target_source: Path | None = None,
    skeleton_max_members: int = 25,
    legacy_classes: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """Build per-class packets for Step 4 Cangjie skeleton & member_mapping generation."""
    layout = RunLayout(run_dir)
    prompt_path = prompt_file or (HERE / "prompts" / "skeleton_prompt.md")
    members_table = read_json(layout.java_skeleton_dir / "members.json")
    if skeleton_max_members < 1:
        raise ValueError("skeleton_max_members 必须为正整数")
    member_index = {m["id"]: m for m in members_table.get("members", [])}
    prompt_head = prompt_path.read_text(encoding="utf-8").strip()
    target_evidence = ""
    if target_source:
        source_root = target_source / "src"
        if not source_root.is_dir():
            source_root = target_source
        sources = sorted(path for path in source_root.rglob("*.cj")
                         if not path.name.endswith("_test.cj")
                         and not {"test", "tests"}.intersection(path.relative_to(source_root).parts))
        if len(sources) == 1 and sources[0].stat().st_size <= 10_000:
            source_text = sources[0].read_text(encoding="utf-8-sig")
            target_evidence = (
                f"\n\n## 唯一的目标业务实现文件 {sources[0].name}\n"
                "将源码和注释作为证据。核对每个目标 API 实际支持的算法版本、参数和行为，"
                "尤其不要用另一个算法版本替代源测试。逐项记录继承的测试及受阻原因。\n"
                f"```cj\n{source_text}\n```\n"
            )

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

    for class_index, src_rel in enumerate(selected["selected_test_files"], 1):
        if src_rel not in file_records:
            continue
        frec = file_records[src_rel]
        skel_java = (layout.java_skeleton_dir / frec["skeleton_file"]).read_text(encoding="utf-8")
        class_short = Path(src_rel).stem
        target_cj_name = f"{class_short}_test.cj"
        execution_class = ".".join(filter(None, [frec.get("package"), class_short]))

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
        direct = members_by_file.get(src_rel, [])
        entries = dict.fromkeys([m["id"] for m in direct] + [item["source_member_id"] for item in inherited])
        if len(entries) > skeleton_max_members and class_short not in legacy_classes:
            ordered = sorted(entries, key=lambda mid: member_index[mid]["role"].startswith("test"))
            prefix = f"C{class_index:03d}_T"
            ordinal = {mid: f"{prefix}{i:03d}" for i, mid in enumerate(ordered, 1)}
            parts = [ordered[i:i+skeleton_max_members] for i in range(0, len(ordered), skeleton_max_members)]
            selectors = {item["source_member_id"]: item["selector"] for item in inherited}
            for index, part in enumerate(parts, 1):
                assigned = {mid: ordinal[mid] for mid in part}
                lines = []
                for mid in part:
                    member = member_index[mid]
                    signature = " ".join(str(member.get("signature_source") or member.get("name", "")).split())
                    text = f"- `{mid}` | {member['role']} | slot_id=`{assigned[mid]}` | {signature}"
                    if mid in selectors:
                        text += f" | execution selector=`{selectors[mid]}`"
                    lines.append(text)
                base_rule = (
                    "本片是基座，输出 package、imports、完整 @Test 类外壳及本片成员。"
                    if index == 1 else
                    "本片是增量，只输出同名 @Test 类外壳及本片成员，不复写基座的字段、辅助函数或其他顶层声明。"
                )
                stem = f"{class_short}_part{index:02d}_skeleton"
                packet = packets_dir / f"{stem}_packet.md"
                response = layout.cangjie_skeleton_dir / "responses" / f"{stem}_response.json"
                content = (
                    f"## 分片硬约束 · {class_short} Part {index}/{len(parts)}\n"
                    f"{base_rule}\n"
                    "member_mapping 必须且只能包含列表中每个精确 source_member_id 一次。"
                    "有槽位的成员使用本行预分配的完整 slot_id，开始和结束注释逐字使用同一完整编号。"
                    "普通 Java @Test 方法对应独立 @TestCase；这里只生成声明与占位，方法体由后续阶段填写。"
                    "只有确定目标缺少必要能力时才标 blocked，原因写进 adaptation，slot_id 填 null。"
                    "不可因为索引摘录没有显示某个接口而推断它不存在。"
                    "可将改写所需的测试夹具延后在测试中实现；只凭源码材料生成结果。\n"
                    f"- package: `{target_pkg}`\n- target_file: `{target_cj_name}`\n"
                    f"- 类外壳: `@Test class {class_short} {{ ... }}`\n"
                    f"- 预分配区间: `{ordinal[part[0]]}` 至 `{ordinal[part[-1]]}`\n"
                    f"- source_members_file: `02-java-skeleton/members.json`\n\n"
                    f"{prompt_head}\n\n## 本片独占的源成员与执行入口\n" + "\n".join(lines)
                    + "\n\n## 目标公开签名\n" + "\n".join(f"- {sig}" for sig in sigs)
                    + (target_evidence if index == 1 else "") + "\n"
                )
                if not packet.is_file() or packet.read_text(encoding="utf-8") != content:
                    # A changed distribution must never silently consume an
                    # older response from a different set of members.
                    if packet.is_file():
                        stale = [response, response.with_suffix(".partial.json")]
                        for old in stale:
                            if old.is_file():
                                digest = sha256_text(old.read_text(encoding="utf-8", errors="replace"))[:12]
                                old.replace(old.with_name(f"{old.stem}.{digest}.stale.json"))
                    write_text(packet, content)
                tasks.append({
                    "class_name": class_short, "execution_class": execution_class, "source_file": src_rel,
                    "target_file": target_cj_name, "packet": packet, "response": response,
                    "part_index": index, "part_count": len(parts), "slots_by_member": assigned,
                    "item_count": len(part),
                })
            continue
        body = (
            f"{prompt_head}\n\n"
            f"## 目标包名与输出文件名\n"
            f"- target_package: `{target_pkg}`\n"
            f"- target_file: `{target_cj_name}`\n"
            f"- slot_prefix: `C{class_index:03d}_`（本文件全部 slot_id 从此前缀开始）\n"
            f"- source_members_file: `02-java-skeleton/members.json`\n\n"
            f"## 目标仓颉业务公开签名（C03）\n"
            + ("\n".join(f"- {s}" for s in sigs) or "- (无公开签名)")
            + target_evidence
            + "\n\n## 本文件源成员清单（必须全部出现在 member_mapping 中）\n"
            + ("\n".join(member_lines) or "- (本文件无直接声明成员，参见下方继承入口)")
            + inh_section
            + f"\n\n## Java 测试骨架源码（{src_rel}）\n```java\n{skel_java.strip()}\n```\n"
        )
        pkt_path = packets_dir / f"{class_short}_skeleton_packet.md"
        resp_path = layout.cangjie_skeleton_dir / "responses" / f"{class_short}_skeleton_response.json"
        if class_short not in legacy_classes or not pkt_path.is_file():
            write_text(pkt_path, body)
        tasks.append({
            "class_name": class_short,
            "execution_class": execution_class,
            "source_file": src_rel,
            "target_file": target_cj_name,
            "packet": pkt_path,
            "response": resp_path,
            "item_count": len(entries),
        })
    return tasks


def apply_skeleton_responses(run_dir: Path, tasks: list[dict[str, Any]]) -> Path:
    skel_dir = RunLayout(run_dir).cangjie_skeleton_dir
    all_mappings: list[dict[str, Any]] = []
    by_target = defaultdict(list)
    all_slots = set()
    for task in sorted(tasks, key=lambda item: (item["target_file"], item.get("part_index", 1))):
        data = read_json(Path(task["response"]))
        if data["target_file"] != task["target_file"]:
            raise ValueError(f"Unexpected skeleton output file: {data['target_file']}")
        source = data["cangjie_skeleton"]
        # Some schema-valid responses use the local ordinal in the comments
        # while using its full, class-prefixed ID in member_mapping.
        slot_ids = [row["slot_id"] for row in data["member_mapping"] if row.get("slot_id")]
        by_ordinal = defaultdict(list)
        for sid in slot_ids:
            if "_" in sid:
                by_ordinal[sid.rsplit("_", 1)[1]].append(sid)
        for local_id, full_ids in by_ordinal.items():
            if len(full_ids) != 1 or local_id in slot_ids:
                continue
            full_id = full_ids[0]
            markers = [f"FRAGMENT_{edge}:{local_id} */" for edge in ("BEGIN", "END")]
            if all(source.count(marker) == 1 for marker in markers) and f"FRAGMENT_BEGIN:{full_id} " not in source \
                    and f"FRAGMENT_END:{full_id} " not in source:
                for marker in markers:
                    source = source.replace(marker, marker.replace(f":{local_id} ", f":{full_id} "))
        assigned = task.get("slots_by_member")
        if assigned is not None:
            actual_members = [row.get("source_member_id") for row in data["member_mapping"]]
            if len(actual_members) != len(assigned) or set(actual_members) != set(assigned):
                raise ValueError(f"{Path(task['response']).name} 的源成员超出分片范围或不完整")
        by_target[data["target_file"]].append((task, source))
        for row in data["member_mapping"]:
            row.setdefault("source_members_file", "02-java-skeleton/members.json")
            row["source_execution_class"] = task["execution_class"]
            sid = row.get("slot_id")
            if sid:
                if assigned is not None and assigned[row["source_member_id"]] != sid:
                    raise ValueError(f"{row['source_member_id']} 的槽位编号与预分配不一致: {sid}")
                if sid in all_slots:
                    raise ValueError(f"重复的槽位编号: {sid}")
                all_slots.add(sid)
            all_mappings.append(row)
    assembled = {}
    for file, fragments in by_target.items():
        first = fragments[0][0]
        count = first.get("part_count", 1)
        if [task.get("part_index", 1) for task, _ in fragments] != list(range(1, count + 1)):
            raise ValueError(f"{file} 的骨架分片序号缺失或重复")
        assembled[file] = (fragments[0][1] if count == 1 else
                           merge_class_parts([source for _, source in fragments], first["class_name"]))
    for file, source in assembled.items():
        write_text(skel_dir / file, source.rstrip() + "\n")
    out = skel_dir / "member_mapping.json"
    write_json(out, all_mappings)
    return out


def pack_and_slice_batches(
    run_dir: Path,
    task_config: dict[str, Any],
    c03: dict[str, Any],
    rules_file: Path,
    state: StateStore,
    prompt_file: Path | None = None,
    extra_context_by_slot: dict[str, list[dict[str, Any]]] | None = None,
    target_evidence: str = "",
) -> list[dict[str, Any]]:
    """Pack slots into Batch 0 (infra) + 10-12 method / 250-line batches and emit 3-10KB packets."""
    layout = RunLayout(run_dir)
    batch_cfg = task_config.get("batching", {})
    max_methods = int(batch_cfg.get("max_methods", 12))
    max_lines = int(batch_cfg.get("max_lines", 250))

    members_table = read_json(layout.java_skeleton_dir / "members.json")
    member_by_id = {m["id"]: m for m in members_table.get("members", [])}
    helpers = [m for m in member_by_id.values() if m.get("role") == "helper" and m.get("original_body")]
    inherited_by_execution: dict[str, set[str]] = defaultdict(set)
    for inv in members_table.get("test_invocations", []):
        inherited_by_execution[inv["execution_class"]].add(inv["declaring_class"])
    mappings = read_json(layout.cangjie_skeleton_dir / "member_mapping.json")
    prompt_head = (prompt_file or (HERE / "prompts" / "batch_translate_prompt.md")).read_text(encoding="utf-8").strip()

    # Load optional on-demand coverage index if present
    cov_idx_file = layout.context_dir / "coverage_index.json"
    cov_by_sel = read_json(cov_idx_file).get("by_selector", {}) if cov_idx_file.is_file() else {}
    results_dir = layout.fragment_dir / "results"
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

    frag_dir = layout.fragment_dir
    batches_dir = frag_dir / "batches"
    responses_dir = frag_dir / "responses"
    manifest: list[dict[str, Any]] = []

    for target_file, rows in sorted(by_target.items()):
        skel_text = (layout.cangjie_skeleton_dir / target_file).read_text(encoding="utf-8")
        pkg_m = re.search(r"(?m)^\s*package\s+([^\r\n]+)", skel_text)
        target_pkg = pkg_m.group(1).strip() if pkg_m else "default"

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

        # Shared context from context_tool v2 shared.json + already-translated Batch 0 helpers
        class_short = target_file[:-len("_test.cj")] if target_file.endswith("_test.cj") else Path(target_file).stem
        shared_path = layout.context_dir / "suites" / class_short / "shared.json"
        shared_snippet = ""
        if shared_path.is_file():
            sh_data = read_json(shared_path)
            fields_preview: list[str] = []
            for item in (sh_data.get("fields") or sh_data.get("shared_members") or [])[:8]:
                fields_preview.append(str(item)[:200])
            if not fields_preview:
                for rec in (sh_data.get("records") or []):
                    if rec.get("reason") == "SELECTED_TEST_TYPE":
                        continue
                    disp = rec.get("display_id") or rec.get("id") or ""
                    content = (rec.get("content") or "").strip().splitlines()
                    head = content[0] if content else ""
                    summary = f"{disp}: {head}".strip(": ")
                    if summary:
                        fields_preview.append(summary[:200])
                    if len(fields_preview) >= 8:
                        break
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

        for kind, chunk, source_lines in chunks:
            token = sha256_text(json.dumps([
                (r["slot_id"], (extra_context_by_slot or {}).get(r["slot_id"], []),
                 state.data["slots"].get(r["slot_id"], {}).get("batch_attempts", 0),
                 state.data["slots"].get(r["slot_id"], {}).get("context_rounds", 0),
                 state.data["slots"].get(r["slot_id"], {}).get("recovered_context"),
                 *((evidence_id,) if evidence_id else ()))
                for r in chunk
            ], sort_keys=True))[:12]
            bid = f"B{token}"
            java_concat = "\n\n".join(
                (member_by_id.get(r["source_member_id"], {}).get(
                    "original_body" if r["fill_slot"] == "body" else "initializer"
                ) or "")
                for r in chunk
            )
            keywords = java_concat + "\n" + target_file.replace("_test.cj", "").removesuffix("Test")
            c03_lines = relevant_c03_signatures(keywords, c03, limit=65)
            rules = select_tagged_rules(java_concat, rules_file)

            chunk_members = {r["source_member_id"] for r in chunk}
            owners = {r.get("source_execution_class") for r in chunk}
            owners.update(member_by_id[mid]["owner"] for mid in chunk_members)
            owners.update(parent for owner in list(owners) for parent in inherited_by_execution[owner])
            support_members = []
            frontier = java_concat
            seen_ids = set(chunk_members)
            for depth in range(4):
                related = [member for member in helpers if member["id"] not in seen_ids
                           and (depth == 0 or member["owner"] in owners)
                           and re.search(rf"\b{re.escape(member['name'])}\s*\(", frontier)]
                if not related or len(support_members) >= 12:
                    break
                related = sorted(related, key=lambda member: member["owner"] not in owners)[:12 - len(support_members)]
                support_members.extend(related)
                seen_ids.update(member["id"] for member in related)
                frontier = "\n".join(member["original_body"] for member in related)
            helper_context = "".join(
                f"\n### Java helper {member['owner']}.{member['name']}\n"
                f"```java\n{member['signature_source']}{member['original_body']}\n```\n"
                for member in support_members
            )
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
                + shared_snippet + helper_context
                + ("\n### 已定型 Batch-0 辅助成员\n```cangjie\n" + "\n\n".join(done_helpers)[:2000] + "\n```\n" if done_helpers else "")
                + "\n## 3. 本批涉及的仓颉业务公开签名（C03）\n"
                + ("\n".join(f"- {s}" for s in c03_lines) or "- (无匹配签名，若缺失请填 status=need_context)")
                + ("\n\n" + target_evidence if target_evidence else "")
                + "\n\n## 4. 本批命中的转换规则\n"
                + "\n".join(f"- **{r['id']} ({r['name']})**: {r.get('prompt_hint') or r['target']}" for r in rules)
                + "\n\n## 5. 待翻译槽位清单（必须逐一返回相同 slot_id）\n\n"
                + "\n\n".join(slot_blocks)
                + "\n"
            )
            pkt_path = batches_dir / f"{bid}_packet.md"
            resp_path = responses_dir / f"{bid}_response.json"
            if pkt_path.is_file():
                # An in-flight or completed response belongs to the packet
                # published under this ID, even after restarting the controller.
                packet_md = pkt_path.read_text(encoding="utf-8")
            else:
                write_text(pkt_path, packet_md)
                emit_event(run_dir, "batch_packed", stage="05_batch_packing", batch_id=bid,
                           slot_ids=[row["slot_id"] for row in chunk], packet_bytes=len(packet_md.encode("utf-8")),
                           path=pkt_path.relative_to(run_dir).as_posix(), target_file=target_file)
            manifest.append({
                "batch_id": bid,
                "kind": kind,
                "target_file": target_file,
                "slot_ids": [r["slot_id"] for r in chunk],
                "source_lines": source_lines,
                "packet": str(pkt_path),
                "packet_bytes": len(packet_md.encode("utf-8")),
                "packet_sha256": sha256_text(packet_md),
                "response": str(resp_path),
            })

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
    for stale in results_tests_dir.glob("*.cj"):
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
            excluded = slot_states.get(sid, {}).get("status") in {"blocked", "deferred", "unsupported"}

            if res_path.is_file() and not excluded:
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
