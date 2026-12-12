"""Minimum frozen data for offline origin rechecking, without JDK/JavaParser classes."""
import os
from pathlib import Path
import shutil
import jtcc as core
from agent_context.expression_facts import hashfile
from agent_context.origin_verify import verify_origins


def export_origin_evidence(index,bundle,output):
    index=Path(index).resolve();bundle=Path(bundle).resolve();out=Path(output).resolve()
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in [index,bundle]):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    verify_origins(index,bundle);project=core.read(index/'project.json');before=hashfile(index/'index/semantic.db')
    out.parent.mkdir(parents=True,exist_ok=True)
    with core.staging_directory(out.parent) as temporary:
        stage=Path(temporary)/'published';stage.mkdir();frozen=stage/'index-snapshot';(frozen/'index').mkdir(parents=True)
        for name in ['project.json','compiler-evidence.json']:shutil.copy2(index/name,frozen/name)
        shutil.copy2(index/'index/semantic.db',frozen/'index/semantic.db')
        for name,expected in project['sourceHashes'].items():
            path=core.safe(index/'source',name)
            if hashfile(path)!=expected:raise ValueError('SOURCE_HASH_MISMATCH')
            target=core.safe(frozen/'source',name);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
        dependencies={}
        for env in project['environments']:
            for artifact in env.get('artifactVerification',{}).get('artifacts',[]):
                if artifact['status']!='VERIFIED':continue
                sha=artifact['sha256'];mirror=index/'dependencies'/(sha+'.jar');source=mirror if mirror.is_file() else Path(artifact['path'])
                if hashfile(source)!=sha:raise ValueError('DEPENDENCY_HASH_MISMATCH')
                destination=frozen/'dependencies'/(sha+'.jar');destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,destination)
                dependencies[sha]={'originalPath':artifact['path'],'mirror':destination.relative_to(frozen).as_posix()}
        core.write(frozen/'dependencies/manifest.json',dependencies)
        shutil.copytree(bundle,stage/'origins')
        if hashfile(index/'index/semantic.db')!=before or hashfile(frozen/'index/semantic.db')!=before:raise ValueError('FROZEN_DATABASE_COPY_MISMATCH')
        manifest={'schemaVersion':'jtcc-origin-evidence-v1','index':'index-snapshot','origins':'origins','inputDatabaseSha256':before,
                  'sourceSnapshotId':project['snapshot'],'mode':'OFFLINE_RECHECK_DATA; NOT_STANDALONE_APPLICATION',
                  'artifacts':{p.relative_to(stage).as_posix():hashfile(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
        manifest['contentId']=core.digest(manifest);core.write(stage/'evidence-manifest.json',manifest);os.replace(stage,out)
    return {'status':'EXPORTED','sourceSnapshotId':project['snapshot'],'files':len(manifest['artifacts']),'inputUnchanged':True}


def verify_origin_evidence(bundle,golden=None):
    root=Path(bundle).resolve();manifest=core.read(root/'evidence-manifest.json')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('EVIDENCE_MANIFEST_ID_MISMATCH')
    for name,expected in manifest['artifacts'].items():
        if hashfile(core.safe(root,name))!=expected:raise ValueError('EVIDENCE_ARTIFACT_HASH_MISMATCH')
    return verify_origins(core.safe(root,manifest['index']),core.safe(root,manifest['origins']),golden)
