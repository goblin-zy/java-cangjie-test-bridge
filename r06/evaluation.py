"""Static release checks and like-for-like legacy comparison on identical frozen indexes."""
import argparse,json,os,subprocess,sys,time,zipfile
from pathlib import Path
from r06.context import Project,build_semantics,generate,verify,query,load,save,hash_bytes,REPO,SCRIPTS

DATA=Path(os.environ.get('R06_EVIDENCE','D:/JTCC_experiment_artifacts/jtcc-r06-20261215'))
INPUT=Path(os.environ.get('R06_INPUT_RUN','D:/JTCC_experiment_artifacts/jtcc-r06-20261215-final'))
CASES=['diff-utils','jmustache','levenshtein']

def run_legacy(case):
    config=load(INPUT/'real'/f'{case}.input.json');index=INPUT/'examples'/f'{case}.work/compiler'
    out=DATA/'comparison'/case;out.parent.mkdir(parents=True,exist_ok=True)
    argv=[sys.executable,str(SCRIPTS/'publish_agent_context.py'),'--index',str(index),'--output',str(out)]
    for path in config['files']:argv+=['--select-test',path]
    t=time.monotonic()
    with (out.parent/f'{case}.stdout.log').open('wb') as stdout,(out.parent/f'{case}.stderr.log').open('wb') as stderr:
        result=subprocess.run(argv,cwd=REPO,stdout=stdout,stderr=stderr,timeout=1800)
    record={'status':'PASS' if result.returncode==0 else 'BLOCKED','command':argv,'exitCode':result.returncode,'seconds':round(time.monotonic()-t,3),'index':str(index),'proof':'NO_SOURCE_LINK_PROOF','output':str(out)}
    save(out.parent/f'{case}.json',record);print(json.dumps(record),flush=True)

def run_release(case):
    config=load(INPUT/'real'/f'{case}.input.json');index=INPUT/'examples'/f'{case}.work/compiler'
    out=DATA/os.environ.get('R06_RELEASE_DIR','release')/case;out.parent.mkdir(parents=True,exist_ok=True);started=time.monotonic()
    p=Project(index)
    try:
        tasks=p.catalog(config['files']);adapter={'status':'NOT_REQUESTED'};external=None
        if case=='levenshtein':
            source=Path('D:/JTCC_experiment_artifacts/jtcc-r05-20261212/commons-proof-real/work/02-java-skeleton/members.json')
            external=load(source);adapted=p.catalog(config['files'],external)
            assert len(adapted)==len(tasks) and all(t['consumerFragmentId'] for t in adapted)
            adapter={'status':'PASS','input':str(source),'sha256':hash_bytes(source.read_bytes()),'members':len(adapted),'targetOrSkeletonRead':False}
        sem=build_semantics(p,config['files'],out.with_name(case+'.semantics'))
        catalog=generate(p,out,config['files'],external=external,semantics=sem)
        generated=time.monotonic()-started;t=time.monotonic();checked=verify(p,out);verified=time.monotonic()-t
        t=time.monotonic();rid=next(r for r,v in catalog['resources'].items() if v['kind']=='analysis');response=query(out,rid);queried=time.monotonic()-t
        archive=out.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for path in sorted(out.rglob('*')):
                if path.is_file():z.write(path,path.relative_to(out).as_posix())
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            for rel,h in load(out/'manifest.json')['artifacts'].items():assert hash_bytes(z.read(rel))==h
        record={'status':'PASS','case':case,'index':str(index),'sourceSnapshotId':p.snapshot,'input':config,'codeSha256':hash_bytes((REPO/'r06/context.py').read_bytes()),
            'fragmentCount':len(tasks),'withGaps':sum(t['status']=='WITH_GAPS' for t in catalog['fragments']),'adapter':adapter,'verify':checked,
            'generateSeconds':round(generated,3),'verifySeconds':round(verified,3),'querySeconds':round(queried,6),
            'queryResource':rid,'queryResponseBytes':len(json.dumps(response,ensure_ascii=False).encode()),'archive':str(archive),'archiveSha256':hash_bytes(archive.read_bytes()),
            'execution':'STATIC_ONLY_NO_INPUT_TESTS_NO_MODEL','proof':'NO_SOURCE_LINK_PROOF'}
        save(out.parent/f'{case}.query.json',response);save(out.parent/f'{case}.catalog.json',{'tasks':catalog['fragments']});save(out.parent/f'{case}.acceptance.json',record)
        print(json.dumps(record,ensure_ascii=False),flush=True)
    finally:p.close()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['legacy','release']);parser.add_argument('--case',choices=CASES)
    args=parser.parse_args()
    for case in ([args.case] if args.case else CASES):
        try:(run_legacy if args.mode=='legacy' else run_release)(case)
        except Exception as error:
            save(DATA/f'{args.mode}-{case}.failure.json',{'status':'BLOCKED','type':type(error).__name__,'error':str(error)});raise
if __name__=='__main__':main()
