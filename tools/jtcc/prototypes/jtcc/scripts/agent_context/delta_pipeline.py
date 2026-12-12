"""D7 source-first publication in a new directory; D6 stays byte-identical."""
import os,shutil
from pathlib import Path
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.compact_verify import verify_reading
from agent_context.delta_preflight import preflight
from agent_context.delta_model import make_tasks
from agent_context.delta_render import render_task,fallback_detail
from agent_context.delta_budget import make_plan,measure


def publish_delta(index,reading,output,soft_budget=1000):
    preflight();index=Path(index).resolve();parent=Path(reading).resolve();out=Path(output).resolve()
    if not isinstance(soft_budget,int) or isinstance(soft_budget,bool) or soft_budget<1:raise ValueError('DELTA_BUDGET_MUST_BE_POSITIVE_INTEGER')
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,parent]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_reading(index,parent);pm=core.read(parent/'manifest.json');model=core.read(parent/'projection-map.json')
    business=core.read(parent/'parents/business/business-semantics.json');contract=core.read(parent/'parents/business/contract/contract.json');evidence=core.read(parent/'parents/business/contract/evidence-map.json')
    with EvidenceView(index) as view:
        tasks=make_tasks(view,model,contract,business,evidence)
        coverage={'schemaVersion':'jtcc-delta-coverage-v1','parentD6ContentId':pm['contentId'],'sourceSnapshotId':model['sourceSnapshotId'],
            'compilerEvidenceRevision':model['compilerEvidenceRevision'],'sourceFile':model['path'],'tasks':tasks,'newAssertions':[],'newExecutionEvents':[],
            'executionStatus':'NOT_EXECUTED','scope':'SOURCE_PLUS_DELTA_JOINT_COVERAGE; NO_PARENT_UNKNOWN_REMOVAL'}
        texts={}
        for key,t in tasks.items():
            texts[t['deltaPath']]=render_task(t,model,contract,business,view)
            if t['fallbackReasons']:texts['delta/details/'+key+'.required.md']=fallback_detail(t,model,contract,business,evidence,view)
            for body in t['bodySources']:
                a=body['anchor'];original,_=view.material.source(view.files[a['fileId']]);texts[body['path']]=original.slice_text(a['span']['start'],a['span']['end'])
        for p in parent.rglob('*'):
            if p.is_file():
                try:texts['expanded/'+p.relative_to(parent).as_posix()]=p.read_bytes().decode('utf-8')
                except UnicodeDecodeError:pass
        reading_plan=make_plan(tasks,core.read(parent/'read-plan.json'))
        texts['coverage-map.json']=__import__('json').dumps(coverage,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
        budget=measure(reading_plan,texts,soft_budget)
        report={'status':'GENERATED_PENDING_INDEPENDENT_DELTA_VALIDATION','tasks':len(tasks),'fileTests':len(tasks['file']['testIds']),
            'fileCoverageFacts':len(tasks['file']['coverage']),'requiredFallbackTasks':sum(bool(t['fallbackRequired']) for t in tasks.values()),
            'executionStatus':'NOT_EXECUTED','parentD6Unchanged':True,'fileMarkdownTokens':budget['delta']['file']['markdownTokens'],
            'fileTotalTokens':budget['delta']['file']['totalTokens'],'softTargetStatus':budget['softTargetStatus']}
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir();shutil.copytree(parent,stage/'expanded')
            for name,text in texts.items():
                if name.startswith('expanded/'):continue
                p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);core.md(p,text)
            core.write(stage/'read-plan-v2.json',reading_plan);core.write(stage/'budget-report.json',budget);core.write(stage/'report.json',report)
            m={'schemaVersion':'jtcc-delta-delivery-v1','parentD6ContentId':pm['contentId'],'sourceSnapshotId':model['sourceSnapshotId'],
                'compilerEvidenceRevision':model['compilerEvidenceRevision'],'inputDatabaseSha256':view.databaseHash,'softBudget':soft_budget,'rulesVersion':'source-first-delta-v1',
                'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            m['contentId']=core.digest(m);core.write(stage/'manifest.json',m);os.replace(stage,out)
        if hashfile(index/'index/semantic.db')!=view.databaseHash:raise ValueError('DELTA_INPUT_CHANGED')
        return report
