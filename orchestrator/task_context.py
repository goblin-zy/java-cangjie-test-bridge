"""One-task selection and offline assembly; the legacy CLI remains available."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from cj_context import tool as t
from cj_context import tasks
from cj_context.java_tasks import task_data, external_identity
from .slot_handoff import validate as validate_slot


def material_path(root, output):
    try:return Path(os.path.relpath(root,output)).as_posix()
    except ValueError:return Path(root).resolve().as_posix()


def assemble(java, material, extraction, output, slot_map=None, target_skeleton=None, expected=None,
             dynamic_java=None, dynamic_cangjie=None, dynamic_cj_source=None,published_output=None):
    java, material, extraction, output = map(Path, (java, material, extraction, output))
    if output.exists():
        raise ValueError('NEW_ASSEMBLY_OUTPUT_REQUIRED')
    ctx, plan = tasks.validate_inputs(material, java)
    if not plan['autoDispatch']:
        raise ValueError('REQUIRED_MAPPING_DISPATCH_BLOCKED')
    if expected:
        tasks.verify(material, java, material / 'lookup/index/source', expected)
    data = task_data(java, plan['task'])
    member = external_identity(data, extraction)
    if member != plan['sourceMember']:
        raise ValueError('TASK_MEMBER_IDENTITY')
    for call in plan['calls']:
        t.validate_mapping(call['mapping'], java, plan['task'])
    if (slot_map is None) != (target_skeleton is None):
        raise ValueError('SLOT_AND_SKELETON_TOGETHER')
    slot = validate_slot(member, slot_map, target_skeleton) if slot_map else None
    metadata = t.load(extraction / 'members.json')
    skeleton_file = next(f['skeleton_file'] for f in metadata['files']
                         if f['original_file'] == member['source_location']['file'])
    fragment = data['fragment']
    primary = t.safe(java, fragment['primary']).read_bytes()
    if t.sha(primary) != fragment['primaryHash']:
        raise ValueError('JAVA_PRIMARY_HASH')
    header = 'Current task: ' + plan['task'] + '\nCurrent source member: ' + member['id'] + '\n'
    header += 'Material roots relative to this input: Java ' + material_path(java,published_output or output)
    header += '; Cangjie ' + material_path(material,output) + '. Run dot-root queries from their material root.\n'
    sk = header + '\nCreate only the selected test declaration and one mapped body slot; do not translate the body.\n'
    sk += '\nExternal Java skeleton:\n' + t.safe(extraction, skeleton_file).read_text(encoding='utf-8')
    sk += '\nReviewed target declarations and type constraints:\n' + (material / 'primary/skeleton.md').read_text(encoding='utf-8')
    payload={'skeleton-agent-input.md':sk.encode()}
    if slot:
        text = header + '\nTranslate only this complete test into its mapped slot. Current assertion count: '
        text += str(len(plan['assertions'])) + '. Preserve inputs, direction and each assertion observation.\n'
        text += '\nSlot:\n' + json.dumps(slot, ensure_ascii=False, indent=2)
        text += '\nTarget skeleton:\n' + Path(target_skeleton).read_text(encoding='utf-8')
        text += '\nJava default material (current body appears once):\n' + primary.decode()
        text += '\nTask-selected target context:\n' + (material / 'primary/fragment.md').read_text(encoding='utf-8')
        if dynamic_java or dynamic_cangjie:
            # Optional overlays are assembled here, never written into sealed static material.
            from coverage_adapter.query import hint
            supplements=[]
            for language,bundle in [('JAVA',dynamic_java),('CANGJIE',dynamic_cangjie)]:
                if not bundle:continue
                try:
                    evidence=t.load(Path(bundle)/'evidence.json')
                    if not isinstance(evidence,dict):raise ValueError('INVALID_DYNAMIC_EVIDENCE_OBJECT')
                    if language=='CANGJIE' and not dynamic_cj_source:
                        raise ValueError('CURRENT_TRANSLATION_REQUIRED_FOR_CANGJIE_EVIDENCE')
                    if evidence['language']!=language:raise ValueError('DYNAMIC_LANGUAGE_MISMATCH')
                    source_hash=data['fragment']['sourceHash']
                    if language=='CANGJIE':source_hash=t.sha(Path(dynamic_cj_source).read_bytes())
                    members={c['mapping']['javaElementKey'] if language=='JAVA' else c['targetMember'] for c in plan['calls']}
                    expected_test=(data['test']['className']+'#'+data['test']['name'] if language=='JAVA'
                                   else slot['target_class']+'.'+slot['target_member'])
                    supplements.append(hint(bundle,evidence['runId'],plan['task'],
                                            plan['javaSnapshot'] if language=='JAVA' else plan['cangjieSnapshot'],source_hash,members,expected_test))
                except Exception as exc:
                    supplements.append('Optional dynamic evidence unavailable: '+str(exc)+'. Static context remains valid.')
            text+='\nOptional dynamic evidence (not a translation verdict):\n'+'\n'.join(supplements)+'\n'
        payload['fragment-agent-input.md']=text.encode()
    manifest=dict(task=plan['task'], sourceMember=member['id'],
           javaSnapshot=plan['javaSnapshot'], cangjieSnapshot=plan['cangjieSnapshot'],
           validation='INDEPENDENT_EXPECTED_VERIFIED' if expected else 'CONSTRUCTION_AND_MAPPING_CHECKED',
           modelInvocation='NOT_RUN_BY_ADAPTER',
           files={name:t.sha(raw) for name,raw in payload.items()})
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.jtcc-assembly-',dir=output.parent) as temporary:
        stage=Path(temporary)/'ready';stage.mkdir()
        for name,raw in payload.items():(stage/name).write_bytes(raw)
        t.save(stage/'assembly-manifest.json',manifest)
        if output.exists() or not stage.resolve().is_relative_to(output.parent.resolve()):
            raise ValueError('ASSEMBLY_PUBLICATION_CONFLICT')
        stage.rename(output)
    return dict(status='PASS_TASK_ASSEMBLY', task=plan['task'], sourceMember=member['id'], fragmentInput=bool(slot))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('java', 'task', 'index', 'registry', 'extraction', 'output'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--slot-map')
    p.add_argument('--target-skeleton')
    p.add_argument('--expected')
    p.add_argument('--dynamic-java')
    p.add_argument('--dynamic-cangjie')
    p.add_argument('--dynamic-cj-source')
    a = p.parse_args()
    out = Path(a.output)
    try:
        if out.exists():
            raise ValueError('NEW_TASK_RUN_REQUIRED')
        result = tasks.select(a.java, a.task, a.index, a.registry, a.extraction, out / 'context')
        if not result['autoDispatch']:
            print(json.dumps(result)); return 2
        result = assemble(a.java, out / 'context', a.extraction, out / 'agent-inputs',
                          a.slot_map, a.target_skeleton, a.expected,a.dynamic_java,a.dynamic_cangjie,a.dynamic_cj_source)
        print(json.dumps(result)); return 0
    except Exception as exc:
        print(json.dumps(dict(status='BLOCKED', error=str(exc)))); return 2


if __name__ == '__main__':
    raise SystemExit(main())
