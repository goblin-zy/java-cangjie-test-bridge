"""Shared pointers to existing two-layer materials; no duplicated source or facts."""
from pathlib import Path
import sys
from cj_context import tool as t
from .task_context import material_path


def describe(mode, output, java=None, task_id=None, native=None, comparison=None):
    output=Path(output)
    roles={'skeleton':[],'fragment':[],'native':[]}
    queries=[];tasks=[]
    if mode in ('java_before','before'):
        roles['skeleton']=['inputs/skeleton-agent-input.md']
        if (output/'inputs/fragment-agent-input.md').is_file():roles['fragment']=['inputs/fragment-agent-input.md']
        tasks=[task_id]
        queries.append(dict(language='JAVA',argv=['-m','r06','query','--output',material_path(java,output),'--resource','contract:'+task_id]))
        if mode=='before':
            queries.append(dict(language='CANGJIE',argv=['-m','cj_context.tasks','read','--bundle','context','--task',task_id]))
    elif mode=='native':
        index=t.load(Path(native)/'context-index.json')
        prefix=material_path(native,output)
        roles['native']=[str(Path(prefix)/row['primary']).replace('\\','/') for row in index['tests']]
        tasks=[row['id'] for row in index['tests']]
        for row in index['tests']:
            queries.append(dict(language='CANGJIE',argv=['-m','cj_native','read','--bundle',prefix,'--test',row['id'],'--view','contract']))
    else:
        roles['comparison']=['comparison.json']
        tasks=[row['java'] for row in comparison['tests']]
        for row in comparison['tests']:
            queries.append(dict(language='CANGJIE',argv=['-m','cj_native','read','--bundle',material_path(native,output),'--test',row['native'],'--view','contract']))
            queries.append(dict(language='JAVA',argv=['-m','r06','query','--output',material_path(java,output),'--resource','contract:'+row['java']]))
    launcher=dict(python=sys.executable,script=str(Path(__file__).with_name('query_run.py').resolve()),runDirectory=str(output.resolve()),moduleRoot=str(Path(__file__).resolve().parents[1]),defaultView='summary')
    public=[]
    for row in queries:
        args=row['argv'];flag='--resource' if row['language']=='JAVA' else '--test' if '--test' in args else '--task'
        identity=args[args.index(flag)+1]
        if flag=='--resource':identity=identity.split(':',1)[1]
        public.append(dict(language=row['language'],argv=['-m','jtcc','query','--root','.', '--language',row['language'],'--task',identity]))
    return dict(schema='jtcc-consumption-v1',tasks=tasks,primary=roles,lookup=dict(runFrom='RUN_DIRECTORY',pythonArgv=queries,publicPythonArgv=public,launcher=launcher),
                layers=2,unknownPolicy='Keep source and explicit gaps; comparison is not equivalence.')
