"""Source-first java_before assembly; keeps trusted detail-v1 explicitly unavailable."""
import os,tempfile
from pathlib import Path
from jtcc_detail.core import load,save,sha,safe
from .tool import checked,source_text,SourceText


def skeleton(root,index,row):
    """Preserve original declarations, replacing only real method/constructor bodies."""
    info=index['files'][row['file']];raw=safe(root,'lookup/source/'+row['file']).read_bytes()
    st=SourceText.decode(raw,override=info['encoding']['encoding'])
    edits=[]
    for member in index['members'].values():
        if member['file']==row['file'] and member['kind'] in ('METHOD','CONSTRUCTOR') and member['bodyStart'] is not None:
            a,b=st.byte_span(member['bodyStart'],member['bodyEnd']);edits.append((a,b,('{ /* body slot '+member['id']+' */ }').encode(st.decision['encoding'])))
    for a,b,text in sorted(edits,reverse=True):raw=raw[:a]+text+raw[b:]
    return SourceText.decode(raw,override=st.decision['encoding']).text


def run(request,base,output):
    root=(base/request['java']).resolve();output=Path(output).resolve();index=checked(root)
    tasks=[t for t in index['tasks'] if t['id']==request.get('task')]
    if len(tasks)!=1 or not tasks[0]['skeletonReady']:raise ValueError('UNIQUE_READY_SOURCE_TASK_REQUIRED')
    task=tasks[0];row=index['members'][task['member']]
    source=source_text(root,row)
    member=dict(id=row['id'],source_location=dict(file=row['file'],start_offset_utf16=row['start'],end_offset_utf16=row['end'],byte_start=row['byteStart'],byte_end=row['byteEnd']))
    if bool(request.get('slotMap'))!=bool(request.get('skeleton')):raise ValueError('SLOT_AND_SKELETON_TOGETHER')
    slot=None
    if request.get('slotMap'):
        from orchestrator.slot_handoff import validate
        mapping=(base/request['slotMap']).resolve();target=(base/request['skeleton']).resolve()
        mappings=load(mapping)
        if len(mappings)!=1 or mappings[0].get('source_location')!=member['source_location']:raise ValueError('SLOT_SOURCE_RANGE_MISMATCH')
        slot=validate(member,mapping,target)
    header='# Source declarations\n\nCreate the target class structure and mapped method body slots from these original declarations. Reuse the class material for other tests in this file. Field values and initialization code are retained as syntax; their execution effects are unknown. Annotation names and types are unresolved unless separately checked.\n\n```java\n'
    text=header+skeleton(root,index,row)+'\n```\n\n## Member roles\n'
    for m in index['members'].values():
        if m['file']==row['file']:
            role='test syntax candidate' if m['discovery']!='NON_TEST' else 'fixture candidate' if m['fixture'] else m['kind'].lower()
            text+='- '+m['owner']+'.'+m['signature']+': '+role+'\n'
    text+='\n## Gaps and lookup\nNo trusted type bindings, assertion directions or runtime effects. Detailed semantic contract: unavailable in SOURCE/LIGHT; use a separate FULL run when needed.\n\npython -m jtcc query --root "'+str(output)+'" --view summary\n'
    payload={'inputs/skeleton-agent-input.md':text.encode('utf-8')}
    if slot:
        primary=safe(root,task['primary']).read_bytes().decode('utf-8')
        if primary.count(source)!=1:raise ValueError('COMPLETE_CURRENT_SOURCE_ONCE_REQUIRED')
        text='# Current test translation\n\nFill only the validated target body slot. Preserve all calls, assertions and deferred expressions. Candidate support is not proof of dispatch or assertion roles.\n\n## Target skeleton\n```cangjie\n'+target.read_text(encoding='utf-8')+'\n```\n\n'+primary
        payload['inputs/fragment-agent-input.md']=text.encode('utf-8')
        payload['lookup/handoff-target.cj']=target.read_bytes()
        payload['lookup/handoff-slot.json']=mapping.read_bytes()
    result=dict(mode='java_before',status=task['status'],denominator=dict(tests=1,assertions=None),entry='inputs/fragment-agent-input.md' if slot else 'inputs/skeleton-agent-input.md',result=dict(task=task['id'],sourceMember=row['id'],fragmentInput=bool(slot),skeletonReuseKey=sha((index['snapshot']+'\0'+row['file']).encode()),skeletonEntry='inputs/skeleton-agent-input.md',fragmentEntry='inputs/fragment-agent-input.md' if slot else None),sourceReady=True,skeletonReady=True,fragmentReady=bool(slot),detailReady=False,reasonCodes=task['reasonCodes'],evidence=dict(status='DISABLED'),materials=dict(layers=2,primary=dict(skeleton=['inputs/skeleton-agent-input.md'],fragment=['inputs/fragment-agent-input.md'] if slot else []),lookup=dict(root=os.path.relpath(root,output),command='python -m source_context query --root "'+str(root)+'" --task "'+task['id']+'"',detail='UNAVAILABLE_SOURCE_LIGHT')))
    result['materials']['lookup']['command']='python -m jtcc query --root "'+str(output)+'" --task "'+task['id']+'"'
    result['materials']['lookup']['publicPythonArgv']=[dict(language='JAVA',argv=['-m','jtcc','query','--root','.', '--task',task['id']])]
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.source-before-',dir=output.parent) as tmp:
        stage=Path(tmp)/'ready';stage.mkdir()
        for f,data in payload.items():p=safe(stage,f);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        save(stage/'handoff-source.json',member)
        save(stage/'assembly-manifest.json',dict(schema='jtcc-source-handoff-v1',javaSnapshot=index['snapshot'],task=task['id'],sourceMember=row['id'],sourceHash=row['sourceHash'],targetSlot=slot,modelInvocation='NOT_RUN',files={**{k:sha(v) for k,v in payload.items()},'handoff-source.json':sha((stage/'handoff-source.json').read_bytes())}))
        save(stage/'result.json',result)
        if output.exists():raise ValueError('PUBLICATION_CONFLICT')
        stage.rename(output)
    return result
