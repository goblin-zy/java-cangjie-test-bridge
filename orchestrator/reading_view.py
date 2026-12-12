"""Self-contained Agent reading transport. Native D1-D7 artifacts are never edited."""
import copy
import json
import re
from collections import Counter

BEGIN = '<!-- JTCC_ENVELOPE_BEGIN -->\n```json\n'
END = '\n```\n<!-- JTCC_ENVELOPE_END -->'
POLICY = ('Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. '
          'isNull requires null. ')
PROFILES = {'r04', 'exact', 'task'}


def throws_only(bundle, fragment_id):
    """Producer selection; the independent verifier re-derives permission from D4."""
    from common import read_json
    coverage = read_json(bundle / 'coverage-map.json')
    contract = read_json(bundle / 'expanded/parents/business/contract/contract.json')
    ids = coverage['tasks'][fragment_id]['testIds']
    tests = [t for t in contract['tests'] if t['testId'] in ids]
    return bool(ids) and len(tests) == len(ids) and all(
        t['assertions'] and all(a['kind'] == a['comparison']['kind'] == 'ASSERTJ_THROWS' for a in t['assertions'])
        and not any('ASSERT' in str(g.get('code', '')) for g in t['coverageGaps']) for t in tests)


def render(payload, profile, prefix):
    if profile not in PROFILES:
        raise ValueError('JTCC_READING_PROFILE')
    if profile == 'r04':
        return prefix + BEGIN + json.dumps(payload, ensure_ascii=False, indent=2) + END + '\n'
    doc = copy.deepcopy(payload)
    projections = doc.pop('_policyProjections', [])
    # Only Markdown prose is segmented. Java bodies keep their own identities and bytes.
    parts = {}
    counts = Counter()
    for b in doc['materials']:
        chunks = re.split(r'(?<=\n\n)', b['content']) if b['type'] in {'semantic-delta', 'required-detail'} else [b['content']]
        parts[b['blockId']] = chunks
        counts.update((b['nativeContentId'], b['type'], c) for c in chunks if len(c.encode('utf-8')) >= 96)
    texts, lookup = [], {}

    def add(text, scope, share=False):
        key = (scope, text)
        if share and key in lookup:
            return lookup[key]
        i = len(texts)
        texts.append(text)
        if share:
            lookup[key] = i
        return i

    for b in doc['materials']:
        refs, pending = [], ''
        for c in parts[b['blockId']]:
            key = (b['nativeContentId'], b['type'], c)
            if counts[key] > 1:
                if pending:
                    refs.append(add(pending, b['blockId'])); pending = ''
                refs.append(add(c, (b['nativeContentId'], b['type']), True))
            else:
                pending += c
        if pending or not refs:
            refs.append(add(pending, b['blockId']))
        b['content'] = refs
    for field in ('targetSkeleton', 'rules'):
        if isinstance(doc[field], str):
            doc[field] = {'text': add(doc[field], field)}
    envelope = {'format': 'jtcc-readable-batch-v2', 'profile': profile, 'payload': doc,
                'textBytes': [len(t.encode('utf-8')) for t in texts], 'policyProjections': projections}
    head = (prefix + '阅读方式：下方 JSON 保留槽位及来源映射；content 中的数字按顺序引用同包 T 段。'
            '共享段只读一次，但每个成员身份和 required 路径仍分别保留。原生文件保持不变。\n\n'
            + BEGIN + json.dumps(envelope, ensure_ascii=False, separators=(',', ':')) + END + '\n')
    return head + ''.join('<!-- JTCC_TEXT T' + str(i) + ' -->\n' + text + '\n<!-- JTCC_TEXT_END -->\n'
                          for i, text in enumerate(texts))


def decode(text):
    # Byte lengths make literal markers, fences, CRLF, and non-BMP source safe.
    if BEGIN not in text:
        raise ValueError('JTCC_PACKET_BOUNDARIES')
    _, tail = text.split(BEGIN, 1)
    head, tail = tail.split(END, 1)
    doc = json.loads(head)
    if doc.get('format') != 'jtcc-readable-batch-v2':
        if '_readingView' in doc or '_policyProjections' in doc:
            raise ValueError('JTCC_READING_RESERVED_FIELD')
        if text.count(BEGIN) != 1 or text.count(END) != 1:
            raise ValueError('JTCC_PACKET_BOUNDARIES')
        return doc
    if (set(doc) != {'format', 'profile', 'payload', 'textBytes', 'policyProjections'}
            or doc['profile'] not in {'exact', 'task'}):
        raise ValueError('JTCC_READING_SCHEMA')
    raw, texts = tail.encode('utf-8'), []
    if not raw.startswith(b'\n'):
        raise ValueError('JTCC_READING_SEPARATOR')
    raw = raw[1:]
    for i, size in enumerate(doc['textBytes']):
        tag = ('<!-- JTCC_TEXT T' + str(i) + ' -->\n').encode()
        if type(size) is not int or size < 0 or not raw.startswith(tag):
            raise ValueError('JTCC_READING_TEXT_ID')
        raw = raw[len(tag):]
        texts.append(raw[:size].decode('utf-8'))
        raw = raw[size:]
        closing = b'\n<!-- JTCC_TEXT_END -->\n'
        if not raw.startswith(closing):
            raise ValueError('JTCC_READING_TEXT_LENGTH')
        raw = raw[len(closing):]
    if raw:
        raise ValueError('JTCC_READING_TRAILING_TEXT')
    payload, used = doc['payload'], set()
    if '_readingView' in payload or '_policyProjections' in payload:
        raise ValueError('JTCC_READING_RESERVED_FIELD')

    def get(i):
        if type(i) is not int or not 0 <= i < len(texts):
            raise ValueError('JTCC_READING_REFERENCE')
        used.add(i)
        return texts[i]

    for b in payload['materials']:
        if not isinstance(b['content'], list) or not b['content']:
            raise ValueError('JTCC_READING_CONTENT_REFS')
        b['content'] = ''.join(get(i) for i in b['content'])
    for field in ('targetSkeleton', 'rules'):
        if isinstance(payload[field], dict) and set(payload[field]) == {'text'}:
            payload[field] = get(payload[field]['text'])
    if used != set(range(len(texts))):
        raise ValueError('JTCC_READING_UNUSED_TEXT')
    payload['_readingView'] = {'profile': doc['profile'], 'policyProjections': doc['policyProjections']}
    return payload
