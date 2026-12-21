"""Opt-in external compiler/test collector. Static extractors never call this module."""
import argparse
import json
import re
import shutil
import subprocess
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from coverage_adapter.common import load, save, sha, require, key
from coverage_adapter.static import catalog
from coverage_adapter.consumer import ingest
from coverage_adapter.run_manifest import build_identity


def collect(config, output, enabled=False):
    # Disabled means no config reads, tool discovery or directory creation.
    if not enabled:return dict(status='DISABLED', releaseGate=False)
    c=load(config);out=Path(output).resolve()
    require(not out.exists() and str(out).isascii(), 'NEW_ASCII_COLLECTION_DIRECTORY_REQUIRED')
    out.mkdir(parents=True);(out/'logs').mkdir();build=out/'build';build.mkdir();commands=[]
    language=c['language'];static=catalog(c['static'],language,c['taskId'])
    tools=c['tools'];business=Path(c['businessRoot']).resolve();prefix=c['businessPrefix']
    source=build/'src';shutil.copytree(business,source)
    suffix='.java' if language=='JAVA' else '.cj'
    files={prefix+'/'+p.relative_to(source).as_posix():p for p in sorted(source.rglob('*'+suffix))}
    require(bool(files), 'NO_BUSINESS_INPUTS')
    business_hashes={name:sha(p.read_bytes()) for name,p in files.items()}
    for name,raw in static['sources'].items():
        require(name not in business_hashes or business_hashes[name]==sha(raw), 'COLLECTION_STATIC_SOURCE_MISMATCH','MISMATCH')
    test=build/('test/CurrentTest'+suffix);test.parent.mkdir();shutil.copy2(c['testSource'],test)
    def record(p):return dict(path=p.relative_to(out).as_posix(),sha256=sha(p.read_bytes()))
    def run(label,args,cwd=build,allow_failure=False):
        start=time.monotonic();q=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,timeout=c.get('timeout',180))
        log=out/'logs'/(label+'.log');log.parent.mkdir(exist_ok=True);log.write_bytes(q.stdout+q.stderr)
        commands.append(dict(label=label,argv=list(map(str,args)),cwd=str(cwd),exitCode=q.returncode,seconds=round(time.monotonic()-start,4),log=record(log)))
        save(out/'commands.json',commands)
        if not allow_failure:require(q.returncode==0, 'COMMAND_FAILED:'+label)
        return q,log
    m=dict(schema='jtcc-coverage-run-v1',runId=c['runId'],language=language,provenance='LIVE',scope='SINGLE_TEST',
           taskId=c['taskId'],snapshot=static['snapshot'],test=dict(id=c['testId'],source=record(test)),
           businessSources=business_hashes,buildSources={name:record(p) for name,p in files.items()},sourceMap={},
           build=dict(id=None,compiler={},arguments=[],artifacts=[],tools=[],originalRoot=str(build)),
           execution=dict(requestedTest=c['testId'],actualTests=[],discovered=0,executed=0,skipped=0,failed=0,
                          exitCode=0,isolated=True,log=dict(path='logs/not-run.log',sha256=sha(b''))),
           collection=dict(status='FAILED',clean=True,exitCode=2),reports=[])
    save(out/'run.json',m)
    try:
        if language=='JAVA':
            java=Path(tools['javaHome'])/'bin/java.exe';javac=Path(tools['javaHome'])/'bin/javac.exe'
            q,_=run('compiler-version',[javac,'-version']);version=(q.stdout+q.stderr).decode().strip()
            m['build']['compiler']=dict(version=version,sha256=sha(javac.read_bytes()))
            # Keep the original public test class file name.
            target=test.with_name(Path(c['testSource']).name);test.rename(target);test=target;m['test']['source']=record(test)
            m['build']['testInput']=record(test)
            main=build/'classes-main';tests=build/'classes-test';main.mkdir();tests.mkdir()
            argfile=build/'main-sources.args';argfile.write_text('\n'.join('"'+p.as_posix()+'"' for p in files.values()),encoding='utf-8')
            run('compile-main',[javac,'-g','-encoding','UTF-8','-d',main,'@'+str(argfile)])
            run('compile-test',[javac,'-g','-encoding','UTF-8','-cp',str(main)+';'+tools['junitJar'],'-d',tests,test])
            for name in ('junitJar','agentJar','cliJar'):
                p=Path(tools[name]);declared=tools.get('jacocoVersion') if name!='junitJar' else tools.get('junitVersion')
                if name!='junitJar':
                    with zipfile.ZipFile(p) as jar:
                        actual=re.search(r'(?m)^Implementation-Version:\s*(\S+)',jar.read('META-INF/MANIFEST.MF').decode())[1]
                    require(actual==declared,'JACOCO_TOOL_VERSION_MISMATCH','MISMATCH')
                m['build']['tools'].append(dict(tool=name,sha256=sha(p.read_bytes()),version=declared))
            q,log=run('test',[java,'-javaagent:'+tools['agentJar']+'=destfile='+str(build/'jacoco.exec')+',append=false,dumponexit=true',
                             '-jar',tools['junitJar'],'--class-path',str(main)+';'+str(tests),'--select-method',c['testId'],
                             '--disable-ansi-colors','--details','tree','--reports-dir',build/'test-reports'],allow_failure=True)
            actual=[];skipped=failed=discovered=0
            xmlfiles=sorted((build/'test-reports').glob('TEST-*.xml'))
            require(bool(xmlfiles),'NO_JUNIT_EXECUTION_REPORT')
            for p in xmlfiles:
                for t in ET.parse(p).findall('.//testcase'):
                    discovered+=1
                    if t.find('skipped') is not None:skipped+=1;continue
                    actual.append(t.get('classname')+'#'+t.get('name').split('(')[0])
                    failed+=int(t.find('failure') is not None or t.find('error') is not None)
            m['execution'].update(actualTests=actual,discovered=discovered,executed=len(actual),skipped=skipped,failed=failed,exitCode=q.returncode,log=record(log),format='JUNIT_XML',identityReports=[record(p) for p in xmlfiles])
            require((build/'jacoco.exec').stat().st_size>0,'EMPTY_EXEC_DATA')
            run('jacoco-report',[java,'-jar',tools['cliJar'],'report',build/'jacoco.exec','--classfiles',main,'--sourcefiles',source,'--xml',build/'jacoco.xml'])
            _,info=run('jacoco-classinfo',[java,'-jar',tools['cliJar'],'classinfo',main])
            _,execinfo=run('jacoco-execinfo',[java,'-jar',tools['cliJar'],'execinfo',build/'jacoco.exec'])
            version=tools['jacocoVersion']
            for tool,p in [('jacoco',build/'jacoco.xml'),('jacoco-classinfo',info),('jacoco-execinfo',execinfo)]:m['reports'].append(dict(tool=tool,version=version,**record(p)))
            for name in files:
                m['sourceMap'][name[len(prefix)+1:]]=name
            artifacts=sorted(main.rglob('*.class'))+sorted(tests.rglob('*.class'))+[build/'jacoco.exec']
        else:
            cjc=Path(tools['cjc']);q,_=run('compiler-version',[cjc,'-v']);version=(q.stdout+q.stderr).decode().strip()
            m['build']['compiler']=dict(version=version,sha256=sha(cjc.read_bytes()))
            require(tools['sdkVersion'] in version,'SDK_VERSION_MISMATCH','MISMATCH')
            for name in ('cjc','cjcov','llvmCov'):
                if tools.get(name):m['build']['tools'].append(dict(tool=name,sha256=sha(Path(tools[name]).read_bytes()),version=tools['sdkVersion']))
            target=source/'current_test.cj';require(not target.exists(),'TEST_SOURCE_COLLISION');shutil.copy2(test,target)
            m['build']['testInput']=record(target)
            run('compile',[cjc,'--test','--coverage','-p',source,'-o',build/'test.exe','--diagnostic-format','noColor'])
            require(not list(build.rglob('*.gcda')),'STALE_GCDA','MISMATCH')
            q,log=run('test',[build/'test.exe'],allow_failure=True)
            text=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',(q.stdout+q.stderr).decode('utf-8'))
            owners=re.findall(r'TCS:\s*(\w+)',text);cases=re.findall(r'(?:PASSED|FAILED)\s*\]\s*CASE:\s*(\w+)',text)
            counts={k:int(v) for k,v in re.findall(r'(TOTAL|PASSED|SKIPPED|ERROR|FAILED):\s*(\d+)',text)}
            require(len(owners)==1 and len(cases)==counts.get('TOTAL',0)-counts.get('SKIPPED',0),'CANGJIE_EXECUTION_AMBIGUOUS')
            m['execution'].update(actualTests=[owners[0]+'.'+n for n in cases],discovered=counts['TOTAL'],executed=len(cases),
                                  skipped=counts['SKIPPED'],failed=counts['FAILED']+counts['ERROR'],exitCode=q.returncode,log=record(log),format='CANGJIE_LOG')
            run('cjcov',[tools['cjcov'],'--json','--xml','--root',build,'--source',source,'--output',build/'report'])
            m['reports'].append(dict(tool='cjcov',version=tools['sdkVersion'],**record(build/'report/coverage.json')))
            for name,p in files.items():m['sourceMap']['src/'+p.relative_to(source).as_posix()]=name;m['sourceMap'][key(p)]=name
            notes=sorted(build.rglob('*.gcno'));data=sorted(build.rglob('*.gcda'))
            require(notes and data and {p.with_suffix('') for p in data} <= {p.with_suffix('') for p in notes},'GCNO_GCDA_BUILD_MISMATCH','MISMATCH')
            if tools.get('llvmCov'):
                # The SDK flat-package profile is validated explicitly; do not merge build units.
                require(len(notes)==1,'MULTI_UNIT_NATIVE_COLLECTION_UNSUPPORTED')
                gcov=build/'native';gcov.mkdir();run('llvm-gcov',[tools['llvmCov'],'gcov','-b','-c','-f',notes[0]],gcov)
                for p in sorted(gcov.glob('*.gcov')):
                    header=re.search(r'(?m)^\s*-:\s*0:Source:(.*)$',p.read_text(encoding='utf-8'))
                    if header and key(header[1].strip()) in m['sourceMap']:
                        m['reports'].append(dict(tool='llvm-gcov',version=tools['sdkVersion'],unit=notes[0].relative_to(build).as_posix(),**record(p)))
            artifacts=[build/'test.exe']+notes+data
        m['build']['arguments']=[r['argv'] for r in commands if r['label'].startswith('compile') and r['label']!='compiler-version']
        m['build']['artifacts']=[record(p) for p in artifacts]
        m['build']['id']=build_identity(m)
        for report in m['reports']:report['buildId']=m['build']['id']
        m['collection']=dict(status='SUCCESS',clean=True,exitCode=0)
    except Exception as exc:
        m['collection'].update(reason=str(exc))
        (out/'logs/not-run.log').write_bytes(b'')
    save(out/'run.json',m)
    evidence=ingest(out/'run.json',c['static'],out/'evidence')
    return dict(status=evidence['status'],runId=c['runId'],evidence=str(out/'evidence'),collection=m['collection'],releaseGate=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);p.add_argument('--enabled',action='store_true');a=p.parse_args()
    try:
        result=collect(a.config,a.output,a.enabled);print(json.dumps(result));return 0 if result['status'] in ('DISABLED','AVAILABLE','PARTIAL') else 2
    except Exception as exc:print(json.dumps(dict(status='UNAVAILABLE',reason=str(exc),releaseGate=False)));return 2


if __name__=='__main__':raise SystemExit(main())
