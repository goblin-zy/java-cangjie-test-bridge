"""覆盖率采集与运行验证共用的 Java 测试构建函数。"""
import os
from pathlib import Path
import sys

from common import java_classpath, run_cmd, write_text


def java_source_dirs(java_root, scope, key):
    """None preserves conventional roots. An explicit empty list uses the JDK/classpath only."""
    if key not in scope:
        if key == "java_test_dirs":
            return None
        default = java_root / "src/main/java"
        return [default] if default.is_dir() else []
    values = scope[key]
    if not isinstance(values, list):
        raise ValueError(f"scope.{key} must be a list")
    roots = []
    for rel in values:
        if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError(f"Invalid scope.{key}: {rel}")
        path = java_root / rel
        if not path.resolve().is_relative_to(java_root.resolve()) or not path.is_dir():
            raise ValueError(f"Invalid scope.{key}: {rel}")
        roots.append(path)
    return roots


def build_java_tests(java_root, selected, task_config, env_profile, base_dir, log_file):
    classes_dir = base_dir / "classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    for stale_class in classes_dir.rglob("*.class"):
        stale_class.unlink()

    java_home = Path(env_profile["java_home"])
    javac_bin = java_home / "bin" / ("javac.exe" if sys.platform == "win32" else "javac")
    cp_entries = java_classpath(task_config, env_profile)

    release = int(task_config.get("scope", {}).get("java_release", 17))
    main_sources: list[str] = []
    scope = task_config.get("scope", {})
    main_dirs = java_source_dirs(java_root, scope, "java_main_dirs")
    for root in main_dirs:
        for p in sorted(root.rglob("*.java")):
            # The JUnit baseline compiles and runs on the classpath. Including
            # the descriptor would put tests in the application's named module.
            if p.name == "module-info.java":
                continue
            main_sources.append(str(p))

    test_rels = selected["selected_test_files"] + selected["test_support_files"]
    test_sources = [str(java_root / rel) for rel in test_rels if (java_root / rel).is_file()]
    all_sources = list(dict.fromkeys(main_sources + test_sources))

    if not all_sources:
        rep = {"status": "skipped", "reason": "no_java_sources", "cases": {}}
        return [], rep

    argfile = base_dir / "sources.txt"
    write_text(argfile, "\n".join(f'"{Path(s).as_posix()}"' for s in all_sources))
    cproc = run_cmd(
        [
            str(javac_bin), "-J-Dfile.encoding=UTF-8", "-encoding", "UTF-8", "--release", str(release),
            "-cp", os.pathsep.join(cp_entries), "-d", str(classes_dir), f"@{argfile}",
        ],
        log_file=log_file,
        timeout=300,
    )
    if cproc.returncode != 0:
        rep = {"status": "compile_failed", "log": str(log_file), "cases": {}}
        return [], rep

    run_cp = [str(classes_dir)]
    test_dirs = java_source_dirs(java_root, scope, "java_test_dirs")
    if test_dirs is None:
        test_dirs = [java_root / "src/test/java"]
    for root in [*main_dirs, *test_dirs]:
        resources = root.parent / "resources"
        if resources.is_dir() and str(resources) not in run_cp:
            run_cp.append(str(resources))
    run_cp.extend(cp_entries)

    return run_cp, None
