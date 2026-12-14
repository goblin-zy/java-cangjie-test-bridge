"""Measure local text costs only; never infer model quality or model token billing."""
import csv,json,os,time
from pathlib import Path
from r06.context import core,load,query,save,hash_bytes
from r06.evaluation import DATA,CASES

def measure():
    rows=[]
    for case in CASES:
        out=DATA/os.environ.get('R06_RELEASE_DIR','release-frozen')/case
        index=load(out/'context-index.json');accept=load(out.parent/f'{case}.acceptance.json')
        legacy=DATA/'comparison'/case;old=load(legacy/'delivery-index.json');oldtime=load(legacy.parent/f'{case}.json')
        assert index['snapshot']==old['sourceSnapshotId'] and accept['proof']==oldtime['proof']=='NO_SOURCE_LINK_PROOF'
        oldtasks={fid:(legacy/f['bundlePath'],task) for f in old['files'] for fid,task in f['fragmentTasks'].items()}
        oldmodels={}
        for f in old['files']:
            bundle=legacy/f['bundlePath'];model=load(bundle/'expanded/projection-map.json')
            oldmodels.update({u['id']:u for u in model['partition']['units']})
        for task in index['fragments']:
            fid=task['fragmentId'];bundle,oldtask=oldtasks[fid];detail=load(out/task['analysis'])
            assert oldmodels[fid]['span']==task['span']
            source=detail['source'];original=(out/('lookup/source/'+task['sourcePath'])).read_bytes()
            common={'case':case,'fragment_id':fid,'source_path':task['sourcePath'],'snapshot':index['snapshot'],'proof':'NO_SOURCE_LINK_PROOF',
                'original_test_bytes':len(original),'fragment_source_bytes':len(source.encode('utf-8')),'tokenizer':'cl100k_base/tiktoken0.12.0',
                'model_translation_accuracy':'NOT_RUN','model_actual_tokens':'NOT_RUN','cross_task_cache':'NONE','coverage_definition':'bounded static declared source coverage, not behavioral closure'}
            required=oldtask['required'];default=[p for p in required if p.endswith('/source.java') or p.endswith(fid+'.delta.md')]
            if not default:default=required[:]
            extra=[p for p in required if p not in default]
            texts=[(bundle/p).read_bytes().decode('utf-8') for p in default]
            more=[(bundle/p).read_bytes().decode('utf-8') for p in extra]
            base_tokens=sum(core.tokens(t) for t in texts);mandatory_tokens=sum(core.tokens(t) for t in more)
            t=time.perf_counter();simulated=(bundle/'expanded/source.java').read_bytes().decode('utf-8');old_query=time.perf_counter()-t
            rows.append({**common,'version':'R05','support_source_bytes':'NOT_SEPARATELY_REPORTED','additional_semantics_bytes':'NOT_SEPARATELY_REPORTED',
                'default_bytes':sum(len(t.encode()) for t in texts),'default_tokens':base_tokens,'required_query_bytes':sum(len(t.encode()) for t in more),'required_query_tokens':mandatory_tokens,
                'default_plus_required_tokens':base_tokens+mandatory_tokens,'simulated_query_cumulative_tokens':base_tokens+mandatory_tokens+core.tokens(simulated),
                'generation_seconds':oldtime['seconds'],'query_seconds':round(old_query,7),'verify_seconds':'INCLUDED_IN_GENERATION',
                'static_coverage':'PASS_R05_ORIGINAL_VERIFIER','unresolved_dependencies':'NOT_SAME_METRIC','unrelated_source':'NOT_MANUALLY_SCORED',
                'simulated_query':'complete current test source via file read; no protocol envelope','artifact_code_hash':'UNCHANGED_R05_BASELINE'})
            primary=(out/task['primary']).read_bytes().decode('utf-8');base_tokens=core.tokens(primary)
            t=time.perf_counter();responses=[query(out,r) for r in task['reading']['requiredQueries']];required_seconds=time.perf_counter()-t
            required_texts=[json.dumps(r,ensure_ascii=False,indent=2) for r in responses];mandatory_tokens=sum(core.tokens(s) for s in required_texts)
            fullrid='F'+task['fileId'];t=time.perf_counter();response=query(out,fullrid);query_seconds=time.perf_counter()-t
            simulated=json.dumps(response,ensure_ascii=False,indent=2)
            semantics=primary.split('## Additional semantics\n',1)[1].split('## Available context\n',1)[0]
            rows.append({**common,'version':'R06','support_source_bytes':sum(len(i['source'].encode()) for i in detail['items']),'additional_semantics_bytes':len(semantics.encode()),
                'default_bytes':len(primary.encode()),'default_tokens':base_tokens,'required_query_bytes':sum(len(t.encode()) for t in required_texts),'required_query_tokens':mandatory_tokens,
                'default_plus_required_tokens':base_tokens+mandatory_tokens,'simulated_query_cumulative_tokens':base_tokens+mandatory_tokens+core.tokens(simulated),
                'generation_seconds':accept['generateSeconds'],'verify_seconds':accept['verifySeconds'],'query_seconds':round(query_seconds+required_seconds,7),
                'static_coverage':'PASS_R06_BOUNDED_VERIFIER','unresolved_dependencies':len(detail['gaps']),'unrelated_source':'NOT_MANUALLY_SCORED',
                'simulated_query':'complete current test source via query JSON; includes protocol envelope','artifact_code_hash':index['consumerCodeHash']})
    target=DATA/'material-cost.csv'
    with target.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    totals=[]
    for case in CASES:
        for version in ['R05','R06']:
            group=[r for r in rows if r['case']==case and r['version']==version]
            totals.append({'case':case,'version':version,'fragments':len(group),**{k:sum(r[k] for r in group) for k in ['default_bytes','default_tokens','required_query_bytes','required_query_tokens','default_plus_required_tokens','simulated_query_cumulative_tokens']}})
    save(DATA/'material-cost-summary.json',{'status':'PASS_MEASUREMENT_ONLY','rows':len(rows),'totals':totals,'csvSha256':hash_bytes(target.read_bytes()),
        'caveat':'Identical snapshot, units and no-source-link proof. Semantics coverage differs: R06 adds source context; this is not a controlled compression-only comparison. Generation times are per project repeated in rows, not additive. Shared fixture/constructors are conservative. R05 support bytes not separately measured. Simulated queries include R06 API envelope; no model invocation.'})
    print(json.dumps(totals,ensure_ascii=False,indent=2))
if __name__=='__main__':measure()
