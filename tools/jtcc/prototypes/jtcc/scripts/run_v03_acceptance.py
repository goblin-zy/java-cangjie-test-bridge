"""Controlled JUnit discovery + native SQL + multi-file handoff evidence."""
from pathlib import Path
import json
import os
import subprocess
import sys
import jtcc as core
import jtcc_v03 as v3
from junit_discovery import discover
from semantic_index import SemanticIndex
from state_store import StateStore
from validate_target import validate_target


def run(output):
    out=Path(output).resolve()
    if out.exists():raise ValueError('OUTPUT_EXISTS')
    source=out/'input'
    fixtures={
      'src/main/java/p/App.java':'package p; public class App { public int add(int a,int b){return a+b;} }',
      'src/test/java/p/AppTest.java':'''package p;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Nested;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;
@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.METHOD) @Test @interface Fast {}
class Base { int value; @BeforeEach void setup(){value=5;} }
class AppTest extends Base {
 @Fast void composed(){assert value==5;}
 @Test void plain(){int x=0; if(value>0){x=1;}else{x=2;} assert x>0;}
 @Nested class NestedCases { @Test void nested(){assert value==5;} }
}
''',
      'src/test/java/p/OtherTest.java':'package p; import org.junit.jupiter.api.Test; class OtherTest { @Test void separate(){assert new App().add(2,3)==5;} }'
    }
    for name,text in fixtures.items():core.md(source/name,text)
    jars=sorted((core.HOME.parent/'real-project-http-validation/deps').glob('*.jar'))
    if not jars:raise ValueError('REAL_JUNIT_JARS_UNAVAILABLE')
    analysis=v3.analyze(source,out/'snapshot',classpath=[str(p) for p in jars],compiler_check=True)
    generated=v3.generate(out/'snapshot')
    classes=out/'classes';classes.mkdir()
    command=['javac','-encoding','UTF-8','-proc:none','--release','17','-cp',os.pathsep.join(str(p) for p in jars),'-d',str(classes),*(str(p) for p in source.rglob('*.java'))]
    build=subprocess.run(command,capture_output=True,timeout=120)
    (out/'junit-compile.stderr.log').write_bytes(build.stderr)
    if build.returncode:raise ValueError('JUNIT_FIXTURE_COMPILE_FAILED')
    discovery=discover(classes,jars,out/'discovery.json')
    index=SemanticIndex(out/'snapshot')
    try:
        static=index.db.execute('SELECT count(*) FROM tests').fetchone()[0]
        fragments=core.read(out/'snapshot/index/fragments.json')
        files=sorted({f['fileId'] for f in fragments})
        context_facts=[json.loads(r[0]) for r in index.db.execute("SELECT payload FROM facts WHERE kind='TEST_CONTRACT'")]
        index.check()
    finally:index.close()
    state=StateStore(out/'snapshot',analysis['sourceSnapshotId'])
    try:
        for file in files:
            task=v3.skeleton(out/'snapshot',file,out/'skeleton-handoffs'/file)
            response={'snapshot':task['snapshot'],'targetCode':'// Protocol fixture only, not translated Cangjie.\n'+'\n'.join('/* FRAGMENT_BEGIN:S'+str(i)+' */' for i,_ in enumerate(task['fragmentIds'])),
                      'slots':[{'fragmentId':fid,'slotId':'S'+str(i),'targetSignature':'UNVALIDATED_PROTOCOL_FIXTURE'} for i,fid in enumerate(task['fragmentIds'])],'mappings':[],'unresolved':['actual target SDK/API mapping is absent']}
            core.write(out/'protocol-responses'/(file+'.json'),response)
            state.accept_skeleton(task,response,task['expectedRevision'])
        stored=state.db.execute('SELECT count(*) FROM skeletons').fetchone()[0]
    finally:state.close()
    fragment=fragments[0]['id']
    normal=v3.handoff(out/'snapshot',fragment,out/'handoff',budget=20000)
    overflow=v3.handoff(out/'snapshot',fragment,out/'overflow',budget=1)
    response={'fragmentId':fragment,'mappingVersion':normal['mappingVersion'],'status':'PARTIAL','targetCode':'// Actual target mapping not established.','usedMappings':[],'unresolved':['target mapping absent'],'preservedSourceRef':fragments[0]['descriptor']}
    core.write(out/'partial-fragment-response.json',response)
    state=StateStore(out/'snapshot',analysis['sourceSnapshotId'])
    try:accepted=state.accept_fragment(normal,response,normal['targetRevision'])
    finally:state.close()
    core.md(out/'protocol-target.cj','// protocol fixture; no target translation claimed\n')
    validation=validate_target(out/'snapshot',out/'protocol-target.cj','ast')
    result={'schemaVersion':'0.3','analysis':analysis,'generated':generated,'staticTestDeclarations':static,'junitDiscoveredTests':sum(r['isTest'] for r in discovery['records']),
            'runtimeTestInstances':'NOT_ESTABLISHED','contractsWithFixture':sum(bool(f['fixtures']) for f in context_facts),'acceptedSkeletonFiles':stored,
            'handoff':normal,'overflow':overflow,'acceptedPartialFragment':accepted,'targetValidation':validation,'realTranslationValidated':False,'sourceUnchanged':core.load_project(source)['source_hashes']==core.read(out/'snapshot/project.json')['sourceHashes']}
    core.write(out/'acceptance.json',result)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    if static!=result['junitDiscoveredTests']:raise ValueError('STATIC_DISCOVERY_MISMATCH')


if __name__=='__main__':run(sys.argv[1])
