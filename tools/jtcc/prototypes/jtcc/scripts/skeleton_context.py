"""Independent integration view: declaration assistance, never a replacement skeleton."""
from pathlib import Path
import json
import jtcc as core
from framework_identity import FrameworkLibraries
from static_context_model import StaticMaterialView
from release_scope import inside

FIXTURES = {'org.junit.Before', 'org.junit.After', 'org.junit.BeforeClass', 'org.junit.AfterClass',
            'org.junit.jupiter.api.BeforeEach', 'org.junit.jupiter.api.AfterEach',
            'org.junit.jupiter.api.BeforeAll', 'org.junit.jupiter.api.AfterAll'}
SIGNATURE_KEYS = ('name', 'kind', 'owner', 'modifiers', 'field_type', 'parameters', 'return_type',
                  'throws', 'type_parameters', 'extends_types', 'implements', 'type_kind')


def render(doc):
    lines = ['# JTCC 骨架翻译辅助上下文', '', doc['sourcePath'], '',
             '权威 Java 骨架由团队提取器另行提供。这里只补充源声明证据，不提供第二份骨架或目标 API。',
             '静态分析：初始化值、顺序、fixture 执行、运行实例和效果均未经执行验证；reference/boxed 的 null 可能性不作收窄。', '',
             '框架/断言库身份：' + ('; '.join(x['coordinate'] + '/' + x['version'] for x in doc['libraries']) or 'UNKNOWN；不按注解简称确认框架。'), '']
    for d in doc['declarations']:
        lines += ['## ' + (d['externalMemberId'] or d['signatureSyntax']['owner']),
                  '源角色：' + d['role'] + '; 外部角色：' + str(d['externalRole']) + '; 冲突：' + str(d['roleConflict']),
                  '声明修饰符：' + ' '.join(d['signatureSyntax'].get('modifiers', [])),
                  '源锚点：' + json.dumps(d['sourceSpan'], sort_keys=True) + '; sourceHash=' + doc['sourceHash']]
        for t in d['typeBindings']:
            target = t['target'] or {}
            lines.append('- ' + t['edgeKind'] + ': ' + str(t['typeRepresentation']) + '; ' + t['status']
                         + '; origin=' + str(target.get('origin', {}).get('kind', 'UNKNOWN'))
                         + '; edge=' + t['edgeId'])
        if d['declarationFallback']:
            lines += ['声明原文回退（语法已知；完整类型绑定/执行语义 UNKNOWN）：',
                      '```java', d['declarationFallback'], '```']
        if d['initializerFragmentId']:
            lines.append('初始化表达式独立片段：' + d['initializerFragmentId'] + '；不推断运行值。')
        lines += ['']
    lines += ['发现/框架边界（完整保留）：', json.dumps(doc['discoveryBoundaries'], ensure_ascii=False, sort_keys=True),
              '未确认/未支持声明：', json.dumps(doc['discoveryGaps'], ensure_ascii=False, sort_keys=True),
              '', '测试行为契约与业务方法正文在片段材料中，不在此处展开。', '']
    return '\n'.join(lines)


def build_context(index, bundle, links, path):
    root, bundle = Path(index), Path(bundle)
    material = StaticMaterialView(root)
    try:
        model = core.read(bundle / 'expanded/projection-map.json')
        file = material.files[model['fileId']]
        source, _ = material.source(file)
        d2 = bundle / 'expanded/parents/business/contract/origins/assertions'
        discovery = core.read(d2 / 'test-discovery.json')
        assertions = core.read(d2 / 'assertion-facts.json')
        member_links = {x['jtccMemberId']: x for x in links['links'] if x['sourcePath'] == path}
        confirmed = {t['symbolId'] for t in discovery['tests']}
        fixture_ids = {f['symbolId'] for t in discovery['tests'] for f in t['fixtures']}
        libraries = FrameworkLibraries(material.environments, root)
        library_rows = {}
        def remember(target):
            found = libraries.identity(target or {}, file['environment_id'])
            if found:
                library_rows[(found['coordinate'], found['sha256'])] = found
            return found
        for test in discovery['tests']:
            item = test['library']
            library_rows[(item['coordinate'], item['sha256'])] = item
        for assertion in assertions['assertions']:
            remember((assertion['binding'].get('merged') or {}).get('compilerTarget'))
        edges = [(row['id'], json.loads(row['payload'])) for row in material.db.execute('SELECT id,payload FROM type_edges WHERE file_id=? ORDER BY id', (file['id'],))]
        declarations = []
        for symbol in sorted(material.db.execute('SELECT * FROM symbols WHERE file_id=? AND external=0', (file['id'],)), key=lambda r: r['id']):
            raw = json.loads(symbol['payload'])
            if symbol['kind'] not in {'type', 'method', 'constructor', 'field', 'initializer'}:
                continue
            start = raw.get('read_start', raw.get('start')) if symbol['kind'] == 'field' else raw.get('start')
            if symbol['kind'] == 'field':
                end = raw.get('initializer_start') if raw.get('initializer_start') is not None else raw.get('read_end', raw['end'])
            elif symbol['kind'] == 'type':
                end = raw.get('header_end', raw.get('signature_end'))
            else:
                end = raw.get('body_start') if raw.get('body_start') is not None else raw.get('end')
            if not isinstance(start, int) or not isinstance(end, int):
                raise ValueError('SKELETON_DECLARATION_ANCHOR_MISSING')
            selected = [(eid, e) for eid, e in edges if start <= e['location']['start'] and e['location']['end'] <= end]
            bindings = []
            trusted_fixture = False
            for eid, e in selected:
                lib = remember(e.get('target'))
                if e['status'] == 'COMPILER_BOUND' and lib and (e.get('target') or {}).get('owner') in FIXTURES:
                    trusted_fixture = True
                bindings.append({'edgeId': eid, 'edgeKind': e['edgeKind'], 'status': e['status'],
                                 'typeRepresentation': e.get('typeRepresentation'), 'target': e.get('target'),
                                 'location': e['location']})
            sid = symbol['id']
            role = ('TEST_DECLARATION_CONFIRMED' if sid in confirmed else
                    'LIFECYCLE_DECLARATION_CONFIRMED' if sid in fixture_ids or trusted_fixture else
                    'TYPE' if symbol['kind'] == 'type' else 'FIELD' if symbol['kind'] == 'field' else
                    'CONSTRUCTOR' if symbol['kind'] == 'constructor' else 'HELPER_OR_UNCONFIRMED')
            link = member_links.get(sid)
            ext_role = link['externalRole'] if link else None
            conflict = bool(ext_role and (ext_role.startswith('test') and role != 'TEST_DECLARATION_CONFIRMED'
                            or ext_role.startswith('lifecycle') and role != 'LIFECYCLE_DECLARATION_CONFIRMED'
                            or role == 'TEST_DECLARATION_CONFIRMED' and not ext_role.startswith('test')))
            unresolved = not bindings or any(e['status'] != 'COMPILER_BOUND' for _, e in selected)
            declarations.append({'jtccMemberId': sid, 'externalMemberId': link['externalMemberId'] if link else None,
                'externalRole': ext_role, 'role': role, 'roleConflict': conflict,
                'sourceSpan': {'start': start, 'end': end, 'unit': 'utf16'},
                'signatureSyntax': {k: raw[k] for k in SIGNATURE_KEYS if k in raw},
                'typeBindings': bindings, 'declarationFallback': source.slice_text(start, end) if unresolved else None,
                'initializerFragmentId': link['fragmentIds'][0] if link and symbol['kind'] == 'field' and link['fragmentIds'] else None,
                'runtimeStatus': 'UNKNOWN_NOT_EXECUTED', 'referenceNullability': 'NOT_ESTABLISHED'})
        doc = {'schemaVersion': 'jtcc-skeleton-context-v1', 'fileId': file['id'], 'sourcePath': path,
               'sourceHash': file['source_hash'], 'sourceSnapshotId': material.manifest['snapshot'],
               'compilerEvidenceRevision': material.overlay['evidenceRevision'],
               'externalCatalogSha256': links['externalCatalogSha256'], 'memberLinksContentId': links['contentId'],
               'd2ContentId': core.read(d2 / 'manifest.json')['contentId'], 'declarations': declarations,
               'libraries': [library_rows[k] for k in sorted(library_rows)],
               'discoveryBoundaries': discovery['boundaries'],
               'discoveryGaps': {k: discovery[k] for k in ('unsupported', 'unresolved') if k in discovery},
               'executionStatus': 'NOT_EXECUTED', 'authority': 'EXTERNAL_EXTRACTOR_SKELETON_JTCC_ASSISTANCE_ONLY'}
        return doc
    finally:
        material.close()
