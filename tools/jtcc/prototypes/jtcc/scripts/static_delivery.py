"""PR-03 portable static context files. No Agent, target project or translation state required."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import jtcc as core
from semantic_index import uid
from source_text import SourceText,SourceError
from static_partition import partition_file,reconstruct_skeleton
from static_context_model import StaticMaterialView,member_summary,fragment_context,gap_for_reference

VERSION='jtcc-static-delivery-v1'


def hashfile(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def producer_hash():
    files=['scripts/'+name for name in ['static_delivery.py','static_context_model.py','static_partition.py','static_delivery_verify.py','source_text.py','semantic_index.py','jtcc.py']]+['schemas/static-context.schema.json']
    return core.digest({name:hashfile(core.HOME/name) for name in files})


def safe_material(root,relative):
    path=(root/relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):raise ValueError('MATERIAL_PATH_OUTSIDE_SNAPSHOT: '+relative)
    return path


def verify_evidence(view):
    if not view.overlay:
        if 'merged_bindings' in view.tables:raise ValueError('COMPILER_PROVENANCE_MISSING')
        return 'UNAVAILABLE'
    if view.overlay['sourceSnapshotId']!=view.manifest['snapshot']:raise ValueError('COMPILER_SNAPSHOT_MISMATCH')
    from compiler_evidence import table_digest,reference_digest
    if core.digest({k:v for k,v in view.overlay.items() if k not in {'parent','analysisSeconds','evidenceRevision'}})!=view.overlay['evidenceRevision']:raise ValueError('COMPILER_REVISION_HASH_MISMATCH')
    if view.overlay['originalReferenceDigest']!=reference_digest(view.db):raise ValueError('PARSER_REFERENCE_HASH_MISMATCH')
    keys={'compiler_observations':'id','compiler_diagnostics':'id','merged_bindings':'reference_id','type_edges':'id','compiler_members':'id','test_semantic_contracts':'symbol_id'}
    for table,expected in view.overlay.get('dataHashes',{}).items():
        if table not in keys or table not in view.tables:raise ValueError('COMPILER_EVIDENCE_TABLE_MISSING: '+table)
        if table_digest(view.db,table,keys[table])!=expected:raise ValueError('COMPILER_EVIDENCE_HASH_MISMATCH: '+table)
    return 'VERIFIED_DATA_HASHES' if view.overlay.get('dataHashes') else 'LEGACY_WITHOUT_DATA_HASHES'


def copy_materials(view,stage):
    inventory=[]
    for relative,expected in sorted(view.manifest['sourceHashes'].items()):
        path=safe_material(view.root/'source',relative)
        if not path.is_file() or hashfile(path)!=expected:raise ValueError('SOURCE_HASH_MISMATCH: '+relative)
        target=stage/'materials/original'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        record={'path':relative,'rawHash':expected,'bytes':path.stat().st_size,'original':target.relative_to(stage).as_posix(),
                'kind':'JAVA_SOURCE' if path.suffix=='.java' else 'BUILD_DESCRIPTOR' if path.name=='pom.xml' else 'PROJECT_RESOURCE_OR_DOCUMENT','interpretation':'STATIC_DATA_ONLY'}
        if path.suffix=='.java':
            try:
                file=view.paths.get(relative)
                source,_=view.source(file) if file else (SourceText.decode(path.read_bytes()),{})
                output=stage/'materials/source'/relative;core.md(output,source.text)
                record.update(readable=output.relative_to(stage).as_posix(),decodeStatus='DECODED',encoding=source.decision['encoding'])
            except (SourceError,LookupError) as exc:record.update(readable=None,decodeStatus='BLOCKED',reasonCode=getattr(exc,'code','UNKNOWN_ENCODING'))
        inventory.append(record)
    core.write(stage/'materials/index.json',inventory)
    return inventory


def display(value):return str(value if value is not None else '—').replace('|','\\|').replace('\n',' ')


def reference_table(references):
    lines=['| 名称/角色 | 目标声明 | 合并证据 | 原始 UTF-16 区间 |','|---|---|---|---|']
    for r in references:
        target=(r.get('target') or {}).get('declaredSignature') or r['parserObservation'].get('targetSignature') or '未确认'
        lines.append('| '+ ' | '.join(display(v) for v in [str(r.get('name',''))+' / '+r['role'],target,r['status'],str(r['span']['start'])+':'+str(r['span']['end'])])+' |')
    return '\n'.join(lines)


def markdown_context(context,path,stage,file_level=True):
    rel=lambda target:os.path.relpath(stage/target,path.parent).replace(os.sep,'/')
    lines=['# '+('文件级静态上下文' if file_level else '片段级静态上下文'),'',
           '- 文件：`'+context.get('file',context.get('fileId',''))+'`',
           '- 源快照：`'+context['sourceSnapshotId']+'`','- 编译器证据修订：`'+str(context['compilerEvidenceRevision'])+'`',
           '- 材料状态：`'+context['status']+'`（不是译文或运行状态）','']
    if file_level:
        if context['source']['readable']:lines.append('[完整源码]('+rel(context['source']['readable'])+')')
        if context['source'].get('skeleton'):lines.append('[源码参考骨架]('+rel(context['source']['skeleton'])+')')
        lines.extend(['[项目材料索引]('+rel('materials/index.json')+')','[完整结构化上下文]('+rel(context['contextJson'])+')','',
                      '## 包、导入与类型','', '包：`'+str(context['package'])+'`',''])
        lines.extend('- `'+display(item.get('name'))+'`'+('（静态导入）' if item.get('static') else '') for item in context['imports'])
        lines.extend(['','## 声明与片段归属','','| 角色 | 声明 | 所属片段 |','|---|---|---|'])
        for member in context['members']:lines.append('| '+' | '.join(display(member.get(k)) for k in ['role','declaredSignature','fragmentId'])+' |')
        lines.extend(['','## 测试与公共支撑','',
                      '测试、Fixture、字段和辅助声明见文件 JSON；引用的源码可从材料索引读取。注解/断言候选和静态依赖不等于运行时行为证明。'])
        for contract in context['testContracts']:lines.append('- `'+contract.get('declaration','')+'`：'+contract['status']+'；Fixture '+str(len(contract.get('fixtures',[])))+' 项。')
    else:
        lines.extend(['[必需的文件级上下文]('+rel(context['fileContext'])+')','[片段原文]('+rel(context['source'])+')',
                      '[完整片段 JSON]('+path.with_suffix('.json').name+')','',
                      '片段范围：`'+str(context['span']['start'])+':'+str(context['span']['end'])+'`（原始 UTF-16 半开区间）。',
                      '这是完整成员体/初始化表达式；外层片段包含的 Lambda、匿名/局部类型和分支保持原文，不再重复切开。'])
    lines.extend(['','## 引用与独立证据','',reference_table(context['references']),'','## 缺口与边界',''])
    for gap in context['gaps']:lines.append('- '+display(gap))
    if not context['gaps']:lines.append('- 当前可交付范围没有已登记的静态证据缺口；不代表已建立目标 API 映射或完成翻译。')
    lines.extend(['','局部控制流、切片提示和完整类型/测试事实保存在 JSON 中；未证明的动态实例数、扩展、资源解析、反射和跨过程效果保持未知。',
                  '本文件仅提供静态材料；不含目标骨架接收、Agent 调用、编译/运行指令或自动翻译承诺。',''])
    core.md(path,'\n'.join(lines))


def source_nodes(view,file_id):
    result=[]
    for node in view.db.execute('SELECT * FROM nodes WHERE file_id=? ORDER BY id',(file_id,)):
        raw=json.loads(node['payload']);loc=raw.get('location',{});raw.pop('location',None)
        result.append({'id':node['id'],'localNodeId':raw.get('nodeId'),'parentId':node['parent_id'],'kind':node['kind'],
                       'span':{'start':node['start'],'end':node['end'],'unit':'utf16'},'positionAvailable':bool(loc.get('ok',node['start'] is not None)),
                       'detail':raw})
    return result


def export_file(view,file,stage,materials,policy,evidence_integrity):
    file_id=file['id'];folder=stage/'files'/file_id;folder.mkdir(parents=True)
    relative=folder.relative_to(stage).as_posix();meta=json.loads(file['payload']);symbols=view.symbols(file_id)
    refs=view.references(file_id);edges=view.type_edges(file_id);facts=view.facts([s['id'] for s in symbols])
    contracts=[view.contracts[s['id']] for s in symbols if s['id'] in view.contracts]
    gaps=[gap_for_reference(r) for r in refs if not r['trusted']]
    gaps.extend({'kind':'TYPE_EVIDENCE_GAP','edgeId':edge['id'],'status':edge['status']} for edge in edges if edge['status']!='COMPILER_BOUND')
    gaps.extend({'kind':'TEST_SEMANTIC_GAP','testSymbolId':c['testSymbolId'],'detail':gap} for c in contracts for gap in c['gaps'])
    if not view.overlay:gaps.append({'kind':'COMPILER_EVIDENCE_UNAVAILABLE','scope':'FILE'})
    elif evidence_integrity!='VERIFIED_DATA_HASHES':gaps.append({'kind':'COMPILER_EVIDENCE_INTEGRITY_UNVERIFIED'})
    diagnostics=view.compiler_diagnostics(file_id)
    gaps.extend({'kind':'COMPILER_DIAGNOSTIC','diagnostic':d} for d in diagnostics if d['severity']=='ERROR')
    material=materials[file['path']];source=None;partition=None;error=None
    try:
        source,meta=view.source(file)
        position_trusted=meta.get('positionTrusted',meta.get('encodingDecision',{}).get('positionTrusted',False))
        if policy=='members' and file['status']!='parsed':raise SourceError('SOURCE_PARSE_INCOMPLETE',file['path'])
        partition=partition_file(file_id,symbols,source,policy,position_trusted)
        if not position_trusted:gaps.append({'kind':'SOURCE_ONLY_UNVERIFIED_STRUCTURE'})
        raw,text,roundtrip=reconstruct_skeleton(source,partition)
        (folder/'source.skeleton.original.bin').write_bytes(raw);core.md(folder/'source.skeleton.java',text)
        roundtrip.update(rawHash=file['source_hash'],restoredHash=hashlib.sha256(source.raw).hexdigest(),bomBytes=source.decision['bomBytes'])
        core.write(folder/'reconstruction.json',roundtrip)
    except (SourceError,LookupError) as exc:
        error={'kind':'STATIC_PARTITION_BLOCKED','reasonCode':getattr(exc,'code','UNKNOWN_ENCODING'),'reason':str(exc)};gaps.append(error)
    units=partition['units'] if partition else []
    members=[member_summary(s,units,source) for s in symbols]
    status='BLOCKED' if error else 'WITH_GAPS' if gaps else 'AVAILABLE'
    context={'schemaVersion':'jtcc-file-context-v1','sourceSnapshotId':view.manifest['snapshot'],'compilerEvidenceRevision':view.overlay['evidenceRevision'] if view.overlay else None,
             'fileId':file_id,'file':file['path'],'sourceHash':file['source_hash'],'environmentId':file['environment_id'],
             'environmentContext':'project/environments.json','package':meta.get('package',''),'imports':meta.get('imports',[]),
             'source':{'readable':material.get('readable'),'original':material['original'],'skeleton':relative+'/source.skeleton.java' if partition else None},
             'contextJson':relative+'/file.ctx.json','members':members,'references':refs,'typeEdges':edges,'memberFacts':facts,'testContracts':contracts,
             'sourceNodes':relative+'/source-nodes.json','resourceInventory':'materials/index.json','partition':relative+'/partition.json',
             'compilerEvidence':relative+'/compiler-evidence.json',
             'gaps':gaps,'parserIssues':meta.get('issues',[]),'positionIssues':meta.get('positionIssues',[]),'status':status,
             'historicalParserGapCount':sum(r['parserObservation']['evidence'] in {'UNKNOWN','MAY'} for r in refs),
             'limits':['Static declaration/call candidates, not runtime test-instance or assertion-effect proofs','No target state or translation operation is required']}
    core.write(folder/'file.ctx.json',context);core.write(folder/'members.json',members)
    core.write(folder/'source-nodes.json',source_nodes(view,file_id));core.write(folder/'gaps.json',gaps)
    core.write(folder/'compiler-evidence.json',view.compiler_evidence(file_id))
    core.write(folder/'partition.json',partition or {'version':'ast-member-bodies-v1','policy':policy,'status':'BLOCKED','units':[],'reason':error})
    markdown_context(context,folder/'file.ctx.md',stage)
    entry={'fileId':file_id,'file':file['path'],'status':status,'contextLevel':'FILE','fileContext':relative+'/file.ctx.md','fileContextJson':relative+'/file.ctx.json',
           'source':material.get('readable'),'sourceSkeleton':relative+'/source.skeleton.java' if partition else None,'partition':relative+'/partition.json','gapCount':len(gaps)}
    fragment_entries=[]
    for unit in units:
        if partition['contextMode']=='FILE_ONLY':
            fragment_entries.append({'fragmentId':unit['id'],'fileId':file_id,'kind':unit['kind'],'span':unit['span'],'byteSpan':unit['byteSpan'],
                                     'contextMode':'FILE_ONLY','fileContext':entry['fileContext'],'fileContextJson':entry['fileContextJson'],
                                     'fragmentContext':None,'fragmentContextJson':None,'source':material['readable'],'original':material['original'],
                                     'reason':partition['reason'],'status':status})
            continue
        target=stage/'fragments'/unit['id'];target.mkdir(parents=True)
        source_path=target.relative_to(stage).as_posix()+'/source.java'
        core.md(target/'source.java',source.slice_text(unit['span']['start'],unit['span']['end']))
        (target/'source.original.bin').write_bytes(source.slice_bytes(unit['span']['start'],unit['span']['end']))
        fragment=fragment_context(context,unit,entry['fileContext'],source_path)
        fragment.update(file=file['path'],fileContextJson=entry['fileContextJson'],sourceHash=file['source_hash'],sourceNodes=context['sourceNodes'])
        core.write(target/'fragment.ctx.json',fragment);core.write(target/'fragment.json',unit)
        markdown_context(fragment,target/'fragment.ctx.md',stage,False)
        fragment_entries.append({'fragmentId':unit['id'],'fileId':file_id,'kind':unit['kind'],'span':unit['span'],'byteSpan':unit['byteSpan'],
                                 'contextMode':'FILE_AND_FRAGMENT','fileContext':entry['fileContext'],'fileContextJson':entry['fileContextJson'],
                                 'fragmentContext':target.relative_to(stage).as_posix()+'/fragment.ctx.md','fragmentContextJson':target.relative_to(stage).as_posix()+'/fragment.ctx.json',
                                 'source':source_path,'original':target.relative_to(stage).as_posix()+'/source.original.bin','status':fragment['status']})
    return entry,fragment_entries


def export_context(root,output,policy='members'):
    started=time.monotonic();root=Path(root).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    if policy not in {'members','file'}:raise ValueError('UNKNOWN_FRAGMENT_POLICY')
    implementation=producer_hash();view=StaticMaterialView(root);input_hash=hashfile(root/'index/semantic.db')
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        evidence_integrity=verify_evidence(view)
        with core.staging_directory(out.parent) as temporary:
            stage=Path(temporary)/'published';stage.mkdir()
            core.write(stage/'schemas/static-context.schema.json',core.read(core.HOME/'schemas/static-context.schema.json'))
            inventory=copy_materials(view,stage);materials={item['path']:item for item in inventory}
            lock=view.manifest.get('scopeLock',{})
            core.write(stage/'project/scope.lock.json',lock)
            environments=[]
            for env in view.manifest['environments']:
                environments.append({k:env.get(k) for k in ['environmentId','moduleId','sourceSet','sourceRoots','javaRelease','sourceEncoding','sourceEncodingProvenance','activeProfiles','completeness','missingDependencies','platformApiHash']}
                                    |{'artifacts':[{'priority':a['priority'],'file':Path(a['path']).name,'sha256':a.get('sha256'),'coordinates':a.get('coordinates',[]),'status':a['status']} for a in env.get('artifactVerification',{}).get('artifacts',[])]})
            core.write(stage/'project/environments.json',environments)
            provenance={k:v for k,v in (view.overlay or {}).items() if k not in {'parent','analysisSeconds'}}
            provenance['dataHashVerification']=evidence_integrity
            provenance['implicitMembers']=[json.loads(r[0]) for r in view.db.execute('SELECT payload FROM compiler_members ORDER BY id')] if 'compiler_members' in view.tables else []
            core.write(stage/'project/compiler-evidence.json',provenance)
            all_symbols=[]
            for file in sorted(view.files.values(),key=lambda r:(r['path'],r['id'])):
                for symbol in view.symbols(file['id']):
                    raw=symbol['detail'];all_symbols.append({k:symbol[k] for k in ['id','kind','name','declaredSignature','resolvedSignature','owner','role']}
                                                         |{'file':file['path'],'fileId':file['id'],'span':{'start':raw.get('start'),'end':raw.get('end'),'unit':'utf16'},'source':materials.get(file['path'],{}).get('readable')})
            core.write(stage/'project/source-symbols.json',all_symbols)
            project={'schemaVersion':VERSION,'sourceSnapshotId':view.manifest['snapshot'],'compilerEvidenceRevision':view.overlay['evidenceRevision'] if view.overlay else None,
                     'compilerEvidenceIntegrity':evidence_integrity,'analysisFiles':lock.get('analysisFiles',sorted(view.paths)),
                     'translationFiles':lock.get('translationFiles',[f['path'] for f in view.selected_files()]),'unmatchedSelectors':lock.get('unmatchedSelectors',[]),
                     'materialInventory':'materials/index.json','sourceSymbolIndex':'project/source-symbols.json','environmentIndex':'project/environments.json',
                     'compilerProvenance':'project/compiler-evidence.json',
                     'purpose':'Static source materials for skeleton and fragment translation; no dispatch or target execution'}
            core.write(stage/'project/context.json',project)
            core.md(stage/'project/context.md','# 项目静态材料\n\n源快照：`'+project['sourceSnapshotId']+'`\n\n[材料索引](../materials/index.json) · [源码符号](source-symbols.json) · [分析环境](environments.json)\n\n材料保留原始路径、字节和哈希；资源/文档作为项目数据保存，不自动执行或解释为翻译指令。无 Agent、目标映射、总控或运行验证依赖。\n')
            files=[];fragments=[]
            for file in view.selected_files():
                entry,units=export_file(view,file,stage,materials,policy,evidence_integrity);files.append(entry);fragments.extend(units)
            core.write(stage/'stages/skeleton.json',{'schemaVersion':VERSION,'stage':'SKELETON_TRANSLATION','contextLevel':'FILE','files':files,'taskScheduling':'EXTERNAL'})
            core.write(stage/'stages/fragments.json',{'schemaVersion':VERSION,'stage':'FRAGMENT_TRANSLATION','units':fragments,'taskScheduling':'EXTERNAL'})
            report={'schemaVersion':VERSION,'files':len(files),'fileStatuses':dict(Counter(f['status'] for f in files)),'fragments':len(fragments),
                    'contextModes':dict(Counter(f['contextMode'] for f in fragments)),'materials':len(inventory),'policy':policy,
                    'unmatchedSelectors':project['unmatchedSelectors'],'roundtrip':'PASS' if files and all(f['status']!='BLOCKED' for f in files) else 'PARTIAL_OR_NOT_APPLICABLE',
                    'compilerEvidenceIntegrity':evidence_integrity,'targetStateRequired':False,'agentInvocation':'NONE','execution':'NOT_PERFORMED'}
            core.write(stage/'delivery-report.json',report)
            core.md(stage/'README.md','# JTCC 静态上下文交付\n\n骨架翻译入口：`stages/skeleton.json`，读取所列文件级上下文和源码参考骨架。\n\n片段翻译入口：`stages/fragments.json`。`FILE_AND_FRAGMENT` 同时读取共享文件上下文与局部片段上下文；`FILE_ONLY` 复用完整文件上下文，不额外生成重复片段上下文。\n\n所有 JSON 交付路径均相对本目录；Markdown 链接相对其所在文件。`materials/original` 保留冻结字节，`materials/source` 为可读 UTF-8 Java 源码。包内没有数据库、翻译状态、目标骨架或 Agent 响应协议。\n\n成员边界采用完整方法/构造器/初始化块体及字段初始化表达式；从属外层的 Lambda、匿名类和局部类型保留在外层片段，不做语句级切分。分支、断言和异常预期保持原文。\n\nWITH_GAPS/BLOCKED 是静态材料质量标志，不是调度命令；原观察、当前冲突和分析边界明确保留。本轮没有 Token 压缩或翻译效果承诺。\n')
            # Frozen content must remain unchanged throughout read-only export.
            for item in inventory:
                if hashfile(safe_material(root/'source',item['path']))!=item['rawHash']:raise ValueError('SOURCE_CHANGED_DURING_EXPORT')
            if hashfile(root/'index/semantic.db')!=input_hash:raise ValueError('INDEX_CHANGED_DURING_EXPORT')
            if producer_hash()!=implementation:raise ValueError('EXPORTER_CHANGED_DURING_RUN')
            artifacts=[{'path':p.relative_to(stage).as_posix(),'sha256':hashfile(p),'bytes':p.stat().st_size} for p in sorted(stage.rglob('*')) if p.is_file()]
            manifest={'schemaVersion':VERSION,'sourceSnapshotId':project['sourceSnapshotId'],'compilerEvidenceRevision':project['compilerEvidenceRevision'],
                      'producerHash':implementation,'inputIndexHash':input_hash,'policy':policy,'skeletonStage':'stages/skeleton.json','fragmentStage':'stages/fragments.json','artifacts':artifacts,
                      'status':'COMPLETE_WITH_GAPS' if report['fileStatuses'].get('BLOCKED') or report['fileStatuses'].get('WITH_GAPS') or project['unmatchedSelectors'] or not files else 'COMPLETE'}
            manifest['deliveryId']=core.digest(manifest);core.write(stage/'manifest.json',manifest)
            os.replace(stage,out)
    finally:view.close()
    return {'status':manifest['status'],'deliveryId':manifest['deliveryId'],'output':str(out),'report':report,'exportSeconds':round(time.monotonic()-started,3)}
