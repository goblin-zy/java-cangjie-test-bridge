"""Reproducible static-only real project runs. No input test/build lifecycle/model."""
import hashlib,json,os,subprocess,sys,time,urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

REPO=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get('R06_DATA','D:/JTCC_experiment_artifacts/jtcc-r06-20261215'))
INPUT=Path('D:/CodexArtifacts/four-projects-20261125/样例材料/01-双语评测项目/projects')
PY=sys.executable
def save(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def command(label,argv,timeout=1800):
    t=time.monotonic();logs=DATA/'real';logs.mkdir(exist_ok=True)
    env=dict(os.environ,JAVA_HOME='C:/Program Files/Java/jdk-17',PYTHONUTF8='1',PYTHONIOENCODING='utf-8');env['PATH']=env['JAVA_HOME']+'/bin;'+env['PATH']
    with (logs/(label+'.stdout.log')).open('wb') as a,(logs/(label+'.stderr.log')).open('wb') as b:
        p=subprocess.run(list(map(str,argv)),cwd=REPO,env=env,stdout=a,stderr=b,timeout=timeout)
    row={'label':label,'command':list(map(str,argv)),'exitCode':p.returncode,'seconds':round(time.monotonic()-t,3),'stdout':str(logs/(label+'.stdout.log')),'stderr':str(logs/(label+'.stderr.log'))}
    save(logs/(label+'.json'),row);print(json.dumps(row),flush=True);return row
def dependency(path,expected=None):
    dest=DATA/'dependencies'/Path(path).name
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen('https://repo.maven.apache.org/maven2/'+path,timeout=60) as response:dest.write_bytes(response.read())
    if expected and sha(dest)!=expected:raise ValueError('PINNED_DEPENDENCY_HASH')
    return dest
def main():
    DATA.mkdir(parents=True,exist_ok=True)
    libs=REPO/'tools/jtcc/prototypes/jtcc/vendor/test-libs'
    junit=dependency('junit/junit/4.13.2/junit-4.13.2.jar','8e495b634469d64fb8acfa3495a065cbacc8a0fff55ce1e31007be4c16dc57d3')
    snake=dependency('org/yaml/snakeyaml/2.7/snakeyaml-2.7.jar')
    commons=json.loads(Path('D:/JTCC_experiment_artifacts/jtcc-d8a-20261211-r01/compiler/project.json').read_bytes())
    cases=[('diff-utils','05-diff-utils',7,['src/test/java/diffutils/DiffTest.java'],[libs/'junit-4.11.jar',libs/'hamcrest-core-1.3.jar'],'Original POM Java 1.5; explicit static analysis adaptation to release7, source/POM unchanged.'),
           ('jmustache','03-jmustache',11,['src/test/java/com/samskivert/mustache/MustacheTest.java','src/test/java/com/samskivert/mustache/SharedTests.java'],[junit,libs/'hamcrest-core-1.3.jar',snake],'Original source.level11; source root, helper and inherited tests retained.'),
           ('levenshtein','07-levenshtein',8,['src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java'],list(commons['dependencyHashes']),'New STATIC_ONLY analysis with recorded ordered project dependencies; no historical proof transplanted.')]
    results=[]
    for label,name,release,files,jars,note in cases:
        out=DATA/'examples'/label
        encoding='ISO-8859-1' if label=='levenshtein' else 'UTF-8'
        argv=[PY,'-m','r06','generate','--project',INPUT/name/'java','--output',out,'--release',release,'--source-encoding',encoding]
        for jar in jars:argv+=['--classpath',jar]
        for file in files:argv+=['--file',file]
        config={'source':str(INPUT/name/'java'),'release':release,'source_encoding':encoding,'files':files,'mode':'STATIC_ONLY','dependencies':[{'path':str(p),'sha256':sha(Path(p))} for p in jars],'note':note}
        save(DATA/'real'/(label+'.input.json'),config)
        row=command(label+'-generate',argv);row['note']=note
        if row['exitCode']==0:
            index=out.with_name(out.name+'.work')/'compiler';catalog=json.loads((out/'context-index.json').read_bytes())
            row['verify']=command(label+'-verify',[PY,'-m','r06','verify','--index',index,'--output',out])
            rid=next(iter(catalog['resources']));row['query']=command(label+'-query',[PY,'-m','r06','query','--output',out,'--resource',rid])
            row['package']=command(label+'-package',[PY,'-m','r06','package','--index',index,'--output',out,'--archive',out.with_suffix('.zip')])
            row['fragments']=len(catalog['fragments']);row['withGaps']=sum(t['status']=='WITH_GAPS' for t in catalog['fragments'])
        results.append(row);save(DATA/'real-results.json',results)
    return results
if __name__=='__main__':main()
