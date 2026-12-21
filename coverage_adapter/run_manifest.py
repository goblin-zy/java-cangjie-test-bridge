"""Validate external run identity independently of coverage report contents."""
import re
import json
import ntpath
import xml.etree.ElementTree as ET
from .common import checked, require, sha, relative, key


def build_identity(m):
    b=m['build']
    return sha(json.dumps(dict(inputs=m['businessSources'],test=m['test'],compiler=b['compiler'],
                               tools=b.get('tools',[]),arguments=b['arguments'],artifacts=b['artifacts'],
                               testInput=b['testInput'],originalRoot=b['originalRoot']),sort_keys=True).encode())


def native_unit(raw, m, record):
    """Report paths are tied to the recorded original build, allowing portable replay."""
    text=raw.decode('utf-8');headers=dict(re.findall(r'(?m)^\s*-:\s*0:(Graph|Data):(.*)$',text))
    unit=relative(record['unit']);require(unit.endswith('.gcno'),'INVALID_NATIVE_UNIT','MISMATCH')
    require('build/'+unit in {r['path'] for r in m['build']['artifacts']},'NATIVE_UNIT_NOT_IN_BUILD','MISMATCH')
    for label,tail in [('Graph',unit),('Data',unit[:-5]+'.gcda')]:
        expected=ntpath.normcase(ntpath.normpath(m['build']['originalRoot']+'/'+tail))
        require(label in headers and ntpath.normcase(ntpath.normpath(headers[label].strip()))==expected,'FOREIGN_NATIVE_BUILD:'+label,'MISMATCH')


def execution_identity(root, e, reader=None):
    reader = reader or (lambda record: checked(root,record))
    if e.get('format') == 'JUNIT_XML':
        actual=[];skipped=failed=discovered=0
        require(e.get('identityReports'), 'EXECUTION_IDENTITY_REPORT_MISSING')
        for record in e['identityReports']:
            raw=reader(record);require(b'<!ENTITY' not in raw.upper(),'XML_ENTITY_NOT_SUPPORTED')
            for t in ET.fromstring(raw).findall('.//testcase'):
                discovered+=1
                if t.find('skipped') is not None:skipped+=1;continue
                actual.append(t.get('classname')+'#'+t.get('name').split('(')[0])
                failed+=int(t.find('failure') is not None or t.find('error') is not None)
    elif e.get('format') == 'CANGJIE_LOG':
        text=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',reader(e['log']).decode('utf-8'))
        owners=re.findall(r'TCS:\s*(\w+)',text);cases=re.findall(r'(?:PASSED|FAILED)\s*\]\s*CASE:\s*(\w+)',text)
        counts={k:int(v) for k,v in re.findall(r'(TOTAL|PASSED|SKIPPED|ERROR|FAILED):\s*(\d+)',text)}
        require(len(owners)==1 and set(counts)=={'TOTAL','PASSED','SKIPPED','ERROR','FAILED'},'EXECUTION_LOG_UNSUPPORTED')
        actual=[owners[0]+'.'+n for n in cases];discovered=counts['TOTAL'];skipped=counts['SKIPPED'];failed=counts['FAILED']+counts['ERROR']
    else:require(False,'LIVE_EXECUTION_IDENTITY_UNVERIFIED')
    require((actual,discovered,skipped,failed)==(e['actualTests'],e['discovered'],e['skipped'],e['failed']), 'EXECUTION_LOG_MISMATCH','MISMATCH')


def validate(m, root, static):
    require(m['schema'] == 'jtcc-coverage-run-v1', 'RUN_SCHEMA')
    require(m['language'] in ('JAVA', 'CANGJIE') and m['provenance'] in ('LIVE','ARCHIVE','SYNTHETIC'), 'RUN_PROFILE')
    require(m['snapshot'] == static['snapshot'], 'STALE_STATIC_SNAPSHOT', 'MISMATCH')
    sources = m['businessSources']
    require(bool(sources), 'NO_BUSINESS_SOURCES')
    for name, digest in sources.items():
        relative(name)
        if name in static['sources']:
            require(sha(static['sources'][name]) == digest, 'BUSINESS_SOURCE_MISMATCH:' + name, 'MISMATCH')
    test = m['test']; checked(root, test['source'])
    if m['language'] == 'JAVA':
        require(static['test']['sourceHash'] == test['source']['sha256'], 'JAVA_TEST_SOURCE_MISMATCH', 'MISMATCH')
        if static.get('expectedTestId'):
            require(test['id']==static['expectedTestId'],'JAVA_TEST_TASK_MISMATCH','MISMATCH')
    source_map = {key(k):relative(v) for k,v in m['sourceMap'].items()}
    require(len(source_map) == len(m['sourceMap']), 'AMBIGUOUS_SOURCE_MAP', 'MISMATCH')
    for file in source_map.values():
        require(file in sources, 'SOURCE_MAP_OUTSIDE_BUILD', 'MISMATCH')
    for member in static['members']:
        require(member['file'] not in sources or sources[member['file']] == member['sourceSha256'], 'MEMBER_BUILD_MISMATCH', 'MISMATCH')
    execution = m['execution']; checked(root, execution['log'])
    if execution.get('format') in ('JUNIT_XML','CANGJIE_LOG'):
        execution_identity(root,execution)
    for n in ('discovered','executed','skipped','failed'):
        require(type(execution[n]) is int and execution[n] >= 0, 'INVALID_TEST_COUNTS')
    actual = execution['actualTests']
    require(len(actual) == execution['executed'] and len(set(actual)) == len(actual), 'EXECUTION_IDENTITY_COUNT_MISMATCH', 'MISMATCH')
    require(execution['executed'] > 0, 'NO_TEST_EXECUTED')
    require(execution['failed'] <= execution['executed'] and execution['discovered'] >= execution['executed'] + execution['skipped'], 'INVALID_EXECUTION_COUNTS')
    require((execution['exitCode'] == 0) == (execution['failed'] == 0), 'TEST_EXIT_COUNT_CONFLICT', 'MISMATCH')
    gaps = []
    single = (execution['executed'] == execution['discovered'] == 1 and execution['skipped'] == 0
              and actual == [test['id']] and execution['requestedTest'] == test['id'] and execution['isolated'])
    scope = 'SINGLE_TEST' if single else 'SUITE' if execution['executed'] > 1 else 'UNKNOWN'
    if scope != m['scope']:gaps.append('REQUESTED_SCOPE_NOT_PROVEN')
    require(m['collection']['status'] == 'SUCCESS' and m['collection']['exitCode'] == 0, 'COLLECTION_FAILED')
    require(m['collection']['clean'], 'UNCLEAN_COLLECTION', 'MISMATCH')
    if m['provenance'] == 'LIVE':
        execution_identity(root, execution)
        if m['language']=='JAVA':require(bool(static.get('expectedTestId')),'STATIC_JAVA_TEST_IDENTITY_UNAVAILABLE')
        build = m['build']
        require(build['id'] and build['compiler']['version'] and build['arguments'] and build['artifacts']
                and build.get('tools') and all(t.get('sha256') and t.get('version') for t in build['tools']), 'BUILD_IDENTITY_INCOMPLETE')
        for record in build['artifacts']:checked(root, record)
        require(sha(checked(root,build['testInput']))==test['source']['sha256'],'COMPILED_TEST_INPUT_MISMATCH','MISMATCH')
        require(build['id']==build_identity(m),'BUILD_ID_MISMATCH','MISMATCH')
        for file,digest in sources.items():
            require(file in m['buildSources'], 'BUILD_SOURCE_MISSING', 'MISMATCH')
            require(sha(checked(root, m['buildSources'][file])) == digest, 'BUILD_INPUT_MISMATCH', 'MISMATCH')
        require(all(r.get('version') for r in m['reports']), 'TOOL_VERSION_MISSING')
    else:gaps.append(m['provenance'] + '_NOT_LIVE')
    reports = []
    require(bool(m['reports']), 'NO_REPORTS')
    for record in m['reports']:
        raw = checked(root, record); require(bool(raw), 'EMPTY_REPORT'); reports.append((record, raw))
        if m['provenance']=='LIVE':
            require(record['buildId']==m['build']['id'],'REPORT_BUILD_ID_MISMATCH','MISMATCH')
            if record['tool']=='llvm-gcov':native_unit(raw,m,record)
    require(len({r['path'] for r,_ in reports}) == len(reports), 'DUPLICATE_REPORT_PATH', 'MISMATCH')
    return scope, source_map, reports, gaps
