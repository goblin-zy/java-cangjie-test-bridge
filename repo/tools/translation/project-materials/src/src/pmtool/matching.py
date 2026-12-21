"""Rank declaration evidence only. A single candidate is still unconfirmed."""
from collections import defaultdict
import re

from .test_graph import TYPES
from .util import stable_id

PREFERRED = {
    "Character": "Rune", "char": "Rune", "boolean": "Bool", "Boolean": "Bool",
    "int": "Int32", "Integer": "Int32", "long": "Int64", "Long": "Int64",
    "double": "Float64", "float": "Float32", "void": "Unit", "CharSequence": "String",
    "List": "ArrayList", "Collection": "ArrayList", "Map": "HashMap",
}


def type_key(name):
    if name.endswith("[]"):
        return "Array"
    raw = re.split(r"[<\s]", name.strip(), 1)[0].split(".")[-1]
    return PREFERRED.get(raw, raw)


def owner(m):
    return m["owner"].split(".")[-1].split(" ")[0].split("<")[0]


def match_key(m):
    return m["kind"], owner(m) if m["kind"] == "constructor" else m["name"]


def rank(s, t):
    signals = ["same_kind", "same_name_or_constructor_owner"]
    if s["kind"] not in TYPES:
        if owner(s) != owner(t):
            return None
        signals.append("same_owner_simple_name")
    src, dst = s.get("parameters", []), t.get("parameters", [])
    if len(src) != len(dst):
        return None
    signals.append("same_arity")
    for a, b in zip(src, dst):
        if a.get("varargs") or not a["type"] or type_key(a["type"]) != type_key(b["type"]):
            break
    else:
        if src:
            signals.append("preferred_parameter_types")
    if s["kind"] == "method" and s.get("return_type") and type_key(s["return_type"]) == type_key(t.get("return_type", "")):
        signals.append("compatible_return")
    return signals


def candidates_for(members, used, issue):
    targets = defaultdict(list)
    functions = defaultdict(list)
    for m in members:
        if m["language"] == "cangjie" and m["file_role"] != "test":
            targets[match_key(m)].append(m)
            if m["kind"] == "method" and m["owner"] == m["package"] and "public" in m["modifiers"]:
                functions[m["name"].casefold()].append(m)
    for s in members:
        if s["id"] not in used:
            continue
        choices = []
        for t in targets[match_key(s)]:
            signals = rank(s, t)
            if signals:
                choices.append((t, signals))
        preferred = [pair for pair in choices if "preferred_parameter_types" in pair[1]]
        choices = preferred or choices
        if len(choices) > 1:
            # Only break ties on return type when the input types already match.
            returns = [pair for pair in preferred if "compatible_return" in pair[1]]
            choices = returns or choices
        if not choices and s["kind"] == "field" and "static" in s["modifiers"]:
            for t in targets[match_key(s)]:
                if (t["owner"] == t["package"] and "public" in t["modifiers"]
                        and s.get("declared_type") and type_key(s["declared_type"]) == type_key(t["declared_type"])):
                    choices.append((t, ["top_level_field", "same_name", "compatible_type"]))
        if not choices and s["kind"] == "method" and s.get("parameters"):
            # A class-based API may become a free function. Treat this only as a review lead.
            stem = owner(s).casefold().rstrip("0123456789")
            for t in functions.get(stem, []):
                if (type_key(s["return_type"]) == type_key(t["return_type"]) and
                        [type_key(a["type"]) for a in s["parameters"]] ==
                        [type_key(b["type"]) for b in t["parameters"]]):
                    choices.append((t, ["owner_stem_matches_function", "preferred_parameter_types", "compatible_return"]))
        if not choices and s["kind"] == "method" and not s["parameters"]:
            for name in {s["name"] + "s", s["name"].removesuffix("s")} - {s["name"]}:
                for t in targets["method", name]:
                    if owner(s) == owner(t) and not t["parameters"] and "public" in t["modifiers"]:
                        choices.append((t, ["similar_name", "same_owner_simple_name", "same_arity"]))
        if choices and "same_kind" not in choices[0][1]:
            issue("pending", s["id"], "仅发现改名或顶层声明线索，需核对版本、类型与语义。")
        if not choices:
            issue("pending", s["id"], "未找到同类同名同参数数量的候选，请按声明补查改名、类型变化或目标缺失。")
        elif len(choices) > 1:
            issue("pending", s["id"], "多个候选，请结合参数类型和行为核对。")
        for t, signals in choices:
            yield {"id": "C-" + stable_id(s["id"], t["id"]), "file_id": s["file_id"],
                   "module": s["module"], "name": s["name"], "source_member": s["id"],
                   "target_member": t["id"], "signals": signals, "status": "pending",
                   "ambiguous": len(choices) > 1,
                   "match_level": "declaration" if "same_kind" in signals else "review",
                   "note": "声明匹配待核对，需检查类型、可见性、调用方式和行为差异。"}

