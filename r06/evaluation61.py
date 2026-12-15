"""R06.1 fixed-index CLI acceptance. No input business tests or model execution."""
import argparse,json,os,subprocess,sys,time,zipfile
from pathlib import Path
from r06.context import REPO,load,save,hash_bytes

DATA=Path(os.environ.get('R061_DATA','D:/JTCC_experiment_artifacts/jtcc-r061-20261215'))
FROZEN=Path('D:/JTCC_experiment_artifacts/jtcc-r06-20261215-final')
R06=Path('D:/JTCC_experiment_artifacts/jtcc-r06-20261215/release-frozen')
CASES=['diff-utils','jmustache','levenshtein']

def run(label,args,cwd=REPO):
    logs=DATA/'commands';logs.mkdir(parents=True,exist_ok=True);started=time.perf_counter()
    with (logs/(label+'.stdout.log')).open('wb') as stdout,(logs/(label+'.stderr.log')).open('wb') as stderr:
        try:code=subprocess.run(list(map(str,args)),cwd=cwd,stdout=stdout,stderr=stderr,timeout=1800).returncode
        except subprocess.TimeoutExpired:code=None
    result={'command':list(map(str,args)),'cwd':str(cwd),'exitCode':code,'seconds':round(time.perf_counter()-started,4),'status':'PASS' if code==0 else 'BLOCKED'}
    save(logs/(label+'.json'),result);print(json.dumps({'step':label,**result}),flush=True);return result

def case_run(case,version,reuse_facts=False):
    config=load(FROZEN/'real'/f'{case}.input.json');index=FROZEN/'examples'/f'{case}.work/compiler';out=DATA/version/case
    old=load(R06/case/'context-index.json')
    argv=[sys.executable,'-m','r06','generate','--index',str(index),'--output',str(out),'--format','r06.1']
    if reuse_facts:argv=[sys.executable,'-m','r06.export61','--index',str(index),'--output',str(out),'--facts-bundle',str(R06/case)]
    for path in config['files']:argv+=['--file',path]
    if case=='levenshtein':argv+=['--external','D:/JTCC_experiment_artifacts/jtcc-r05-20261212/commons-proof-real/work/02-java-skeleton/members.json']
    result={'case':case,'scope':config['files'],'index':str(index),'proof':'NO_SOURCE_LINK_PROOF','status':'BLOCKED','steps':{}}
    result['steps']['generate']=run(version+'-'+case+'-generate',argv)
    if result['steps']['generate']['exitCode']==0:
        idx=load(out/'context-index.json');assert idx['snapshot']==old['snapshot']
        assert {t['fragmentId'] for t in idx['fragments']}=={t['fragmentId'] for t in old['fragments']}
        result['steps']['verify']=run(version+'-'+case+'-verify',[sys.executable,'-m','r06','verify','--index',str(index),'--output',str(out)])
        # This query uses only the exported package, not the frozen index.
        fragment=next((t for t in idx['fragments'] if idx['resources'][t['lookup']['contract']]['testIds']),idx['fragments'][0]);rid=fragment['lookup']['contract']
        result['steps']['contract-query']=run(version+'-'+case+'-contract-query',[sys.executable,'-m','r06','query','--output',str(out),'--resource',rid,'--fragment',fragment['fragmentId'],'--max-bytes','64000000'])
        evidence=next(((rid,r) for rid,r in idx['resources'].items() if r['kind']=='evidence' and fragment['fragmentId'] in r['fragmentIds']),None)
        doc=load(out/idx['resources'][fragment['lookup']['contract']]['path'])
        example_test=next((t for t in doc['contract']['tests'] if t['symbolId']==fragment['ownerSymbolId'] and t['assertions']),None)
        if example_test:
            identity=example_test['assertions'][0]['sourceAnchorRef']
            evidence=next(((rid,r) for rid,r in idx['resources'].items() if r['kind']=='evidence' and r.get('identity')==identity and fragment['fragmentId'] in r['fragmentIds']),evidence)
        if evidence:
            rid,r=evidence
            result['steps']['evidence-query']=run(version+'-'+case+'-evidence-query',[sys.executable,'-m','r06','query','--output',str(out),'--resource',r['identity'],'--kind','evidence','--fragment',r['fragmentIds'][0]])
        else:result['evidenceQueryBoundary']='No evidence facts in the frozen contract; unresolved source/discovery records retained.'
        for kind in ['event','value','origin','business']:
            resource=next(((rid,r) for rid,r in idx['resources'].items() if r['kind']==kind and fragment['fragmentId'] in r['fragmentIds']),None)
            if resource:
                rid,r=resource
                result['steps'][kind+'-query']=run(version+'-'+case+'-'+kind+'-query',[sys.executable,'-m','r06','query','--output',str(out),'--resource',r['identity'],'--kind',kind,'--fragment',fragment['fragmentId']])
        result['steps']['package']=run(version+'-'+case+'-package',[sys.executable,'-m','r06','package','--index',str(index),'--output',str(out),'--archive',str(out.with_suffix('.zip'))])
        if all(r['status']=='PASS' for r in result['steps'].values()):
            with zipfile.ZipFile(out.with_suffix('.zip')) as z:
                assert z.testzip() is None
                for rel,h in load(out/'manifest.json')['artifacts'].items():assert hash_bytes(z.read(rel))==h
            result['status']='PASS';result['fragments']=len(idx['fragments']);result['withGaps']=sum(t['status']=='WITH_GAPS' for t in idx['fragments'])
            result['snapshot']=idx['snapshot'];result['consumerCodeHash']=idx['consumerCodeHash'];result['archiveSha256']=hash_bytes(out.with_suffix('.zip').read_bytes())
    save(DATA/version/(case+'.acceptance.json'),result)
    return result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--version',default='candidate');parser.add_argument('--case',choices=CASES);parser.add_argument('--reuse-facts',action='store_true');args=parser.parse_args()
    env=dict(os.environ,JAVA_HOME='C:/Program Files/Java/jdk-17',PYTHONUTF8='1',PYTHONIOENCODING='utf-8');env['PATH']=env['JAVA_HOME']+'/bin;'+env['PATH'];os.environ.update(env)
    results=[]
    for case in ([args.case] if args.case else CASES):
        results.append(case_run(case,args.version,args.reuse_facts));save(DATA/args.version/'acceptance.json',results)
if __name__=='__main__':main()
