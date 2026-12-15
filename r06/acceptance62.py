"""R06.2 real acceptance: separate fixed-index presentation from recovered evidence."""
import argparse,json,os,sys,sqlite3
from pathlib import Path
from collections import Counter
from r06.context import load,save,core,query
from r06.lookup import query61
from r06 import evaluation61 as base
from r06.reading62 import entries

def binding_report(index):
    db=sqlite3.connect('file:'+str(Path(index)/'index/semantic.db')+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    rows=[dict(r) for r in db.execute('SELECT * FROM merged_bindings')]
    runs=[json.loads(r['payload']) for r in db.execute('SELECT payload FROM compiler_runs')]
    examples={}
    for role in ['METHOD_CALL','FIELD_ACCESS','CONSTRUCTOR_CALL']:
        examples[role]=[json.loads(r['payload']) for r in rows if r['role']==role and r['trusted']][:8]
    result={'denominator':len(rows),'trusted':sum(r['trusted'] for r in rows),'statuses':dict(Counter(r['status'] for r in rows)),
            'compilerStatuses':dict(Counter(json.loads(r['payload']).get('compilerStatus') for r in rows)),
            'runs':runs,'representativeBindings':examples,'status':'PASS' if all(r['status']=='ATTRIBUTED' for r in runs) else 'PARTIAL'}
    db.close();return result

def costs(out):
    idx=load(out/'context-index.json');totals=Counter(mandatoryTokens=0);assertions=0;support=set()
    def query(out,rid,**kwargs):return query61(out,rid,_index=idx,**kwargs)
    for t in idx['fragments']:
        fid=t['fragmentId'];text=(out/t['primary']).read_bytes().decode();d=load(out/t['analysis'])
        totals['sourceTokens']+=core.tokens(query(out,d['sourceResource'],fragment=fid)['content'])
        totals['defaultTokens']+=core.tokens(text)
        totals['semanticsTokens']+=core.tokens(text.split('## Additional semantics',1)[1].split('## Gaps and lookup',1)[0])
        for rid in t['reading']['requiredQueries']:totals['mandatoryTokens']+=core.tokens(json.dumps(query(out,rid,fragment=fid,max_bytes=64000000),ensure_ascii=False,indent=2))
        response=query(out,t['lookup']['sourceFile'],fragment=fid,max_bytes=64000000)
        totals['simulatedResponseTokens']+=core.tokens(json.dumps(response,ensure_ascii=False,indent=2))
        support.update(i['symbolId'] for i in d['items'])
        r=idx['resources'][t['lookup']['contract']];doc=load(out/r['path'])
        assertions+=sum(len(test['assertions']) for test in doc['contract']['tests'] if test['testId'] in r['testIds'])
    totals['defaultPlusMandatoryTokens']=totals['defaultTokens']+totals['mandatoryTokens']
    totals['simulatedCumulativeTokens']=totals['defaultPlusMandatoryTokens']+totals['simulatedResponseTokens']
    return {**dict(totals),'fragments':len(idx['fragments']),'assertions':assertions,'distinctCandidateMembers':len(support),
            'tokenizer':'cl100k_base','scenario':'one full current source file API response per fragment; no cross-task cache; excludes skeleton/control index'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--version',default='release');p.add_argument('--recovered-cache');a=p.parse_args()
    data=Path(a.data);base.DATA=data
    env=dict(os.environ,JAVA_HOME='C:/Program Files/Java/jdk-17',PYTHONUTF8='1',PYTHONIOENCODING='utf-8');env['PATH']=env['JAVA_HOME']+'/bin;'+env['PATH'];os.environ.update(env)
    result={'status':'PARTIAL','presentation':[],'newEvidence':{},'costs':[]}
    for case in base.CASES:
        accepted=base.case_run(case,a.version,True);result['presentation'].append(accepted)
        out=data/a.version/case
        if accepted['status']=='PASS':
            result['costs'] += [{'case':case,'track':'R06.1 baseline',**costs(Path('D:/JTCC_experiment_artifacts/jtcc-r061-20261215/delivery')/case)},
                                {'case':case,'track':'R06.2 same index',**costs(out)}]
            idx=load(out/'context-index.json');task=next((t for t in idx['fragments'] if any(r['kind']=='event' and t['fragmentId'] in r['fragmentIds'] for r in idx['resources'].values())),idx['fragments'][0]);detail=load(out/task['analysis'])
            for label,lookup in entries(idx,task,detail):
                base.run(a.version+'-'+case+'-read-'+str(entries(idx,task,detail).index((label,lookup))),[sys.executable,'-m','r06','read','--output',str(out),'--primary',task['primary'],'--lookup',lookup,'--max-bytes','64000000'])
        save(data/a.version/'acceptance62.json',result)
    config=load(base.FROZEN/'real/jmustache.input.json');index=data/'jmustache-index';out=data/a.version/'jmustache-recovered'
    result['newEvidence']['oldBindings']=binding_report(base.FROZEN/'examples/jmustache.work/compiler')
    result['newEvidence']['newBindings']=binding_report(index)
    args=[sys.executable,'-m','r06','generate','--index',str(index),'--output',str(out)]
    if a.recovered_cache:args=[sys.executable,'-m','r06.export61','--index',str(index),'--output',str(out),'--facts-bundle',a.recovered_cache]
    for file in config['files']:args+=['--file',file]
    result['newEvidence']['generate']=base.run(a.version+'-recovered-generate',args)
    if result['newEvidence']['generate']['status']=='PASS':
        result['newEvidence']['verify']=base.run(a.version+'-recovered-verify',[sys.executable,'-m','r06','verify','--index',str(index),'--output',str(out)])
        result['newEvidence']['package']=base.run(a.version+'-recovered-package',[sys.executable,'-m','r06','package','--index',str(index),'--output',str(out),'--archive',str(out.with_suffix('.zip'))])
        result['costs'].append({'case':'jmustache','track':'R06.2 new index; coverage differs',**costs(out)})
    save(data/a.version/'acceptance62.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
