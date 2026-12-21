import fnmatch
import re
from pathlib import Path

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


def discover_tests(java_root: Path, scope: dict) -> dict:
    """Resolve Java test inputs independently of the available target APIs."""
    excludes = scope.get("exclude", ["target/**", "build/**", "**/*Benchmark*.java"])
    explicit = scope.get("test_files", "auto")
    if explicit != "auto" and not isinstance(explicit, list):
        raise ValueError("scope.test_files must be auto or a list")
    test_sources_by_package = {}
    test_packages = {}
    test_text_cache = {}
    if isinstance(explicit, list):
        explicit = [Path(rel).as_posix() for rel in explicit]
    support = {Path(rel).as_posix() for rel in scope.get("test_support_files", [])}
    requested = support.union(explicit if isinstance(explicit, list) else [])
    for rel in requested:
        path = (java_root / rel).resolve()
        if ".." in Path(rel).parts or Path(rel).is_absolute() or not path.is_relative_to(java_root.resolve()) or not path.is_file() or path.suffix != ".java":
            raise ValueError(f"Invalid Java input: {rel}")
    for jfile in sorted(java_root.rglob("*.java")):
        rel = jfile.relative_to(java_root).as_posix()
        if rel not in requested and (not {"test", "tests"}.intersection(jfile.relative_to(java_root).parts)
                                     or any(fnmatch.fnmatch(rel, pat) for pat in excludes)):
            continue
        if jfile.name == "module-info.java" or not jfile.resolve().is_relative_to(java_root.resolve()):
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
    explicit_support = support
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
        "counts": {
            "selected_tests": len(selected_tests),
            "support_files": len(explicit_support - set(selected_tests)),
        },
    }
    return result
