"""Read-only compiler-summary diagnostics; does not repair or promote bindings."""
import argparse,json,sqlite3
from pathlib import Path
from r06.context import load,save,hash_bytes

def diagnose(index):
    root=Path(index).resolve();db=sqlite3.connect('file:'+str(root/'index/semantic.db').replace('\\','/')+'?mode=ro',uri=True)
    try:
        groups=[{'compilerStatus':r[0],'reason':r[1],'count':r[2]} for r in db.execute("SELECT json_extract(payload,'$.compilerStatus'),json_extract(payload,'$.reason'),count(*) FROM merged_bindings GROUP BY 1,2")]
        diagnostic_count=db.execute('SELECT count(*) FROM compiler_diagnostics').fetchone()[0]
    finally:db.close()
    records=[]
    for path in sorted((root/'compiler').glob('*/evidence.jsonl')):
        with path.open(encoding='utf-8') as f:
            for line in f:
                row=json.loads(line)
                if row.get('entity')=='summary':records.append({'environmentId':path.parent.name,'file':str(path),'sha256':hash_bytes(path.read_bytes()),'summary':row['payload']})
    failures=[r for r in records if r['summary']['status']=='ATTRIBUTION_FAILED']
    return {'status':'BLOCKED' if failures else 'PASS_RECORDED_BACKEND_STATUS','snapshot':load(root/'project.json')['snapshot'],
        'bindingGroups':groups,'compilerDiagnosticRows':diagnostic_count,'compilerSummaries':records,
        'interpretation':'Compiler attribution failure is recorded separately from diagnostic error count. Zero diagnostic rows does not establish successful attribution.',
        'fixedIndexPolicy':'No facts, hashes or trust flags changed. Repairing backend source-file/module adaptation requires a new controlled analysis index.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--index',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    value=diagnose(a.index);save(a.output,value);print(json.dumps({'status':value['status'],'output':a.output},ensure_ascii=False))
