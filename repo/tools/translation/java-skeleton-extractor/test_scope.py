import fnmatch
import os
import re
import sys
from pathlib import Path
from typing import Any

IMPORT_RE = re.compile(r"(?m)\bimport\s+(?:(static)\s+)?([\w.]+?)(\.\*)?\s*;")
PACKAGE_RE = re.compile(r"(?m)^\s*package\s+([\w.]+)\s*;")
JAVA_TRIVIA_RE = re.compile(r'//[^\r\n]*|/\*[\s\S]*?\*/|"""[\s\S]*?"""|"(?:\\.|[^"\\])*"|'
                            r"'(?:\\.|[^'\\])*'")
DOTTED_RE = re.compile(r"\b\w+(?:\s*\.\s*\w+)+\b")
ANNOTATION_DECL_RE = re.compile(
    r"(?:@[\w.]+(?:\s*\((?:[^()]|\([^()]*\))*\))?\s*)+"
    r"(?:(?:public|protected|private|static|abstract)\s+)*@interface\b"
)
TEST_MARKER_RE = re.compile(
    r"@(?:[\w.]+\.)?(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b"
    r"|extends\s+\w*TestCase\b|public\s+void\s+test[A-Z0-9_]\w*\s*\("
)
RUN_WITH_RE = re.compile(r"@(?:[\w.]+\.)?RunWith\s*\(\s*([^)]+)\)")
PARAMETERIZED_RE = re.compile(
    r"@(?:[\w.]+\.)?(?:ParameterizedTest|Parameters)\b|@(?:[\w.]+\.)?RunWith\s*\([^)]*\bParameterized\b"
)
EXTENDS_RE = re.compile(r"\bclass\s+([A-Za-z_]\w*)(?:\s*<[^>{}]+>)?\s+extends\s+([\w.$]+)")


def _java_code(text: str) -> str:
    return JAVA_TRIVIA_RE.sub(lambda match: re.sub(r"[^\r\n]", " ", match[0]), text)


def _type_owner(name: str, qualified_sources: dict[str, str]) -> str | None:
    while name:
        if name in qualified_sources:
            return qualified_sources[name]
        name = name.rpartition(".")[0]
    return None


def _referenced_sources(code, qualified_sources, sources_by_package, *, package=None):
    dependencies = set()
    imports = IMPORT_RE.findall(code)
    body = IMPORT_RE.sub("", PACKAGE_RE.sub("", code))
    words = set(re.findall(r"\b\w+\b", body))
    visible_packages = {package} if package is not None else set()
    for static, name, wildcard in imports:
        if wildcard and not static:
            visible_packages.add(name)
        reference = name.rpartition(".")[0] if static and not wildcard else name
        if owner := _type_owner(reference, qualified_sources):
            dependencies.add(owner)
    for pkg in visible_packages:
        dependencies.update(rel for rel in sources_by_package.get(pkg, []) if Path(rel).stem in words)
    for match in DOTTED_RE.finditer(body):
        if owner := _type_owner(re.sub(r"\s+", "", match[0]), qualified_sources):
            dependencies.add(owner)
    return dependencies


def _resolve_parent_file(
    code: str,
    extends_name: str | None,
    package: str,
    qualified_sources: dict[str, str],
    sources_by_package: dict[str, list[str]],
) -> str | None:
    """按显式导入、全限定名、通配符导入与同包规则解析父类所在测试文件。"""
    if not extends_name:
        return None
    if owner := _type_owner(extends_name, qualified_sources):
        return owner
    short = extends_name.split(".")[0]
    for static, name, wildcard in IMPORT_RE.findall(code):
        if static:
            continue
        if not wildcard and name.rsplit(".", 1)[-1] == short:
            candidate = name if extends_name == short else f"{name}.{extends_name.split('.', 1)[1]}"
            if owner := _type_owner(candidate, qualified_sources):
                return owner
    candidate_pkgs = [package] if package is not None else []
    for static, name, wildcard in IMPORT_RE.findall(code):
        if wildcard and not static:
            candidate_pkgs.append(name)
    for pkg in dict.fromkeys(candidate_pkgs):
        fq = f"{pkg}.{extends_name}".lstrip(".")
        if owner := _type_owner(fq, qualified_sources):
            return owner
        for rel in sources_by_package.get(pkg, []):
            if Path(rel).stem == short:
                return rel
    return None


def _declared_extends(code: str, stem: str) -> str | None:
    """优先提取与文件名同名的主类父类，退化为首个 class extends 声明。"""
    matches = EXTENDS_RE.findall(code)
    for cls_name, parent in matches:
        if cls_name == stem:
            return parent
    return matches[0][1] if matches else None


def discover_tests(java_root: Path, scope: dict) -> dict:
    """Resolve Java test inputs independently of the available target APIs, and emit candidate audit."""
    excludes = scope.get("exclude", ["target/**", "build/**", "**/*Benchmark*.java"])
    explicit = scope.get("test_files", "auto")
    if explicit != "auto" and not isinstance(explicit, list):
        raise ValueError("scope.test_files must be auto or a list")
    test_sources_by_package: dict[str, list[str]] = {}
    test_packages: dict[str, str] = {}
    test_text_cache: dict[str, str] = {}
    excluded_by_rel: dict[str, list[str]] = {}
    if isinstance(explicit, list):
        explicit = [Path(rel).as_posix() for rel in explicit]
    support = {Path(rel).as_posix() for rel in scope.get("test_support_files", [])}
    explicit_support_input = set(support)
    requested = support.union(explicit if isinstance(explicit, list) else [])
    for rel in requested:
        path = (java_root / rel).resolve()
        if ".." in Path(rel).parts or Path(rel).is_absolute() or not path.is_relative_to(java_root.resolve()) or not path.is_file() or path.suffix != ".java":
            raise ValueError(f"Invalid Java input: {rel}")

    test_dirs = None
    if "java_main_dirs" in scope or "java_test_dirs" in scope:
        from java_test_build import java_source_dirs
        java_source_dirs(java_root, scope, "java_main_dirs")
        test_dirs = java_source_dirs(java_root, scope, "java_test_dirs")

    all_candidate_rels: list[str] = []
    for jfile in sorted(java_root.rglob("*.java")):
        rel = jfile.relative_to(java_root).as_posix()
        in_test_tree = bool({"test", "tests"}.intersection(jfile.relative_to(java_root).parts))
        if test_dirs is not None:
            in_test_tree = any(jfile.is_relative_to(root) for root in test_dirs)
        if rel not in requested and not in_test_tree:
            continue
        if jfile.name == "module-info.java" or not jfile.resolve().is_relative_to(java_root.resolve()):
            continue
        matched_rules = [pat for pat in excludes if fnmatch.fnmatch(rel, pat)]
        all_candidate_rels.append(rel)
        if rel not in requested and matched_rules:
            excluded_by_rel[rel] = matched_rules
            continue
        text = _java_code(jfile.read_text(encoding="utf-8-sig", errors="replace"))
        package_match = PACKAGE_RE.search(text)
        package = package_match.group(1) if package_match else ""
        test_packages[rel] = package
        test_sources_by_package.setdefault(package, []).append(rel)
        test_text_cache[rel] = text

    selected_tests = list(dict.fromkeys(explicit)) if isinstance(explicit, list) else [
        rel for rel, text in test_text_cache.items()
        if not re.search(r"\babstract\s+class\b", text)
        and TEST_MARKER_RE.search(ANNOTATION_DECL_RE.sub("", text))
    ]
    selected_set = set(selected_tests)
    explicit_support = set(support)
    qualified_test_sources = {
        f"{package}.{Path(rel).stem}".lstrip("."): rel for rel, package in test_packages.items()
    }
    queue = list(dict.fromkeys([*selected_tests, *sorted(explicit_support)]))
    visited = set(queue)
    while queue:
        cur_rel = queue.pop(0)
        txt = test_text_cache.get(cur_rel, "")
        dependencies = _referenced_sources(
            txt, qualified_test_sources, test_sources_by_package, package=test_packages.get(cur_rel))
        for dependency in sorted(dependencies - visited):
            visited.add(dependency)
            explicit_support.add(dependency)
            queue.append(dependency)

    final_support = sorted(explicit_support - selected_set)
    support_set = set(final_support)

    # 逐文件分析测试标记、抽象类与继承链，不改变既有选择结果，但为每个候选给出可追溯去向。
    meta: dict[str, dict[str, Any]] = {}
    for rel, text in test_text_cache.items():
        cleaned = ANNOTATION_DECL_RE.sub("", text)
        is_abstract = bool(re.search(r"\babstract\s+class\b", text))
        has_marker = bool(TEST_MARKER_RE.search(cleaned))
        run_with = RUN_WITH_RE.search(cleaned)
        parameterized = bool(PARAMETERIZED_RE.search(cleaned))
        extends_name = _declared_extends(text, Path(rel).stem)
        parent_file = _resolve_parent_file(
            text, extends_name, test_packages.get(rel, ""), qualified_test_sources, test_sources_by_package
        )
        meta[rel] = {
            "is_abstract": is_abstract,
            "has_test_marker": has_marker,
            "has_run_with": bool(run_with),
            "run_with": run_with.group(1).strip() if run_with else None,
            "parameterized": parameterized,
            "extends": extends_name,
            "parent_file": parent_file,
        }

    def _find_inherited_test_ancestor(rel: str) -> str | None:
        seen_chain = {rel}
        cur = meta.get(rel, {}).get("parent_file")
        while cur and cur not in seen_chain:
            seen_chain.add(cur)
            info = meta.get(cur, {})
            if info.get("has_test_marker") or info.get("has_run_with"):
                return cur
            cur = info.get("parent_file")
        return None

    # 标记哪些抽象父类被测试目录下具体子类继承。
    inherited_by: dict[str, list[str]] = {}
    for rel, info in meta.items():
        parent = info.get("parent_file")
        if parent:
            inherited_by.setdefault(parent, []).append(rel)

    candidate_audit: list[dict[str, Any]] = []
    by_role: dict[str, int] = {}
    pending_review: list[str] = []
    excluded_files: list[str] = []

    for rel in sorted(dict.fromkeys(all_candidate_rels)):
        if rel in excluded_by_rel:
            rules = excluded_by_rel[rel]
            row = {
                "path": rel,
                "package": "",
                "class_name": Path(rel).stem,
                "role": "excluded_by_rule",
                "selected": False,
                "is_support": False,
                "is_abstract": False,
                "has_test_marker": False,
                "has_run_with": False,
                "parameterized": False,
                "extends": None,
                "inherits_test_from": None,
                "matched_exclude_rules": rules,
                "reason": f"命中排除规则：{', '.join(rules)}",
                "review_reason": "",
            }
            excluded_files.append(rel)
        else:
            info = meta[rel]
            ancestor = _find_inherited_test_ancestor(rel)
            is_selected = rel in selected_set
            is_support = rel in support_set
            review_reason = ""
            if is_selected:
                role = "selected_test"
                if isinstance(explicit, list):
                    reason = "显式列在 scope.test_files 中入选"
                else:
                    reason = "自动模式命中当前文件测试标记入选"
            elif info["is_abstract"] and (info["has_test_marker"] or rel in inherited_by):
                role = "abstract_test_base"
                if is_support:
                    reason = "抽象父类供继承，不直接作为测试入口，已因依赖关系作为支持文件引入"
                else:
                    reason = "抽象父类供继承，不直接作为测试入口"
            elif (not info["is_abstract"]) and (ancestor is not None or info["has_run_with"]):
                # 仅标风险不擅自扩大旧分母；扩大范围前需用已编译 JUnit 发现确认实际测试实例数。
                role = "inherited_test_pending"
                tags = []
                if ancestor:
                    tags.append(f"继承测试父类 {Path(ancestor).name}")
                if info["has_run_with"]:
                    tags.append(f"声明 @RunWith({info['run_with']})")
                if info["parameterized"]:
                    tags.append("含参数化测试标记")
                detail = "、".join(tags)
                if isinstance(explicit, list):
                    reason = f"继承/自定义运行器测试（{detail}），显式选择模式下未列入 scope.test_files"
                else:
                    reason = f"继承/自定义运行器测试待解析（{detail}），自动模式仅检查当前文件测试标记故未直接选中"
                review_reason = (
                    "扩大执行范围前需通过已编译 JUnit 测试发现核实实际测试实例数并同步更新对账分母，"
                    "避免将参数化测试方法误算作单次执行"
                )
            elif is_support:
                role = "support_only"
                if rel in explicit_support_input:
                    reason = "显式指定为测试支持文件，不作为独立测试入口"
                else:
                    reason = "被已选测试或其依赖引用，仅作支持文件"
            elif isinstance(explicit, list) and (not info["is_abstract"]) and info["has_test_marker"]:
                role = "not_in_explicit_scope"
                reason = "当前文件含测试标记，但显式选择模式下未列入 scope.test_files"
            else:
                role = "unreferenced_helper"
                reason = "未命中测试标记且未被当前选中测试引用"

            row = {
                "path": rel,
                "package": test_packages.get(rel, ""),
                "class_name": Path(rel).stem,
                "role": role,
                "selected": is_selected,
                "is_support": is_support,
                "is_abstract": info["is_abstract"],
                "has_test_marker": info["has_test_marker"],
                "has_run_with": info["has_run_with"],
                "parameterized": info["parameterized"],
                "extends": info["extends"],
                "inherits_test_from": ancestor,
                "matched_exclude_rules": [],
                "reason": reason,
                "review_reason": review_reason,
            }
            if review_reason:
                pending_review.append(rel)

        by_role[row["role"]] = by_role.get(row["role"], 0) + 1
        candidate_audit.append(row)

    result = {
        "selected_test_files": selected_tests,
        "test_support_files": final_support,
        "counts": {
            "selected_tests": len(selected_tests),
            "support_files": len(final_support),
        },
        "candidate_audit": candidate_audit,
        "audit_summary": {
            "total_candidates": len(candidate_audit),
            "by_role": by_role,
            "pending_review_files": pending_review,
            "excluded_files": excluded_files,
        },
    }
    return result


def _parse_junit_discover_tree(output: str) -> dict[str, Any]:
    """解析 JUnit Console `discover --details=tree` 输出（兼容 ASCII 与 Unicode 树形符号），统计实际叶测试实例数。"""
    nodes: list[dict[str, Any]] = []
    node_re = re.compile(r"^([|`'│\s]*)(?:\+--|'--|`--|├─|└─)\s+(.+?)\s*$")
    for raw in output.splitlines():
        m = node_re.match(raw)
        if not m:
            continue
        prefix, label = m.group(1), m.group(2).strip()
        # 过滤引擎根节点（JUnit Jupiter / JUnit Vintage / JUnit Platform Suite）
        if label in {"JUnit Jupiter", "JUnit Vintage", "JUnit Platform Suite"}:
            continue
        depth = len(prefix)
        nodes.append({"depth": depth, "label": label})

    leaf_nodes: list[str] = []
    container_nodes: list[str] = []
    for idx, node in enumerate(nodes):
        has_child = idx + 1 < len(nodes) and nodes[idx + 1]["depth"] > node["depth"]
        if has_child:
            container_nodes.append(node["label"])
        else:
            leaf_nodes.append(node["label"])
    return {
        "containers": container_nodes,
        "leaf_tests": leaf_nodes,
        "leaf_count": len(leaf_nodes),
    }


def discover_junit_instances(
    java_root: Path,
    candidate_files: list[str],
    task_config: dict[str, Any],
    env_profile: dict[str, Any],
    work_dir: Path,
) -> dict[str, Any]:
    """第二步：通过已编译的 JUnit 测试发现核实继承与参数化类的实际测试实例数，不凭类名推算。"""
    from common import run_cmd
    from java_test_build import build_java_tests

    work_dir.mkdir(parents=True, exist_ok=True)
    scope = dict(task_config.get("scope", {}))
    scope["test_files"] = list(candidate_files)
    selected = discover_tests(java_root, scope)
    compile_log = work_dir / "junit_discover_javac.log"
    run_cp, error = build_java_tests(java_root, selected, task_config, env_profile, work_dir, compile_log)
    if error:
        return {
            "status": "compile_failed",
            "log": str(compile_log),
            "classes": {},
            "total_leaf_tests": 0,
            "error": error,
        }

    java_home = Path(env_profile["java_home"])
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    junit_jar = Path(env_profile["junit_console_jar"])
    classes_report: dict[str, Any] = {}
    total_leaves = 0

    for rel in selected["selected_test_files"]:
        p = java_root / rel
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        pm = PACKAGE_RE.search(_java_code(text))
        fqcn = f"{pm.group(1)}.{p.stem}" if pm else p.stem
        log_file = work_dir / f"junit_discover_{p.stem}.log"
        proc = run_cmd(
            [
                str(java_bin), "-Dfile.encoding=UTF-8", "-jar", str(junit_jar), "discover",
                "--class-path", os.pathsep.join(run_cp),
                "--select-class", fqcn,
                "--details=tree",
                "--details-theme=ascii",
                "--disable-ansi-colors",
            ],
            cwd=work_dir,
            log_file=log_file,
            timeout=120,
        )
        parsed = _parse_junit_discover_tree(proc.stdout)
        # JUnit Vintage 在部分参数化配置下若输出容器本身为唯一叶节点，保留原始输出位置便于人工复核。
        classes_report[fqcn] = {
            "file": rel,
            "exit_code": proc.returncode,
            "leaf_count": parsed["leaf_count"],
            "containers": parsed["containers"],
            "leaf_tests": parsed["leaf_tests"],
            "log": str(log_file),
        }
        total_leaves += parsed["leaf_count"]

    return {
        "status": "ok" if all(c["exit_code"] == 0 for c in classes_report.values()) else "partial_error",
        "classes": classes_report,
        "total_leaf_tests": total_leaves,
        "denominator_note": "以上为 JUnit 实际发现的叶测试实例数；若纳入参数化类，对账分母必须按实例数而非方法声明数计算。",
    }
