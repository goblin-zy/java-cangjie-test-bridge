"""Store each test-side reference once. Follow shared edges only up to the business boundary."""
from collections import defaultdict, deque

from .util import stable_id

TYPES = {"class", "interface", "enum", "record", "annotation"}


def suggest_fluent_targets(refs, by_id):
    """Offer evidence from the same test file without changing symbol resolution or traversing guesses."""
    examples = defaultdict(dict)
    for ref in refs:
        shape = ref.pop("chain_shape", None)
        has_null = ref.pop("contains_null", False)
        if not shape or not ref.get("test_entry_ids"):
            continue
        key = (ref["file_id"], shape)
        if ref["resolution"] == "resolved" and len(ref["target_member_ids"]) == 1:
            target = ref["target_member_ids"][0]
            if by_id[target]["file_role"] != "test":
                examples[key][target] = ref["id"]
        elif has_null and ref["resolution"] == "unresolved":
            ref["lookup_shape"] = shape
    for ref in refs:
        shape = ref.pop("lookup_shape", None)
        if not shape:
            continue
        matches = examples.get((ref["file_id"], shape), {})
        if len(matches) == 1:
            target, evidence = next(iter(matches.items()))
            ref["review_hint"] = {"member_id": target, "reference_id": evidence,
                                  "basis": "同文件同调用链名称及参数数量。含 null，重载与接收者仍需核对。"}



def build_test_graph(files, members, refs, issue, test_classes):
    by_id = {m["id"]: m for m in members if m["language"] == "java"}
    positions = {}
    signatures = defaultdict(list)
    classes = {}
    owned = defaultdict(list)
    for mid, m in by_id.items():
        positions[m["file_id"], m["range"]] = mid
        if m["file_role"] == "test":
            owned[m["owner"]].append(m)
        if m["kind"] in TYPES:
            classes[m["qualified_name"]] = m
        if m["kind"] in TYPES | {"field", "enum_constant"}:
            signatures[m["qualified_name"]].append(mid)
        elif m.get("resolved_signature"):
            signatures[m["resolved_signature"]].append(mid)

    # Default constructors have no declaration node. Retain the construction site on the type.
    explicit = {m["owner"] for m in by_id.values() if m["kind"] == "constructor"}
    for name, cls in classes.items():
        if cls["kind"] == "class" and name not in explicit:
            signatures[name + "." + cls["name"] + "()"].append(cls["id"])

    # @MethodSource is an implicit test dependency, never an executed call here.
    for m in by_id.values():
        if m["file_role"] != "test":
            continue
        for provider in dict.fromkeys(m.get("method_sources", [])):
            scope, _, name = provider.rpartition("#")
            name = name.removesuffix("()")
            methods = [p for p in owned[scope or m["owner"]] if p["kind"] == "method"
                       and p["name"] == name and not p["parameters"] and p["id"] != m["id"]]
            ref = {"id": "R-" + stable_id(m["id"], "method_source", provider),
                   "kind": "method_source", "name": name, "expression": provider,
                   "file_id": m["file_id"], "module": m["module"], "language": "java",
                   "context_range": m["range"], "start_line": m["start_line"], "end_line": m["end_line"]}
            if len(methods) == 1 and methods[0].get("resolved_signature"):
                ref.update(resolution="resolved", target_signature=methods[0]["resolved_signature"])
            else:
                ref.update(resolution="unresolved", reason="需核对参数化测试的数据提供方法")
            refs.append(ref)

    edges = defaultdict(list)
    # Index resolved qualifiers by location before processing nested type access.
    qualifiers = {}
    for ref in refs:
        if ref["kind"] == "type" and ref.get("target_signature"):
            qualifiers[ref["file_id"], ref["start_line"], ref["expression"]] = ref["target_signature"]
    for ref in refs:
        caller = positions.get((ref["file_id"], ref.get("context_range")))
        ref["caller_member_id"] = caller
        targets = signatures.get(ref.get("target_signature"), [])
        if ref["kind"] == "field_access" and not targets and "." in ref["expression"]:
            scope, name = ref["expression"].rsplit(".", 1)
            nested = qualifiers.get((ref["file_id"], ref["start_line"], scope), "") + "." + name
            if nested in classes and ref["resolution"] == "unresolved":
                ref.update(kind="type", target_signature=nested, resolution="resolved")
                ref.pop("reason", None)
                targets = signatures[nested]
        if caller and ref.get("local_scope") and ref["resolution"] == "unresolved":
            local = [m for m in owned[by_id[caller]["owner"]]
                     if m["kind"] == "method" and m["name"] == ref["name"]]
            if len(local) == 1 and local[0]["parameters"] and local[0]["parameters"][-1].get("varargs"):
                if len(ref["arguments"]) >= len(local[0]["parameters"]) - 1:
                    targets = [local[0]["id"]]
                    ref.update(resolution="inferred_varargs", reason="唯一同类可变参数声明，需核对参数类型")
        if ref["kind"] == "construction" and targets and by_id[targets[0]]["kind"] == "class":
            ref["implicit_constructor"] = True
        ref["target_member_ids"] = targets
        if len(targets) > 1:
            ref["resolution"] = "ambiguous"
        elif not targets and ref["resolution"] == "resolved":
            ref["resolution"] = "external_or_unindexed"
        if not caller:
            issue("coverage", ref["id"], "未定位引用所属声明，需补查。")
        edges[caller].append(ref)

    def lineage(cls):
        seen = set()
        while cls and cls["id"] not in seen:
            seen.add(cls["id"])
            yield cls
            bases = cls.get("extends", [])
            if not bases:
                break
            name = bases[0].split("<")[0]
            paths = [name, cls["package"] + "." + name]
            for imp in files[cls["file_id"]]["imports"]:
                path = imp.strip().removeprefix("import ").rstrip(";")
                if path.endswith("." + name):
                    paths.append(path)
                elif path.endswith(".*"):
                    paths.append(path[:-1] + name)
            cls = next((classes[p] for p in paths if p in classes), None)

    entries = []
    for cls in classes.values():
        if cls["file_role"] != "test" or cls["kind"] != "class":
            continue
        if test_classes and cls["qualified_name"] not in test_classes:
            continue
        chain = list(lineage(cls))
        junit3 = any("TestCase" in base.get("extends", []) or
                     "junit.framework.TestCase" in base.get("extends", []) for base in chain)
        setup = []
        tests = []
        for base in chain:
            setup.append(base["id"])
            for m in owned[base["qualified_name"]]:
                if junit3 and m["kind"] == "method" and not m["parameters"] and m["return_type"] == "void":
                    if m["name"].startswith("test") and "public" in m["modifiers"] and "static" not in m["modifiers"]:
                        m["role"] = "test"
                    elif m["name"] in ("setUp", "tearDown"):
                        m["role"] = "setup" if m["name"] == "setUp" else "cleanup"
                if m["role"] == "test":
                    tests.append(m)
                elif m["role"] in {"setup", "cleanup"} or m["kind"] in {"initializer", "constructor"} or (
                        m["kind"] == "field" and m.get("initializer")):
                    setup.append(m["id"])
        if "abstract" in cls["modifiers"]:
            continue
        for test in tests:
            entries.append((test, cls, setup, chain))

    for missing in sorted(set(test_classes) - {cls["qualified_name"] for _, cls, _, _ in entries}):
        issue("coverage", missing, "指定测试类未识别到测试入口。")

    def receiver_types(cls, chain):
        # Resolve direct generic test fixtures through their declared superclass argument.
        if len(chain) < 2:
            return {}
        base = chain[1]
        args = cls["extends"][0].partition("<")[2].removesuffix(">").split(",")
        bindings = {}
        for param, arg in zip(base.get("type_parameters", []), args):
            matches = [by_id[mid] for ref in edges[cls["id"]] for mid in ref["target_member_ids"]
                       if by_id[mid]["kind"] in TYPES and by_id[mid]["name"] == arg.strip().split(".")[-1]]
            if len(matches) == 1:
                bindings[base["qualified_name"], param.split()[0]] = matches[0]
        return bindings

    used = set()
    for test, cls, setup, chain in entries:
        entry = test["id"]
        bindings = receiver_types(cls, chain)
        test.setdefault("fixtures_by_class", {})[cls["id"]] = setup
        queue = deque([entry, *setup])
        seen = set()
        while queue:
            caller = queue.popleft()
            if caller in seen:
                continue
            seen.add(caller)
            for ref in edges[caller]:
                ref.setdefault("test_entry_ids", set()).add(entry)
                for target in ref["target_member_ids"]:
                    member = by_id[target]
                    if member["file_role"] != "test":
                        used.add(target)
                        getters = signatures.get(ref.get("generic_receiver"), [])
                        if len(getters) == 1:
                            getter = by_id[getters[0]]
                            receiver = bindings.get((getter["owner"], getter.get("return_type")))
                            if receiver and member.get("resolved_signature"):
                                suffix = member["resolved_signature"].removeprefix(member["owner"])
                                implementations = signatures.get(receiver["qualified_name"] + suffix, [])
                                if implementations:
                                    ref.setdefault("receiver_candidates_by_class", {})[cls["id"]] = implementations
                                    used.update(implementations)
                        continue
                    queue.append(target)
                    if "abstract" in member["modifiers"] and member["kind"] == "method":
                        for base in chain:
                            overrides = [m["id"] for m in owned[base["qualified_name"]]
                                         if m["kind"] == "method" and m["name"] == member["name"]
                                         and [p["type"] for p in m["parameters"]] ==
                                         [p["type"] for p in member["parameters"]] and "abstract" not in m["modifiers"]]
                            if overrides:
                                ref.setdefault("overrides_by_class", {})[cls["id"]] = overrides
                                queue.extend(overrides)
                                break
    suggest_fluent_targets(refs, by_id)
    for ref in refs:
        ref["test_entry_ids"] = sorted(ref.get("test_entry_ids", []))
        if ref["test_entry_ids"] and ref["resolution"] == "inferred_varargs":
            issue("pending", ref["id"], ref["reason"])
        if ref["test_entry_ids"] and ref["resolution"] in {"unresolved", "ambiguous"}:
            detail = ref.get("reason", "多个声明匹配同一签名")
            if ref.get("review_hint"):
                detail += "；同形调用线索见 review_hint，未据此绑定。"
            issue("unresolved_reference", ref["id"], detail)
    if test_classes:
        refs[:] = [ref for ref in refs if ref["test_entry_ids"] or not ref["caller_member_id"]]
    if not entries:
        issue("coverage", "test_entries", "未找到可识别的测试入口，无法按测试需求筛选接口。")
    return used


def chain_view(entry, refs):
    """Attach one shortest witness per concrete fixture, keeping all call sites."""
    edges = defaultdict(list)
    for ref in refs:
        if entry["id"] in ref.get("test_entry_ids", []):
            edges[ref["caller_member_id"]].append(ref)
    for cls, fixtures in entry["fixtures_by_class"].items():
        paths = {entry["id"]: [entry["id"]]}
        for fixture in fixtures:
            paths[fixture] = [entry["id"], fixture]
        queue = deque(paths)
        while queue:
            caller = queue.popleft()
            for ref in edges[caller]:
                ref.setdefault("caller_paths_by_class", {})[cls] = paths[caller]
                targets = ref["target_member_ids"] + ref.get("overrides_by_class", {}).get(cls, [])
                for target in targets:
                    if target in edges and target not in paths:
                        paths[target] = paths[caller] + [target]
                        queue.append(target)
    return [ref for ref in refs if ref.get("caller_paths_by_class")]
