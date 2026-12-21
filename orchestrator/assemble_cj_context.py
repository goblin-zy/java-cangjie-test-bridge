"""Offline assembly boundary: no model invocation and no business execution."""
import argparse,json,os
from pathlib import Path
from cj_context import tool as t


def assemble(java,cangjie,extraction,task,out,slot_map=None,target_skeleton=None,assertion_mapping=None,assertion_context=None,expected=None,assertion_expected=None):
    java=Path(java);cj=Path(cangjie);extraction=Path(extraction);out=Path(out)
    if out.exists():raise ValueError('NEW_ASSEMBLY_OUTPUT_REQUIRED')
    if not expected:raise ValueError('REVIEWED_EXPECTATION_REQUIRED')
    t.verify(cj,cj/'lookup/index/source',expected)
    ji=t.load(java/'context-index.json');ctx=t.load(cj/'context-index.json')
    fragment=next(f for f in ji['fragments'] if f['fragmentId']==task)
    if ctx['mode']!='mapped' or ctx['task']!=task:raise ValueError('MAPPED_CONTEXT_REQUIRED')
    t.validate_mapping(ctx['mapping'],java,task)
    members=t.load(extraction/'members.json');source=t.safe(java/'lookup/source',fragment['sourcePath']).read_bytes()
    source_body=source[fragment['byteSpan']['start']:fragment['byteSpan']['end']].decode()
    matched=[m for m in members['members'] if m.get('original_body')==source_body]
    if len(matched)!=1:raise ValueError('EXTERNAL_MEMBER_IDENTITY')
    member=matched[0]
    if t.sha(t.safe(extraction,member['source_location']['file']).read_bytes())!=fragment['sourceHash']:raise ValueError('EXTRACTOR_SNAPSHOT')
    jprimary=t.safe(java,fragment['primary']).read_bytes()
    if t.sha(jprimary)!=fragment['primaryHash']:raise ValueError('JAVA_PRIMARY_HASH')
    if (slot_map is None)!=(target_skeleton is None):raise ValueError('SLOT_AND_SKELETON_TOGETHER')
    skeleton_file=next(f['skeleton_file'] for f in members['files'] if f['original_file']==member['source_location']['file'])
    header='Task '+task+'; source member '+member['id']+'. Only this test is in scope.\n'
    header+='Query roots relative to this input file: Java '+Path(os.path.relpath(java,out)).as_posix()+'; Cangjie '+Path(os.path.relpath(cj,out)).as_posix()+'. Run printed dot-root commands from the respective material root, with tool source on PYTHONPATH.\n'
    sk=header+'Produce one Cangjie test skeleton with one body slot; preserve the external member identity. Do not translate the body.\n\nExternal Java skeleton:\n'+t.safe(extraction,skeleton_file).read_text(encoding='utf-8')+'\n\nTarget business declaration:\n'+(cj/'primary/skeleton.md').read_text(encoding='utf-8')
    out.mkdir(parents=True);(out/'skeleton-agent-input.md').write_bytes(sk.encode())
    mapping_proof=None
    supplement='Additional assertion API mappings are UNKNOWN unless independently supplied.'
    if assertion_mapping:
        am=t.load(assertion_mapping);mapping_proof=t.validate_mapping(am,java,task)
        if not assertion_context:raise ValueError('ASSERTION_CONTEXT_REQUIRED')
        ac=Path(assertion_context)
        if not assertion_expected:raise ValueError('ASSERTION_EXPECTATION_REQUIRED')
        t.verify(ac,ac/'lookup/index/source',assertion_expected)
        actx=t.load(ac/'context-index.json')
        if actx['task']!=task or actx['mapping']!=am:raise ValueError('ASSERTION_CONTEXT_IDENTITY')
        if am['cangjieSnapshot']!=ctx['snapshot'] or am['cangjieMember'] not in actx['allowedMembers']:raise ValueError('ASSERTION_MAPPING_SCOPE')
        q=t.read(ac,task,mid=am['cangjieMember'])
        supplement='Additional reviewed assertion API mapping: '+am['javaElementKey']+'\n'+am['parameterAdaptation']+'\n```cangjie\n'+q['content']+'\n```'
        t.save(out/'assertion-mapping-evidence.json',mapping_proof)
    if slot_map:
        slots=t.load(slot_map)
        if len(slots)!=1 or slots[0]['source_member_id']!=member['id']:raise ValueError('SLOT_MEMBER_MISMATCH')
        slot=slots[0];target=Path(target_skeleton).read_text(encoding='utf-8')
        for marker in ('FRAGMENT_BEGIN:','FRAGMENT_END:'):
            if target.count(marker+slot['slot_id'])!=1:raise ValueError('SLOT_MARKER_MISMATCH')
        text=header+'Translate the current complete Java test into the designated body slot. Preserve business inputs, calls, and all current-source assertion intents. Query when uncertain.\n\nSlot mapping:\n'+json.dumps(slot,ensure_ascii=False,indent=2)+'\n\nTarget skeleton:\n'+target+'\n\nJava default material (includes the complete current test exactly once):\n'+jprimary.decode()+'\n\nCangjie business material:\n'+(cj/'primary/fragment.md').read_text(encoding='utf-8')+'\n\nAssertion API:\n'+supplement
        (out/'fragment-agent-input.md').write_bytes(text.encode())
    t.save(out/'assembly-manifest.json',{'task':task,'sourceMember':member['id'],'javaSnapshot':ji['snapshot'],'cangjieSnapshot':ctx['snapshot'],'modelInvocation':'NOT_RUN_BY_ADAPTER','files':{p.name:t.sha(p.read_bytes()) for p in out.iterdir() if p.is_file()}})
    return {'status':'PASS_ASSEMBLED','task':task,'fragmentInput':bool(slot_map)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--java',required=True);p.add_argument('--cangjie',required=True);p.add_argument('--extraction',required=True);p.add_argument('--task',required=True);p.add_argument('--output',required=True);p.add_argument('--slot-map');p.add_argument('--target-skeleton');p.add_argument('--assertion-mapping');p.add_argument('--assertion-context');p.add_argument('--expected',required=True);p.add_argument('--assertion-expected');a=p.parse_args()
    print(json.dumps(assemble(a.java,a.cangjie,a.extraction,a.task,a.output,a.slot_map,a.target_skeleton,a.assertion_mapping,a.assertion_context,a.expected,a.assertion_expected)))
if __name__=='__main__':main()
