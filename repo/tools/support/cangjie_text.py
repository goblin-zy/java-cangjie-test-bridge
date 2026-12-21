"""翻译、验证和修复共用的仓颉导入、断言及测试日志规则。"""
import re

ANSI_RE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[78])")
CJ_CASE_RE = re.compile(r"(?m)^[ \t]*\[\s*(PASSED|FAILED|ERROR|SKIPPED)\s*\]\s*CASE:\s*([^\s(]+)")
_IDENTIFIER = r"[^\W\d]\w*"
_IMPORT_PATH = rf"{_IDENTIFIER}(?:::{_IDENTIFIER})?(?:\.{_IDENTIFIER})*"
_IMPORT_MEMBER = rf"{_IDENTIFIER}(?:\.{_IDENTIFIER})*(?:[ \t]+as[ \t]+{_IDENTIFIER})?"
CJ_IMPORT_RE = re.compile(
    rf"{_IMPORT_PATH}(?:\.\*|[ \t]+as[ \t]+{_IDENTIFIER}"
    rf"|\.\{{[ \t]*{_IMPORT_MEMBER}(?:[ \t]*,[ \t]*{_IMPORT_MEMBER})*[ \t]*\}})?"
)
CJ_ASSERT_RE = re.compile(r"@(?:Assert|Expect|AssertThrows|Fail)\b|\bfail\s*\(")


def clean_imports(raw_imports: list[str]) -> tuple[list[str], list[str]]:
    valid, bad = [], []
    for item in raw_imports:
        s = item.strip()
        if s.startswith("import "):
            s = s[len("import "):].strip()
        s = s.rstrip(";").strip()
        if not s:
            continue
        if CJ_IMPORT_RE.fullmatch(s):
            if s not in valid:
                valid.append(s)
        else:
            bad.append(item)
    return valid, bad
