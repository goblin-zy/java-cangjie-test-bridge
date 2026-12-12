"""One-command static publication. No model, translator or target project execution."""
import argparse,fnmatch,hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path,PureWindowsPath
import jtcc as core


def safe_file(root,name):
    if not isinstance(name,str) or not name or '\\' in name or PureWindowsPath(name).drive or Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('INVALID_CONSUMER_PATH')
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():raise ValueError('MISSING_CONSUMER_FILE:'+name)
    return p


def consumer_check(bundle):
    root=Path(bundle);m=core.read(root/'manifest.json');plan=core.read(root/'read-plan-v2.json');model=core.read(root/'expanded/projection-map.json')
    if m['contentId']!=core.digest({k:v for k,v in m.items() if k!='contentId'}):raise ValueError('CONSUMER_MANIFEST_ID')
    units=model['partition']['units'];ids=[u['id'] for u in units]
    if len(ids)!=len(set(ids)) or set(plan['delta'])!={'file',*ids}:raise ValueError('CONSUMER_SLOT_ID_MISMATCH')
    skeleton=(root/'expanded/source.skeleton.java').read_bytes().decode('utf-8')
    if model['partition']['policy']!='WHOLE_FILE':
        restored=skeleton
        for unit in units:
            if skeleton.count(unit['sourcePlaceholder'])!=1:raise ValueError('CONSUMER_SKELETON_SLOT_MISMATCH')
            body=safe_file(root,'expanded/fragments/'+unit['id']+'/source.java').read_bytes().decode('utf-8')
            restored=restored.replace(unit['sourcePlaceholder'],body)
        if restored!=safe_file(root,'expanded/source.java').read_bytes().decode('utf-8'):raise ValueError('CONSUMER_SOURCE_ROUNDTRIP')
    tasks={'skeleton':plan['skeleton'],**plan['delta']};result={}
    for tid,task in tasks.items():
        paths=task['required']
        if len(paths)!=len(set(paths)):raise ValueError('CONSUMER_DUPLICATE_REQUIRED_FILE')
        rows=[]
        for name in paths:
            p=safe_file(root,name);raw=p.read_bytes();raw.decode('utf-8')
            h=hashlib.sha256(raw).hexdigest()
            if m['artifacts'].get(name)!=h:raise ValueError('CONSUMER_REQUIRED_HASH')
            rows.append({'path':name,'sha256':h,'bytes':len(raw)})
        if not any(p.endswith('.java') for p in paths):raise ValueError('CONSUMER_SOURCE_REQUIRED')
        result[tid]={'required':paths,'loaded':rows}
    return {'status':'PASS_CONSUMER_PROTOCOL_ONLY','slots':ids,'tasks':result,'auditReadsPartitionAndSources':True,'consumerTasksLoadOnlyRequired':True,'execution':'NO_AGENT_NO_TARGET_EXECUTION'}


def verify_release(directory,index=None,expected_scope=None):
    root=Path(directory).resolve();delivery=core.read(root/'delivery-index.json');results=[]
    from release_scope import validate_scope
    scope=validate_scope(root,delivery,core.read(expected_scope) if expected_scope else None,index)
    if not delivery['status'].startswith('READY') or not delivery['files']:raise ValueError('RELEASE_NOT_DISPATCHABLE')
    seen=set()
    for f in delivery['files']:
        if not f['status'].startswith('READY') or f['fileId'] in seen:raise ValueError('RELEASE_FAILED_OR_DUPLICATED_FILE')
        seen.add(f['fileId']);bundle=safe_file(root,f['bundlePath']+'/manifest.json').parent
        m=core.read(bundle/'manifest.json');model=core.read(bundle/'expanded/projection-map.json');plan=core.read(bundle/'read-plan-v2.json')
        if (f['fileId'],f['sourcePath'],f['contentId'])!=(model['fileId'],model['path'],m['contentId']):raise ValueError('RELEASE_FILE_IDENTITY_MISMATCH')
        if f['skeletonTask']!=plan['skeleton'] or f['fragmentTasks']!={k:v for k,v in plan['delta'].items() if k!='file'} or f['fileTask']!=plan['delta']['file']:raise ValueError('RELEASE_TASK_PLAN_MISMATCH')
        if index:
            from agent_context.delta_verify import verify_delta
            verify_delta(index,bundle)
        results.append({'fileId':f['fileId'],'consumer':consumer_check(bundle)})
    return {'status':'PASS_STATIC_AND_CONSUMER_PROTOCOL' if index else 'PASS_CONSUMER_PROTOCOL_ONLY','files':results,'scope':scope,'model':'NOT_RUN'}


def publish(args):
    out=Path(args.output).resolve();inputs=[Path(p).resolve() for p in [args.index,args.project,args.source_links] if p]
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in inputs):raise ValueError('OUTPUT_NOT_NEW_OR_DISJOINT')
    out.parent.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(prefix='.jtcc-release-',dir=out.parent));records=[];files=[]
    def run(name,argv):
        logs=stage/'diagnostics';logs.mkdir(exist_ok=True);t=time.perf_counter()
        with (logs/(name+'.stdout.log')).open('wb') as stdout,(logs/(name+'.stderr.log')).open('wb') as stderr:
            try:code=subprocess.run([sys.executable,*map(str,argv)],stdout=stdout,stderr=stderr,timeout=1800).returncode
            except subprocess.TimeoutExpired:code=None
        record={'step':name,'command':[sys.executable,*map(str,argv)],'exitCode':code,'seconds':round(time.perf_counter()-t,3),'status':'TIMEOUT' if code is None else 'EXITED'}
        records.append(record);core.write(logs/'steps.json',records)
        if code!=0:raise ValueError('STATIC_STAGE_FAILED:'+name)
    cli=Path(__file__).with_name('jtcc.py');index=Path(args.index).resolve() if args.index else None;failure=None
    try:
        run('preflight',[cli,'delta-preflight'])
        if args.project:
            index=stage/'input/compiler';analysis=stage/'input/analysis'
            argv=[cli,'analyze','--project',args.project,'--output',analysis,'--mode',args.mode]
            if args.release:argv+=['--release',args.release]
            if args.maven:argv+=['--maven',args.maven]
            if args.source_encoding:argv+=['--source-encoding',args.source_encoding]
            for cp in args.classpath:argv+=['--classpath',cp]
            for profile in args.profile:argv+=['--profile',profile]
            for selector in args.select_test:argv+=['--select-test',selector]
            run('analyze',argv);run('compiler',[cli,'compiler-evidence','--index',analysis,'--output',index])
        project=core.read(index/'project.json')
        selectors=args.select_test or project.get('scopeLock',{}).get('translationFiles',[])
        if not selectors:raise ValueError('EXPLICIT_TEST_SELECTION_REQUIRED')
        from release_scope import resolve_scope
        expectation=core.read(args.expected_scope) if getattr(args,'expected_scope',None) else None
        scope=resolve_scope(index,selectors,expectation);core.write(stage/'scope-lock.json',scope)
        roles={r['path']:r['role'] for r in scope['files']};selected=set(roles)
        for number,path in enumerate(sorted(selected)):
            fid=core.digest([project['snapshot'],path])[:24];work=stage/'work'/fid;work.mkdir(parents=True);bundle=stage/'files'/fid
            entry={'fileId':fid,'sourcePath':path,'scopeRole':roles[path],'bundlePath':'files/'+fid,'status':'FAILED','verificationStatus':'FAIL'}
            files.append(entry)
            try:
                steps=[('d2',['assertion-facts','--file',path,'--output',work/'d2']),('d3',['trace-origins','--assertions',work/'d2','--output',work/'d3']),('d4',['build-contract','--origins',work/'d3','--output',work/'d4'])]
                for name,argv in steps:run(fid+'-'+name,[cli,argv[0],'--index',index,*argv[1:]])
                if args.source_links:
                    # The proof must match this exact D4; the independent verifier rejects wrong-file reuse.
                    run(fid+'-d5',[cli,'build-business','--index',index,'--contract',work/'d4','--output',work/'d5','--source-links',args.source_links])
                else:run(fid+'-d5',[cli,'build-business','--index',index,'--contract',work/'d4','--output',work/'d5'])
                run(fid+'-d6',[cli,'build-reading','--index',index,'--business',work/'d5','--file',path,'--output',work/'d6'])
                run(fid+'-d7',[cli,'build-delta','--index',index,'--reading',work/'d6','--output',bundle])
                run(fid+'-verify',[cli,'verify-delta','--index',index,'--bundle',bundle])
                smoke=consumer_check(bundle);core.write(stage/'diagnostics'/(fid+'-consumers.json'),smoke)
                plan=core.read(bundle/'read-plan-v2.json');report=core.read(bundle/'report.json');contract=core.read(work/'d4/contract.json')
                gaps=not report['fileTests'] or report['requiredFallbackTasks']>0 or any(t['coverageGaps'] or t['discoveryBoundaries'] for t in contract['tests'])
                entry.update(fileId=core.read(bundle/'expanded/projection-map.json')['fileId'],status='READY_WITH_GAPS' if gaps else 'READY_SUPPORTED',verificationStatus='PASS_STRUCTURAL_ONLY',
                    contentId=core.read(bundle/'manifest.json')['contentId'],skeletonTask=plan['skeleton'],fragmentTasks={k:v for k,v in plan['delta'].items() if k!='file'},
                    fileTask=plan['delta']['file'],gaps=report['requiredFallbackTasks'],budget=core.read(bundle/'budget-report.json')['softTargetStatus'],
                    confirmedTests=report['fileTests'],interpretedAssertions=sum(len(t['assertions']) for t in contract['tests']),
                    discoveryStatus='CONFIRMED_DIRECT_DECLARATIONS' if report['fileTests'] else 'NO_CONFIRMED_TEST_DECLARATIONS_SOURCE_ONLY')
                if args.export_evidence:run(fid+'-evidence',[cli,'export-delta-evidence','--index',index,'--bundle',bundle,'--output',stage/'evidence'/fid])
            except Exception as error:entry.update(status='FAILED',verificationStatus='FAIL',error=str(error))
    except Exception as error:failure=str(error)
    status='BLOCKED' if failure else 'FAILED' if any(f['status']=='FAILED' for f in files) else 'READY_WITH_GAPS' if any(f['status']=='READY_WITH_GAPS' for f in files) else 'READY_SUPPORTED'
    core.write(stage/'delivery-index.json',{'schemaVersion':'jtcc-static-agent-release-v1','sourceSnapshotId':core.read(index/'project.json')['snapshot'] if index and (index/'project.json').is_file() else None,
        'requestedSelectors':selectors if 'selectors' in locals() else args.select_test,'files':files,'status':status,'error':failure,
        'scopeContentId':scope['contentId'] if 'scope' in locals() else None})
    core.write(stage/'acceptance.json',{'status':status,'files':len(files),'failed':sum(f['status']=='FAILED' for f in files),'modelUsage':None,'translation':'NOT_RUN','consumerProtocol':'PASS' if files and all(f['status']!='FAILED' for f in files) else 'NOT_COMPLETE'})
    core.md(stage/'START_HERE.md','# 静态 Agent 交付\n\n状态：'+status+'。先读取 delivery-index.json，只有 READY_* 文件可派发。\n\n骨架消费者读取 skeletonTask.required；片段消费者按 fragmentId 读取 fragmentTasks[id].required，保持顺序，包含全部必要回退。槽位与 source.skeleton.java 一致。目标 API、槽位映射及仓颉骨架版本由总控另行提供。READY_WITH_GAPS 不代表完整语义支持。\n\n这是静态材料交付，没有执行模型或目标工程；预算软超限单列。诊断和实际命令在 diagnostics/。\n')
    os.replace(stage,out);return 0 if status.startswith('READY') else 2


def main():
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group(required=True);group.add_argument('--project');group.add_argument('--index');group.add_argument('--verify-release')
    p.add_argument('--verify-index');p.add_argument('--output');p.add_argument('--select-test',action='append',default=[]);p.add_argument('--mode',choices=['STATIC_ONLY','BUILD_MODEL'],default='STATIC_ONLY')
    p.add_argument('--release',type=int);p.add_argument('--maven');p.add_argument('--source-encoding');p.add_argument('--classpath',action='append',default=[]);p.add_argument('--profile',action='append',default=[])
    p.add_argument('--source-links');p.add_argument('--expected-scope');p.add_argument('--export-evidence',action='store_true');args=p.parse_args()
    if args.verify_release:print(json.dumps(verify_release(args.verify_release,args.verify_index,args.expected_scope),ensure_ascii=False));return 0
    if not args.output:p.error('--output is required for publication')
    return publish(args)


if __name__=='__main__':raise SystemExit(main())
