"""Standalone Cangjie test skeleton translator: packet preparation, sharding/merging, and check entry.

Zero dependency on `orchestrator/` or `tools/fragment-translation/`.
Communicates purely through standard filesystem artifacts under `<RUN_DIR>/work/` (or flat `--run <work_dir>`).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from skeleton_parts import merge_class_parts

DEFAULT_PROMPT_PATH = TOOL_DIR / "prompts" / "skeleton_prompt.md"
DEFAULT_SCHEMA_PATH = TOOL_DIR / "schemas" / "skeleton_response.schema.json"
CHECK_SKELETON_PATH = TOOL_DIR / "check_skeleton.py"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_text(path: Path, content: str) -> None:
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


def _write_json(path: Path, data: Any) -> None:
    _write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _resolve_work_dir(run_dir: Path) -> Path:
    """Support both `<RUN_DIR>` (3-partition layout with `work/`) and a flat `<work_dir>`."""
    root = run_dir.resolve()
    if (root / "02-java-skeleton").is_dir() or (root / "05-cangjie-skeleton").is_dir():
        return root
    return root / "work"


def _relevant_c03_signatures(java_snippets: str, c03: dict[str, Any], limit: int = 35) -> list[str]:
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
    """Build per-class (or sharded) packets for Step 4 Cangjie skeleton & member_mapping generation."""
    work_dir = _resolve_work_dir(run_dir)
    java_skeleton_dir = work_dir / "02-java-skeleton"
    cangjie_skeleton_dir = work_dir / "05-cangjie-skeleton"

    prompt_path = prompt_file or DEFAULT_PROMPT_PATH
    members_table = _read_json(java_skeleton_dir / "members.json")
    if skeleton_max_members < 1:
        raise ValueError("skeleton_max_members 必须为正整数")
    member_index = {m["id"]: m for m in members_table.get("members", [])}
    prompt_head = prompt_path.read_text(encoding="utf-8").strip()
    target_evidence = ""
    if target_source:
        source_root = target_source / "src"
        if not source_root.is_dir():
            source_root = target_source
        sources = sorted(
            path for path in source_root.rglob("*.cj")
            if not path.name.endswith("_test.cj")
            and not {"test", "tests"}.intersection(path.relative_to(source_root).parts)
        )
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

    inv_by_exec: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for inv in members_table.get("test_invocations", []):
        inv_by_exec[inv["execution_class"].rsplit(".", 1)[-1]].append(inv)

    target_pkg = (c03.get("packages") or ["translated_tests"])[0]
    packets_dir = cangjie_skeleton_dir / "packets"
    tasks: list[dict[str, Any]] = []

    for class_index, src_rel in enumerate(selected["selected_test_files"], 1):
        if src_rel not in file_records:
            continue
        frec = file_records[src_rel]
        skel_java = (java_skeleton_dir / frec["skeleton_file"]).read_text(encoding="utf-8")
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

        direct = members_by_file.get(src_rel, [])
        entries = dict.fromkeys([m["id"] for m in direct] + [item["source_member_id"] for item in inherited])
        keyword_corpus = "\n".join([
            skel_java,
            *(
                (member_index[mid].get("original_body") or "") + "\n" + (member_index[mid].get("initializer") or "")
                for mid in entries
                if mid in member_index
            ),
        ])
        sigs = _relevant_c03_signatures(keyword_corpus, c03, limit=80)
        if len(entries) > skeleton_max_members and class_short not in legacy_classes:
            ordered = sorted(entries, key=lambda mid: member_index[mid]["role"].startswith("test"))
            prefix = f"C{class_index:03d}_T"
            ordinal = {mid: f"{prefix}{i:03d}" for i, mid in enumerate(ordered, 1)}
            parts = [ordered[i:i + skeleton_max_members] for i in range(0, len(ordered), skeleton_max_members)]
            selectors = {item["source_member_id"]: item["selector"] for item in inherited}
            for index, part in enumerate(parts, 1):
                assigned = {mid: ordinal[mid] for mid in part}
                lines = []
                for mid in part:
                    member = member_index[mid]
                    signature = " ".join(str(member.get("signature_source") or member.get("name", "")).split())
                    text = f"- `{mid}` | {member['role']} | slot_id=`{assigned[mid]}` | {signature}"
                    if member.get("kind") == "field" and not member.get("initializer"):
                        text = f"- `{mid}` | 字段无初值，只保留声明，slot_id 和 fill_slot 填 null | {signature}"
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
                response = cangjie_skeleton_dir / "responses" / f"{stem}_response.json"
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
                    if packet.is_file():
                        stale = [response, response.with_suffix(".partial.json")]
                        for old in stale:
                            if old.is_file():
                                digest = _sha256_text(old.read_text(encoding="utf-8", errors="replace"))[:12]
                                old.replace(old.with_name(f"{old.stem}.{digest}.stale.json"))
                    _write_text(packet, content)
                tasks.append({
                    "class_name": class_short,
                    "execution_class": execution_class,
                    "source_file": src_rel,
                    "target_file": target_cj_name,
                    "packet": packet,
                    "response": response,
                    "target_package": target_pkg,
                    "part_index": index,
                    "part_count": len(parts),
                    "slots_by_member": assigned,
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
        resp_path = cangjie_skeleton_dir / "responses" / f"{class_short}_skeleton_response.json"
        if class_short not in legacy_classes or not pkt_path.is_file():
            _write_text(pkt_path, body)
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


def render_plain_test_parts(tasks, members):
    """只展开普通无参测试的增量片。类基座、夹具及复杂签名仍由统一模型处理。"""
    by_id = {row["id"]: row for row in members["members"]}
    pending = []
    for task in tasks:
        if task.get("part_index", 1) == 1 or not task.get("slots_by_member"):
            pending.append(task)
            continue
        rows = []
        bodies = []
        for mid, sid in task["slots_by_member"].items():
            member = by_id[mid]
            name = member["name"]
            if not (member["role"] == "test" and member.get("return_type") == "void"
                    and member.get("parameters") == [] and re.fullmatch(r"test[A-Z_0-9]\w*", name)
                    and [a.get("source") for a in member.get("annotations", [])] == ["@Test"]):
                break
            signature = f"func {name}(): Unit"
            rows.append(dict(source_member_id=mid, source_members_file="02-java-skeleton/members.json",
                             status="mapped", target_file=task["target_file"], target_class=task["class_name"],
                             target_member=name, target_signature=signature, fill_slot="body", slot_id=sid,
                             adaptation="普通无参测试，程序生成声明"))
            bodies.append(f'    @TestCase\n    {signature} {{ /* FRAGMENT_BEGIN:{sid} */ '
                          f'@Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:{sid} */ }}')
        else:
            source = "package " + task["target_package"] + "\n\n@Test\nclass " + task["class_name"] + " {\n" + "\n".join(bodies) + "\n}\n"
            _write_json(Path(task["response"]), dict(target_file=task["target_file"],
                                                      cangjie_skeleton=source, member_mapping=rows))
            continue
        pending.append(task)
    return pending


def apply_skeleton_responses(run_dir: Path, tasks: list[dict[str, Any]]) -> Path:
    """Validate, merge sharded skeleton responses, and publish `<work>/05-cangjie-skeleton/*_test.cj` & `member_mapping.json`."""
    skel_dir = _resolve_work_dir(run_dir) / "05-cangjie-skeleton"
    members_file = _resolve_work_dir(run_dir) / "02-java-skeleton/members.json"
    uninitialized = {m["id"] for m in _read_json(members_file)["members"]
                     if m.get("kind") == "field" and not m.get("initializer")} if members_file.exists() else set()
    all_mappings: list[dict[str, Any]] = []
    by_target = defaultdict(list)
    all_slots = set()
    for task in sorted(tasks, key=lambda item: (item["target_file"], item.get("part_index", 1))):
        data = _read_json(Path(task["response"]))
        if data["target_file"] != task["target_file"]:
            raise ValueError(f"Unexpected skeleton output file: {data['target_file']}")
        source = data["cangjie_skeleton"]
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
            if (
                all(source.count(marker) == 1 for marker in markers)
                and f"FRAGMENT_BEGIN:{full_id} " not in source
                and f"FRAGMENT_END:{full_id} " not in source
            ):
                for marker in markers:
                    source = source.replace(marker, marker.replace(f":{local_id} ", f":{full_id} "))
        # 只有声明而无 Java 初值时，保留字段声明，去掉模型误加的初始化槽。
        for row in data["member_mapping"]:
            if (row.get("source_member_id") in uninitialized and row.get("fill_slot") == "initializer"
                    and row.get("slot_id") and row.get("target_signature")):
                sid = re.escape(row["slot_id"])
                pattern = (re.escape(row["target_signature"]) + r'[ \t]*=[ \t]*/\* FRAGMENT_BEGIN:'
                           + sid + r' \*/[^\r\n]*?/\* FRAGMENT_END:' + sid + r' \*/[ \t]*(?=\r?$)')
                source, count = re.subn(pattern, lambda _: row["target_signature"], source, flags=re.M)
                if count == 1:
                    row.update(fill_slot=None, slot_id=None, adaptation="源字段无声明初值，保留声明。")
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
        assembled[file] = (
            fragments[0][1]
            if count == 1
            else merge_class_parts([source for _, source in fragments], first["class_name"])
        )
    for file, source in assembled.items():
        _write_text(skel_dir / file, source.rstrip() + "\n")
    out = skel_dir / "member_mapping.json"
    _write_json(out, all_mappings)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="独立仓颉测试骨架翻译工具（打包 / 合并落盘 / 结构检查）")
    ap.add_argument("--run", required=True, type=Path, help="<RUN_DIR> 或其 work 目录")
    ap.add_argument("--action", required=True, choices=["pack", "apply", "check"])
    ap.add_argument("--target-source", type=Path, default=None, help="目标仓颉业务源码根目录")
    ap.add_argument("--max-members", type=int, default=25, help="单类分片阈值（默认 25）")
    ap.add_argument("--prompt", type=Path, default=None, help="可选自定义骨架提示词路径")
    ap.add_argument("--manifest", type=Path, default=None, help="apply 阶段使用的任务清单 JSON")
    args = ap.parse_args()

    work_dir = _resolve_work_dir(args.run)
    skel_dir = work_dir / "05-cangjie-skeleton"
    manifest_path = args.manifest or (skel_dir / "skeleton_tasks.json")

    if args.action == "pack":
        c03 = _read_json(work_dir / "00-preflight" / "cangjie_symbols.json")
        selected = _read_json(work_dir / "00-preflight" / "selected_tests.json")
        tasks = build_skeleton_packets(
            args.run,
            c03,
            selected,
            prompt_file=args.prompt,
            target_source=args.target_source,
            skeleton_max_members=args.max_members,
        )
        serializable = [{**t, "packet": str(t["packet"]), "response": str(t["response"])} for t in tasks]
        _write_json(manifest_path, serializable)
        print(json.dumps({"packets": len(tasks), "manifest": str(manifest_path)}, ensure_ascii=False, indent=2))
        return 0

    if args.action == "apply":
        tasks = _read_json(manifest_path)
        out = apply_skeleton_responses(args.run, tasks)
        print(json.dumps({"member_mapping": str(out), "tasks": len(tasks)}, ensure_ascii=False, indent=2))
        return 0

    if not args.target_source:
        ap.error("--action check 必须指定 --target-source")
    target_src = args.target_source / "src" if (args.target_source / "src").is_dir() else args.target_source
    report_path = skel_dir / "skeleton_check.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(CHECK_SKELETON_PATH),
            "--run",
            str(work_dir),
            "--target-source",
            str(target_src),
            "--report",
            str(report_path),
        ],
        check=False,
    )
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
