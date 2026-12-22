"""Verify an explicit external translation handoff, without invoking an agent."""
from pathlib import Path
from cj_context import tool as t
from cj_context.java_tasks import task_data
from cj_native.tool import checked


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
    case=next(x for x in checked(native)['tests'] if x['id']==pairs[0]['native'])
    if (case['owner'],case['name'])!=(slot['target_class'],slot['target_member']):raise ValueError('HANDOFF_TARGET_MISMATCH')
    if case['sourceHash']!=t.sha(Path(translated).read_bytes()):raise ValueError('HANDOFF_TRANSLATED_SOURCE_MISMATCH')
    return dict(status='VERIFIED',sourceMember=m['sourceMember'],target=case['qualifiedName'])
