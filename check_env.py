'''Check local paths without importing any model client.'''
import json
import sys
import shutil
import subprocess
from pathlib import Path
import pydantic
import pydantic_core
import annotated_types
import typing_extensions

root = Path(__file__).resolve().parent
config = root / 'repo/configs/env_profile.json'
profile = json.loads(config.read_text(encoding='utf-8'))
OPTIONAL_COVERAGE_KEYS = {'jacoco_agent_jar', 'jacoco_cli_jar'}
for name, value in profile.items():
    if name in {'schema_version', 'codex_bin'} or not isinstance(value, str):
        continue
    path = (config.parent / value).resolve()
    if not path.exists():
        if name in OPTIONAL_COVERAGE_KEYS:
            # 默认关闭动态覆盖率，缺失 JaCoCo JAR 时仅提示不阻断主流程。
            print(f'[optional] Missing coverage tool {name}: {path} (only required when policy.coverage_mode=on_demand)')
            profile[name] = str(path)
            continue
        raise SystemExit(f'Missing {name}: {path}')
    profile[name] = str(path)
for name in ['java', 'javac']:
    subprocess.run([str(Path(profile['java_home']) / 'bin' / (name+'.exe')), '-version'], check=True)
for rel in ['env/cangjie/bin/cjc.exe', 'env/jars/snakeyaml-2.7.jar',
            'benchmarks/03-jmustache/java', 'benchmarks/03-jmustache/cangjie']:
    if not (root / rel).exists():
        raise SystemExit(f'Missing {rel}')

# 干净检出没有项目约定的 Java 助手。复用上下文工具同版本依赖，避免联网。
tools = root / 'repo/tools/translation'
pm = tools / 'project-materials/src'
lib = pm / '.build/java/lib'
lib.mkdir(parents=True, exist_ok=True)
for jar in (tools / 'context-tool/vendor/java-libs').glob('*.jar'):
    if not (lib / jar.name).exists():
        shutil.copyfile(jar, lib / jar.name)
subprocess.run([sys.executable, '-X', 'utf8', '-B', str(pm / 'scripts/build_adapters.py'),
                '--java', '--offline', '--javac', str(Path(profile['java_home']) / 'bin/javac.exe')],
               check=True)
(root / 'env/check-profile.json').write_text(json.dumps(profile, indent=2), encoding='utf-8')
print(f'Local paths and Python imports OK (pydantic {pydantic.__version__}). Check Codex login separately.')
