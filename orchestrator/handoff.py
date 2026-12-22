"""Verify an explicit external translation handoff, without invoking an agent."""
from pathlib import Path
from cj_context import tool as t
from cj_context.java_tasks import task_data
from cj_native.tool import checked
import json,re
from .slot_handoff import checker


def slot_parts(code):
    ids=re.findall(r'/\* FRAGMENT_BEGIN:([A-Za-z0-9_-]+) \*/',code)
    if len(ids)!=len(set(ids)):raise ValueError('DUPLICATE_HANDOFF_SLOT')
    return [(sid,*checker().region(code,sid)) for sid in ids]


def replace_contents(code,template=None):
    entries=slot_parts(code);other={sid:(a,b) for sid,a,b in slot_parts(template)} if template is not None else {}
    if template is not None and set(other)!={sid for sid,_,_ in entries}:raise ValueError('HANDOFF_SLOT_SET_CHANGED')
    for sid,a,b in sorted(entries,key=lambda x:x[1],reverse=True):
        begin,end=checker().markers(sid)
        inner=''
        if template is not None:
            ta,tb=other[sid];inner=template[ta+len(begin):tb-len(end)]
        code=code[:a+len(begin)]+inner+code[b-len(end):]
    return code


def verify_after(assembly,java,native,comparison,translated):
    assembly=Path(assembly);m=t.load(assembly/'assembly-manifest.json')
    if translated is None:raise ValueError('TRANSLATED_SOURCE_REQUIRED_FOR_HANDOFF')
    if not isinstance(m.get('files'),dict) or not {'inputs/skeleton-agent-input.md','inputs/fragment-agent-input.md'}<=set(m['files']):raise ValueError('HANDOFF_INPUTS_REQUIRED')
    for rel,digest in m['files'].items():
        if t.sha(t.safe(assembly,rel).read_bytes())!=digest:raise ValueError('HANDOFF_INPUT_HASH')
    data=task_data(java,m['task'])
    if data['index']['snapshot']!=m['javaSnapshot'] or data['fragment']['sourceHash']!=m['sourceHash']:raise ValueError('STALE_HANDOFF_JAVA')
    pairs=[x for x in comparison['tests'] if x['java']==m['task']]
    if len(pairs)!=1:raise ValueError('HANDOFF_TASK_REQUIRED')
    slot=m.get('targetSlot')
    if not slot or slot['source_member_id']!=m['sourceMember'] or slot.get('fill_slot')!='body' or slot.get('status')!='mapped':raise ValueError('HANDOFF_SLOT_REQUIRED')
    text=(assembly/'inputs/fragment-agent-input.md').read_text(encoding='utf-8')
    start=text.index('\nSlot:\n')+len('\nSlot:\n');embedded,stop=json.JSONDecoder().raw_decode(text[start:])
    begin=text.index('\nTarget test skeleton:\n',start+stop)+len('\nTarget test skeleton:\n')
    end=text.index('\nJava primary:\n',begin);display=text[begin:end]
    if embedded!=slot:raise ValueError('HANDOFF_SLOT_RECORD_MISMATCH')
    if m.get('handoffVersion')==2:
        if not {'lookup/handoff-slot.json','lookup/handoff-target.cj'}<=set(m['files']):raise ValueError('HANDOFF_ORIGINALS_REQUIRED')
        if t.load(assembly/'lookup/handoff-slot.json')!=slot:raise ValueError('HANDOFF_SLOT_RECORD_MISMATCH')
        original=(assembly/'lookup/handoff-target.cj').read_bytes()
        if original.decode('utf-8').replace('\r\n','\n')!=display:raise ValueError('HANDOFF_TARGET_DISPLAY_MISMATCH')
    else:
        # Old exports normalized display line endings. Recover only candidates backed
        # by the protected input and actual filled template; never trust a hash alone.
        final=Path(translated).read_bytes().decode('utf-8')
        candidates=[display.encode(),display.replace('\n','\r\n').encode(),replace_contents(final,display).encode()]
        originals=[raw for raw in candidates if t.sha(raw)==m.get('targetSkeletonSha256')]
        if not originals:raise ValueError('LEGACY_HANDOFF_ORIGINAL_UNAVAILABLE')
        original=originals[0]
    if t.sha(original)!=m['targetSkeletonSha256']:raise ValueError('HANDOFF_SKELETON_HASH_MISMATCH')
    # Reuse the existing target parser and slot checks on retained original bytes.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='jtcc-handoff-') as tmp:
        p=Path(tmp)/'original.cj';p.write_bytes(original);source=checker().TargetSource(p)
        _,declaration_end=source.declaration(slot);source.slot(slot,declaration_end)
    if replace_contents(original.decode('utf-8')).replace('\r\n','\n')!=replace_contents(Path(translated).read_bytes().decode('utf-8')).replace('\r\n','\n'):raise ValueError('HANDOFF_TEMPLATE_CHANGED')
    case=next(x for x in checked(native)['tests'] if x['id']==pairs[0]['native'])
    if (case['owner'],case['name'])!=(slot['target_class'],slot['target_member']):raise ValueError('HANDOFF_TARGET_MISMATCH')
    if case['sourceHash']!=t.sha(Path(translated).read_bytes()):raise ValueError('HANDOFF_TRANSLATED_SOURCE_MISMATCH')
    return dict(status='VERIFIED',sourceMember=m['sourceMember'],target=case['qualifiedName'])
