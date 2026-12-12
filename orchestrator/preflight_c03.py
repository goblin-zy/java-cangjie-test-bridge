"""[Missing Tool 1] Pre-flight capability gate & 0-token C03 target signature extractor.

Also contains read-only bridges to untouched Tool 1 (JavaTestSkeletonExtractor),
untouched Tool 2 (context_tool v2), and untouched check_skeleton.py.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Any

from common import (
    RunLayout,
    StateStore,
    build_runtime_env,
    load_task_and_env,
    read_json,
    run_cmd,
    write_json,
)

IMPORT_RE = re.compile(r"(?m)^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;")
PACKAGE_RE = re.compile(r"(?m)^\s*package\s+([\w.]+)\s*;")
EXTENDS_RE = re.compile(r"\bclass\s+\w+(?:<[^>]+>)?\s+extends\s+([A-Za-z_][\w.]*)")
TEST_MARKER_RE = re.compile(
    r"@(?:[A-Za-z_]\w*\.)*(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b"
    r"|extends\s+(?:[A-Za-z_]\w*\.)*\w*TestCase\b|public\s+void\s+test[A-Z0-9_]\w*\s*\("
)


def _load_cj_ast(cj_ast_py: Path):
    spec = importlib.util.spec_from_file_location("pmtool_cj_ast", str(cj_ast_py))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 cj_ast.py: {cj_ast_py}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _extract_members_from_ast_root(cj_ast, root, package: str, cj_file: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Walk decoded std.ast 1.2 DumpNode tree without failing when Token lacks `pos` attributes."""
    supported = {
        "ClassDecl": "class",
        "StructDecl": "struct",
        "InterfaceDecl": "interface",
        "EnumDecl": "enum",
        "ExtendDecl": "extension",
        "FuncDecl": "method",
        "PrimaryCtorDecl": "constructor",
        "PropDecl": "property",
        "TypeAliasDecl": "type_alias",
    }
    containers = {"class", "struct", "interface", "enum", "extension"}
    src_lines = cj_file.read_text(encoding="utf-8", errors="replace").splitlines()
    types: list[dict[str, Any]] = []
    callables: list[dict[str, Any]] = []

    def find_line(name: str, kind: str) -> int | None:
        if not name:
            return None
        pat = re.compile(rf"\b{re.escape(name)}\b")
        for idx, ln in enumerate(src_lines, 1):
            if pat.search(ln) and not ln.strip().startswith("//"):
                return idx
        return None

    def visit(node, owners: list[str], in_body: bool = False) -> None:
        now_in_body = in_body or node.kind in {"Block", "Body", "LambdaExpr"}
        next_owners = owners
        if node.kind in supported and (not in_body or node.kind in {"ClassDecl", "StructDecl"}):
            kind = supported[node.kind]
            name = cj_ast.token_value(node.first("identifier"))
            if not name and kind == "extension":
                name = cj_ast.spelling(node.first("extendedType") or node.first("targetType"))
            if name == "init":
                kind = "constructor"
            if name:
                owner = ".".join([p for p in [package, *owners] if p])
                modifiers = [cj_ast.spelling(c) for c in node.children_named("modifiers")]
                if kind in {"method", "constructor"}:
                    params = []
                    for p in node.children_named("funcParams"):
                        pname = cj_ast.token_value(p.first("identifier"))
                        ptype = cj_ast.spelling(p.first("paramType"))
                        params.append(f"{pname}: {ptype}" if pname and ptype else (ptype or pname))
                    ret = cj_ast.spelling(node.first("declType") or node.first("returnType"))
                    sig = f"{name}({', '.join(params)})" + (f": {ret}" if ret else "")
                else:
                    ret = cj_ast.spelling(node.first("declType"))
                    sig = f"{kind} {name}" + (f": {ret}" if ret else "")
                rec = {
                    "package": package,
                    "file": cj_file.name,
                    "kind": kind,
                    "name": name,
                    "qualified_name": f"{owner}.{name}".strip("."),
                    "owner": owner,
                    "modifiers": modifiers,
                    "signature": sig,
                    "line": find_line(name, kind),
                }
                if kind in {"class", "struct", "interface", "enum", "type_alias"}:
                    types.append(rec)
                else:
                    callables.append(rec)
                if kind in containers:
                    next_owners = owners + [name]
        for child in node.children:
            visit(child, next_owners, now_in_body)

    visit(root, [])
    return types, callables


def extract_cangjie_c03(
    cangjie_root: Path,
    extra_deps: list[Path],
    env_profile: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Run ast_dump.exe + untouched cj_ast.decode_dump to extract C03 target public signatures (0 Token)."""
    ast_dump = Path(env_profile["cj_ast_dump"])
    cj_ast = _load_cj_ast(Path(env_profile["cj_ast_py"]))
    env = build_runtime_env(env_profile)

    cj_files: list[Path] = []
    for root in [cangjie_root, *extra_deps]:
        src_dir = root / "src" if (root / "src").is_dir() else root
        for path in sorted(src_dir.rglob("*.cj")):
            parts = {p.lower() for p in path.relative_to(root).parts}
            if {"test", "tests"} & parts or path.name.endswith("_test.cj"):
                continue
            cj_files.append(path)

    packages: set[str] = set()
    types: list[dict[str, Any]] = []
    callables: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for cj_file in cj_files:
        # The fixed SDK dumper rejects some non-ASCII Windows argv paths. Parse an
        # exact byte copy in RUN_DIR; retain original source identity in C03 records.
        raw = cj_file.read_bytes()
        input_sha = hashlib.sha256(raw).hexdigest()
        staged_input = out_dir / "ast-input" / (input_sha[:16] + ".cj")
        staged_input.parent.mkdir(parents=True, exist_ok=True)
        if staged_input.exists() and staged_input.read_bytes() != raw:
            raise ValueError("C03_AST_TRANSPORT_NAME_COLLISION")
        staged_input.write_bytes(raw)
        proc = run_cmd(
            [str(ast_dump), str(staged_input)],
            env=env,
            log_file=out_dir / "raw_ast" / f"{cj_file.stem}.log",
            timeout=60,
        )
        if proc.returncode != 0 or "PMTOOL_CJ_AST_1_2" not in proc.stdout:
            issues.append({"file": str(cj_file), "error": proc.stderr.strip() or "ast_dump failed"})
            continue
        normalized_out = re.sub(r"(?m)^(\s*-\w+:\s*)\}\s*$", r'\1""\n}', proc.stdout)
        root = cj_ast.decode_dump(normalized_out)
        pkg = cj_ast.spelling(root.first("packageHeader")).replace("package ", "").strip()
        if pkg:
            packages.add(pkg)
        f_types, f_calls = _extract_members_from_ast_root(cj_ast, root, pkg, cj_file)
        types.extend(f_types)
        callables.extend(f_calls)

    c03 = {
        "schema_version": "1.0",
        "packages": sorted(packages),
        "source_file_count": len(cj_files),
        "types": types,
        "callables": callables,
        "issues": issues,
    }
    write_json(out_dir / "cangjie_symbols.json", c03)
    return c03


def preflight_select_tests(
    java_root: Path,
    task_config: dict[str, Any],
    c03: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Filter unsupported Java test classes and automatically resolve inherited test base classes."""
    scope = task_config.get("scope", {})
    excludes = scope.get("exclude", ["target/**", "build/**", "**/*Benchmark*.java"])
    explicit = scope.get("test_files", "auto")
    preflight_on = task_config.get("policy", {}).get("preflight_filter", True)

    cj_tokens: set[str] = set()
    for item in c03.get("types", []) + c03.get("callables", []):
        if item.get("name") and len(_norm(item["name"])) >= 4:
            cj_tokens.add(_norm(item["name"]))
        if item.get("file") and len(_norm(Path(item["file"]).stem)) >= 4:
            cj_tokens.add(_norm(Path(item["file"]).stem))
    for pkg in c03.get("packages", []):
        for part in re.split(r"[:._/]", pkg):
            clean = re.sub(r"4cj$|cj$", "", _norm(part))
            if len(clean) >= 4 and clean not in {"cangjie", "stdx", "test"}:
                cj_tokens.add(clean)

    business_classes: dict[str, str] = {}
    test_tree_by_simple: dict[str, list[str]] = {}
    test_text_cache: dict[str, str] = {}

    for jfile in sorted(java_root.rglob("*.java")):
        rel = jfile.relative_to(java_root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes) or jfile.name == "module-info.java":
            continue
        text = jfile.read_text(encoding="utf-8", errors="replace")
        if "/test/" in "/" + rel or rel.startswith("test/"):
            test_tree_by_simple.setdefault(jfile.stem, []).append(rel)
            test_text_cache[rel] = text
        else:
            pkg_m = PACKAGE_RE.search(text)
            fqcn = f"{pkg_m.group(1)}.{jfile.stem}" if pkg_m else jfile.stem
            business_classes[fqcn] = jfile.stem

    candidates = (
        list(explicit)
        if isinstance(explicit, list)
        else sorted(test_text_cache.keys())
    )

    selected_tests: list[str] = []
    explicit_support: set[str] = set(scope.get("test_support_files", []))
    skipped: list[dict[str, Any]] = []

    for rel in candidates:
        text = test_text_cache.get(rel) or (java_root / rel).read_text(encoding="utf-8", errors="replace")
        is_abstract = bool(re.search(r"\babstract\s+class\b", text))
        has_test_marker = bool(TEST_MARKER_RE.search(text))
        if is_abstract or not has_test_marker:
            if isinstance(explicit, list) and task_config.get("context", {}).get("provider") == "jtcc":
                # Explicit source selection is authoritative; JTCC reports SOURCE_ONLY
                # or framework gaps rather than silently dropping a requested file.
                selected_tests.append(rel)
            continue

        if not preflight_on or isinstance(explicit, list) or not cj_tokens:
            selected_tests.append(rel)
            continue

        stem_clean = _norm(re.sub(r"(Unit|Abstract)?Tests?$", "", Path(rel).stem))
        ref_tokens = {stem_clean} if len(stem_clean) >= 4 else set()
        for imp in IMPORT_RE.findall(text):
            if imp in business_classes:
                bt = _norm(business_classes[imp])
                if len(bt) >= 4:
                    ref_tokens.add(bt)

        matched = any(
            (tok in cjt or cjt in tok)
            for tok in ref_tokens
            for cjt in cj_tokens
        )
        if matched:
            selected_tests.append(rel)
        else:
            skipped.append({
                "file": rel,
                "referenced_tokens": sorted(ref_tokens),
                "reason": "unsupported_target_api",
            })

    # Automatically pull in ancestor base classes (`extends FooAbstractTest`) for selected tests!
    queue = list(selected_tests)
    visited = set(selected_tests)
    while queue:
        cur_rel = queue.pop(0)
        txt = test_text_cache.get(cur_rel, "")
        for parent_raw in EXTENDS_RE.findall(txt):
            parent_simple = parent_raw.rsplit(".", 1)[-1]
            for cand_rel in test_tree_by_simple.get(parent_simple, []):
                if cand_rel not in visited:
                    visited.add(cand_rel)
                    explicit_support.add(cand_rel)
                    queue.append(cand_rel)

    result = {
        "selected_test_files": selected_tests,
        "test_support_files": sorted(explicit_support - set(selected_tests)),
        "skipped_unsupported": skipped,
        "counts": {
            "selected_tests": len(selected_tests),
            "support_files": len(explicit_support - set(selected_tests)),
            "skipped_unsupported": len(skipped),
        },
    }
    write_json(out_dir / "selected_tests.json", result)
    return result


def run_untouched_skeleton_extractor(
    java_root: Path,
    selected: dict[str, Any],
    env_profile: dict[str, Any],
    run_dir: Path,
) -> Path:
    """Invoke untouched week12 JavaTestSkeletonExtractor.java with incremental compilation."""
    extractor_src = Path(env_profile["java_skeleton_extractor_java"])
    java_home = Path(env_profile["java_home"])
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")

    layout = RunLayout(run_dir)
    cache_classes = layout.tool_cache_dir / "extractor_classes"
    cache_classes.mkdir(parents=True, exist_ok=True)
    main_cls = cache_classes / "JavaTestSkeletonExtractor.class"
    if not main_cls.is_file() or main_cls.stat().st_mtime < extractor_src.stat().st_mtime:
        proc = run_cmd(
            [str(javac_bin), "-encoding", "UTF-8", "--add-modules", "jdk.compiler", "-d", str(cache_classes), str(extractor_src)],
            log_file=layout.logs / "extractor_javac.log",
        )
        if proc.returncode != 0:
            raise RuntimeError(f"JavaTestSkeletonExtractor 编译失败: {proc.stderr}")

    stage_in = layout.tool_cache_dir / "staged_java_input"
    if stage_in.exists():
        shutil.rmtree(stage_in)
    for rel in selected["selected_test_files"] + selected["test_support_files"]:
        src = java_root / rel
        if src.is_file():
            dst = stage_in / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    out_dir = layout.java_skeleton_dir
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proc = run_cmd(
        [
            str(java_bin), "-Dfile.encoding=UTF-8", "--add-modules", "jdk.compiler",
            "-cp", str(cache_classes), "JavaTestSkeletonExtractor",
            "--input", str(stage_in), "--output", str(out_dir),
        ],
        log_file=layout.java_skeleton_log,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Java 骨架提取失败，详见 {layout.java_skeleton_log}")

    members_path = out_dir / "members.json"
    data = read_json(members_path)
    data["input_root"] = str(java_root.resolve())
    write_json(members_path, data)
    return members_path


def run_untouched_context_v2(
    java_root: Path,
    selected: dict[str, Any],
    members_json: Path,
    env_profile: dict[str, Any],
    run_dir: Path,
) -> Path:
    """Invoke untouched context_tool.py v2 (`build` + per-selected-class `suite`)."""
    ctx_py = Path(env_profile["context_tool_v2_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    java_home = Path(env_profile["java_home"])
    java_bin = java_home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    env = build_runtime_env(env_profile)

    layout = RunLayout(run_dir)
    ctx_root = layout.context_dir
    index_dir = ctx_root / "index"
    if index_dir.exists():
        shutil.rmtree(index_dir)

    cmd = [
        str(py_bin), str(ctx_py), "build",
        "--project", str(java_root),
        "--output", str(index_dir),
        "--java", str(java_bin),
        "--javac", str(javac_bin),
        "--java-members", str(members_json),
    ]
    for rel in selected["selected_test_files"] + selected["test_support_files"]:
        cmd += ["--test-scope", rel]

    build_log = layout.logs / "context_build.log"
    proc = run_cmd(cmd, env=env, log_file=build_log, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"context_tool v2 建索引失败，详见 {build_log}")

    members_data = read_json(members_json)
    selected_set = set(selected["selected_test_files"])
    file_map = {f["original_file"]: f["source_file"] for f in members_data.get("files", [])}
    suites_dir = ctx_root / "suites"
    for cls in members_data.get("classes", []):
        orig = cls.get("source_location", {}).get("file", "")
        if file_map.get(orig) in selected_set and "$" not in cls["qualified_name"]:
            qname = cls["qualified_name"]
            short = qname.rsplit(".", 1)[-1]
            out_suite = suites_dir / short
            if out_suite.exists():
                shutil.rmtree(out_suite)
            run_cmd(
                [str(py_bin), str(ctx_py), "suite", "--index", str(index_dir), "--target", qname, "--output", str(out_suite)],
                env=env,
                log_file=layout.logs / f"context_suite_{short}.log",
                timeout=180,
            )
    return ctx_root


def query_untouched_context_symbols(
    index_dir: Path, queries: list[str], env_profile: dict[str, Any]
) -> list[dict[str, Any]]:
    """Query untouched context_tool.py v2 for specific missing symbols requested via need_context."""
    ctx_py = Path(env_profile["context_tool_v2_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    env = build_runtime_env(env_profile)
    results: list[dict[str, Any]] = []
    for query in queries[:5]:
        short_name = query.split(".")[-1].split("#")[-1]
        proc = run_cmd(
            [str(py_bin), str(ctx_py), "search", "--index", str(index_dir), "--name", short_name, "--limit", "5"],
            env=env,
            timeout=60,
        )
        if proc.returncode != 0:
            continue
        try:
            found = json.loads(proc.stdout)
        except ValueError:
            continue
        for hit in (found.get("items") or found.get("results") or [])[:2]:
            hit_id = hit.get("id") or hit.get("key")
            if not hit_id:
                continue
            rproc = run_cmd(
                [str(py_bin), str(ctx_py), "read", "--index", str(index_dir), "--id", str(hit_id), "--max-chars", "4000"],
                env=env,
                timeout=60,
            )
            if rproc.returncode == 0:
                results.append({"query": query, "id": hit_id, "detail": rproc.stdout.strip()[:4000]})
    return results


def run_untouched_skeleton_checker(
    run_dir: Path, cangjie_root: Path, env_profile: dict[str, Any]
) -> dict[str, Any]:
    """Invoke untouched week12 check_skeleton.py using `<RUN_DIR>/work` as its `--run` root."""
    layout = RunLayout(run_dir)
    checker_py = Path(env_profile["check_skeleton_py"])
    py_bin = Path(env_profile.get("python_bin") or sys.executable)
    target_src = cangjie_root / "src" if (cangjie_root / "src").is_dir() else cangjie_root
    report_path = layout.cangjie_skeleton_dir / "skeleton_check.json"
    proc = run_cmd(
        [str(py_bin), str(checker_py), "--run", str(layout.work), "--target-source", str(target_src), "--report", str(report_path)],
        log_file=layout.logs / "check_skeleton.log",
        timeout=60,
    )
    report = read_json(report_path) if report_path.is_file() else {"status": "failed", "errors": [proc.stderr]}
    report["exit_code"] = proc.returncode
    return report


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Step 0: 前置能力门控与 C03 自动抽取器")
    ap.add_argument("--config", required=True, type=Path, help="task_config.json 路径")
    args = ap.parse_args()
    task_cfg, env_cfg, run_dir = load_task_and_env(args.config)
    state = StateStore(run_dir, task_cfg["project_id"])
    pre_dir = RunLayout(run_dir).preflight_dir
    c03 = extract_cangjie_c03(
        Path(task_cfg["paths"]["cangjie_business"]),
        [Path(p) for p in task_cfg["paths"]["cangjie_extra_deps"]],
        env_cfg,
        pre_dir,
    )
    sel = preflight_select_tests(Path(task_cfg["paths"]["java_project"]), task_cfg, c03, pre_dir)
    state.mark_stage("00_preflight", "done", **sel["counts"])
    print(json.dumps({"c03_callables": len(c03["callables"]), **sel["counts"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
