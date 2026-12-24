"""Run one complete PMTool workflow. Only the analysis step is delegated."""
from pathlib import Path
import json
import re
import sys

from common import java_classpath, read_json, write_json, write_text
PM_ROOT = Path(__file__).resolve().parent / "src"

STAGE = "project_materials"
OUTPUTS = ("project_materials.json", "project_materials.md", "target_signatures.json")


def _config(task, env, selected):
    paths = task["paths"]
    java = Path(paths["java_project"])
    scope = task.get("scope", {})
    tests = selected["selected_test_files"] + selected["test_support_files"]
    # 仅在显式指定了非空 java_main_dirs（如多模块工程）时收窄业务扫描范围；空列表或未配置保持原行为。
    main_dirs = [Path(rel).as_posix().rstrip("/") for rel in (scope.get("java_main_dirs") or []) if rel]
    business_include = [f"{rel}/**/*.java" for rel in main_dirs] if main_dirs else ["**/*.java"]
    sources = [dict(name="business", language="java", path=str(java), role="business",
                    include=business_include, exclude=["**/test/**", "**/tests/**", *tests,
                                                       *scope.get("exclude", [])]),
               dict(name="tests", language="java", path=str(java), role="test", include=tests)]
    for i, root in enumerate([paths["cangjie_business"], *paths.get("cangjie_extra_deps", [])]):
        sources.append(dict(name=f"cj{i}", language="cangjie", role="business", path=root,
                            include=["**/*.cj"], exclude=["**/test/**", "**/tests/**",
                                                          "**/*_test.cj", "**/*Test.cj"]))
    java_bin = Path(env["java_home"]) / "bin"
    suffix = ".exe" if sys.platform == "win32" else ""
    return dict(project_name=task["project_id"], sources=sources,
                parsers=dict(java=str(java_bin / ("java" + suffix)), javac=str(java_bin / ("javac" + suffix)),
                             java_classpath=java_classpath(task, env),
                             cangjie_helper=env["cj_ast_dump"]))


def _resolve_citation(source, members):
    """仅在同文件且行范围完整覆盖的唯一证据下校正成员 ID，无法确定时原样交由原生校验拒绝。"""
    key = source.get("member_id")
    if not key or not (source.get("quote") or "").strip():
        return key
    file_id = source.get("file_id")
    start, end = source.get("start_line"), source.get("end_line")
    if not file_id or start is None or end is None:
        return key

    # 1. 已存在的成员若位于同文件但行范围完全不相交，常见于同名重载错标，仅按同名唯一覆盖成员校正。
    if key in members:
        fid, first, last, name = members[key]
        if fid == file_id and max(start, first) > min(end, last) and name:
            same_name = [
                mid for mid, (m_fid, m_first, m_last, m_name) in members.items()
                if m_fid == file_id and m_name == name and m_first <= start <= end <= m_last
            ]
            if same_name:
                narrowest = min(members[mid][2] - members[mid][1] for mid in same_name)
                best = [mid for mid in same_name if members[mid][2] - members[mid][1] == narrowest]
                if len(best) == 1:
                    return best[0]
        return key

    # 2. 未知哈希 ID（允许 22~26 位十六进制以兼容漏抄/多抄 1~2 位），仅在同文件完整覆盖且长前缀唯一时校正。
    if not re.fullmatch(r"M-[0-9a-fA-F]{22,26}", key):
        return key
    covering = [
        mid for mid, (fid, first, last, _) in members.items()
        if fid == file_id and first <= start <= end <= last
    ]
    for prefix_len in (14, 10):
        matches = [mid for mid in covering if mid.startswith(key[:prefix_len])]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            return key
    return key


def merge_inputs(work, draft, jobs):
    """保留原始响应和原问题。还原成员短编号，对跨分片同号或同定位条目/问题去重与消歧。"""
    issues = {issue["id"]: issue for issue in draft.get("issues", [])}
    items_by_id = {item["id"]: item for item in draft.get("items", []) if "id" in item}
    semantic_keys = {
        (item["category"], item["subject"], item["title"])
        for item in draft.get("items", [])
        if all(k in item for k in ("category", "subject", "title"))
    }
    paths = []
    for number, job in enumerate(jobs, 1):
        path = job["response"]
        data = read_json(path)
        if set(data["reviewed_file_ids"]) != set(job["files"]):
            raise ValueError(f"模块审阅范围不完整或越界：{path}")
        changed = False
        alias_map = job.get("member_aliases") or {}
        members = job.get("members", {})
        # 只取所报行范围与同文件成员范围的交集。引文不变，仍由 PMTool 逐条核验。
        for entry in data["items"] + data["issues"]:
            if alias_map and entry.get("related_members"):
                decoded = [alias_map.get(k, k) for k in entry["related_members"]]
                if decoded != entry["related_members"]:
                    entry["related_members"] = decoded
                    changed = True
            # 仅处理选填关联，保留原始响应并逐条记录；引文定位仍须通过原工具校验。
            if members and entry.get("sources") and entry.get("related_members"):
                invalid = [key for key in entry["related_members"] if key not in members]
                if invalid:
                    entry["related_members"] = [k for k in entry["related_members"] if k not in invalid]
                    data.setdefault("analysis_notes", []).append(
                        f"{entry['id']} 未匹配的可选成员引用 {invalid} 已隔离，保留原引文。")
                    changed = True
            for source in entry.get("sources", []):
                original = source.get("member_id")
                if original in alias_map:
                    source["member_id"] = alias_map[original]
                    original = source["member_id"]
                    changed = True
                resolved = _resolve_citation(source, members)
                if resolved != original:
                    source["member_id"] = resolved
                    data.setdefault("analysis_notes", []).append(
                        f"{entry['id']} 引文 {source['file_id']}:{source['start_line']} "
                        f"按位置与成员证据校正 {original} → {resolved}")
                    changed = True
                member = members.get(resolved)
                if not member or member[0] != source["file_id"]:
                    continue
                start, end = source["start_line"], source["end_line"]
                lo, hi = max(start, member[1]), min(end, member[2])
                if lo <= hi and (lo, hi) != (start, end):
                    source.update(start_line=lo, end_line=hi)
                    changed = True
        # 多分片合并时防条目 ID 与 (category, subject, title) 语义定位冲突，原响应保持只读。
        id_remap: dict[str, str] = {}
        deduped_items = []
        for item in data["items"]:
            # 对模型偶发的跨字段标签组合笔误仅做保守降级（→ pending），绝不自动升级为 confirmed，也不改引文内容。
            basis = item.get("basis")
            status = item.get("status")
            downgrade_reason = None
            if basis == "ai_analysis" and status == "extracted":
                downgrade_reason = "basis=ai_analysis 不可标 extracted"
            elif basis == "heuristic_candidate" and status not in (None, "pending"):
                downgrade_reason = f"basis=heuristic_candidate 仅可标 pending（原 {status}）"
            elif status == "confirmed" and not (item.get("confirmation_note") or "").strip():
                downgrade_reason = "status=confirmed 缺少 confirmation_note"
            elif status not in (None, "pending", "missing") and not item.get("sources"):
                downgrade_reason = f"status={status} 缺少 sources 来源"
            if downgrade_reason:
                item["status"] = "pending"
                data.setdefault("analysis_notes", []).append(
                    f"条目 {item.get('id')} 状态保守降级为 pending（{downgrade_reason}），原响应只读保留。")
                changed = True
            item_id = item.get("id")
            if item_id and item_id in items_by_id:
                if items_by_id[item_id] == item:
                    data.setdefault("analysis_notes", []).append(f"分片 {number} 重复条目 {item_id} 已去重。")
                    changed = True
                    continue
                new_id = f"review-{number}-{item_id}"
                seq = 2
                while new_id in items_by_id:
                    new_id = f"review-{number}-{seq}-{item_id}"
                    seq += 1
                id_remap[item_id] = new_id
                item["id"] = new_id
                data.setdefault("analysis_notes", []).append(
                    f"条目 {item_id} 的跨分片补充说明另存为 {new_id}，原记录保留。")
                changed = True
            if all(k in item for k in ("category", "subject", "title")):
                skey = (item["category"], item["subject"], item["title"])
                if skey in semantic_keys:
                    base_title = item["title"]
                    cand_title = f"{base_title}（分片 {number}）"
                    seq = 2
                    while (item["category"], item["subject"], cand_title) in semantic_keys:
                        cand_title = f"{base_title}（分片 {number}-{seq}）"
                        seq += 1
                    item["title"] = cand_title
                    data.setdefault("analysis_notes", []).append(
                        f"条目 {item.get('id')} 标题补充为「{cand_title}」以避免跨分片语义定位冲突。")
                    changed = True
                semantic_keys.add((item["category"], item["subject"], item["title"]))
            if item.get("id"):
                items_by_id[item["id"]] = item
            deduped_items.append(item)
        if len(deduped_items) != len(data["items"]):
            data["items"] = deduped_items
        for issue in data["issues"]:
            if issue["kind"] == "read_failure":
                raise RuntimeError(f"项目约定子代理报告证据读取失败：{path}")
            if id_remap and issue.get("related_items"):
                remapped = [id_remap.get(iid, iid) for iid in issue["related_items"]]
                if remapped != issue["related_items"]:
                    issue["related_items"] = remapped
                    changed = True
            key = issue["id"]
            if key in issues and issues[key] != issue:
                new_key = f"review-{number}-{key}"
                seq = 2
                while new_key in issues:
                    new_key = f"review-{number}-{seq}-{key}"
                    seq += 1
                issue["id"] = new_key
                data.setdefault("analysis_notes", []).append(
                    f"问题 {key} 的补充说明另存为 {issue['id']}，原记录保留。")
                changed = True
            issues[issue["id"]] = issue
        if changed:
            path = work / f"merge_input_{number}.json"
            write_json(path, data)
        paths.append(path)
    return paths


def _review_schema(work):
    """CLI 需要封闭的对象结构。只约束本次模型输出，不改 PM 原生格式及校验。"""
    schema = read_json(PM_ROOT / "schemas/analysis_contribution.schema.json")
    item = schema["$defs"]["ContributionItem"]
    # 4.0 的 content 是自由对象。保留常用接口字段和开放文本补充项。
    fields = {key: {"type": "array", "items": {"type": "string"}}
              for key in ("source_signature", "target_signature", "required_imports")}
    fields.update({key: {"type": "string"} for key in
                   ("target_package", "call_form", "behavior", "decisions", "implementation_evidence", "details")})
    item["properties"]["content"] = dict(type="object", properties=fields, required=list(fields),
                                           additionalProperties=False)
    for obj in [schema, *schema["$defs"].values()]:
        obj["required"] = list(obj["properties"])
        for prop in obj["properties"].values():
            prop.pop("default", None)
            if "const" in prop:
                prop["enum"] = [prop.pop("const")]
    path = work / "project_review.schema.json"
    write_json(path, schema)
    return path


def generate_project(layout, task, env, selected, channel, run_pmtool):
    """扫描、分析、合并及导出均由项目材料工具组织。"""
    config = _config(task, env, selected)
    work = layout.work / STAGE
    work.mkdir(parents=True, exist_ok=True)
    config["output_dir"] = str(work)
    write_json(work / "config.json", config)
    run_pmtool(env, work, "scan", "--config", work / "config.json")
    counts = read_json(work / "scan.json")["coverage"]["status_counts"]
    if counts.get("parse_failure") and not counts.get("parsed"):
        raise RuntimeError(f"全部源码解析失败，请检查 SDK、Java 助手及路径长度，详见 {work / 'index.sqlite'}")
    index = work / "index.sqlite"
    run_pmtool(env, work, "draft", "--index", index, "--output", work / "draft.json")
    policy = task.get("policy", {})
    if policy.get("project_static_only"):
        return _publish(layout, env, index, work / "draft.json", run_pmtool)
    if policy.get("reviewed_project_dir"):
        # 输出目录也参与快照标识。核对输入与草稿，使用原索引复查，绝不篡改快照号。
        prior = Path(policy["reviewed_project_dir"])
        for filename, ignored in [("config.json", "output_dir"), ("draft.json", "snapshot_id")]:
            before, now = read_json(prior / filename), read_json(work / filename)
            before.pop(ignored)
            now.pop(ignored)
            if filename == "draft.json":
                for doc in (before, now):
                    doc["read_scope"]["config"].pop("output_dir", None)
            if before != now:
                raise ValueError(f"项目输入已变更，不能复用已审查材料 {filename}")
        reviewed = prior / "reviewed.json"
        if read_json(reviewed)["phase"] != "codex_reviewed":
            raise ValueError("项目约定未完成审查")
        return _publish(layout, env, prior / "index.sqlite", reviewed, run_pmtool)
    schema = _review_schema(work)
    files = []
    while True:
        page = json.loads(run_pmtool(env, work, "query", "--index", index, "--table", "files",
                                    "--offset", len(files), "--limit", 1000))
        files.extend(page["records"])
        if page["next_offset"] is None:
            break
    run_pmtool(env, work, "packet", "--index", index, "--output", work / "packets")
    packet_limit = task.get("batching", {}).get("project_packet_max_chars")
    jobs = channel.request_material(
        "project_packets",
        files=files,
        prompt_file=PM_ROOT / "prompts/ANALYSIS.md",
        **({"max_chars": packet_limit} if packet_limit is not None else {}),
    )
    channel.request_agents(STAGE, jobs, schema)
    export_review(layout, env, jobs, run_pmtool)


def export_review(layout, env, jobs, run_pmtool):
    """合并模块贡献，通过工具的快照、引文及完整性检查后再发布。"""
    work = layout.work / STAGE
    index = work / "index.sqlite"
    responses = merge_inputs(work, read_json(work / "draft.json"), jobs)
    reviewed = work / "reviewed.json"
    run_pmtool(env, work, "merge", "--index", index, "--base", work / "draft.json",
               "--analysis", *responses, "--mark-complete", "--output", reviewed)
    _publish(layout, env, index, reviewed, run_pmtool)


def _publish(layout, env, index, reviewed, run_pmtool):
    work = layout.work / STAGE
    run_pmtool(env, work, "check", "--index", index, "--materials", reviewed, "--live")
    run_pmtool(env, work, "export", "--index", index, "--materials", reviewed,
               "--output", work / "final", "--target-signatures")
    for name in OUTPUTS:
        dest = layout.materials / name
        write_text(dest, (work / "final" / name).read_text(encoding="utf-8"))
    _attach_excerpts(work, layout.materials / "target_signatures.json")
    _set_package(layout)


def _attach_excerpts(work, path):
    """仅从 PM 已允许审阅的证据包取源码，按成员 ID 关联，不读原工程。"""
    directory = work / "packets"
    if not (directory / "manifest.json").is_file():
        return
    view = read_json(path)
    manifest = read_json(directory / "manifest.json")
    if manifest["snapshot_id"] != view["snapshot_id"]:
        raise ValueError("签名与审阅包快照不一致")
    allowed = set(read_json(work / "draft.json")["read_scope"]["reviewable_file_ids"])
    wanted_callables = {m["member_id"]: m for m in view.get("callables", [])}
    wanted_types = {m["member_id"]: m for m in view.get("types", [])}
    wanted_ids = set(wanted_callables) | set(wanted_types)
    lines, spans = {}, {}
    for part in manifest["parts"]:
        for rec in read_json(directory / part["file"])["records"]:
            row = rec["value"]
            fid = row.get("file_id")
            if fid not in allowed:
                continue
            if rec["record_type"] == "members" and row["id"] in wanted_ids:
                spans[row["id"]] = (fid, row["start_line"], row["end_line"])
            elif rec["record_type"] == "source":
                lines.setdefault(fid, {}).update(enumerate(row["content"].splitlines(), row["start_line"]))
    for mid, (fid, start, end) in spans.items():
        content = lines.get(fid, {})
        if mid in wanted_callables and end - start < 40 and all(i in content for i in range(start, end + 1)):
            wanted_callables[mid]["excerpt"] = "\n".join(content[i] for i in range(start, end + 1)).strip()
        if mid in wanted_types and start in content:
            # 保留类型声明首行（含 <: 父接口/父类约束），供回调适配器与翻译阶段准确核对继承要求。
            wanted_types[mid]["header"] = content[start].strip()
    write_json(path, view)


def _set_package(layout):
    config = read_json(layout.translation_config)
    packages = read_json(layout.materials / "target_signatures.json")["packages"]
    if not config.get("target_package") and len(packages) == 1:
        config["target_package"] = packages[0]
        write_json(layout.translation_config, config)
