"""Fixed-scope cost/coverage accounting, including all mandatory responses."""
import argparse,csv,json,time
from collections import Counter
from pathlib import Path
from r06.context import load,save,core,query,hash_bytes
from r06.evaluation61 import DATA,R06,CASES
from source_text import SourceText

def encoded(response):return json.dumps(response,ensure_ascii=False,indent=2)
def section(text,start,end):return text.split(start,1)[1].split(end,1)[0]

def measure(version='candidate-v1'):
    rows=[];coverage=[];totals=[]
    r05totals=load('D:/JTCC_experiment_artifacts/jtcc-r06-20261215/material-cost-summary.json')['totals']
    for case in CASES:
        out=DATA/version/case;idx=load(out/'context-index.json');oldroot=R06/case;oldidx=load(oldroot/'context-index.json')
        accepted=load(DATA/version/(case+'.acceptance.json'))
        if accepted['status']!='PASS':raise ValueError('REAL_ACCEPTANCE_REQUIRED:'+case)
        assert idx['snapshot']==oldidx['snapshot'] and {t['fragmentId'] for t in idx['fragments']}=={t['fragmentId'] for t in oldidx['fragments']}
        oldtasks={t['fragmentId']:t for t in oldidx['fragments']};doc_checks={};modes=Counter()
        for t in idx['fragments']:
            fid=t['fragmentId'];ot=oldtasks[fid];old=load(oldroot/ot['analysis']);d=load(out/t['analysis']);path=idx['resources'][t['lookup']['contract']]['path']
            if path not in doc_checks:
                doc=load(out/path);previous=load(next((oldroot/'lookup/analysis').glob(hash_bytes(t['sourcePath'].encode())[:20]+'.complete.json')))
                assert all(doc[k]==v for k,v in previous.items());doc_checks[path]=True
            assert {i['symbolId'] for i in old['items']}=={i['symbolId'] for i in d['items']}
            assert old['source']==query(out,d['sourceResource'],fragment=fid)['content']
            common={'case':case,'fragmentId':fid,'sourcePath':t['sourcePath'],'snapshot':idx['snapshot'],'proof':'NO_SOURCE_LINK_PROOF','tokenizer':'cl100k_base/tiktoken0.12.0',
                    'sourceTokens':core.tokens(old['source']),'sourceBytes':len(old['source'].encode()),'candidateCount':len(old['items']),'sameCandidateCoverage':True,'sameD2D5Facts':True,'modelTokens':'NOT_RUN','translationAccuracy':'NOT_RUN'}
            for name,root,task,detail in [('R06',oldroot,ot,old),('R06.1',out,t,d)]:
                text=(root/task['primary']).read_bytes().decode()
                if name=='R06':
                    support=section(text,'## Required source context','## Additional semantics');semantic=section(text,'## Additional semantics','## Available context')
                    source_support=[i['source'] for i in old['items']];required_ids=task['reading']['requiredQueries']
                else:
                    support=section(text,'## Required source context','## Additional semantics');semantic=section(text,'## Additional semantics','## Gaps and lookup')
                    by_sid={i['symbolId']:i for i in old['items']};source_support=[]
                    for decision in detail['selection']:
                        modes[decision['mode']]+=1
                        if decision['mode']=='FULL':source_support.append(by_sid[decision['symbolId']]['source'])
                        elif decision['mode']=='EXCERPT':source_support.append(decision['proof']['source'])
                    required_ids=task['reading']['requiredQueries']
                    for owner in detail.get('ownerDeclarations',{}).values():
                        if not any(by_sid[c['symbolId']]['sourcePath']==owner['sourcePath'] and by_sid[c['symbolId']]['signature'].split('#',1)[0]==owner['owner'] and c['mode']!='OPTIONAL' for c in detail['selection']):continue
                        resource=next(r for r in idx['resources'].values() if r['kind']=='source_member' and r['path']=='lookup/source/'+owner['sourcePath'])
                        view=SourceText.decode((root/resource['path']).read_bytes(),override=resource['encoding'])
                        source_support.append(view.slice_text(owner['span']['start'],owner['span']['end']))
                source_support.append(detail['contextHeader'])
                first=core.tokens(text);start=time.perf_counter()
                mandatory=[query(root,r,fragment=fid,max_bytes=64000000) for r in required_ids]
                mt=sum(core.tokens(encoded(r)) for r in mandatory);source_rid='F'+task['fileId']
                response=query(root,source_rid,fragment=fid,max_bytes=64000000);query_seconds=time.perf_counter()-start
                # Scenario 1 is identical source content. Scenario 2 counts the actual API envelope as well.
                source_query=core.tokens(response['content']);response_query=core.tokens(encoded(response))
                rows.append({**common,'version':name,'supportSourceTokens':sum(core.tokens(s) for s in source_support),'supportSectionTokens':core.tokens(support),'additionalSemanticsTokens':core.tokens(semantic),
                    'firstLayerTokens':first,'requiredQueryTokens':mt,'cumulativeTokens':first+mt,'simulatedSourceContentCumulativeTokens':first+mt+source_query,
                    'simulatedActualResponseCumulativeTokens':first+mt+response_query,'requiredQueries':len(required_ids),'querySeconds':round(query_seconds,7),
                    'unavailableKinds':len(task['reading']['unavailable']),'sourceGapOccurrences':len(old['gaps']) if name=='R06' else len(d['sourceGaps']),
                    'unrelatedSource':'NOT_FULLY_MANUALLY_SCORED','cachePolicy':'NO_CROSS_TASK_CACHE'})
        coverage.append({'case':case,'status':'PASS','snapshot':idx['snapshot'],'fragments':len(idx['fragments']),'sameCandidates':True,'sameCanonicalD2D5':True,'selectionCounts':dict(modes),
            'archiveBytes':out.with_suffix('.zip').stat().st_size,'uncompressedBytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file()),'commands':accepted['steps']})
        for name in ['R06','R06.1']:
            subset=[r for r in rows if r['case']==case and r['version']==name]
            totals.append({'case':case,'version':name,'fragments':len(subset),**{key:sum(r[key] for r in subset) for key in ['sourceTokens','supportSourceTokens','additionalSemanticsTokens','firstLayerTokens','requiredQueryTokens','cumulativeTokens','simulatedSourceContentCumulativeTokens','simulatedActualResponseCumulativeTokens']}})
    dest=DATA/version/'cost.csv'
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    result={'status':'PASS_MEASUREMENT','rows':len(rows),'coverage':coverage,'totals':totals,'r05Reference':r05totals,
        'notes':['R05 reference retains the earlier differing scope of presented material; no causal compression-only claim.',
                 'R06 and R06.1 retain identical candidate identities and canonical D2-D5 facts; first-layer selection/presentation differs.',
                 'Every required response is included; optional simulated query reads the complete current test source once per fragment.',
                 'Support source includes current declaration context and extra owner class headers, as well as selected member bodies/excerpts. Component sums need not equal whole tokens because of headings, boundaries and tokenizer merges.',
                 'Unresolved runtime knowledge is not made known by querying; no model or business tests executed.']}
    save(DATA/version/'cost-summary.json',result);print(json.dumps(totals,indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--version',default='candidate-v1');measure(parser.parse_args().version)
