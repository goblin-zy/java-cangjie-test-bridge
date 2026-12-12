"""R03.1 new proof delivery, without changing historical D5 decisions."""
import argparse,copy,os,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jtcc as core
from agent_context.evidence_view import EvidenceView
from agent_context.expression_facts import hashfile
from agent_context.contract_verify import verify_contract
from agent_context.source_link import locate
from agent_context.environment_proof import inspect_comparison,prove


def build(index,contract,comparison,output):
    index,contract,comparison,output=map(lambda p:Path(p).resolve(),[index,contract,comparison,output])
    if output.exists() or any(output.is_relative_to(p) or p.is_relative_to(output) for p in [index,contract,comparison]):raise ValueError('OUTPUT_NOT_NEW_OR_DISJOINT')
    verify_contract(index,contract);c=core.read(contract/'contract.json');rows=[];proofs={};matches={}
    with EvidenceView(index) as view:
        compared=inspect_comparison(view,comparison);cache={}
        for key,event in c['events'].items():
            symbol=c['symbols'].get(event['symbolRef'],{});t=symbol.get('target',{});caller=symbol.get('environmentId')
            if t.get('origin',{}).get('kind')!='SOURCE' or t.get('kind') not in {'METHOD','CONSTRUCTOR'}:continue
            if event['bindingStatus']!='TRUSTED':raise ValueError('UNTRUSTED_SOURCE_CALL')
            identity=core.digest([t,caller])
            if identity not in cache:
                m=locate(view,t,caller);p=prove(view,m,caller,compared);cache[identity]=(m,p);proofs[p['proofId']]=p;matches[identity]=m
            m,p=cache[identity];test=next(x for x in c['tests'] if x['testId']==event['testId'])
            triggers=[{'assertionId':a['assertionId'],**link} for a in test['assertions'] for link in a['comparison'].get('deferredInvocationLinks',[]) if link['deferredRegionId']==event['regionId']]
            rows.append({'eventRef':key,'sourceEventId':event['eventId'],'testId':event['testId'],'regionId':event['regionId'],
                'executionMode':event['executionMode'],'targetElementKey':t['elementKey'],'declarationMatchId':identity,'proofId':p['proofId'],
                'declarationStatus':m['status'],'proofStatus':p['verdict'],'applicationStatus':'NOT_ATTACHED_R03_1_CHECKPOINT',
                'summaryStatus':'NOT_RUN_R03_2_PENDING','deferredTriggers':triggers,
                'receiverValueId':event['receiverValueId'],'argumentValueIds':event['orderedArgumentValueIds']})
        doc={'schemaVersion':'jtcc-source-links-v1','sourceSnapshotId':view.manifest['snapshot'],
            'compilerEvidenceRevision':view.material.overlay['evidenceRevision'],'parentD4ContentId':core.read(contract/'manifest.json')['contentId'],
            'databaseSha256':view.databaseHash,'matches':matches,'proofs':proofs,'occurrences':rows,
            'newExecutionEvents':[],'newAssertions':[],'executionStatus':'NOT_EXECUTED','historicalD5Unchanged':True}
        output.parent.mkdir(parents=True,exist_ok=True)
        with core.staging_directory(output.parent) as temp:
            stage=Path(temp)/'published';stage.mkdir();core.write(stage/'source-links.json',doc)
            shutil.copytree(comparison,stage/'comparison',ignore=shutil.ignore_patterns('classes'))
            report={'status':'GENERATED_PENDING_INDEPENDENT_PROOF_REPLAY','occurrences':len(rows),'uniqueDeclarations':len({m['symbolId'] for m in matches.values() if m['status']=='EXACT'}),
                'exactOccurrences':sum(r['declarationStatus']=='EXACT' for r in rows),
                'boundedCompatibleOccurrences':sum(r['proofStatus']=='PROVEN_BOUNDED_COMPATIBILITY' for r in rows),
                'deferredOccurrences':sum(r['executionMode']=='DEFERRED' for r in rows),'attachedApplications':0,'executionStatus':'NOT_EXECUTED'}
            core.write(stage/'report.json',report)
            manifest={'schemaVersion':'jtcc-source-link-delivery-v1','artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in stage.rglob('*') if p.is_file()}}
            manifest['contentId']=core.digest(manifest);core.write(stage/'manifest.json',manifest);os.replace(stage,output)
        return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['index','contract','comparison','output']:p.add_argument('--'+name,required=True)
    a=p.parse_args();print(__import__('json').dumps(build(a.index,a.contract,a.comparison,a.output)))
