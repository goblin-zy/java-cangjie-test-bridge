"""D3 immutable intermediate delivery from a verified D2 bundle and frozen index."""
import os
from pathlib import Path
import shutil
import jtcc as core
from agent_context.assertion_verify import verify_assertions
from agent_context.evidence_view import EvidenceView
from agent_context.expression_facts import hashfile
from agent_context.value_origin_tracer import trace_origins
from agent_context.semantic_slicer import build_slices
from agent_context.origin_preview import render_origin_preview


def build_origins(index,assertions,output):
    root=Path(index).resolve();parent=Path(assertions).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [root,parent]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verification=verify_assertions(root,parent)
    before_parent={p.name:hashfile(p) for p in parent.iterdir() if p.is_file()}
    manifest=core.read(parent/'manifest.json');discovery=core.read(parent/'test-discovery.json');facts=core.read(parent/'assertion-facts.json')
    with EvidenceView(root) as view:
        query=view.prepare_expressions(manifest['files']);origins=trace_origins(query,discovery,facts)
        slices=build_slices(query,discovery,facts,origins)
        core.validate(origins,'value-origins.schema.json')
        report={'schemaVersion':'jtcc-d3-report-v1','tests':len(origins['tests']),
                'assertions':sum(len(t['assertions']) for t in origins['tests']),'values':len(origins['values']),
                'referenceTokens':len(origins['references']),'barriers':sum(len(t['barriers']) for t in origins['tests']),
                'gaps':sum(len(t['gaps']) for t in origins['tests']),'d2Verification':verification,
                'inputDatabaseUnchanged':hashfile(root/'index/semantic.db')==view.databaseHash,
                'scope':origins['scope'],'executionStatus':'NOT_EXECUTED','valueCompleteness':'BOUNDED; SEE UNKNOWN STATES AND EFFECT BARRIERS',
                'slicing':'CONSERVATIVE_PREFIXES_AND_WHOLE_MEMBER; NO_PRUNING_SAVINGS_CLAIM'}
        if not report['inputDatabaseUnchanged']:raise ValueError('ORIGIN_INPUT_CHANGED')
        if before_parent!={p.name:hashfile(p) for p in parent.iterdir() if p.is_file()}:raise ValueError('D2_PARENT_CHANGED')
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir()
            core.write(stage/'value-origins.json',origins);core.write(stage/'semantic-slices.json',slices)
            core.write(stage/'report.json',report);core.md(stage/'origins.preview.md',render_origin_preview(discovery,facts,origins))
            shutil.copytree(parent,stage/'assertions')
            result={'schemaVersion':'jtcc-origin-delivery-v1','sourceSnapshotId':manifest['sourceSnapshotId'],
                    'compilerEvidenceRevision':manifest['compilerEvidenceRevision'],'inputDatabaseSha256':view.databaseHash,
                    'parentAssertionContentId':manifest['contentId'],'parentAssertions':'assertions',
                    'rulesVersion':'jdk-collection-origins-v1; region-local-provenance-v1','inputIndexRequired':True,
                    'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            result['contentId']=core.digest(result);core.write(stage/'manifest.json',result);os.replace(stage,out)
        return report
