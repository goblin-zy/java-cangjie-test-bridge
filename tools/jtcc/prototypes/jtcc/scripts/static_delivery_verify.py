"""Verify a portable delivery using its own files only; never opens the source index."""
import hashlib
import json
from pathlib import Path,PureWindowsPath
import jtcc as core
from source_text import SourceText
from jsonschema import Draft202012Validator


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_bundle(bundle):
    root=Path(bundle).resolve();checked=set()
    def path(relative):
        if not isinstance(relative,str) or not relative or '\\' in relative or PureWindowsPath(relative).drive:
            raise ValueError('INVALID_DELIVERY_PATH: '+str(relative))
        target=(root/relative).resolve()
        if Path(relative).is_absolute() or not target.is_relative_to(root) or not target.is_file():
            raise ValueError('MISSING_OR_ESCAPED_DELIVERY_PATH: '+relative)
        checked.add(relative);return target
    def read(relative):return json.loads(path(relative).read_text(encoding='utf-8'))
    def require(condition,reason):
        if not condition:raise ValueError(reason)
    contract=core.read(core.HOME/'schemas/static-context.schema.json')
    def validate(value,definition):
        Draft202012Validator({'$ref':'#/$defs/'+definition,'$defs':contract['$defs']}).validate(value)
    manifest=read('manifest.json')
    validate(manifest,'manifest')
    require(manifest['schemaVersion']=='jtcc-static-delivery-v1','UNSUPPORTED_DELIVERY_VERSION')
    require(core.digest({k:v for k,v in manifest.items() if k!='deliveryId'})==manifest['deliveryId'],'DELIVERY_ID_MISMATCH')
    artifacts={}
    for item in manifest['artifacts']:
        relative=item['path'];require(relative not in artifacts,'DUPLICATE_ARTIFACT')
        target=path(relative);require(sha(target)==item['sha256'] and target.stat().st_size==item['bytes'],'ARTIFACT_HASH_MISMATCH: '+relative)
        artifacts[relative]=item
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}-{'manifest.json'}
    require(actual==set(artifacts),'ARTIFACT_INVENTORY_MISMATCH')
    project=read('project/context.json');inventory=read(project['materialInventory'])
    materials={m['path']:m for m in inventory}
    require(len(materials)==len(inventory),'DUPLICATE_MATERIAL')
    for material in inventory:
        require(sha(path(material['original']))==material['rawHash'],'MATERIAL_HASH_MISMATCH')
        if material.get('readable'):
            view=SourceText.decode(path(material['original']).read_bytes(),override=material['encoding'])
            require(path(material['readable']).read_bytes()==view.text.encode('utf-8'),'READABLE_SOURCE_MISMATCH')
    path(project['sourceSymbolIndex']);path(project['environmentIndex']);path(project['compilerProvenance']);read('project/scope.lock.json')
    skeleton=read(manifest['skeletonStage']);fragments=read(manifest['fragmentStage'])
    validate(skeleton,'skeletonStage');validate(fragments,'fragmentStage')
    require(skeleton['stage']=='SKELETON_TRANSLATION' and skeleton['contextLevel']=='FILE','INVALID_SKELETON_STAGE')
    require(fragments['stage']=='FRAGMENT_TRANSLATION','INVALID_FRAGMENT_STAGE')
    file_entries={entry['fileId']:entry for entry in skeleton['files']}
    require(len(file_entries)==len(skeleton['files']),'DUPLICATE_STAGE_FILE')
    require({e['file'] for e in skeleton['files']}==set(project['translationFiles']),'TRANSLATION_SCOPE_MISMATCH')
    fragment_entries={unit['fragmentId']:unit for unit in fragments['units']}
    require(len(fragment_entries)==len(fragments['units']),'DUPLICATE_FRAGMENT_ID')
    expected_units=set();restored_count=0;reference_count=0
    for fid,entry in file_entries.items():
        path(entry['fileContext']);context=read(entry['fileContextJson']);partition=read(entry['partition'])
        validate(context,'fileContext')
        require(context['schemaVersion']=='jtcc-file-context-v1' and context['fileId']==fid,'FILE_CONTEXT_ID_MISMATCH')
        require(context['status']==entry['status'],'FILE_STATUS_MISMATCH')
        require(context['sourceSnapshotId']==manifest['sourceSnapshotId'] and context['compilerEvidenceRevision']==manifest['compilerEvidenceRevision'],'CONTEXT_PROVENANCE_MISMATCH')
        material=materials[entry['file']];require(context['sourceHash']==material['rawHash'],'FILE_SOURCE_HASH_MISMATCH')
        path(context['sourceNodes']);path(context['resourceInventory']);path(context['environmentContext'])
        evidence=read(context['compilerEvidence']);observations={r['id'] for r in evidence['observations']}
        reference_ids={r['id'] for r in context['references']}
        for link in evidence['referenceEvidence']:
            require(link['reference_id'] in reference_ids,'ORPHAN_REFERENCE_EVIDENCE')
            if link['observation_id']:require(link['observation_id'] in observations,'MISSING_COMPILER_OBSERVATION')
        if entry['status']=='BLOCKED':
            require(not partition['units'],'BLOCKED_PARTITION_HAS_UNITS');continue
        view=SourceText.decode(path(material['original']).read_bytes(),override=material['encoding'])
        raw_skeleton=path(str(Path(entry['sourceSkeleton']).with_name('source.skeleton.original.bin')).replace('\\','/')).read_bytes()
        require(path(entry['sourceSkeleton']).read_bytes()==raw_skeleton[view.decision['bomBytes']:].decode(view.decision['encoding']).encode('utf-8'),'SKELETON_READABLE_MISMATCH')
        restored=raw_skeleton;last_end=-1
        for unit in partition['units']:
            uid=unit['id'];expected_units.add(uid);require(uid in fragment_entries,'MISSING_FRAGMENT_ENTRY')
            delivery=fragment_entries[uid];span=unit['span'];start,end=span['start'],span['end'];a,b=view.byte_span(start,end)
            require(start>=last_end,'OVERLAPPING_DELIVERY_FRAGMENTS');last_end=end
            require(unit['byteSpan']=={'start':a,'end':b} and delivery['span']==span and delivery['byteSpan']==unit['byteSpan'],'FRAGMENT_SPAN_MISMATCH')
            require(delivery['fileId']==fid and delivery['fileContext']==entry['fileContext'] and delivery['fileContextJson']==entry['fileContextJson'],'FRAGMENT_PARENT_MISMATCH')
            if delivery['contextMode']=='FILE_ONLY':
                require(partition['contextMode']=='FILE_ONLY' and delivery['fragmentContext'] is None and delivery['fragmentContextJson'] is None,'INVALID_FILE_ONLY_CONTEXT')
                require(path(delivery['source']).read_bytes()==view.text.encode('utf-8'),'WHOLE_FILE_SOURCE_MISMATCH')
                require(path(delivery['original']).read_bytes()==view.raw,'WHOLE_FILE_BYTES_MISMATCH')
                continue
            require(partition['contextMode']=='FILE_AND_FRAGMENT','FRAGMENT_MODE_MISMATCH')
            raw=path(delivery['original']).read_bytes()
            require(raw==view.slice_bytes(start,end),'FRAGMENT_BYTES_MISMATCH')
            require(path(delivery['source']).read_bytes()==view.slice_text(start,end).encode('utf-8'),'FRAGMENT_SOURCE_MISMATCH')
            path(delivery['fragmentContext']);local=read(delivery['fragmentContextJson'])
            validate(local,'fragmentContext')
            require(local['schemaVersion']=='jtcc-fragment-context-v1' and local['fragmentId']==uid and local['span']==span,'FRAGMENT_CONTEXT_MISMATCH')
            require(local['fileContext']==entry['fileContext'] and local['fileContextJson']==entry['fileContextJson'],'FRAGMENT_CONTEXT_PARENT_MISMATCH')
            require(local['status']==delivery['status'] and local['sourceHash']==context['sourceHash'],'FRAGMENT_STATUS_OR_HASH_MISMATCH')
            require(local['sourceSnapshotId']==manifest['sourceSnapshotId'] and local['compilerEvidenceRevision']==manifest['compilerEvidenceRevision'],'FRAGMENT_PROVENANCE_MISMATCH')
            expected=[r for r in context['references'] if isinstance(r['span']['start'],int) and isinstance(r['span']['end'],int) and start<=r['span']['start']<=r['span']['end']<=end]
            require(local['references']==expected,'FRAGMENT_REFERENCE_COVERAGE_MISMATCH')
            token=unit['sourcePlaceholder'].encode(view.decision['encoding']);require(restored.count(token)==1,'SKELETON_MARKER_MISMATCH')
            restored=restored.replace(token,raw)
            for reference in local['references']:
                if not reference['trusted']:require(any(g.get('referenceId')==reference['id'] for g in local['gaps']),'UNREPORTED_FRAGMENT_REFERENCE_GAP')
        require(restored==view.raw,'DELIVERY_BYTE_ROUNDTRIP_FAILED');restored_count+=1
        reference_count+=len(context['references'])
        for reference in context['references']:
            if not reference['trusted']:require(any(g.get('referenceId')==reference['id'] for g in context['gaps']),'UNREPORTED_FILE_REFERENCE_GAP')
    require(expected_units==set(fragment_entries),'ORPHAN_STAGE_FRAGMENT')
    report=read('delivery-report.json')
    require(report['files']==len(file_entries) and report['fragments']==len(fragment_entries) and report['materials']==len(inventory),'REPORT_COUNT_MISMATCH')
    require(report['targetStateRequired'] is False and report['agentInvocation']=='NONE' and report['execution']=='NOT_PERFORMED','INVALID_STATIC_TOOL_BOUNDARY')
    return {'status':'PASS','deliveryStatus':manifest['status'],'deliveryId':manifest['deliveryId'],'files':len(file_entries),'fragments':len(fragment_entries),
            'materials':len(inventory),'artifacts':len(artifacts),'checkedPaths':len(checked),'byteRoundtripFiles':restored_count,
            'fileReferences':reference_count,'inputIndexRequired':False,'targetStateRequired':False,'execution':'NOT_PERFORMED'}
