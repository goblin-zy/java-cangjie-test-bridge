"""D4 atomic publication over verified D3, without changing prior artifacts."""
import os
from pathlib import Path
import shutil
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.evidence_view import EvidenceView
from agent_context.origin_verify import verify_origins
from agent_context.contract_builder import build_contracts
from agent_context.contract_preview import render_contract_preview


def publish_contract(index,origins,output):
    index=Path(index).resolve();parent=Path(origins).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,parent]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_origins(index,parent)
    d3=core.read(parent/'manifest.json');d2=core.read(parent/'assertions/manifest.json')
    discovery=core.read(parent/'assertions/test-discovery.json');facts=core.read(parent/'assertions/assertion-facts.json')
    graph=core.read(parent/'value-origins.json');slices=core.read(parent/'semantic-slices.json')
    with EvidenceView(index) as view:
        query=view.prepare_expressions(d2['files'])
        contract,evidence=build_contracts(view,query,discovery,facts,graph,slices,d2['contentId'],d3['contentId'])
        core.validate(contract,'test-contract.schema.json')
        report={'status':'GENERATED_PENDING_INDEPENDENT_GOLDEN','tests':len(contract['tests']),'assertions':sum(len(t['assertions']) for t in contract['tests']),
                'events':len(contract['events']),'values':len(contract['values']),'effects':sum(len(t['effects']) for t in contract['tests']),
                'executionStatus':'NOT_EXECUTED','implementationSemantics':'NOT_SUMMARIZED_IN_D4','defaultAgentContext':'NOT_DELIVERED_IN_D4',
                'inputDatabaseUnchanged':hashfile(index/'index/semantic.db')==view.databaseHash}
        if not report['inputDatabaseUnchanged']:raise ValueError('CONTRACT_INPUT_CHANGED')
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir()
            core.write(stage/'contract.json',contract);core.write(stage/'evidence-map.json',evidence);core.write(stage/'report.json',report)
            core.md(stage/'contract.preview.md',render_contract_preview(contract));shutil.copytree(parent,stage/'origins')
            manifest={'schemaVersion':'jtcc-contract-delivery-v1','sourceSnapshotId':d3['sourceSnapshotId'],'compilerEvidenceRevision':d3['compilerEvidenceRevision'],
                      'parentD2ContentId':d2['contentId'],'parentD3ContentId':d3['contentId'],'inputDatabaseSha256':view.databaseHash,
                      'rulesVersion':'uncompressed-contract-v1','inputIndexRequired':True,
                      'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            manifest['contentId']=core.digest(manifest);core.write(stage/'manifest.json',manifest);os.replace(stage,out)
        return report
