"""Portable frozen D5 proofs; no regeneration of compiler or parent evidence."""
import os,shutil,tempfile
from pathlib import Path
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.contract_evidence import export_contract_evidence
from agent_context.business_verify import verify_business


def export_business_evidence(index,bundle,output):
    index=Path(index).resolve();bundle=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,bundle]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_business(index,bundle);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.d5-proof-',dir=out.parent) as temp:
        helper=Path(temp).resolve()
        if not helper.is_relative_to(out.parent):raise ValueError('TEMP_PATH_OUTSIDE_OUTPUT_PARENT')
        export_contract_evidence(index,bundle/'contract',helper/'d4')
        stage=helper/'published';stage.mkdir();shutil.copytree(helper/'d4/index-snapshot',stage/'index-snapshot');shutil.copytree(bundle,stage/'business')
        m={'schemaVersion':'jtcc-business-evidence-v1','index':'index-snapshot','business':'business','mode':'FROZEN_RECHECK_NOT_COMPILER_REEXECUTION',
            'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
        m['contentId']=core.digest(m);core.write(stage/'evidence-manifest.json',m);os.replace(stage,out)
    return {'status':'EXPORTED','files':len(m['artifacts'])}


def verify_business_evidence(bundle,golden=None):
    root=Path(bundle).resolve();m=core.read(root/'evidence-manifest.json')
    if m['contentId']!=core.digest({k:v for k,v in m.items() if k!='contentId'}):raise ValueError('BUSINESS_PROOF_MANIFEST_MISMATCH')
    for name,sha in m['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('BUSINESS_PROOF_HASH_MISMATCH')
    return verify_business(core.safe(root,m['index']),core.safe(root,m['business']),golden)
