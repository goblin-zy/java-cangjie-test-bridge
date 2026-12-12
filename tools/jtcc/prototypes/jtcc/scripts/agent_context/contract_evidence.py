"""Offline D4 evidence using the exact D3 frozen index and artifact mirrors."""
import os
from pathlib import Path
import shutil
import tempfile
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.origin_evidence import export_origin_evidence
from agent_context.contract_verify import verify_contract


def export_contract_evidence(index,bundle,output):
    index=Path(index).resolve();bundle=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,bundle]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_contract(index,bundle);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.d4-proof-',dir=out.parent) as temp:
        helper=Path(temp).resolve()
        if not helper.is_relative_to(out.parent):raise ValueError('TEMP_PATH_OUTSIDE_OUTPUT_PARENT')
        export_origin_evidence(index,bundle/'origins',helper/'source-proof')
        stage=helper/'published';stage.mkdir()
        shutil.copytree(helper/'source-proof/index-snapshot',stage/'index-snapshot');shutil.copytree(bundle,stage/'contract')
        manifest={'schemaVersion':'jtcc-contract-evidence-v1','index':'index-snapshot','contract':'contract',
                  'mode':'FROZEN_EVIDENCE_RECHECK_NOT_FRESH_COMPILER_PROOF',
                  'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
        manifest['contentId']=core.digest(manifest);core.write(stage/'evidence-manifest.json',manifest);os.replace(stage,out)
    return {'status':'EXPORTED','files':len(manifest['artifacts']),'inputUnchanged':True}


def verify_contract_evidence(bundle,golden=None):
    root=Path(bundle).resolve();manifest=core.read(root/'evidence-manifest.json')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('CONTRACT_EVIDENCE_MANIFEST_MISMATCH')
    for name,sha in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('CONTRACT_EVIDENCE_ARTIFACT_MISMATCH')
    return verify_contract(core.safe(root,manifest['index']),core.safe(root,manifest['contract']),golden)
