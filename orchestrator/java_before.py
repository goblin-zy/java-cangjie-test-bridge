"""Java-only initial translation assembly. No target business material is required."""
import json
import tempfile
import time
from pathlib import Path
from cj_context import tool as t
from cj_context.java_tasks import task_data, external_identity
from .slot_handoff import validate
from .task_context import material_path


def run(request, root, output):
    if request.get('java') and t.load((root/request['java']).resolve()/'context-index.json').get('schema')=='jtcc-source-context-v1':
        from source_context.assembly import run as source_run
        return source_run(request,root,output)
    started=time.perf_counter();timings={}
    def measured(label,function,*args):
        begin=time.perf_counter()
        try:return function(*args)
        finally:timings[label]=timings.get(label,0.0)+time.perf_counter()-begin
    if any(not isinstance(request.get(k),str) or not request[k] for k in ('java','task','extraction')):
        raise ValueError('JAVA_TASK_EXTRACTION_REQUIRED')
    def path(name):
        return (root/request[name]).resolve() if request.get(name) else None
    java, extraction = path('java'), path('extraction')
    from .source_handoff import verify_extraction
    extraction_proof=measured('sourceVerification',verify_extraction,extraction)
    data = task_data(java, request['task'])
    member = external_identity(data, extraction)
    fragment = data['fragment']
    body = data['source'][fragment['byteSpan']['start']:fragment['byteSpan']['end']].decode('utf-8')
    if member['original_body'] != body:
        raise ValueError('EXTERNAL_BODY_HASH_MISMATCH')
    if bool(path('slotMap')) != bool(path('skeleton')):
        raise ValueError('SLOT_AND_SKELETON_TOGETHER')
    slot = validate(member, path('slotMap'), path('skeleton')) if path('slotMap') else None
    primary = t.safe(java, fragment['primary']).read_bytes()
    if t.sha(primary) != fragment['primaryHash']:
        raise ValueError('JAVA_PRIMARY_HASH')
    if primary.decode().count(body) != 1:
        raise ValueError('COMPLETE_BODY_ONCE_REQUIRED')
    metadata = t.load(extraction/'members.json')
    skeleton_file = next(f['skeleton_file'] for f in metadata['files']
                         if f['original_file']==member['source_location']['file'])
    header = 'Current task: '+request['task']+'\nCurrent source member: '+member['id']+'\n'
    header += 'Java material root: '+material_path(java,output/'inputs')+'\n'
    query = 'python "'+str(Path(__file__).with_name('query_run.py').resolve())+'" --run ".." --language JAVA --test "'+request['task']+'" --view summary'
    boundary = '\nPreserve assertion direction, fixtures, fields, helpers, exceptions and deferred Lambda execution. Static gaps remain unknown. Runtime observations do not establish assertion causality, order, counts, parameters, final values, complete branches or translation correctness.\n'
    class_identity=member['owner'];reuse_key=t.sha((fragment['sourceHash']+'\0'+class_identity).encode())
    sk='Source class: '+class_identity+'\nClass material key: '+reuse_key+'\n'
    sk+='Translate declarations only; preserve all members and create mapped body slots. Reuse this class input across its test tasks.\n'
    sk+=t.safe(extraction,skeleton_file).read_text(encoding='utf-8')+'\nMember roles:\n'
    for item in metadata['members']:
        if item['owner']==class_identity:sk+='- '+item['name']+': '+item['role']+'; '+(item.get('signature_source') or item.get('declaration') or item['kind']).strip()+'\n'
    sk+='\nOriginal type, generic, annotation and field syntax is retained. External annotation identity, inherited fixture behavior and initialization effects may remain unresolved. Query detailed material through the run metadata when needed.\n'
    payload = {'inputs/skeleton-agent-input.md':sk.encode('utf-8')}
    evidence = {'status':'DISABLED'}
    selection = None
    if slot:
        text = header+'\nTranslate the complete current Java test into the validated target slot.\nSlot:\n'+json.dumps(slot,ensure_ascii=False,indent=2)
        text += '\nTarget test skeleton:\n'+path('skeleton').read_text(encoding='utf-8')
        text += '\nJava primary:\n'+primary.decode()+boundary+'\nQuery from this input directory:\n'+query+'\n'
        if path('dynamicJava'):
            from coverage_adapter.java_verified import verified
            from coverage_adapter.java_source import index
            from coverage_adapter.java_selection import choose
            from coverage_adapter.common import EvidenceError
            import xml.etree.ElementTree as ET
            try:
                if not path('project'):raise EvidenceError('PROJECT_REQUIRED_FOR_DYNAMIC_SELECTION')
                data['_java']=java
                run,hits=measured('evidenceVerification',verified,path('dynamicJava'),data,path('project'))
                from coverage_adapter.common import object_,require
                analysis=object_(request.get('analysis',{}),'ANALYSIS')
                require(isinstance(analysis.get('classpath',[]),list) and all(isinstance(x,str) for x in analysis.get('classpath',[])),'INVALID_ANALYSIS_CLASSPATH')
                declarations=measured('hitMapping',index,path('project'),list(run['businessSources']),analysis)
                if any(v['sourceSha256']!=run['businessSources'][v['file']] for v in declarations.values()):
                    raise EvidenceError('BUSINESS_SOURCE_CHANGED_DURING_INDEX')
                selection,extra=measured('selection',choose,data,path('project'),declarations,hits,primary.decode(),run)
                evidence=dict(status='AVAILABLE',hit=len(hits),mapped=len(selection['mapped']),unmapped=len(selection['unmapped']),
                              promoted={k:v['reason'] for k,v in selection['mapped'].items() if v['dynamicPromoted']},
                              trustBoundary='Unsigned captured build chain; coordinated replacement of all original artifacts is not authenticated.')
                text+=extra
                promoted=[k for k,v in selection['mapped'].items() if v['dynamicPromoted']]
                if promoted:
                    text+='\nObserved declaration query: python -m orchestrator.java_member --run ".." --project "'+material_path(path('project'),output/'inputs')+'" --member "'+promoted[0]+'"\n'
            except (EvidenceError,OSError,KeyError,ValueError,ET.ParseError) as exc:
                evidence=dict(status='UNAVAILABLE',reason=str(exc))
        # The query command is stable for disabled and unavailable evidence.
        text+='\nQuery one static contract or member at a time; do not read an entire index.\n'
        payload['inputs/fragment-agent-input.md'] = text.encode('utf-8')
    response = dict(mode='java_before',status='PARTIAL_STATIC',denominator=dict(tests=1,assertions=len(data['assertions'])),
                    entry='inputs/fragment-agent-input.md' if slot else 'inputs/skeleton-agent-input.md',result=dict(task=request['task'],sourceMember=member['id'],fragmentInput=bool(slot),
                    skeletonEntry='inputs/skeleton-agent-input.md',skeletonReuseKey=reuse_key,fragmentEntry='inputs/fragment-agent-input.md' if slot else None),evidence=evidence)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.java-before-',dir=output.parent) as temporary:
        stage = Path(temporary)/'ready';stage.mkdir()
        for name,raw in payload.items():
            dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        protected={}
        if slot:
            protected={'lookup/handoff-slot.json':t.encode_response(slot),'lookup/handoff-target.cj':path('skeleton').read_bytes()}
            for name,raw in protected.items():
                dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        if selection is not None:
            response['selection']='lookup/selection.json'
            t.save(stage/'lookup/selection.json',selection)
        from .consumption import describe
        # Resolve external roots against the final directory, not the temporary stage.
        response['materials']=describe('java_before',output,java,request['task'])
        response['materials']['primary']['fragment']=['inputs/fragment-agent-input.md'] if slot else []
        t.save(stage/'assembly-manifest.json',dict(handoffVersion=2,extractionProof=extraction_proof,task=request['task'],javaSnapshot=data['index']['snapshot'],sourceMember=member['id'],sourceHash=fragment['sourceHash'],targetSlot=slot,
            targetSkeletonSha256=t.sha(path('skeleton').read_bytes()) if slot else None,files={k:t.sha(v) for k,v in {**payload,**protected}.items()},selectionSha256=t.sha((stage/'lookup/selection.json').read_bytes()) if selection is not None else None,modelInvocation='NOT_RUN'))
        timings['total']=time.perf_counter()-started
        timings['assembly']=max(0,timings['total']-sum(v for k,v in timings.items() if k!='total'))
        response['timingsSeconds']=timings
        t.save(stage/'result.json',response)
        if output.exists():raise ValueError('PUBLICATION_CONFLICT')
        stage.rename(output)
    return response
