"""D6 atomically publishes static Agent reading files over verified D4/D5."""
import os,shutil
from pathlib import Path
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.business_verify import verify_business
from agent_context.compact_model import project,select_file
from agent_context.compact_renderer import render_files
from agent_context.read_plan import plan,measure


def publish_reading(index,business,output,file=None,soft_budget=1000):
    index=Path(index).resolve();parent=Path(business).resolve();out=Path(output).resolve()
    if soft_budget<1:raise ValueError('READING_BUDGET_MUST_BE_POSITIVE')
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,parent]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_business(index,parent)
    business_doc=core.read(parent/'business-semantics.json');contract=core.read(parent/'contract/contract.json')
    pm=core.read(parent/'manifest.json');d4=core.read(parent/'contract/manifest.json');evidence=core.read(parent/'contract/evidence-map.json')
    with EvidenceView(index) as view:
        chosen=select_file(view,contract,file);model,source,skeleton=project(view,contract,business_doc,chosen,[d4['contentId'],pm['contentId']])
        texts=render_files(model,contract,business_doc,evidence,view);texts['source.java']=source.text;texts['source.skeleton.java']=skeleton
        for u in model['partition']['units']:texts['fragments/'+u['id']+'/source.java']=source.slice_text(u['span']['start'],u['span']['end'])
        reading=plan(model);budget=measure(reading,texts,soft_budget)
        report={'status':'GENERATED_PENDING_INDEPENDENT_READING_ORACLE','tests':len(model['tests']),
            'assertions':sum(o['kind']=='ASSERTION' for t in model['tests'] for o in t['operations'].values()),
            'operations':sum(len(t['operations']) for t in model['tests']),'effects':sum(len(t['effectIds']) for t in model['tests']),
            'fragments':len(model['partition']['units']),'applications':len(model['applications']),'summaries':len(model['summaries']),
            'executionStatus':'NOT_EXECUTED','budget':budget}
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir()
            for name,text in texts.items():p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);core.md(p,text)
            core.write(stage/'projection-map.json',model);core.write(stage/'read-plan.json',reading);core.write(stage/'report.json',report)
            shutil.copytree(parent,stage/'parents/business')
            m={'schemaVersion':'jtcc-agent-reading-delivery-v1','parentD4ContentId':d4['contentId'],'parentD5ContentId':pm['contentId'],
                'sourceSnapshotId':contract['sourceSnapshotId'],'compilerEvidenceRevision':contract['compilerEvidenceRevision'],
                'inputDatabaseSha256':view.databaseHash,'sourceFile':chosen['path'],'softBudget':soft_budget,'rulesVersion':'static-agent-reading-v1',
                'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            m['contentId']=core.digest(m);core.write(stage/'manifest.json',m);os.replace(stage,out)
        if hashfile(index/'index/semantic.db')!=view.databaseHash:raise ValueError('READING_INPUT_CHANGED')
        return report
