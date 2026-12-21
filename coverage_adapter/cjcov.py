"""cjcov line hits and optional native counts; start-line matches remain candidates."""
import json
import re
from .common import key, require, object_


def parse(raw, source_map):
    doc = object_(json.loads(raw), 'CJCOV_REPORT'); require(isinstance(doc.get('fileLists'), list), 'NOT_CJCOV_JSON')
    files = {}; unresolved = []
    for record in doc['fileLists']:
        object_(record, 'CJCOV_FILE')
        require(isinstance(record.get('filepath'),str), 'INVALID_CJCOV_PATH')
        name = key(record['filepath']); file = source_map.get(name)
        if not file:
            unresolved.append('UNMAPPED_SOURCE:' + name); continue
        require(file not in files, 'DUPLICATE_REPORT_FILE:' + file, 'MISMATCH')
        hits = record['hitLines']
        require(isinstance(hits, list) and all(type(n) is int and n > 0 for n in hits)
                and len(hits) == len(set(hits)), 'INVALID_HIT_LINES')
        # cjcov totalLines counts instrumentable lines, not the maximum source line.
        files[file] = {n: {} for n in hits}
    return dict(files=files, methods={}, unresolved=unresolved)


def gcov(raw, source_map, unit, declared_file=None):
    text = raw.decode('utf-8').replace('\r\n', '\n')
    header = re.search(r'(?m)^\s*-:\s*0:Source:(.*)$', text)
    file = source_map.get(key(header[1].strip())) if header else declared_file
    require(bool(file), 'UNMAPPED_NATIVE_SOURCE')
    if header and declared_file:
        require(file == declared_file, 'NATIVE_SOURCE_MISMATCH', 'MISMATCH')
    result = []; pending = None
    for line in text.splitlines():
        match = re.match(r'^function (.*?) called (\d+)(?:\s|$)', line)
        if match:
            if pending is not None:result.append(pending)
            pending = dict(file=file, symbol=match[1], called=int(match[2]), firstLine=None, unit=unit)
        elif pending:
            match = re.match(r'^\s*[^:]+:\s*(\d+):', line)
            if match and int(match[1]) > 0:
                pending['firstLine'] = int(match[1]); result.append(pending); pending = None
    if pending is not None:result.append(pending)
    require(len({(r['symbol'],r['firstLine']) for r in result}) == len(result), 'DUPLICATE_NATIVE_RECORD', 'MISMATCH')
    return result
