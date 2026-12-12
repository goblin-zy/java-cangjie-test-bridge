"""Pre-flight capability gate & 0-token C03 target signature extractor."""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Any

_ORCH_DIR = Path(__file__).resolve().parents[2] / "orchestrator"
if str(_ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(_ORCH_DIR))

from common import (
    RunLayout,
    StateStore,
    build_runtime_env,
    load_task_and_env,
    run_cmd,
    stage_windows_cangjie_runtime,
    write_json,
)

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
    r"@(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b"
    r"|extends\s+\w*TestCase\b|public\s+void\s+test[A-Z0-9_]\w*\s*\("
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


def _matches_target(token: str, target: str) -> bool:
    return token == target or (min(len(token), len(target)) >= 4 and (token in target or target in token))


def extract_cangjie_c03(
    cangjie_root: Path,
    extra_deps: list[Path],
    env_profile: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Run ast_dump.exe + cj_ast.normalize_dump to extract C03 target public signatures (0 Token)."""
    ast_dump = Path(env_profile["cj_ast_dump"])
    if sys.platform == "win32":
        local_bin = out_dir.parent / ".tool_cache" / "c03_bin"
        stage_windows_cangjie_runtime(local_bin, env_profile)
        ast_dump = Path(shutil.copy2(ast_dump, local_bin / ast_dump.name))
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
        proc = run_cmd(
            [str(ast_dump), str(cj_file)],
            env=env,
            log_file=out_dir / "raw_ast" / f"{cj_file.stem}.log",
            timeout=60,
        )
        if proc.returncode != 0 or "PMTOOL_CJ_AST_1_2" not in proc.stdout:
            issues.append({"file": str(cj_file), "error": proc.stderr.strip() or "ast_dump failed"})
            continue
        try:
            normalized = cj_ast.normalize_dump(proc.stdout)
        except ValueError as exc:
            issues.append({"file": str(cj_file), "error": str(exc)})
            continue
        pkg = normalized["package"]
        if pkg:
            packages.add(pkg)
        for member in normalized["members"]:
            kind, name = member["kind"], member["name"]
            ret = member["return_type"]
            owner = member["owner"]
            if kind in {"method", "constructor"}:
                params = [
                    f"{p['name']}{'!' if p['named'] else ''}: {p['type']}"
                    if p["name"] and p["type"] else p["type"] or p["name"]
                    for p in member["parameters"]
                ]
                signature = f"{name}({', '.join(params)})"
            elif kind in {"class", "struct", "interface", "enum", "type_alias", "extension", "property"}:
                signature = f"{kind} {name}"
            else:
                continue
            record = {
                "package": pkg,
                "file": cj_file.name,
                "kind": kind,
                "name": name,
                "qualified_name": f"{owner}.{name}".strip("."),
                "owner": owner,
                "modifiers": member["modifiers"],
                "signature": signature + (f": {ret}" if ret else ""),
                "line": member["start_line"] or None,
            }
            target = types if kind in {"class", "struct", "interface", "enum", "type_alias"} else callables
            target.append(record)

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
        if item.get("name") and len(_norm(item["name"])) >= 3:
            cj_tokens.add(_norm(item["name"]))
        if item.get("file") and len(_norm(Path(item["file"]).stem)) >= 3:
            cj_tokens.add(_norm(Path(item["file"]).stem))
    for pkg in c03.get("packages", []):
        for part in re.split(r"[:._/]", pkg):
            clean = re.sub(r"4cj$|cj$", "", _norm(part))
            if len(clean) >= 3 and clean not in {"cangjie", "stdx", "test"}:
                cj_tokens.add(clean)

    business_classes: dict[str, str] = {}
    business_sources: dict[str, str] = {}
    business_sources_by_package: dict[str, list[str]] = {}
    test_sources_by_package: dict[str, list[str]] = {}
    test_packages: dict[str, str] = {}
    test_text_cache: dict[str, str] = {}
    conventional_main = (java_root / "src/main/java").is_dir()

    for jfile in sorted(java_root.rglob("*.java")):
        rel = jfile.relative_to(java_root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes) or jfile.name == "module-info.java":
            continue
        text = _java_code(jfile.read_text(encoding="utf-8", errors="replace"))
        pkg_m = PACKAGE_RE.search(text)
        package = pkg_m.group(1) if pkg_m else ""
        if "/test/" in "/" + rel or rel.startswith("test/"):
            test_packages[rel] = package
            test_sources_by_package.setdefault(package, []).append(rel)
            test_text_cache[rel] = text
        elif not conventional_main or rel.startswith("src/main/java/"):
            fqcn = f"{package}.{jfile.stem}".lstrip(".")
            business_classes[fqcn] = jfile.stem
            business_sources[fqcn] = rel
            business_sources_by_package.setdefault(package, []).append(rel)
    business_simple_names = {_norm(name) for name in business_classes.values()}

    candidates = (
        list(explicit)
        if isinstance(explicit, list)
        else sorted(test_text_cache.keys())
    )

    selected_tests: list[str] = []
    explicit_support: set[str] = set(scope.get("test_support_files", []))
    skipped: list[dict[str, Any]] = []

    for rel in candidates:
        text = test_text_cache[rel] if rel in test_text_cache else _java_code(
            (java_root / rel).read_text(encoding="utf-8", errors="replace"))
        is_abstract = bool(re.search(r"\babstract\s+class\b", text))
        has_test_marker = bool(TEST_MARKER_RE.search(ANNOTATION_DECL_RE.sub("", text)))
        if is_abstract or not has_test_marker:
            continue

        if not preflight_on or isinstance(explicit, list) or not cj_tokens:
            selected_tests.append(rel)
            continue

        stem_clean = _norm(re.sub(r"(?:Unit|Abstract)?(?:Tests?|IT)$", "", Path(rel).stem))
        ref_tokens = {stem_clean} if len(stem_clean) >= 3 else set()
        if stem_clean not in business_simple_names:
            for source in _referenced_sources(text, business_sources, business_sources_by_package):
                token = _norm(Path(source).stem)
                if len(token) >= 3:
                    ref_tokens.add(token)

        matched = any(
            _matches_target(tok, cjt)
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
