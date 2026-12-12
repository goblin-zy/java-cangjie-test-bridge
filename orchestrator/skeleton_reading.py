"""Lossless factoring of repeated auxiliary facts; external skeleton stays intact."""
import hashlib
import re
from collections import Counter


def build(original):
    raw = original.encode('utf-8')
    # Shared suffixes/prefixes retain every per-member anchor and every edge ID.
    pattern = rb'; sourceHash=[0-9a-f]{64}|(?m:^.*?(?=; edge=))|(?m:^(?!.*(?:; sourceHash=|; edge=)).{60,}$)'
    hits = list(re.finditer(pattern, raw))
    counts = Counter(m.group() for m in hits)
    candidates = {s for s, count in counts.items() if count > 1 and len(s) >= 60}
    marker = 'JTCC-' + hashlib.sha256(raw).hexdigest()[:12] + '-S'
    while marker.encode() in raw:
        marker += 'X'
    shared, segments, pos = {}, [], 0
    for m in hits:
        if m.group() not in candidates:
            continue
        if m.start() > pos:
            segments.append({'span': [pos, m.start()], 'kind': 'COPY'})
        value = m.group().decode('utf-8')
        key = next((k for k, v in shared.items() if v == value), None)
        if key is None:
            key = marker + str(len(shared) + 1); shared[key] = value
        segments.append({'span': [m.start(), m.end()], 'kind': 'SHARE', 'ref': key})
        pos = m.end()
    if pos < len(raw):
        segments.append({'span': [pos, len(raw)], 'kind': 'COPY'})
    coverage = {'schemaVersion': 'jtcc-skeleton-reading-v1', 'originalSha256': hashlib.sha256(raw).hexdigest(),
                'shared': shared, 'segments': segments}
    text = ('共享事实说明：正文中的 [JTCC-…-S编号] 引用本节同名原文；按出现顺序展开即为完整辅助材料。成员、源锚点和 edge ID 仍逐项保留。\n'
            + ''.join('[' + k + '] = ' + v + '\n' for k, v in shared.items()) + '\n' if shared else '')
    for s in segments:
        text += ('[' + s['ref'] + ']' if s['kind'] == 'SHARE' else raw[s['span'][0]:s['span'][1]].decode('utf-8'))
    return text, coverage
