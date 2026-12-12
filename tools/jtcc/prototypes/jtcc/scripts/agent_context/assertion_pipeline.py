"""D2 immutable static delivery; no Agent, target project or value tracing."""
from pathlib import Path
import os
import jtcc as core
from static_test_discovery import discover_tests
from agent_context.evidence_view import EvidenceView
from agent_context.assertion_interpreter import interpret_assertions
from agent_context.expression_facts import hashfile


def build_assertions(index,output,files=None):
    root=Path(index).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    with EvidenceView(root) as view:
        discovery=discover_tests(view.material.index,view.manifest,files)
        selected=set(files) if files is not None else set(view.manifest.get('scopeLock',{}).get('translationFiles',[]))
        known={f['path'] for f in view.files.values()}
        if selected-known:raise ValueError('UNKNOWN_SOURCE_FILE')
        selected.update(t['declarationFile'] for t in discovery['tests'])
        data=view.expressions(sorted(selected))
        facts=interpret_assertions(view,discovery,data);core.validate(facts,'assertion-facts.schema.json')
        report={'schemaVersion':'jtcc-d2-report-v1','tests':len(discovery['tests']),'assertions':len(facts['assertions']),
                'uninterpretedCandidates':len(facts['uninterpretedCandidates']),'inputDatabaseUnchanged':view.databaseHash==hashfile(root/'index/semantic.db'),
                'scope':'STATIC_ASSERTION_CALL_SEMANTICS; NO_VALUE_ORIGINS_OR_BUSINESS_CONTRACTS',
                'executionStatus':'NOT_EXECUTED','testDiscovery':('Verified direct Jupiter @Test plus legacy JUnit3; runtime instances unknown' if discovery['schemaVersion'].endswith('v2') else 'JUnit3 only in new D2 delivery; existing JUnit4/5 paths retained'),
                'boundaries':discovery['boundaries'],'independentVerification':'RUN_VERIFY_ASSERTIONS_WITH_GOLDEN'}
        if not report['inputDatabaseUnchanged']:raise ValueError('INPUT_DATABASE_CHANGED')
        if any(t['framework']=='JUnit4' for t in discovery['tests']):report['testDiscovery']='Verified direct JUnit4/Jupiter plus legacy JUnit3; fixtures are declarations with unknown effects; runtime instances unknown'
        preview=['# D2 assertion preview','','Static bound calls; Java tests were not executed. No input/value propagation.','']
        for test in discovery['tests']:
            preview.extend(['## '+test['className']+'#'+test['name'],''])
            for a in sorted((a for a in facts['assertions'] if a['testId']==test['testId']),key=lambda a:a['anchor']['span']['start']):
                preview.append('- `'+a['source']+'` — '+a['comparison']['kind']+('; '+a['observation'] if a['observation']!='NONE' else ''))
            preview.append('')
        out.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(out.parent) as temporary:
            stage=Path(temporary)/'published';stage.mkdir()
            core.write(stage/'test-discovery.json',discovery);core.write(stage/'assertion-facts.json',facts);core.write(stage/'report.json',report)
            core.md(stage/'assertions.preview.md','\n'.join(preview)+'\n')
            manifest={'schemaVersion':'jtcc-assertion-delivery-v1','sourceSnapshotId':view.manifest['snapshot'],
                      'compilerEvidenceRevision':data['compilerEvidenceRevision'],'inputDatabaseSha256':view.databaseHash,
                      'files':sorted(selected),'inputIndexRequired':True,'artifacts':{p.name:hashfile(p) for p in sorted(stage.iterdir())}}
            manifest['contentId']=core.digest(manifest);core.write(stage/'manifest.json',manifest)
            os.replace(stage,out)
        return report
