"""D7 portable rechecks; original D6 proof is preserved, not regenerated."""
import os,shutil,tempfile
from pathlib import Path
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.compact_evidence import export_reading_evidence
from agent_context.delta_verify import verify_delta


def export_delta_evidence(index,bundle,output):
    index=Path(index).resolve();bundle=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,bundle]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_delta(index,bundle);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.d7-proof-',dir=out.parent) as temp:
        helper=Path(temp).resolve()
        if not helper.is_relative_to(out.parent):raise ValueError('TEMP_PATH_OUTSIDE_OUTPUT_PARENT')
        export_reading_evidence(index,bundle/'expanded',helper/'d6');stage=helper/'published';stage.mkdir()
        shutil.copytree(helper/'d6/index-snapshot',stage/'index-snapshot');shutil.copytree(bundle,stage/'delta-context')
        m={'schemaVersion':'jtcc-delta-evidence-v1','index':'index-snapshot','delta':'delta-context','mode':'FROZEN_STATIC_RECHECK; NOT_COMPILER_OR_AGENT_EXECUTION',
            'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
        m['contentId']=core.digest(m);core.write(stage/'evidence-manifest.json',m);os.replace(stage,out)
    return {'status':'EXPORTED','files':len(m['artifacts'])}


def verify_delta_evidence(bundle,golden=None):
    root=Path(bundle).resolve();m=core.read(root/'evidence-manifest.json')
    if m['contentId']!=core.digest({k:v for k,v in m.items() if k!='contentId'}):raise ValueError('DELTA_EVIDENCE_MANIFEST')
    for name,sha in m['artifacts'].items():
        if hashfile(core.safe(root,name))!=sha:raise ValueError('DELTA_EVIDENCE_HASH')
    return verify_delta(core.safe(root,m['index']),core.safe(root,m['delta']),golden)
