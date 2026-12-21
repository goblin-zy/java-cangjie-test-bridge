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
    tests = selected["selected_test_files"] + selected["test_support_files"]
    sources = [dict(name="business", language="java", path=str(java), role="business",
                    include=["**/*.java"], exclude=["**/test/**", "**/tests/**", *tests,
                                                   *task.get("scope", {}).get("exclude", [])]),
               dict(name="tests", language="java", path=str(java), role="test", include=tests)]
    for i, root in enumerate([paths["cangjie_business"], *paths.get("cangjie_extra_deps", [])]):
        sources.append(dict(name=f"cj{i}", language="cangjie", role="business", path=root,
                            include=["**/*.cj"], exclude=["**/test/**", "**/tests/**"]))
    java_bin = Path(env["java_home"]) / "bin"
    suffix = ".exe" if sys.platform == "win32" else ""
    return dict(project_name=task["project_id"], sources=sources,
                parsers=dict(java=str(java_bin / ("java" + suffix)), javac=str(java_bin / ("javac" + suffix)),
                             java_classpath=java_classpath(task, env),
                             cangjie_helper=env["cj_ast_dump"]))


def _resolve_citation(source, members):
    """未知 ID 仅在长前缀唯一且同文件完整覆盖行范围时校正。其他情况留给原生校验拒绝。"""
    key = source.get("member_id")
    if not key or key in members or not (source.get("quote") or "").strip():
        return key
    # PM 成员键为 M- 加 24 个十六进制字符，至少保留一半且键长不变。
    if not re.fullmatch(r"M-[0-9a-fA-F]{24}", key):
        return key
    matches = [mid for mid in members if len(mid) == len(key) and mid.startswith(key[:14])]
    if len(matches) == 1:
        fid, first, last, _ = members[matches[0]]
        if fid == source["file_id"] and first <= source["start_line"] <= source["end_line"] <= last:
            return matches[0]
    return key


def merge_inputs(work, draft, jobs):
    """保留原始响应和原问题。对同号不同内容的补充说明另存新编号。"""
    issues = {issue["id"]: issue for issue in draft["issues"]}
    paths = []
    for number, job in enumerate(jobs, 1):
        path = job["response"]
        data = read_json(path)
        if set(data["reviewed_file_ids"]) != set(job["files"]):
            raise ValueError(f"模块审阅范围不完整或越界：{path}")
        changed = False
        # 只取所报行范围与同文件成员范围的交集。引文不变，仍由 PMTool 逐条核验。
        for entry in data["items"] + data["issues"]:
            # 仅处理选填关联，保留原始响应并逐条记录；引文定位仍须通过原工具校验。
            if job.get("members") and entry.get("sources") and entry.get("related_members"):
                invalid = [key for key in entry["related_members"] if key not in job["members"]]
                if invalid:
                    entry["related_members"] = [k for k in entry["related_members"] if k not in invalid]
                    data["analysis_notes"].append(f"{entry['id']} 未匹配的可选成员引用 {invalid} 已隔离，保留原引文。")
                    changed = True
            for source in entry.get("sources", []):
                members = job.get("members", {})
                original = source.get("member_id")
                resolved = _resolve_citation(source, members)
                if resolved != original:
                    source["member_id"] = resolved
                    data["analysis_notes"].append(
                        f"{entry['id']} 引文 {source['file_id']}:{source['start_line']} "
                        f"按唯一前缀与成员范围校正 {original} → {resolved}")
                    changed = True
                member = members.get(resolved)
                if not member or member[0] != source["file_id"]:
                    continue
                start, end = source["start_line"], source["end_line"]
                lo, hi = max(start, member[1]), min(end, member[2])
                if lo <= hi and (lo, hi) != (start, end):
                    source.update(start_line=lo, end_line=hi)
                    changed = True
        for issue in data["issues"]:
            if issue["kind"] == "read_failure":
                raise RuntimeError(f"项目约定子代理报告证据读取失败：{path}")
            key = issue["id"]
            if key in issues and issues[key] != issue:
                issue["id"] = f"review-{number}-{key}"
                data["analysis_notes"].append(f"问题 {key} 的补充说明另存为 {issue['id']}，原记录保留。")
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
    jobs = channel.request_material("project_packets", files=files, prompt_file=PM_ROOT / "prompts/ANALYSIS.md")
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
    wanted = {m["member_id"]: m for m in view["callables"]}
    lines, spans = {}, {}
    for part in manifest["parts"]:
        for rec in read_json(directory / part["file"])["records"]:
            row = rec["value"]
            fid = row.get("file_id")
            if fid not in allowed:
                continue
            if rec["record_type"] == "members" and row["id"] in wanted:
                spans[row["id"]] = (fid, row["start_line"], row["end_line"])
            elif rec["record_type"] == "source":
                lines.setdefault(fid, {}).update(enumerate(row["content"].splitlines(), row["start_line"]))
    for mid, (fid, start, end) in spans.items():
        content = lines.get(fid, {})
        if end - start < 40 and all(i in content for i in range(start, end + 1)):
            wanted[mid]["excerpt"] = "\n".join(content[i] for i in range(start, end + 1)).strip()
    write_json(path, view)


def _set_package(layout):
    config = read_json(layout.translation_config)
    packages = read_json(layout.materials / "target_signatures.json")["packages"]
    if not config.get("target_package") and len(packages) == 1:
        config["target_package"] = packages[0]
        write_json(layout.translation_config, config)
