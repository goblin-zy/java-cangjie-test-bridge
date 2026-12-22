import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from cj_context.tool import sha, encode_response


class EvidenceError(ValueError):
    def __init__(self, reason, status='UNAVAILABLE'):
        super().__init__(reason)
        self.status = status


def require(condition, reason, status='UNAVAILABLE'):
    if not condition:
        raise EvidenceError(reason, status)


def key(value):
    return str(value).replace('\\', '/')


def relative(value):
    require(isinstance(value,str) and bool(value),'INVALID_RESOURCE_PATH_TYPE','MISMATCH')
    p = PurePosixPath(key(value))
    require(bool(value) and not p.is_absolute() and not PureWindowsPath(value).drive
            and '..' not in p.parts and '.' != str(p), 'UNSAFE_RESOURCE_PATH', 'MISMATCH')
    return p.as_posix()


def safe(root, value):
    p = (Path(root) / relative(value)).resolve()
    require(p.is_relative_to(Path(root).resolve()), 'RESOURCE_ESCAPE', 'MISMATCH')
    return p


def load(path):
    return json.loads(Path(path).read_bytes())


def object_(value, label):
    require(isinstance(value, dict), 'INVALID_OBJECT:' + label)
    return value


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_response(value))


def checked(root, record):
    raw = safe(root, record['path']).read_bytes()
    require(sha(raw) == record['sha256'], 'RESOURCE_HASH_MISMATCH:' + record['path'], 'MISMATCH')
    return raw


def lines(raw, span):
    a, b = span['start'], span['end']
    require(type(a) is int and type(b) is int and 0 <= a < b <= len(raw), 'INVALID_STATIC_SPAN', 'MISMATCH')
    raw[:a].decode('utf-8'); raw[:b].decode('utf-8')
    return 1 + raw[:a].count(b'\n'), 1 + raw[:b-1].count(b'\n')
