"""Replay canonical audit facts, then independently regenerate parents before publication.

This experiment/recovery helper skips duplicate production of D2-D5 on generation,
never skips the fresh D2-D5 reconstruction performed by verify61.
"""
import argparse,json,os,tempfile
from pathlib import Path
from r06.context import Project,load,save,hash_bytes,safe,verify
from r06.consumer61 import generate61

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--index',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--facts-bundle',required=True);parser.add_argument('--file',action='append',required=True);parser.add_argument('--external');args=parser.parse_args()
    out=Path(args.output).resolve();bundle=Path(args.facts_bundle).resolve()
    try:
        if out.exists() or out.is_relative_to(bundle) or bundle.is_relative_to(out):raise ValueError('NEW_DISJOINT_OUTPUT_REQUIRED')
        manifest=load(bundle/'manifest.json')
        for rel,h in manifest['artifacts'].items():
            if hash_bytes(safe(bundle,rel).read_bytes())!=h:raise ValueError('CACHED_ARTIFACT_HASH')
        index=load(bundle/'context-index.json');p=Project(args.index)
        try:
            if index['snapshot']!=p.snapshot:raise ValueError('CACHED_SNAPSHOT')
            facts={}
            for path in args.file:
                key=hash_bytes(path.encode())[:20]
                location=bundle/('lookup/facts/'+key+'.json') if index['schemaVersion']=='jtcc-r061-context-v1' else bundle/('lookup/analysis/'+key+'.complete.json')
                doc=load(location)
                if doc['contract']['sourceSnapshotId']!=p.snapshot:raise ValueError('CACHED_CONTRACT_SNAPSHOT')
                facts[path]={k:doc[k] for k in ['contract','evidenceMap','assertions','origins','business']}
            out.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='.jtcc-r061-replay-',dir=out.parent) as tmp:
                stage=Path(tmp)/'materials';generate61(p,stage,args.file,external=load(args.external) if args.external else None,semantics=facts)
                result=verify(p,stage);os.replace(stage,out)
            print(json.dumps({**result,'canonicalCache':str(bundle),'freshParentReconstruction':True},ensure_ascii=False));return 0
        finally:p.close()
    except Exception as error:
        save(out.with_name(out.name+'.failure.json'),{'status':'BLOCKED','error':str(error),'published':False})
        print(json.dumps({'status':'BLOCKED','type':type(error).__name__,'error':str(error)},ensure_ascii=False));return 2
if __name__=='__main__':raise SystemExit(main())
