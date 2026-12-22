"""Recheck portable evidence against independent execution, raw reports and current sources.

The captured build chain is unsigned: this detects inconsistent/tampered components,
not coordinated replacement of every original artifact by an adversary.
"""
import xml.etree.ElementTree as ET
from pathlib import Path
from .common import load,safe,sha,require,object_
from .query import read
from .run_manifest import execution_identity,build_identity
from .jacoco import parse,class_ids


def verified(bundle,data,project):
    bundle=Path(bundle)
    run=object_(load(bundle/'lookup/run-manifest.json'),'RUN_MANIFEST')
    for field in ('test','execution','build','collection','businessSources','buildSources','sourceMap'):
        object_(run.get(field),'RUN_'+field)
    require(isinstance(run.get('reports'),list) and all(isinstance(r,dict) for r in run['reports']),'INVALID_REPORT_LIST')
    for field in ('source',):object_(run['test'].get(field),'TEST_'+field)
    execution=run['execution']
    require(isinstance(execution.get('identityReports'),list) and all(isinstance(r,dict) for r in execution['identityReports']),'INVALID_IDENTITY_REPORTS')
    require(isinstance(execution.get('actualTests'),list),'INVALID_ACTUAL_TESTS')
    for field in ('discovered','executed','skipped','failed','exitCode'):
        require(type(execution.get(field)) is int,'INVALID_EXECUTION_COUNT')
    require(all(isinstance(v,str) for v in run['businessSources'].values()),'INVALID_BUSINESS_DIGESTS')
    require(all(isinstance(v,dict) for v in run['buildSources'].values()),'INVALID_BUILD_SOURCES')
    object_(run['build'].get('compiler'),'COMPILER')
    object_(run['build'].get('testInput'),'BUILD_TEST_INPUT')
    require(type(execution.get('isolated')) is bool and execution['isolated'],'INVALID_ISOLATED_FLAG')
    require(type(run['collection'].get('clean')) is bool and run['collection']['clean'],'INVALID_CLEAN_FLAG')
    require(type(run['collection'].get('exitCode')) is int,'INVALID_COLLECTION_EXIT_CODE')
    require(all(isinstance(k,str) and isinstance(v,str) for k,v in run['sourceMap'].items()),'INVALID_SOURCE_MAP')
    require(all(isinstance(k,str) and isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v) for k,v in run['businessSources'].items()),'INVALID_BUSINESS_DIGESTS')
    for record in [*run['reports'],*execution['identityReports'],run['test']['source'],run['build']['testInput'],*run['buildSources'].values()]:
        object_(record,'INPUT_RECORD')
        digest=record.get('sha256')
        require(isinstance(digest,str) and len(digest)==64 and all(c in '0123456789abcdef' for c in digest),'INVALID_CAPTURED_SHA256')
    require(isinstance(run['build'].get('artifacts'),list) and all(isinstance(x,dict) for x in run['build']['artifacts']),'INVALID_BUILD_ARTIFACTS')
    require(isinstance(run['build'].get('tools'),list) and all(isinstance(x,dict) for x in run['build']['tools']),'INVALID_BUILD_TOOLS')
    require(all(isinstance(x,str) for x in execution['actualTests']),'INVALID_ACTUAL_TEST_ID')
    test=data['test']['className']+'#'+data['test']['name']
    doc,_=read(bundle,run['runId'],test_id=test,test_sha=data['fragment']['sourceHash'],snapshot=data['index']['snapshot'])
    for key,value in dict(language='JAVA',provenance='LIVE',scope='SINGLE_TEST',status='AVAILABLE',outcome='PASSED').items():
        require(doc[key]==value,'UNTRUSTED_'+key.upper())
    require(run['schema']=='jtcc-coverage-run-v1','RUN_SCHEMA')
    require(run['taskId']==data['fragment']['fragmentId'] and run['test']['id']==test,'DYNAMIC_TASK_MISMATCH')
    require(all(run[k]==doc[k] for k in ('runId','language','provenance','scope','snapshot')),'RUN_EVIDENCE_CONFLICT')
    require(run['snapshot']==data['index']['snapshot'],'STALE_STATIC_SNAPSHOT')
    def captured(record):
        object_(record,'CAPTURED_INPUT')
        digest=record.get('sha256')
        require(isinstance(digest,str) and len(digest)==64 and all(c in '0123456789abcdef' for c in digest),'INVALID_CAPTURED_SHA256')
        raw=safe(bundle,'lookup/inputs/'+record['sha256']).read_bytes()
        require(sha(raw)==record['sha256'],'IDENTITY_INPUT_HASH')
        return raw
    require(sha(captured(run['test']['source']))==data['fragment']['sourceHash'],'TEST_SOURCE_MISMATCH')
    e=run['execution']
    require(e.get('format')=='JUNIT_XML','UNSUPPORTED_JAVA_IDENTITY_FORMAT')
    for record in e['identityReports']:
        raw=captured(record)
        require(b'<!ENTITY' not in raw.upper(),'XML_ENTITY_NOT_SUPPORTED')
        cases=ET.fromstring(raw).findall('.//testcase')
        require(all(isinstance(x.get('classname'),str) and isinstance(x.get('name'),str) for x in cases),'INVALID_JUNIT_TEST_IDENTITY')
    execution_identity(bundle,e,captured)
    require(e['actualTests']==[test] and e['requestedTest']==test and e['isolated'] and
            e['executed']==e['discovered']==1 and e['skipped']==e['failed']==e['exitCode']==0,'NOT_ONE_PASSED_TEST')
    # Parameterized names cannot be collapsed to an apparently unique method.
    for r in e['identityReports']:
        cases=ET.fromstring(captured(r)).findall('.//testcase')
        require(all(t.get('name')==data['test']['name'] for t in cases),'AMBIGUOUS_JUNIT_NAME')
    require(run['collection']['clean'] and run['collection']['status']=='SUCCESS' and run['collection']['exitCode']==0,'UNCLEAN_COLLECTION')
    require(run['build']['id']==build_identity(run)==doc['buildId'],'BUILD_ID_MISMATCH')
    require(bool(run['build']['artifacts']) and bool(run['build']['compiler']['version']) and bool(run['build'].get('tools')),'BUILD_IDENTITY_INCOMPLETE')
    require(run['build']['testInput']['sha256']==run['test']['source']['sha256'],'COMPILED_TEST_INPUT_MISMATCH')
    require(bool(run['businessSources']),'NO_BUSINESS_SOURCES')
    require(set(run['businessSources'])==set(run['buildSources']),'BUILD_SOURCE_LIST_MISMATCH')
    for file,digest in run['businessSources'].items():
        require(sha(safe(project,file).read_bytes())==digest==run['buildSources'][file]['sha256'],'BUSINESS_SOURCE_MISMATCH:'+file)
        static=safe(Path(data['_java'])/'lookup/source',file)
        if static.exists():require(sha(static.read_bytes())==digest,'STATIC_BUSINESS_MISMATCH')
    require(set(run['sourceMap'].values())<=set(run['businessSources']),'SOURCE_MAP_OUTSIDE_BUILD')
    reports=[]
    for i,r in enumerate(run['reports']):
        candidates=list((bundle/'lookup/reports').glob(str(i)+'.*'))
        require(len(candidates)==1,'REPORT_MISSING')
        raw=candidates[0].read_bytes()
        require(sha(raw)==r['sha256'] and r['buildId']==run['build']['id'] and r.get('version'),'REPORT_IDENTITY_MISMATCH')
        reports.append((r,raw))
    xml=[raw for r,raw in reports if r['tool']=='jacoco'];require(len(xml)==1,'UNIQUE_PRIMARY_REPORT_REQUIRED')
    normalized=parse(xml[0],run['sourceMap'])
    details=object_(load(bundle/'lookup/details.json'),'DETAILS')
    object_(details.get('normalized'),'NORMALIZED')
    require(details['taskId']==run['taskId'],'DETAILS_TASK_MISMATCH')
    # JSON line-number keys are strings, parser keys are integers.
    require(normalized['methods']==details['normalized']['methods'],'NORMALIZED_REPORT_MISMATCH')
    classes=class_ids(reports)
    hits={k.split('#')[0].replace('/','.')+'#'+k.split('#')[1]:v
          for k,v in normalized['methods'].items() if v['hit']=='HIT'}
    require(all(k.split('#')[0].replace('.','/') in classes for k in hits),'COVERED_CLASS_WITHOUT_EXEC_ID')
    return run,hits
