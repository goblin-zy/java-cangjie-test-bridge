"""Check generated Cangjie declarations and their Java member mappings before filling."""

import argparse
import json
from pathlib import Path
import re
import sys
from typing import NamedTuple

# Slot helpers from the integrated fragment_tool.py.


def inside(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"路径超出允许目录: {name}")
    return path


def markers(slot):
    return f"/* FRAGMENT_BEGIN:{slot} */", f"/* FRAGMENT_END:{slot} */"


def region(source, slot):
    start, end = markers(slot)
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError(f"{slot}: 起止标记必须各出现一次")
    a, b = source.index(start), source.index(end) + len(end)
    if a + len(start) >= b - len(end) or "/* FRAGMENT_" in source[a + len(start):b - len(end)]:
        raise ValueError(f"{slot}: 标记顺序错误、空槽或嵌套")
    return a, b


class Token(NamedTuple):
    value: str
    start: int
    end: int


TOKEN = re.compile(
    r"(?P<comment>//[^\r\n]*|/\*.*?\*/)"
    r'''|""".*?"""|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\W\d]\w*|::|[^\s]''',
    re.DOTALL,
)
MARKER = re.compile(r"/\* FRAGMENT_(?:BEGIN|END):([A-Za-z0-9_-]+) \*/")
TYPE_DECLARATIONS = {"class", "struct", "interface", "enum"}
MEMBER_DECLARATIONS = TYPE_DECLARATIONS | {"func", "init", "let", "var", "prop"}
MEMBER_MODIFIERS = {
    "public", "protected", "internal", "private", "static", "abstract", "open",
    "override", "redef", "operator", "const", "sealed", "mut",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def tokens(source):
    return [Token(match[0], match.start(), match.end())
            for match in TOKEN.finditer(source) if match.lastgroup != "comment"]


def selector_key(selector):
    if "(" not in selector:
        return selector + "()"
    return re.sub(r"\s+", "", selector)


def source_members(run, config, required):
    project = Path(config["project_root"]).resolve()
    selected_files = {inside(project, name) for name in config["test_files"]}
    permitted_files = selected_files | {inside(project, name) for name in config.get("test_support_files", [])}
    tables = {}
    selectors = {}
    default_required = set()
    invocations = []
    for table_path in sorted((run / "02-java-skeleton").rglob("members.json")):
        table = load(table_path)
        table_id = table_path.relative_to(run).as_posix()
        indexed = {}
        records = {item["original_file"]: item["source_file"] for item in table["files"]}
        selected_classes = {
            cls["qualified_name"]
            for cls in table.get("classes", [])
            if inside(project, Path(table["input_root"]) / records[cls["source_location"]["file"]]) in selected_files
        }
        for member in table["members"]:
            original = records[member["source_location"]["file"]]
            source_path = inside(project, Path(table["input_root"]) / original)
            if source_path not in permitted_files:
                continue
            key = member["id"]
            indexed[key] = member
            if member["role"] == "test" or member["role"].startswith("test_"):
                if source_path in selected_files:
                    default_required.add(key)
                # Declaring-class selectors continue to work for older member tables.
                selectors.setdefault(selector_key(key.split("::", 1)[1]), set()).add(key)
        for invocation in table.get("test_invocations", []):
            key = invocation["source_member_id"]
            if key in indexed:
                selectors.setdefault(selector_key(invocation["selector"]), set()).add(key)
                exec_cls = invocation.get("execution_class")
                if not selected_classes or not exec_cls or exec_cls in selected_classes:
                    invocations.append(invocation)
        tables[table_id] = indexed
    if not tables:
        raise ValueError("未找到 Java 成员表")
    if required:
        expected = set(required)
    elif config.get("selected_test_methods"):
        expected = set()
        for selector in config["selected_test_methods"]:
            matches = selectors.get(selector_key(selector), set())
            if len(matches) != 1:
                raise ValueError(f"测试选择器无法唯一定位源成员：{selector}")
            expected.update(matches)
    else:
        expected = default_required
    all_ids = {member_id for table in tables.values() for member_id in table}
    if not expected:
        raise ValueError("没有找到要核对的测试；请检查本轮选中的文件或成员")
    if expected - all_ids:
        raise ValueError(f"选中的源成员不存在：{sorted(expected - all_ids)}")
    return tables, expected, invocations


def qualified_names(code, keyword):
    sequence = tokens(code)
    for start, token in enumerate(sequence[:-1]):
        if token.value != keyword:
            continue
        i = start + 1
        name = sequence[i].value
        while i + 2 < len(sequence) and sequence[i + 1].value in {".", "::"}:
            name += sequence[i + 1].value + sequence[i + 2].value
            i += 2
        yield name


class TargetSource:
    def __init__(self, path):
        self.code = path.read_text(encoding="utf-8-sig")
        self.tokens = tokens(self.code)
        self.values = [token.value for token in self.tokens]
        self.owners = []
        self.closing = {}
        scopes = []
        declared_type = None
        for i, value in enumerate(self.values):
            self.owners.append(tuple(owner for _, owner in scopes))
            if value in TYPE_DECLARATIONS and i + 1 < len(self.values) and self.values[i + 1].isidentifier():
                declared_type = self.values[i + 1]
            elif value == "{":
                scopes.append((i, declared_type))
                declared_type = None
            elif value == "}":
                if not scopes:
                    raise ValueError("目标源码有未配对的右花括号")
                start, _ = scopes.pop()
                self.closing[start] = i
        if scopes:
            raise ValueError("目标源码有未配对的左花括号")

    def declaration(self, row):
        signature = [token.value for token in tokens(row["target_signature"])]
        keywords = {"func", "init", "let", "var", "prop"}
        pivot = next((i for i, value in enumerate(signature) if value in keywords), -1)
        if pivot < 0 or pivot + 1 >= len(signature):
            raise ValueError("target_signature 缺少可识别的声明")
        name = "init" if signature[pivot] == "init" else signature[pivot + 1]
        if name != row["target_member"]:
            raise ValueError(f"target_member 与签名不一致：{row['target_member']} / {name}")
        target_class = row.get("target_class")
        expected_scope = tuple(target_class.rsplit(".", 1)[-1].split("$")) if target_class else ()
        candidates = []
        for i, item in enumerate(self.values):
            end = i + len(signature)
            if (item == signature[0] and self.values[i:end] == signature
                    and self.owners[i] == expected_scope
                    and self.signature_ends_at(end, signature[pivot])):
                candidates.append((i, end))
        if len(candidates) != 1:
            raise ValueError(f"目标声明匹配 {len(candidates)} 处：{target_class or '<package>'}.{row['target_signature']}")
        return candidates[0]

    def signature_ends_at(self, end, kind):
        if end == len(self.values) or self.values[end] in {"{", "=", ";", "let", "var", "func", "}", "@"}:
            return True
        if kind not in {"let", "var"}:
            return False
        gap = self.code[self.tokens[end - 1].end:self.tokens[end].start]
        if "\n" not in gap:
            return False
        while end < len(self.values) and self.values[end] in MEMBER_MODIFIERS:
            end += 1
        return end < len(self.values) and self.values[end] in MEMBER_DECLARATIONS

    def slot(self, row, end):
        slot = row["slot_id"]
        start, stop = region(self.code, slot)
        begin_marker, end_marker = markers(slot)
        if not tokens(self.code[start + len(begin_marker):stop - len(end_marker)]):
            raise ValueError(f"槽位 {slot} 缺少占位内容")
        if row["fill_slot"] == "body" and end in self.closing:
            opening = self.tokens[end].end
            closing = self.tokens[self.closing[end]].start
            if opening <= start < stop <= closing and not tokens(self.code[opening:start] + self.code[stop:closing]):
                return
        if row["fill_slot"] == "initializer" and end < len(self.tokens) and self.values[end] == "=":
            opening = self.tokens[end].end
            if opening <= start and not tokens(self.code[opening:start]):
                return
        raise ValueError(f"槽位 {slot} 未包住目标声明的 {row['fill_slot']} 占位")


def target_packages(roots):
    paths = {path for root in roots for path in (root.rglob("*.cj") if root.is_dir() else [root])}
    return {pkg for path in paths
            for pkg in qualified_names(path.read_text(encoding="utf-8-sig"), "package")}


def wrong_namespace(import_name, packages):
    if any(import_name == package or import_name.startswith(package + ".") for package in packages):
        return []
    short = import_name.split("::")[-1]
    return sorted(package for package in packages if "::" in package
                  and (short == package.split("::")[-1] or short.startswith(package.split("::")[-1] + ".")))


def _skeleton_declared_names(skeleton: Path) -> dict[str, set[str]]:
    """提取仓颉骨架源码中实际声明的成员名称，用于区分骨架直接实现与未登记成员。"""
    by_file: dict[str, set[str]] = {}
    decl_re = re.compile(r"\b(?:func|let|var|prop)\s+([A-Za-z_]\w*)\b|\b(init)\s*\(")
    for path in sorted(skeleton.rglob("*.cj")):
        rel = path.relative_to(skeleton).as_posix()
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        names = {m.group(1) or m.group(2) for m in decl_re.finditer(text)}
        by_file[rel] = names
    return by_file


def _member_code_text(member: dict) -> str:
    return "\n".join(filter(None, [
        member.get("signature_source"),
        member.get("original_body"),
        member.get("initializer"),
    ]))


def _build_member_audit(
    tables: dict,
    expected: set[str],
    invocations: list[dict],
    mapping: list[dict],
    skeleton: Path,
    *,
    required_override: bool = False,
) -> dict:
    """以源成员 ID 为主键向映射表左连接，并按 test_invocations 实际执行入口对账。"""
    all_members: dict[str, dict] = {}
    for table in tables.values():
        all_members.update(table)

    rows_by_member: dict[str, list[dict]] = {}
    merged_into: dict[str, list[dict]] = {}
    added_target_members: list[dict] = []
    for row in mapping:
        mid = row.get("source_member_id")
        if mid is None:
            added_target_members.append({
                "target_file": row.get("target_file"),
                "target_class": row.get("target_class"),
                "target_member": row.get("target_member"),
                "slot_id": row.get("slot_id"),
                "adaptation": row.get("adaptation", ""),
            })
            continue
        rows_by_member.setdefault(mid, []).append(row)
        for merged_id in row.get("merged_source_member_ids") or []:
            merged_into.setdefault(merged_id, []).append(row)

    # 1. 按 test_invocations 的实际 selector 对账（支持同一声明对应多个继承执行入口）。
    exec_classes_by_member: dict[str, set[str]] = {}
    for inv in invocations:
        exec_classes_by_member.setdefault(inv["source_member_id"], set()).add(inv.get("execution_class") or "")

    invocation_audit: list[dict] = []
    missing_invocations: list[dict] = []
    invocations_by_member: dict[str, list[dict]] = {}
    for inv in invocations:
        mid = inv["source_member_id"]
        exec_cls = inv.get("execution_class")
        selector = inv.get("selector") or f"{exec_cls}#{all_members.get(mid, {}).get('name', '')}"
        candidates = rows_by_member.get(mid, [])
        matched = [r for r in candidates if r.get("source_execution_class") == exec_cls]
        if not matched and len(exec_classes_by_member.get(mid, set())) <= 1:
            # 兼容未填写 source_execution_class 的旧映射表（仅当该成员无多执行类歧义时）。
            matched = [r for r in candidates if not r.get("source_execution_class")]
        if matched:
            row = matched[0]
            if row.get("status") == "blocked":
                inv_status = "blocked"
            elif row.get("status") == "reused":
                inv_status = "reused"
            elif row.get("slot_id"):
                inv_status = "mapped_slot"
            else:
                inv_status = "mapped_direct"
            entry = {
                "selector": selector,
                "source_member_id": mid,
                "declaring_class": inv.get("declaring_class"),
                "execution_class": exec_cls,
                "status": inv_status,
                "target_file": row.get("target_file"),
                "target_class": row.get("target_class"),
                "target_member": row.get("target_member"),
                "slot_id": row.get("slot_id"),
                "adaptation": row.get("adaptation", ""),
            }
        else:
            entry = {
                "selector": selector,
                "source_member_id": mid,
                "declaring_class": inv.get("declaring_class"),
                "execution_class": exec_cls,
                "status": "missing",
                "target_file": None,
                "target_class": None,
                "target_member": None,
                "slot_id": None,
                "adaptation": "",
            }
            if not required_override or mid in expected:
                missing_invocations.append({
                    "selector": selector,
                    "source_member_id": mid,
                    "execution_class": exec_cls,
                })
        invocation_audit.append(entry)
        invocations_by_member.setdefault(mid, []).append(entry)

    # 2. 构建源码级辅助方法/字段/构造器引用图，用于追踪调用链与识别疑似辅助缺口。
    member_texts = {mid: _member_code_text(m) for mid, m in all_members.items()}
    call_tokens = {mid: set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", text)) for mid, text in member_texts.items()}
    word_tokens = {mid: set(re.findall(r"\b([A-Za-z_]\w*)\b", text)) for mid, text in member_texts.items()}

    helpers_by_name: dict[str, list[str]] = {}
    for mid, m in all_members.items():
        if m.get("role") == "helper" and m.get("name"):
            helpers_by_name.setdefault(m["name"], []).append(mid)

    mapped_ids = {mid for mid, rows in rows_by_member.items() if any(r.get("status") != "blocked" for r in rows)}
    referenced_by: dict[str, list[str]] = {}
    calls_helpers: dict[str, list[str]] = {}
    for caller_id, caller in all_members.items():
        c_calls = call_tokens[caller_id]
        c_words = word_tokens[caller_id]
        caller_owner = caller.get("owner") or ""
        caller_file = (caller.get("source_location") or {}).get("file") or ""
        callees: list[str] = []
        for name in sorted(c_calls):
            candidates = [cid for cid in helpers_by_name.get(name, []) if cid != caller_id]
            if not candidates:
                continue
            # 优先匹配同类或同文件内的同名辅助方法，避免跨类同名方法（如 toString/getFoo）产生误连。
            same_owner = [cid for cid in candidates if all_members[cid].get("owner") == caller_owner]
            same_file = [cid for cid in candidates if (all_members[cid].get("source_location") or {}).get("file") == caller_file]
            picked = same_owner or same_file or candidates
            for callee_id in picked:
                callees.append(callee_id)
                referenced_by.setdefault(callee_id, []).append(caller_id)
        calls_helpers[caller_id] = sorted(set(callees))
        for target_id, target in all_members.items():
            if target_id == caller_id:
                continue
            role = target.get("role", "")
            tname = target.get("name") or ""
            if role == "field" and tname and tname in c_words:
                referenced_by.setdefault(target_id, []).append(caller_id)
            elif role == "constructor":
                short_owner = (target.get("owner") or "").rsplit(".", 1)[-1].rsplit("$", 1)[-1]
                if short_owner and (re.search(rf"\bnew\s+{re.escape(short_owner)}\s*\(", member_texts[caller_id])
                                    or (caller.get("owner") == target.get("owner") and "super(" in member_texts[caller_id])):
                    referenced_by.setdefault(target_id, []).append(caller_id)

    # 3. 结合骨架源码声明信息完成全量源成员左连接。
    skeleton_decls = _skeleton_declared_names(skeleton)
    target_files_by_owner: dict[str, set[str]] = {}
    for mid, rows in rows_by_member.items():
        owner = all_members.get(mid, {}).get("owner")
        if owner:
            for r in rows:
                if r.get("target_file"):
                    target_files_by_owner.setdefault(owner, set()).add(r["target_file"])

    member_records: list[dict] = []
    disposition_counts: dict[str, int] = {}
    role_disposition: dict[str, dict[str, int]] = {}
    warnings: list[dict] = []

    for mid in sorted(all_members):
        member = all_members[mid]
        role = member.get("role", "unknown")
        name = member.get("name") or ""
        rows = rows_by_member.get(mid, [])
        refs = sorted(set(referenced_by.get(mid, [])))
        mapped_refs = [r for r in refs if r in mapped_ids]
        affected_invs = [inv["selector"] for inv in invocations_by_member.get(mid, [])]
        if not affected_invs and mapped_refs:
            # 沿直接引用回溯受影响的测试入口，便于定位辅助缺口波及面。
            affected_invs = sorted({
                inv["selector"]
                for ref_id in mapped_refs
                for inv in invocations_by_member.get(ref_id, [])
            })[:12]

        target_files = sorted({r["target_file"] for r in rows if r.get("target_file")})
        target_members = sorted({
            f"{r.get('target_class') or '<package>'}.{r.get('target_member')}"
            for r in rows if r.get("target_member")
        })
        slot_ids = sorted({r["slot_id"] for r in rows if r.get("slot_id")})
        adaptations = [r.get("adaptation", "") for r in rows if r.get("adaptation")]

        if rows:
            statuses = {r.get("status") for r in rows}
            if slot_ids:
                disposition = "slot"
                evidence = f"已映射为 {len(slot_ids)} 个独立待填充槽位"
            elif statuses == {"blocked"}:
                disposition = "blocked"
                evidence = "; ".join(adaptations) or "映射表标记为 blocked"
            elif statuses == {"reused"}:
                disposition = "reused"
                evidence = "; ".join(adaptations) or "复用已有目标或骨架成员"
            else:
                disposition = "direct_skeleton"
                evidence = "; ".join(adaptations) or "已在仓颉骨架中直接实现，无需独立填充槽位"
        elif mid in merged_into:
            mrows = merged_into[mid]
            disposition = "merged_or_inlined"
            target_files = sorted({r["target_file"] for r in mrows if r.get("target_file")})
            target_members = sorted({
                f"{r.get('target_class') or '<package>'}.{r.get('target_member')}"
                for r in mrows if r.get("target_member")
            })
            slot_ids = sorted({r["slot_id"] for r in mrows if r.get("slot_id")})
            evidence = "映射表显式登记已合并或内联至目标成员"
        elif role == "test" or role.startswith("test_"):
            if mid in expected or any(inv["status"] == "missing" for inv in invocations_by_member.get(mid, [])):
                disposition = "missing_required"
                evidence = "必需执行测试缺少对应仓颉骨架映射"
            else:
                disposition = "excluded_out_of_scope"
                evidence = "非本轮选中执行范围的测试声明（未出现在选中执行类的 test_invocations 中）"
        else:
            owner_files = sorted(target_files_by_owner.get(member.get("owner") or "", set()))
            lookup_name = "init" if role == "constructor" else name
            matched_skel_files = [tf for tf in owner_files if lookup_name and lookup_name in skeleton_decls.get(tf, set())]
            if matched_skel_files:
                disposition = "direct_skeleton"
                target_files = matched_skel_files
                target_members = [lookup_name]
                evidence = "仓颉骨架源码中已直接出现同名声明（member_mapping.json 未单独登记）"
            elif mapped_refs:
                disposition = "pending_review"
                evidence = f"未见映射记录，但被 {len(mapped_refs)} 个已映射成员引用，需人工核实是否已内联或缺失"
                warnings.append({
                    "source_member_id": mid,
                    "role": role,
                    "name": name,
                    "reason": evidence,
                    "referenced_by_mapped": mapped_refs[:8],
                    "affected_invocations": affected_invs,
                })
            else:
                disposition = "unreferenced_support"
                evidence = "未被本轮已映射测试或辅助调用链引用，无需生成独立槽位"

        disposition_counts[disposition] = disposition_counts.get(disposition, 0) + 1
        role_disposition.setdefault(role, {})[disposition] = role_disposition.get(role, {}).get(disposition, 0) + 1
        member_records.append({
            "source_member_id": mid,
            "role": role,
            "owner": member.get("owner"),
            "name": name,
            "disposition": disposition,
            "target_files": target_files,
            "target_members": target_members,
            "slot_ids": slot_ids,
            "evidence": evidence,
            "referenced_by_mapped": mapped_refs,
            "calls_helpers": calls_helpers.get(mid, []),
            "affected_invocations": affected_invs,
        })

    # 4. 为辅助方法构建调用链摘要（如 check -> test -> context），便于离线核验辅助行为流向。
    rec_by_id = {row["source_member_id"]: row for row in member_records}
    helper_chains: dict[str, dict] = {}
    for mid, m in sorted(all_members.items()):
        if m.get("role") != "helper":
            continue
        chain = [mid]
        visited_chain = {mid}
        cur = mid
        while len(chain) < 8:
            next_helpers = [h for h in calls_helpers.get(cur, []) if h not in visited_chain]
            if not next_helpers:
                break
            cur = next_helpers[0]
            visited_chain.add(cur)
            chain.append(cur)
        rec = rec_by_id[mid]
        helper_chains[mid] = {
            "name": m.get("name"),
            "owner": m.get("owner"),
            "disposition": rec["disposition"],
            "slot_ids": rec["slot_ids"],
            "direct_callers": sorted(set(referenced_by.get(mid, []))),
            "direct_callees": calls_helpers.get(mid, []),
            "sample_chain": chain,
        }

    inv_counts: dict[str, int] = {}
    for inv in invocation_audit:
        inv_counts[inv["status"]] = inv_counts.get(inv["status"], 0) + 1

    return {
        "schema_version": "1.0",
        "summary": {
            "source_members": len(member_records),
            "disposition_counts": disposition_counts,
            "role_disposition": role_disposition,
            "invocations": {
                "total": len(invocation_audit),
                "by_status": inv_counts,
                "missing": len(missing_invocations),
            },
            "warning_count": len(warnings),
            "added_target_members": len(added_target_members),
        },
        "missing_invocations": missing_invocations,
        "warnings": warnings,
        "invocations": invocation_audit,
        "members": member_records,
        "helper_chains": helper_chains,
        "added_target_members": added_target_members,
    }


def verify(run, roots=(), required=()):
    roots = tuple(root.resolve(strict=True) for root in roots)
    config = load(run / "translation_config.json")
    tables, expected, invocations = source_members(run, config, required)
    skeleton = run / "05-cangjie-skeleton"
    mapping = load(skeleton / "member_mapping.json")
    if not isinstance(mapping, list) or any(not isinstance(row, dict) for row in mapping):
        raise ValueError("member_mapping.json 应为映射对象数组")
    packages = target_packages(roots)
    errors, blocked = [], []
    seen, declarations = set(), set()
    assigned_slots = {}
    files = {}
    for row in mapping:
        member_id = row.get("source_member_id")
        try:
            member = None
            if member_id is not None:
                table = inside(run, row["source_members_file"]).relative_to(run).as_posix()
                member = tables.get(table, {}).get(member_id)
                if member is None:
                    raise ValueError("源成员在指定成员表或本轮范围中不存在")
            elif not row.get("adaptation"):
                raise ValueError("新增目标成员应说明来源和作用")
            status = row["status"]
            if status == "blocked":
                if not member_id or not row.get("adaptation"):
                    raise ValueError("blocked 必须给出源成员和原因")
                blocked.append(member_id)
                seen.add(member_id)
                continue
            if status not in {"mapped", "reused"}:
                raise ValueError(f"未知的映射状态 {status}")
            if status == "reused":
                path = (skeleton / row["target_file"]).resolve()
                if not path.is_relative_to(skeleton) and not any(path == root or path.is_relative_to(root) for root in roots):
                    raise ValueError("复用的目标文件不在骨架或已给出的目标源码范围内")
            else:
                path = inside(skeleton, row["target_file"])
            if path not in files:
                files[path] = TargetSource(path)
            target = files[path]
            start, end = target.declaration(row)
            if (path, start) in declarations:
                raise ValueError("目标声明被重复映射")
            declarations.add((path, start))
            fill, slot = row.get("fill_slot"), row.get("slot_id")
            if fill is not None:
                if (status != "mapped" or fill not in {"body", "initializer"}
                        or not re.fullmatch(r"[A-Za-z0-9_-]+", slot or "") or slot in assigned_slots):
                    raise ValueError(f"无效或重复的槽位 {slot}")
                original_field = "original_body" if fill == "body" else "initializer"
                if member is None or not member.get(original_field):
                    raise ValueError(f"槽位 {slot} 缺少对应的 Java 原文 {original_field}")
                target.slot(row, end)
                assigned_slots[slot] = path
            elif slot is not None:
                raise ValueError(f"槽位 {slot} 缺少填充类型")
            seen.add(member_id)
        except (KeyError, OSError, TypeError, ValueError) as error:
            errors.append(f"{member_id}: {error}")
    for path in sorted(skeleton.rglob("*.cj")):
        source = path.read_text(encoding="utf-8-sig")
        for name in qualified_names(source, "import"):
            namespaced = wrong_namespace(name, packages)
            if namespaced:
                errors.append(f"{path.name}: import {name} 缺少正确的包命名空间，可用声明 {namespaced}")
        for marker in sorted(set(MARKER.findall(source))):
            if assigned_slots.get(marker) != path:
                errors.append(f"{path.name}: 槽位 {marker} 没有关联到本文件的成员映射")
    errors.extend(f"{member_id}: 缺少有效的成员映射" for member_id in sorted(expected - seen))

    # 全量源成员左连接与继承测试执行入口对账：仅对确实缺少执行映射阻塞，疑似辅助缺口记录为告警。
    audit = _build_member_audit(
        tables, expected, invocations, mapping, skeleton, required_override=bool(required)
    )
    for miss in audit["missing_invocations"]:
        msg = f"{miss['source_member_id']}: 缺少执行入口 {miss['selector']} 的有效映射"
        if msg not in errors:
            errors.append(msg)
    audit_path = skeleton / "member_audit.json"
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "failed" if errors else ("partial" if blocked else "passed"),
        "checked_members": len(seen - {None}),
        "required_members": len(expected),
        "slots": len(assigned_slots),
        "blocked": blocked,
        "errors": errors,
        "warnings": [f"{w['source_member_id']} ({w['role']}): {w['reason']}" for w in audit["warnings"]],
        "missing_invocations": audit["missing_invocations"],
        "audit_summary": audit["summary"],
        "audit_report": "05-cangjie-skeleton/member_audit.json",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path, help="包含 Java 成员、生成骨架和本轮配置的目录")
    parser.add_argument("--target-source", action="append", type=Path, default=[], help="可重复，校对包命名空间的目标源码")
    parser.add_argument("--required-member", action="append", default=[], help="可重复，覆盖默认要求核对的成员 ID")
    parser.add_argument("--report", type=Path, help="结构检查 JSON 输出路径")
    args = parser.parse_args()
    try:
        report = verify(args.run.resolve(), args.target_source, args.required_member)
    except (KeyError, OSError, TypeError, ValueError) as error:
        report = {"status": "failed", "errors": [str(error)]}
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(output, end="")
    return {"passed": 0, "failed": 1, "partial": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
