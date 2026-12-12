"""Explicit, verified frozen-index supplement for unselected source dependencies."""
from pathlib import Path
from static_context_model import StaticMaterialView,member_summary,gap_for_reference
from static_delivery import verify_evidence,hashfile
from semantic_fact_store import ingest_context
import jtcc as core


def supplement_index(store,index_root,bundle,output):
    root=Path(bundle);manifest=core.read(root/'manifest.json');view=StaticMaterialView(index_root)
    try:
        if view.manifest['snapshot']!=manifest['sourceSnapshotId']:raise ValueError('SUPPLEMENT_SNAPSHOT_MISMATCH')
        if not view.overlay or view.overlay['evidenceRevision']!=manifest['compilerEvidenceRevision']:raise ValueError('SUPPLEMENT_COMPILER_REVISION_MISMATCH')
        verify_evidence(view)
        inventory=core.read(root/'materials/index.json')
        if {r['path']:r['rawHash'] for r in inventory}!=view.manifest['sourceHashes']:raise ValueError('SUPPLEMENT_SOURCE_SET_MISMATCH')
        before=hashfile(Path(index_root)/'index/semantic.db');records=[]
        for file in sorted(view.files.values(),key=lambda f:(f['path'],f['id'])):
            if file['id'] in store.contexts:continue
            source,meta=view.source(file);symbols=view.symbols(file['id']);refs=view.references(file['id'])
            for symbol in symbols:store.facts.pop('symbol:'+symbol['id'],None)
            context={'fileId':file['id'],'file':file['path'],'sourceHash':file['source_hash'],'environmentId':file['environment_id'],
                     'source':{'readable':'materials/source/'+file['path'],'original':'materials/original/'+file['path']},'status':'AVAILABLE' if file['status']=='parsed' else 'BLOCKED',
                     'package':meta.get('package',''),'imports':meta.get('imports',[]),'members':[member_summary(s,[],source) for s in symbols],
                     'references':refs,'typeEdges':view.type_edges(file['id']),'memberFacts':view.facts([s['id'] for s in symbols]),'testContracts':[],
                     'gaps':[gap_for_reference(r) for r in refs if not r['trusted']],'parserIssues':meta.get('issues',[]),'positionIssues':meta.get('positionIssues',[]),
                     'limits':['Static supplementary reference graph; source nodes remain in original analysis index; runtime effects unknown']}
            relative='analysis-input/'+file['id']+'.json';core.write(Path(output)/relative,context)
            ingest_context(store,context,relative)
            store.files[file['id']]['sourceSet']=view.environments[file['environment_id']]['sourceSet']
            records.append({'fileId':file['id'],'path':relative,'sha256':hashfile(Path(output)/relative)})
        if hashfile(Path(index_root)/'index/semantic.db')!=before:raise ValueError('SUPPLEMENT_INDEX_CHANGED')
        report={'schemaVersion':'frozen-index-supplement-v1','sourceSnapshotId':manifest['sourceSnapshotId'],'compilerEvidenceRevision':manifest['compilerEvidenceRevision'],
                'inputIndexHash':before,'sourceContexts':records,'sourceFiles':len(view.files),'referenceGraph':'FROZEN_ANALYSIS_SCOPE_ONLY','inputIndexCopied':False}
        core.write(Path(output)/'analysis-input/manifest.json',report)
        store.boundaries=[{'kind':'STATIC_ANALYSIS_SCOPE','files':len(view.files),'runtimeEffects':'UNKNOWN','resourceSemantics':'UNKNOWN'}]
        return report
    finally:view.close()
