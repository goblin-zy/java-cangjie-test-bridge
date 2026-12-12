"""Portable D6 frozen evidence; no project execution or compiler regeneration."""
import os,shutil,tempfile
from pathlib import Path
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.business_evidence import export_business_evidence
from agent_context.compact_verify import verify_reading


def export_reading_evidence(index,bundle,output):
    index=Path(index).resolve();bundle=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,bundle]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_reading(index,bundle);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.d6-proof-',dir=out.parent) as temp:
        helper=Path(temp).resolve()
        if not helper.is_relative_to(out.parent):raise ValueError('TEMP_PATH_OUTSIDE_OUTPUT_PARENT')
        export_business_evidence(index,bundle/'parents/business',helper/'d5')
        stage=helper/'published';stage.mkdir();shutil.copytree(helper/'d5/index-snapshot',stage/'index-snapshot');shutil.copytree(bundle,stage/'agent-context')
        m={'schemaVersion':'jtcc-reading-evidence-v1','index':'index-snapshot','reading':'agent-context','mode':'FROZEN_RECHECK_NOT_COMPILER_REEXECUTION',
            'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
        m['contentId']=core.digest(m);core.write(stage/'evidence-manifest.json',m);os.replace(stage,out)
    return {'status':'EXPORTED','files':len(m['artifacts'])}


def verify_reading_evidence(bundle,golden=None):
    root=Path(bundle).resolve();m=core.read(root/'evidence-manifest.json')
    if m['contentId']!=core.digest({k:v for k,v in m.items() if k!='contentId'}):raise ValueError('READING_PROOF_MANIFEST')
    for name,sha in m['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('READING_PROOF_HASH')
    return verify_reading(core.safe(root,m['index']),core.safe(root,m['reading']),golden)
