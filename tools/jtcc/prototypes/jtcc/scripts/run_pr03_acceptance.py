"""Reproduce static PR-03 acceptance from an existing compiler-evidence snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time
import zipfile
import jtcc as core
from static_delivery import export_context,hashfile
from static_delivery_verify import verify_bundle


def run(evidence,output):
    evidence=Path(evidence).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(evidence) or evidence.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    out.mkdir(parents=True);started=time.monotonic()
    frozen=['project.json','scope.lock.json','compiler-evidence.json','index/semantic.db']
    before={p:hashfile(evidence/p) for p in frozen}
    results={};verifications={}
    for name,policy in [('members','members'),('members-repeat','members'),('whole-file','file')]:
        results[name]=export_context(evidence,out/name,policy);verifications[name]=verify_bundle(out/name)
    if results['members']['deliveryId']!=results['members-repeat']['deliveryId']:raise ValueError('REPEAT_DELIVERY_MISMATCH')
    archive=out/'JTCC_PR03_static_context.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted((out/'members').rglob('*')):
            if path.is_file():z.write(path,path.relative_to(out/'members').as_posix())
    # The extracted package is verified without querying the evidence index.
    portable=out/'portable';portable.mkdir()
    with zipfile.ZipFile(archive) as z:z.extractall(portable)
    verifications['portable']=verify_bundle(portable)
    negative=out/'negative-corrupted';shutil.copytree(out/'members',negative)
    fragment=next((negative/'fragments').glob('*/source.java'),None)
    if fragment is None:fragment=next((negative/'materials/source').rglob('*.java'))
    fragment.write_bytes(fragment.read_bytes()+b'\n// controlled corruption\n')
    rejected=[]
    def expect_rejected(kind):
        try:verify_bundle(negative)
        except (ValueError,KeyError) as exc:rejected.append({'case':kind,'status':'REJECTED','reason':str(exc)});return
        raise ValueError('NEGATIVE_CASE_NOT_REJECTED: '+kind)
    expect_rejected('CORRUPTED_ARTIFACT')
    # Even a rewritten inventory cannot disguise inconsistent source bytes.
    manifest=core.read(negative/'manifest.json');relative=fragment.relative_to(negative).as_posix()
    for item in manifest['artifacts']:
        if item['path']==relative:item.update(sha256=hashfile(fragment),bytes=fragment.stat().st_size)
    manifest['deliveryId']=core.digest({k:v for k,v in manifest.items() if k!='deliveryId'});core.write(negative/'manifest.json',manifest)
    expect_rejected('REHASHED_INCONSISTENT_SOURCE')
    after={p:hashfile(evidence/p) for p in frozen}
    if before!=after:raise ValueError('FROZEN_INPUT_CHANGED')
    contexts=[core.read(p) for p in (out/'members/files').glob('*/file.ctx.json')]
    summary={'status':'PASS','scope':'STATIC_MATERIAL_DELIVERY_ONLY','sourceSnapshotId':core.read(evidence/'project.json')['snapshot'],
             'compilerEvidenceRevision':core.read(evidence/'compiler-evidence.json')['evidenceRevision'],
             'exports':results,'verifications':verifications,'negativeCases':rejected,'inputHashesBefore':before,'inputHashesAfter':after,
             'repeatDeliveryIdEqual':True,'translationStatePresentInInput':(evidence/'translation-state').exists(),
             'testDeclarations':sum(len(c['testContracts']) for c in contexts),
             'criticalReferences':len({r['referenceId'] for c in contexts for contract in c['testContracts'] for r in contract['references']}),
             'criticalGaps':sum(len(contract['gaps']) for c in contexts for contract in c['testContracts']),
             'zip':{'path':str(archive),'sha256':hashfile(archive),'bytes':archive.stat().st_size},
             'agentInvoked':False,'targetCompilation':'NOT_PERFORMED','testsExecuted':'NOT_PERFORMED','seconds':round(time.monotonic()-started,3)}
    core.write(out/'acceptance.json',summary);return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--index',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    print(json.dumps(run(args.index,args.output),ensure_ascii=True,indent=2))
