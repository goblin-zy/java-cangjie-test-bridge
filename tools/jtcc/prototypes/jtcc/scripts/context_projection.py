"""Immutable L0 archive plus normalized L1 and independently verified L2 reading files."""
from collections import Counter
from pathlib import Path
import os
import shutil
import time
import jtcc as core
from static_delivery import hashfile
from static_delivery_verify import verify_bundle
from semantic_fact_store import build_fact_store,verify_fact_integrity
from semantic_dependency_graph import build_dependency_graph,detect_dependency_cycles
from dependency_resolver import build_support_index
from file_context_projection import build_file_projection
from fragment_context_projection import build_fragment_projection
from projection_render import reading_value,render_projection,compact
from projection_budget import select_optional_facts

VERSION='jtcc-projection-bundle-v1'


def implementation_hash():
    names=['context_projection.py','semantic_fact_store.py','semantic_fact_normalizer.py','semantic_fact_index.py','semantic_dependency_graph.py',
           'dependency_resolver.py','semantic_index_evidence.py','file_context_projection.py','fragment_context_projection.py','projection_render.py','projection_budget.py','projection_verify.py']
    names+=['jtcc.py','static_delivery.py','static_delivery_verify.py','source_text.py','semantic_index.py']
    inputs={name:hashfile(core.HOME/'scripts'/name) for name in names}
    inputs.update({name:hashfile(core.HOME/'schemas'/name) for name in ['semantic-facts.schema.json','context-projection.schema.json']})
    return core.digest(inputs)


def attach_reading_values(model,store):
    env=store.files[model['fileId']].get('environmentId')
    model={**model,'readingCodec':'semantic-reading-v1','environmentId':env,'facts':{key:reading_value(key,store,env) for key in model['requiredFactIds']},'boundaries':store.boundaries}
    model['source']='archive/'+model['source'] if model.get('source') else None
    return model


def save_projection(stage,relative,model,budget,store):
    candidates=[]
    if model['kind']=='FILE':
        for identifier in sorted(store.fileFacts[model['fileId']]):
            fact=store.facts[identifier]
            if identifier not in model['facts'] and fact['kind'] in {'CONTRACT','FLOW'}:
                candidates.append({'id':identifier,'value':reading_value(identifier,store,model['environmentId']),'gain':3 if fact['kind']=='CONTRACT' else 1})
    selected,report=select_optional_facts(model,candidates,budget)
    target=stage/relative;core.md(target,compact(selected)+'\n');core.md(target.with_suffix('.md'),render_projection(selected))
    return selected,report


def build_projection_bundle(bundle,output,profile='balanced',file_budget=4000,fragment_budget=3000,index=None):
    started=time.monotonic();root=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    if profile!='balanced' or min(file_budget,fragment_budget)<0:raise ValueError('INVALID_PROJECTION_PROFILE_OR_BUDGET')
    if index and (out.is_relative_to(Path(index).resolve()) or Path(index).resolve().is_relative_to(out)):raise ValueError('SUPPLEMENT_OUTPUT_NOT_DISJOINT')
    verified=verify_bundle(root);parent=core.read(root/'manifest.json');source_manifest_hash=hashfile(root/'manifest.json');implementation=implementation_hash()
    out.parent.mkdir(parents=True,exist_ok=True)
    with core.staging_directory(out.parent) as temporary:
        stage=Path(temporary)/'published';stage.mkdir();shutil.copytree(root,stage/'archive')
        for name in ['semantic-facts.schema.json','context-projection.schema.json']:core.write(stage/'schemas'/name,core.read(core.HOME/'schemas'/name))
        store=build_fact_store(stage/'archive')
        supplement=None
        if index:
            from semantic_index_evidence import supplement_index
            supplement=supplement_index(store,index,stage/'archive',stage)
        normalization=verify_fact_integrity(store)
        graph=build_dependency_graph(store);cycles=detect_dependency_cycles(graph);graph['cycles']=cycles
        core.write(stage/'project/dependencies.json',graph);core.write(stage/'project/targets.json',store.targets)
        shards=[]
        for file_id,identifiers in sorted(store.fileFacts.items()):
            relative='project/facts/'+file_id+'.json';core.write(stage/relative,{key:store.facts[key] for key in sorted(identifiers)})
            shards.append({'fileId':file_id,'path':relative,'facts':len(identifiers),'sha256':hashfile(stage/relative)})
        fact_index={'schemaVersion':'semantic-facts-v1','files':store.files,'shards':shards,'targets':'project/targets.json',
                    'boundaries':store.boundaries,'facts':len(store.facts),'targetCount':len(store.targets),'normalization':normalization,'supplement':supplement,
                    'sourceSnapshotId':parent['sourceSnapshotId'],'compilerEvidenceRevision':parent['compilerEvidenceRevision']}
        core.write(stage/'project/semantic-facts.json',fact_index)
        skeleton=core.read(stage/'archive/stages/skeleton.json');units=core.read(stage/'archive/stages/fragments.json')['units']
        file_models={};files=[];fragments=[];budgets=[]
        def archived_entry(entry):
            return {k:('archive/'+v if k in {'fileContext','fileContextJson','fragmentContext','fragmentContextJson','source','original','partition','sourceSkeleton'} and isinstance(v,str) else v) for k,v in entry.items()}
        for entry in skeleton['files']:
            file_id=entry['fileId'];context=store.contexts[file_id];partition=core.read(stage/'archive'/entry['partition'])
            model=attach_reading_values(build_file_projection(file_id,store,graph,partition['units']),store)
            relative='files/'+file_id+'/file.read.json'
            selected,budget=save_projection(stage,relative,model,file_budget,store);file_models[file_id]=selected
            budget.update(kind='FILE',fileId=file_id);budgets.append(budget)
            support=build_support_index(model['requiredFactIds'],graph,store);core.write(stage/'files'/file_id/'file.support.json',support)
            files.append({**archived_entry(entry),'fileRead':relative,'fileReadMarkdown':relative.replace('.json','.md')})
        for entry in units:
            file_id=entry['fileId'];shared='files/'+file_id+'/file.read.json'
            if entry['contextMode']=='FILE_ONLY':
                fragments.append({**archived_entry(entry),'fileRead':shared,'fragmentRead':None,'fragmentReadMarkdown':None});continue
            unit={**core.read(stage/'archive/fragments'/entry['fragmentId']/'fragment.json'),**entry}
            model=attach_reading_values(build_fragment_projection(entry['fragmentId'],store,graph,unit,file_models[file_id]),store)
            model['sharedFile']=shared
            relative='fragments/'+entry['fragmentId']+'/fragment.read.json';selected,budget=save_projection(stage,relative,model,fragment_budget,store)
            budget.update(kind='FRAGMENT',fragmentId=entry['fragmentId'],fileId=file_id,
                          mandatorySharedFileTokens=core.tokens(render_projection(file_models[file_id])),
                          sourceTokens=core.tokens((stage/'archive'/entry['source']).read_text(encoding='utf-8')))
            budget['separateReadUpperBound']=budget['actualTokens']['markdown']+budget['mandatorySharedFileTokens']+budget['sourceTokens']
            budgets.append(budget);fragments.append({**archived_entry(entry),'projectionStatus':model['status'],'missingDependencies':model['missingDependencies'],'fileRead':shared,'fragmentRead':relative,'fragmentReadMarkdown':relative.replace('.json','.md')})
        core.write(stage/'stages/skeleton.json',{'schemaVersion':VERSION,'files':files,'responsibility':'STATIC_FILES_ONLY'})
        core.write(stage/'stages/fragments.json',{'schemaVersion':VERSION,'units':fragments,'responsibility':'STATIC_FILES_ONLY'})
        report={'schemaVersion':VERSION,'files':len(files),'fragments':len(fragments),'fileStatuses':dict(Counter(f['status'] for f in files)),
                'normalization':normalization,'cycles':len(cycles),'budgets':budgets,'budgetStatuses':dict(Counter(b['status'] for b in budgets)),
                'coverage':'PENDING_INDEPENDENT_VERIFICATION','agentInvocation':'NONE','targetStateRequired':False,'execution':'NOT_PERFORMED',
                'projectionFragmentStatuses':dict(Counter(f.get('projectionStatus',f['status']) for f in fragments)),
                'readingScope':'Markdown preserves the complete embedded normalized required values. Source and mandatory shared-file costs are reported separately; full archive links are not presumed read.'}
        core.write(stage/'projection-report.json',report)
        core.md(stage/'README.md','# JTCC PR-04 静态阅读投影\n\n骨架入口：stages/skeleton.json；片段入口：stages/fragments.json。FILE_ONLY 仅复用文件阅读投影。\n\nL0 在 archive/ 保留全部原始交付；L1 在 project/；L2 为 *.read.json/md。两种阅读格式来自同一模型。\n\n预算不足仍保留必要事实，MANDATORY_OVER_BUDGET 不是覆盖失败。共享文件和源码的读取量另列；未测量 Agent/API 消耗。\n\n独立校验：jtcc.py verify-projection --bundle <目录>。本包不接入总控、Agent、目标工程或翻译状态。\n')
        manifest={'schemaVersion':VERSION,'parentDeliveryId':parent['deliveryId'],'parentManifestHash':source_manifest_hash,
                  'sourceSnapshotId':parent['sourceSnapshotId'],'compilerEvidenceRevision':parent['compilerEvidenceRevision'],
                  'implementationHash':implementation,'profile':profile,'fileBudget':file_budget,'fragmentBudget':fragment_budget,
                  'tokenizer':'cl100k_base','tokenizerVersion':'0.12.0','archive':'archive','facts':'project/semantic-facts.json','graph':'project/dependencies.json',
                  'artifacts':[],'verification':'PENDING'}
        core.write(stage/'projection-manifest.json',manifest)
        from projection_verify import verify_projection_bundle
        verification=verify_projection_bundle(stage,publishing=True)
        report['coverage']='PASS';report['verification']=verification;core.write(stage/'projection-report.json',report)
        manifest['verification']='PASS';manifest['artifacts']=[{'path':p.relative_to(stage).as_posix(),'sha256':hashfile(p),'bytes':p.stat().st_size} for p in sorted(stage.rglob('*')) if p.is_file() and p!=stage/'projection-manifest.json']
        manifest['projectionId']=core.digest(manifest);core.write(stage/'projection-manifest.json',manifest)
        if implementation_hash()!=implementation:raise ValueError('PROJECTION_IMPLEMENTATION_CHANGED_DURING_RUN')
        if hashfile(root/'manifest.json')!=source_manifest_hash:raise ValueError('PARENT_DELIVERY_CHANGED_DURING_RUN')
        verify_projection_bundle(stage)
        os.replace(stage,out)
    return {'status':'COMPLETE_WITH_GAPS' if report['fileStatuses'].get('WITH_GAPS') or report['fileStatuses'].get('BLOCKED') else 'COMPLETE',
            'projectionId':manifest['projectionId'],'output':str(out),'files':len(files),'fragments':len(fragments),
            'budgetStatuses':report['budgetStatuses'],'coverage':'PASS','seconds':round(time.monotonic()-started,3)}
