"""请求按测试类打包的上下文，核对并合并分析结果。"""
import re

from common import ORCHESTRATOR_DIR as HERE, read_json, write_json


def match_symbols(query, rows):
    """先精确匹配所属类与签名。未指定类或参数时保留同名候选。"""
    def split(value):
        name, sep, params = re.sub(r"\s+", "", value).partition("(")
        return name.replace("#", ".").replace("field:", ""), sep + params

    name, args = split(query)
    matches, fallback = [], []
    for row in rows:
        candidate, signature = split(row["id"])
        if candidate != name and not candidate.endswith("." + name):
            continue
        if not args or args == signature:
            matches.append(row)
        elif re.sub(r"\bjava\.lang\.", "", args) == re.sub(r"\bjava\.lang\.", "", signature):
            fallback.append(row)
    return matches or fallback


def summarize_context(layout, task, channel):
    if task.get("policy", {}).get("context_static_only"):
        # 片段按测试类取程序解析的声明，缺少方法体仍走 symbols 按需补查。
        suites = {}
        for file in sorted((layout.context_dir / "suites").glob("*/agent_context.json")):
            view = read_json(file)
            if not view.get("records"):
                raise ValueError(f"缺少上下文记录 {file}")
            suites[file.parent.name] = list(dict.fromkeys(
                r["display_id"] for r in view["records"] if r.get("display_id")))
        if not suites:
            raise ValueError("未生成测试上下文")
        write_json(layout.materials / "context.json", {"mode": "static", "suites": suites})
        return
    schema = HERE / "schemas/material_notes_response.schema.json"
    jobs = channel.request_material("context_packets", task=task)
    channel.request_agents("context", jobs, schema)

    # 任务响应与正式材料分开，任一套件未完成时不发布部分结果。
    combined = {"findings": [], "unresolved": []}
    for job in jobs:
        result = read_json(job["response"])
        findings = result["findings"]
        if not findings or any(not row[k].strip() for row in findings for k in ("subject", "note", "evidence")):
            raise RuntimeError(f"上下文分析缺少有效证据：{job['response']}，{result['unresolved']}")
        combined["findings"].extend(findings)
        combined["unresolved"].extend(result["unresolved"])
    write_json(layout.materials / "context.json", combined)
