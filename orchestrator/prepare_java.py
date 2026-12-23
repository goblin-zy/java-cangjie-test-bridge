"""Thin source-to-material preparation. Calls existing tools; no model or target SDK."""
import argparse,json,os,subprocess,sys,tempfile
from pathlib import Path
from cj_context import tool as t


def prepare(request,output):
    request=Path(request).resolve();root=request.parent;r=t.load(request);output=Path(output).resolve()
    if r.get('strategy') in ('source','light','auto') or r.get('mode')=='business':
        from source_context.tool import prepare as source_prepare
        return source_prepare(request,output)
    if 'strategy' in r and r['strategy']!='full':raise ValueError('INVALID_ANALYSIS_STRATEGY')
    if output.exists():raise ValueError('NEW_PREPARATION_OUTPUT_REQUIRED')
    def path(key):return (root/r[key]).resolve()
    project=path('project');files=r.get('files')
    if not isinstance(files,list) or not files or any(not isinstance(f,str) for f in files) or len(files)!=len(set(files)):raise ValueError('EXPLICIT_UNIQUE_FILES_REQUIRED')
    for f in files:
        if not t.safe(project,f).is_file():raise ValueError('SOURCE_FILE_MISSING')
    analysis=r.get('analysis',{});repo=Path(__file__).resolve().parents[1];env=os.environ.copy();env['PYTHONUTF8']='1'
    if analysis.get('javaHome'):
        home=(root/analysis['javaHome']).resolve();env['JAVA_HOME']=str(home);env['PATH']=str(home/'bin')+os.pathsep+env.get('PATH','')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.prepare-java-',dir=output.parent) as tmp:
        stage=Path(tmp)/'ready';stage.mkdir();commands=[]
        def call(argv,label):
            q=subprocess.run(argv,cwd=repo,env=env,capture_output=True)
            (stage/(label+'.stdout.log')).write_bytes(q.stdout);(stage/(label+'.stderr.log')).write_bytes(q.stderr)
            commands.append(dict(argv=argv,exitCode=q.returncode))
            if q.returncode:
                failure=output.with_name(output.name+'.failure.json')
                if not failure.exists():t.save(failure,dict(stage=label,argv=argv,exitCode=q.returncode,stdout=q.stdout.decode('utf-8',errors='replace'),stderr=q.stderr.decode('utf-8',errors='replace'),analysis=analysis,javaHome=env.get('JAVA_HOME'),cwd=str(repo)))
                raise ValueError(label.upper()+'_FAILED:'+str(failure)+':'+q.stdout.decode('utf-8',errors='replace')[-1500:]+q.stderr.decode('utf-8',errors='replace')[-1500:])
        cmd=[sys.executable,'-m','r06','generate','--project',str(project),'--output',str(stage/'java'),
             '--source-encoding',analysis.get('encoding','UTF-8')]
        if 'release' in analysis:cmd+=['--release',str(analysis['release'])]
        for f in files:cmd+=['--file',f]
        for cp in analysis.get('classpath',[]):cmd+=['--classpath',str((root/cp).resolve())]
        call(cmd,'analysis')
        java=Path(env['JAVA_HOME'])/'bin'/('java.exe' if os.name=='nt' else 'java') if env.get('JAVA_HOME') else 'java'
        extractor=repo/'tools/java-skeleton-extractor/src/JavaTestSkeletonExtractor.java'
        entries=[]
        for i,f in enumerate(files):
            rel='extraction/'+str(i);call([str(java),str(extractor),'--input',str(t.safe(project,f)),'--output',str(stage/rel)],'extraction-'+str(i))
            entries.append(dict(file=f,root=rel))
        index=t.load(stage/'java/context-index.json');tasks=[]
        for f in index['fragments']:
            # Do not turn field/class declarations into test tasks.
            from cj_context.java_tasks import task_data
            try:data=task_data(stage/'java',f['fragmentId'])
            except ValueError as e:
                if str(e)=='ONE_COMPLETE_TEST_REQUIRED':continue
                raise
            from cj_context.java_tasks import external_identity
            matches=[]
            for item in entries:
                try:external_identity(data,stage/item['root']);matches.append(item)
                except ValueError as e:
                    if str(e)!='EXTERNAL_MEMBER_RANGE_IDENTITY':raise
            if len(matches)!=1:raise ValueError('UNIQUE_PREPARED_EXTRACTION_REQUIRED')
            name='requests/'+f['fragmentId']+'.json'
            t.save(stage/name,dict(mode='java_before',java='../java',task=f['fragmentId'],extraction='../'+matches[0]['root']))
            tasks.append(dict(id=f['fragmentId'],name=data['test']['name'],request=name))
        if not tasks:raise ValueError('NO_COMPLETE_TEST_TASKS')
        result=dict(status='PREPARED',java='java',tasks=tasks,commands=commands,modelInvocation='NOT_RUN',coverage='DISABLED',next='Run a skeleton request, then supply validated slotMap+skeleton for fragment assembly.')
        t.save(stage/'preparation.json',result)
        stage.rename(output)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--request',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    try:result=prepare(a.request,a.output);code=2 if result.get('status')=='BLOCKED' else 0
    except (ValueError,OSError,KeyError) as e:result=dict(status='BLOCKED',reason=str(e));code=2
    sys.stdout.buffer.write(t.encode_response(result));return code


if __name__=='__main__':raise SystemExit(main())
