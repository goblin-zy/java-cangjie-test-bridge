"""覆盖率采集与运行验证共用的 Java 测试构建函数。"""
import os
from pathlib import Path
import sys

from common import java_classpath, run_cmd, write_text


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
    if (java_root / "src" / "main" / "java").is_dir():
        for p in (java_root / "src" / "main" / "java").rglob("*.java"):
            # The JUnit baseline compiles and runs on the classpath. Including
            # the descriptor would put tests in the application's named module.
            if p.name == "module-info.java":
                continue
            main_sources.append(str(p))

    test_rels = selected["selected_test_files"] + selected["test_support_files"]
    test_sources = [str(java_root / rel) for rel in test_rels if (java_root / rel).is_file()]
    all_sources = main_sources + test_sources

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
    for res_rel in ("src/main/resources", "src/test/resources"):
        if (java_root / res_rel).is_dir():
            run_cp.append(str(java_root / res_rel))
    run_cp.extend(cp_entries)

    return run_cp, None
