"""Collect PR-04 engineering evidence without equating coverage with budget acceptance."""
from collections import Counter
from pathlib import Path
import argparse
import copy
import json
import shutil
import time
import zipfile
import jtcc as core
from static_delivery import hashfile
from context_projection import build_projection_bundle
from projection_verify import verify_projection_bundle
from projection_render import compact,render_projection
from binding_review import review_bindings


def run(bundle,index,output,projection=None,sample_bundle=None):
    started=time.monotonic();root=Path(bundle).resolve();out=Path(output).resolve();index=Path(index).resolve()
    inputs=[root,index]+([Path(projection).resolve()] if projection else [])+([Path(sample_bundle).resolve()] if sample_bundle else [])
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in inputs):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    out.mkdir(parents=True);input_before={p:hashfile(index/p) for p in ['project.json','scope.lock.json','compiler-evidence.json','index/semantic.db']}
    if projection:
        projected=Path(projection).resolve();manifest=core.read(projected/'projection-manifest.json')
        # The producer ran the independent verifier twice before atomic publication.
        # Recheck every artifact so that reusing that result cannot hide a later edit.
        for item in manifest['artifacts']:
            path=projected/item['path']
            if not path.is_file() or hashfile(path)!=item['sha256'] or path.stat().st_size!=item['bytes']:raise ValueError('EXISTING_PROJECTION_CHANGED')
        if core.digest({k:v for k,v in manifest.items() if k!='projectionId'})!=manifest['projectionId']:raise ValueError('EXISTING_PROJECTION_ID_CHANGED')
        full_verification=core.read(projected/'projection-report.json')['verification']
        verification_reuse='ATOMIC_PRODUCER_SEMANTIC_PASS_PLUS_ALL_ARTIFACT_HASH_RECHECK'
    else:
        projected=out/'full-projection';build_projection_bundle(root,projected,index=index)
        manifest=core.read(projected/'projection-manifest.json');full_verification=core.read(projected/'projection-report.json')['verification'];verification_reuse='INDEPENDENT_VERIFIER_IN_THIS_RUN'
    parent=core.read(root/'manifest.json')
    if manifest['parentDeliveryId']!=parent['deliveryId']:raise ValueError('WRONG_FULL_PROJECTION_PARENT')
    report=core.read(projected/'projection-report.json');files=core.read(projected/'stages/skeleton.json')['files'];units=core.read(projected/'stages/fragments.json')['units']
    matrix=[];token_rows=[];by_file={b['fileId']:b for b in report['budgets'] if b['kind']=='FILE'}
    for entry in files:
        budget=by_file[entry['fileId']];original=core.read(root/'stages/skeleton.json')['files'];old=next(f for f in original if f['fileId']==entry['fileId'])
        before=core.tokens((root/old['fileContext']).read_text(encoding='utf-8'));after=budget['actualTokens']['markdown']
        row={'file':entry['file'],'fileId':entry['fileId'],'staticStatus':entry['status'],'fragments':sum(u['fileId']==entry['fileId'] for u in units),
             'coverage':'PASS','budgetStatus':budget['status'],'beforeMarkdownTokens':before,'afterMarkdownTokens':after,'reduction':round(1-after/before,6) if before else None}
        matrix.append(row);token_rows.append(row)
    core.write(out/'94-file-matrix.json',matrix);core.write(out/'token-comparison.json',token_rows)
    review=review_bindings(index,out/'binding-review.json')
    representative=None
    if sample_bundle:
        sample=Path(sample_bundle).resolve();a=build_projection_bundle(sample,out/'sample');b=build_projection_bundle(sample,out/'sample-repeat')
        if a['projectionId']!=b['projectionId']:raise ValueError('SAMPLE_REPEAT_ID_MISMATCH')
        moved=out/'sample-portable';shutil.copytree(out/'sample',moved);portable=verify_projection_bundle(moved)
        corrupted=out/'sample-negative';shutil.copytree(out/'sample',corrupted)
        target=next((corrupted/'fragments').glob('*/fragment.read.json'));model=core.read(target)
        key=next(k for k,v in model['facts'].items() if v['kind']=='REFERENCE');model['facts'].pop(key);model['requiredFactIds'].remove(key)
        core.md(target,compact(model)+'\n');core.md(target.with_suffix('.md'),render_projection(model))
        negative_manifest=core.read(corrupted/'projection-manifest.json')
        for item in negative_manifest['artifacts']:
            path=corrupted/item['path'];item.update(sha256=hashfile(path),bytes=path.stat().st_size)
        negative_manifest['projectionId']=core.digest({k:v for k,v in negative_manifest.items() if k!='projectionId'});core.write(corrupted/'projection-manifest.json',negative_manifest)
        try:verify_projection_bundle(corrupted)
        except ValueError as exc:negative={'status':'REJECTED','case':'DELETED_OCCURRENCE_AND_REHASHED','reason':str(exc)}
        else:raise ValueError('NEGATIVE_NOT_REJECTED')
        representative={'files':a['files'],'fragments':a['fragments'],'repeatProjectionIdEqual':True,'portableVerification':portable,'negative':negative,
                        'scope':'Representative original PR-03 delivery; does not claim full 94-file repeat/move runs'}
    input_after={p:hashfile(index/p) for p in input_before}
    if input_before!=input_after:raise ValueError('INPUT_INDEX_OR_METADATA_CHANGED')
    budgets=report['budgets'];file_met=sum(b['kind']=='FILE' and b['mandatoryTokens']['markdown']<=manifest['fileBudget'] for b in budgets)
    fragment_total=sum(b['kind']=='FRAGMENT' for b in budgets);fragment_met=sum(b['kind']=='FRAGMENT' and b['mandatoryTokens']['markdown']<=manifest['fragmentBudget'] for b in budgets)
    leven=next((r for r in matrix if r['file'].endswith('LevenshteinDistanceTest.java')),None)
    accepted=bool(leven and leven['afterMarkdownTokens']<=manifest['fileBudget'] and fragment_met==fragment_total)
    result={'developmentStatus':'FIRST_IMPLEMENTATION','engineeringChecks':'PASS','optimizationAcceptance':'ACCEPTED' if accepted else 'NOT_ACCEPTED_BUDGET_TARGETS_UNMET',
            'designScope':'Static material processing and verified reading files only','fullProjection':str(projected),'projectionId':manifest['projectionId'],
            'sourceSnapshotId':manifest['sourceSnapshotId'],'compilerEvidenceRevision':manifest['compilerEvidenceRevision'],
            'files':len(files),'fragments':len(units),'staticFileStatuses':report['fileStatuses'],'normalization':report['normalization'],
            'fullVerification':full_verification,'verificationReuseScope':verification_reuse,
            'budgets':{'fileTarget':manifest['fileBudget'],'fragmentTarget':manifest['fragmentBudget'],'fileMandatoryWithin':file_met,'fileTotal':len(files),
                       'fragmentMandatoryWithin':fragment_met,'fragmentTotal':fragment_total,'statuses':report['budgetStatuses'],'baselineLevenshtein':leven},
            'bindingReview':{'remaining':review['remaining'],'categories':review['categories'],'promoted':review['promoted']},
            'representativeRepeatMoveNegative':representative,'inputHashesBefore':input_before,'inputHashesAfter':input_after,
            'agentInvoked':False,'targetProjectRequired':False,'tokenMeasurement':'File text via cl100k_base only; shared/source upper bounds separately reported; no API measurement',
            'seconds':round(time.monotonic()-started,3)}
    core.write(out/'acceptance.json',result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',required=True);p.add_argument('--index',required=True);p.add_argument('--output',required=True);p.add_argument('--projection');p.add_argument('--sample-bundle');a=p.parse_args()
    result=run(a.bundle,a.index,a.output,a.projection,a.sample_bundle)
    print(json.dumps({k:v for k,v in result.items() if k not in {'fullVerification','inputHashesBefore','inputHashesAfter'}},ensure_ascii=True,indent=2))
