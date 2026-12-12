"""Independent L0-driven coverage/content verification, not a generator self-check.

This module never imports graph/closure/projection builders or fact normalizers.
Presentation rendering is shared; semantic expectations are rebuilt from L0 rows.
"""
from collections import defaultdict,deque
import copy
from pathlib import Path,PureWindowsPath
import jtcc as core
from static_delivery import hashfile
from static_delivery_verify import verify_bundle
from projection_render import render_projection,compact
from jsonschema import Draft202012Validator


def verify_projection_bundle(bundle,publishing=False):
    root=Path(bundle).resolve()
    def require(ok,reason):
        if not ok:raise ValueError(reason)
    def path(relative):
        require(isinstance(relative,str) and bool(relative) and '\\' not in relative and not PureWindowsPath(relative).drive,'INVALID_PROJECTION_PATH')
        target=(root/relative).resolve();require(not Path(relative).is_absolute() and target.is_relative_to(root) and target.is_file(),'MISSING_OR_ESCAPED_PROJECTION_PATH: '+relative)
        return target
    def read(relative):return core.read(path(relative))
    manifest=read('projection-manifest.json');require(manifest['schemaVersion']=='jtcc-projection-bundle-v1','PROJECTION_VERSION_MISMATCH')
    if not publishing:
        require(manifest.get('verification')=='PASS','UNVERIFIED_PROJECTION')
        require(core.digest({k:v for k,v in manifest.items() if k!='projectionId'})==manifest['projectionId'],'PROJECTION_ID_MISMATCH')
        artifacts={}
        for item in manifest['artifacts']:
            require(item['path'] not in artifacts,'DUPLICATE_PROJECTION_ARTIFACT');target=path(item['path'])
            require(hashfile(target)==item['sha256'] and target.stat().st_size==item['bytes'],'PROJECTION_ARTIFACT_HASH_MISMATCH: '+item['path']);artifacts[item['path']]=item
        actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}-{'projection-manifest.json'}
        require(actual==set(artifacts),'PROJECTION_ARTIFACT_INVENTORY_MISMATCH')
    archive_result=verify_bundle(root/'archive');parent=read('archive/manifest.json')
    require(parent['deliveryId']==manifest['parentDeliveryId'] and hashfile(path('archive/manifest.json'))==manifest['parentManifestHash'],'PROJECTION_PARENT_MISMATCH')
    require(parent['sourceSnapshotId']==manifest['sourceSnapshotId'] and parent['compilerEvidenceRevision']==manifest['compilerEvidenceRevision'],'PROJECTION_PROVENANCE_MISMATCH')
    index=read(manifest['facts']);targets=read(index['targets']);facts={}
    Draft202012Validator(core.read(core.HOME/'schemas/semantic-facts.schema.json')).validate(index)
    for shard in index['shards']:
        require(hashfile(path(shard['path']))==shard['sha256'],'FACT_SHARD_HASH_MISMATCH')
        data=read(shard['path']);require(not (set(data)&set(facts)),'DUPLICATE_FACT_ID');facts.update(data)
    skeleton=read('archive/stages/skeleton.json');original_units=read('archive/stages/fragments.json')['units']
    original_files={entry['fileId']:entry for entry in skeleton['files']}
    contexts={entry['fileId']:read('archive/'+entry['fileContextJson']) for entry in skeleton['files']}
    origin_paths={entry['fileId']:entry['fileContextJson'] for entry in skeleton['files']}
    if index.get('supplement'):
        supplement=read('analysis-input/manifest.json')
        require(supplement==index['supplement'] and supplement['sourceSnapshotId']==manifest['sourceSnapshotId'] and supplement['compilerEvidenceRevision']==manifest['compilerEvidenceRevision'],'SUPPLEMENT_PROVENANCE_MISMATCH')
        for item in supplement['sourceContexts']:
            require(hashfile(path(item['path']))==item['sha256'],'SUPPLEMENT_CONTEXT_HASH_MISMATCH')
            require(item['fileId'] not in contexts,'DUPLICATE_SOURCE_CONTEXT')
            contexts[item['fileId']]=read(item['path']);origin_paths[item['fileId']]=item['path']
    environments=read('archive/project/environments.json');by_env={e['environmentId']:e for e in environments}
    expected={};expected_targets=set();members_by_file=defaultdict(list);owned=defaultdict(list);types_owned=defaultdict(list);expected_by_file=defaultdict(list)
    def put(identifier,kind,file_id,value,owner=None):
        require(identifier not in expected,'DUPLICATE_L0_FACT');expected[identifier]={'kind':kind,'fileId':file_id,'owner':owner,'value':value}
    def target_id(raw,env):
        if raw is None:return None
        identifier='T'+core.digest({'version':'semantic-facts-v1','environment':env,'target':raw})[:32]
        require(targets.get(identifier)=={'id':identifier,'environmentId':env,'value':raw},'TARGET_CONTENT_OR_ENVIRONMENT_MISMATCH')
        expected_targets.add(identifier);return identifier
    for file_id,context in contexts.items():
        env=context.get('environmentId');links=defaultdict(list)
        if file_id in original_files:
            raw_evidence=read('archive/'+context['compilerEvidence'])
            for link in raw_evidence['referenceEvidence']:links[link['reference_id']].append(link['id'])
        metadata={k:copy.deepcopy(context.get(k)) for k in ['fileId','file','sourceHash','environmentId','package','imports','source','parserIssues','positionIssues','limits','status']}
        put('file:'+file_id,'FILE',file_id,metadata)
        for symbol in context['members']:
            value={**symbol,'file':context['file']};sid='symbol:'+symbol['id'];put(sid,'SYMBOL',file_id,value,symbol['id']);members_by_file[file_id].append(sid)
        for reference in context['references']:
            original_binding=reference.get('bindingEvidence');value={k:copy.deepcopy(v) for k,v in reference.items() if k not in {'target','bindingEvidence'}}
            value['targetId']=target_id(reference.get('target'),env)
            value['bindingProof']={k:copy.deepcopy(v) for k,v in original_binding.items() if k!='compilerTarget'} if original_binding is not None else None
            value['compilerTargetState']='ABSENT' if original_binding is None or 'compilerTarget' not in original_binding else 'NULL' if original_binding['compilerTarget'] is None else 'PRESENT'
            value['evidenceIds']=sorted(links[reference['id']]);put('ref:'+reference['id'],'REFERENCE',file_id,value,reference.get('sourceSymbolId'))
        for edge in context['typeEdges']:
            value=copy.deepcopy(edge)
            if 'target' in value.get('data',{}):value['data']['targetId']=target_id(value['data'].pop('target'),env)
            put('type:'+edge['id'],'TYPE',file_id,value)
        for flow in context['memberFacts']:put('flow:'+flow['id'],'FLOW',file_id,flow,flow['symbolId'])
        for contract in context['testContracts']:
            value=copy.deepcopy(contract);local_references={r['id']:r for r in context['references']};rows=[]
            for row in contract.get('references',[]):
                original=local_references.get(row['referenceId'])
                if original is None:rows.append({'referenceId':row['referenceId'],'standalone':copy.deepcopy(row)});continue
                target=original.get('target') or {}
                base={'referenceId':original['id'],'sourceAnchor':original.get('sourceAnchor'),'status':original['status'],'trusted':original['trusted'],
                      'role':original['role'],'elementKey':target.get('elementKey'),'declaredSignature':target.get('declaredSignature'),'inferredType':original.get('inferredType'),'origin':target.get('origin')}
                transformed={field:data for field,data in row.items() if field=='referenceId' or field not in base or base[field]!=data}
                omitted=sorted(field for field in base if field not in row)
                if omitted:transformed['omittedFields']=omitted
                rows.append(transformed)
            value['references']=rows;value['referenceCodec']='contract-reference-overlay-v1';by_reference={row['referenceId']:row for row in contract.get('references',[])}
            value['calls']=[row['referenceId'] if by_reference.get(row['referenceId'])==row else {'standalone':row} for row in contract.get('calls',[])]
            mapped_types=[]
            for edge in contract.get('typeEdges',[]):
                candidates=['type:'+source['id'] for source in context['typeEdges'] if source['data']==edge]
                mapped_types.append(candidates[0] if len(candidates)==1 else {'standalone':edge})
            value['typeEdges']=mapped_types
            put('contract:'+file_id+':'+contract['testSymbolId'],'CONTRACT',file_id,value,contract['testSymbolId'])
        for number,gap in enumerate(context['gaps']):put('gap:'+file_id+':'+str(number),'GAP',file_id,gap)
        require(index['files'][file_id]['environmentId']==env and index['files'][file_id]['sourceSet']==by_env[env]['sourceSet'],'SOURCE_CONTEXT_ENVIRONMENT_MISMATCH')
    for symbol in read('archive/project/source-symbols.json'):
        key='symbol:'+symbol['id']
        if key not in expected:put(key,'SYMBOL',symbol['fileId'],symbol,symbol['id']);members_by_file[symbol['fileId']].append(key)
    require(set(facts)==set(expected),'NORMALIZED_FACT_COVERAGE_MISMATCH');require(set(targets)==expected_targets,'NORMALIZED_TARGET_COVERAGE_MISMATCH')
    for identifier,wanted in expected.items():
        actual=facts[identifier]
        require(actual['id']==identifier and all(actual.get(k)==v for k,v in wanted.items()),'NORMALIZED_FACT_CONTENT_MISMATCH: '+identifier)
        expected_by_file[wanted['fileId']].append(identifier)
        if wanted['owner']:owned[wanted['owner']].append(identifier)
    require(index['facts']==len(facts) and index['targetCount']==len(targets),'FACT_INDEX_COUNT_MISMATCH')
    def contained(outer,inner):
        return all(isinstance(s.get(k),int) for s in [outer,inner] for k in ['start','end']) and outer['start']<=inner['start']<=inner['end']<=outer['end']
    by_source=defaultdict(list)
    for identifier,entry in expected.items():
        if entry['kind']=='SYMBOL':by_source[entry['value']['file']].append(identifier)
    declaration_target={}
    for tid,target in targets.items():
        raw=target['value'];loc=raw.get('origin',{}).get('declaration') or {};candidates=[]
        acceptable={'type'} if raw.get('kind') in {'CLASS','INTERFACE','ENUM','ANNOTATION_TYPE','RECORD'} else {'method'} if raw.get('kind')=='METHOD' else {'constructor'} if raw.get('kind')=='CONSTRUCTOR' else {'field'} if raw.get('kind') in {'FIELD','ENUM_CONSTANT'} else set()
        for sid in by_source.get(loc.get('file'),[]):
            value=expected[sid]['value'];span=value.get('span',{})
            if value.get('kind') not in acceptable:continue
            if isinstance(loc.get('start'),int) and isinstance(loc.get('end'),int) and isinstance(span.get('start'),int) and loc['start']<=span['start']<loc['end'] and (value.get('name')==raw.get('name') or value.get('kind')=='constructor' and raw.get('name')=='<init>'):candidates.append(sid)
        if len(candidates)==1:declaration_target[tid]=candidates[0]
    for identifier,entry in expected.items():
        if entry['kind']!='TYPE':continue
        location=entry['value']['data'].get('location',{});candidates=[sid for sid in members_by_file[entry['fileId']] if contained(expected[sid]['value'].get('span',{}),location)] if all(isinstance(location.get(k),int) for k in ['start','end']) else []
        if candidates:
            sid=min(candidates,key=lambda k:expected[k]['value']['span']['end']-expected[k]['value']['span']['start']);symbol=expected[sid]['value'];local=False
            for name in ['bodySpan','initializerSpan']:
                body=symbol.get(name) or {}
                if all(isinstance(body.get(k),int) for k in ['start','end']) and contained(body,location):local=True
            types_owned[sid].append((identifier,local))
    wanted_edges=set()
    def expected_edge(source,target,kind,evidence,required=True):wanted_edges.add((source,target,kind,evidence,required))
    for key,item in expected.items():
        kind=item['kind'];value=item['value'];owner='symbol:'+item['owner'] if item.get('owner') else None
        if kind=='SYMBOL':expected_edge('file:'+item['fileId'],key,'DECLARES',key,False)
        elif kind=='REFERENCE':
            if owner:expected_edge(owner,key,'HAS_REFERENCE',key)
            if value.get('targetId'):expected_edge(key,value['targetId'],'CALLS' if value['kind'] in {'method','constructor','method_reference'} else 'READS_OR_VALUE','ref:'+value['id'])
        elif kind=='TYPE' and value.get('data',{}).get('targetId'):expected_edge(key,value['data']['targetId'],value['kind'],key)
        elif kind in {'FLOW','CONTRACT'}:
            if owner:expected_edge(owner,key,'TEST_CONTRACT' if kind=='CONTRACT' else 'FLOW_FACT',key)
            if kind=='CONTRACT':
                for row in value.get('fixtures',[]):
                    if 'symbol:'+row['symbolId'] in expected:expected_edge(key,'symbol:'+row['symbolId'],'USES_FIXTURE',key)
                for row in value.get('references',[]):
                    if 'ref:'+row['referenceId'] in expected:expected_edge(key,'ref:'+row['referenceId'],'ASSERTS' if row.get('category')=='ASSERTION' else 'CONTRACT_REFERENCE',key)
                for row in value.get('typeEdges',[]):
                    if isinstance(row,str) and row in expected:expected_edge(key,row,'CONTRACT_TYPE',key)
        elif kind=='GAP' and 'ref:'+str(value.get('referenceId','')) in expected:expected_edge(key,'ref:'+value['referenceId'],'EVIDENCE_GAP_REFERENCE',key)
    for sid,rows in types_owned.items():
        for tid,local in rows:expected_edge(sid,tid,'BODY_TYPE' if local else 'DECLARATION_TYPE',tid)
    for tid,sid in declaration_target.items():expected_edge(tid,sid,'SOURCE_DECLARATION',tid)
    graph=read(manifest['graph']);observed_edges={(e['source'],e['target'],e['kind'],e['evidence'],e['required']) for e in graph['edges']}
    require(observed_edges==wanted_edges and len(observed_edges)==len(graph['edges']),'DEPENDENCY_GRAPH_CONTENT_MISMATCH')
    require(set(graph['nodes'])==set(facts)|set(targets)|{edge[k] for edge in wanted_edges for k in [0,1]},'DEPENDENCY_GRAPH_NODE_MISMATCH')
    expected_boundaries=[{'kind':'STATIC_ANALYSIS_SCOPE','files':index['supplement']['sourceFiles'],'runtimeEffects':'UNKNOWN','resourceSemantics':'UNKNOWN'}] if index.get('supplement') else [{'kind':'REFERENCE_GRAPH_SCOPE','selectedFileCount':len(original_files),'statement':'Unselected source declarations are locators, not complete dependency evidence'}]
    require(index['boundaries']==expected_boundaries and graph['boundaries']==expected_boundaries,'DEPENDENCY_BOUNDARY_MISMATCH')
    def closure(roots,expand):
        required=set();queue=deque(sorted(roots));missing=[]
        while queue:
            key=queue.popleft()
            if key in required:continue
            require(key in expected or key in targets,'MANDATORY_DEPENDENCY_MISSING: '+key);required.add(key)
            if key in targets:
                if key in declaration_target:queue.append(declaration_target[key])
                continue
            fact=expected[key];value=fact['value'];kind=fact['kind']
            if kind=='SYMBOL':
                test_source=index['files'][fact['fileId']]['sourceSet']=='test' or value.get('role') in {'LIFECYCLE_CANDIDATE','TEST','TEST_CANDIDATE'};body=expand and test_source
                if body and fact['fileId'] not in contexts and value.get('kind') in {'method','constructor','initializer','field'}:missing.append({'kind':'HELPER_REFERENCE_GRAPH_UNAVAILABLE','symbolId':value['id'],'file':value['file']})
                queue.extend(tid for tid,local in types_owned[key] if not local or body)
                if body:queue.extend(k for k in owned[value['id']] if expected[k]['kind'] in {'REFERENCE','FLOW','CONTRACT'})
            elif kind=='REFERENCE':
                if value.get('targetId'):queue.append(value['targetId'])
            elif kind=='TYPE':
                if value.get('data',{}).get('targetId'):queue.append(value['data']['targetId'])
            elif kind=='CONTRACT':
                queue.extend('symbol:'+row['symbolId'] for row in value.get('fixtures',[]) if 'symbol:'+row['symbolId'] in expected)
                queue.extend('ref:'+row['referenceId'] for row in value.get('references',[]) if 'ref:'+row['referenceId'] in expected)
                queue.extend(row for row in value.get('typeEdges',[]) if isinstance(row,str) and row in expected)
            elif kind=='GAP' and 'ref:'+str(value.get('referenceId','')) in expected:queue.append('ref:'+value['referenceId'])
        return required,missing
    def check_values(model):
        # The presentation codec is checked field by field against the independently
        # reconstructed original atoms; optional atoms are held to the same rule.
        require(model.get('readingCodec')=='semantic-reading-v1','READING_CODEC_MISMATCH')
        Draft202012Validator(core.read(core.HOME/'schemas/context-projection.schema.json')).validate(model)
        require(model['boundaries']==expected_boundaries,'UNKNOWN_BOUNDARIES_NOT_PRESERVED')
        def original_reading(key):
            if key in targets:
                target=targets[key];raw=target['value'];value={}
                for field in ['elementKey','kind','declaredSignature','parameters','erasedParameters','type','implicit','modifiers']:
                    if field in raw and raw[field] not in ([],{}):value[field]=raw[field]
                origin=raw.get('origin',{});value['originKind']=origin.get('kind')
                if origin.get('declaration'):value['declaration']={f:origin['declaration'].get(f) for f in ['file','start','end']}
                value['environmentId']='$file' if target['environmentId']==model['environmentId'] else target['environmentId']
                return {'kind':'TARGET','value':value}
            item=expected[key];raw=item['value'];kind=item['kind']
            if kind=='SYMBOL':
                fields={'kind','role','declaredSignature','resolvedSignature','declarationSource','span','annotations','modifiers','parameters','return_type','field_type','type_parameters','extends_types','implements','throws','type_kind'}
                value={k:v for k,v in raw.items() if k in fields and v not in (None,[],{})}
                if value.get('resolvedSignature')==str(value.get('declaredSignature','')).replace('#','.'):
                    del value['resolvedSignature'];value['resolvedSignatureFromDeclared']=True
            elif kind=='TYPE':
                data=raw.get('data',{});value={'kind':raw['kind'],'status':raw['status'],'span':{f:data.get('location',{}).get(f) for f in ['start','end']}}
                for field in ['role','typeRepresentation','semanticPath','targetId','diagnosticIds']:
                    if field in data and data[field] not in (None,[],{}):value[field]=data[field]
            elif kind=='FILE':value={k:v for k,v in raw.items() if k not in {'fileId','source'} and v not in (None,[],{})}
            elif kind=='REFERENCE':
                value={k:v for k,v in raw.items() if k not in {'id','byteSpan','bindingProof','evidenceIds','sourceAnchor'} and v not in (None,[],{})}
                if raw.get('bindingProof'):value['comparison']={k:v for k,v in raw['bindingProof'].items() if k in {'reason','matchStatus','comparison','diagnostics'} and v not in (None,[],{})}
            else:value=raw
            return {'kind':kind,'value':value}
        for key,actual in {**model['facts'],**model.get('optionalFacts',{})}.items():
            require(key in expected or key in targets,'UNSOURCED_READING_FACT')
            require(actual==original_reading(key),'READING_FACT_CONTENT_MISMATCH: '+key)
    stage_files=read('stages/skeleton.json')['files'];stage_units=read('stages/fragments.json')['units']
    require({f['fileId'] for f in stage_files}==set(original_files) and len(stage_files)==len(original_files),'PROJECTION_FILE_SCOPE_MISMATCH')
    require({u['fragmentId'] for u in stage_units}=={u['fragmentId'] for u in original_units} and len(stage_units)==len(original_units),'PROJECTION_FRAGMENT_SCOPE_MISMATCH')
    expected_file_sets={};coverage=[];file_models={}
    for entry in stage_files:
        fid=entry['fileId'];context=contexts[fid];partition=read('archive/'+original_files[fid]['partition']);spans=[u['span'] for u in partition['units']]
        roots=[]
        for key in expected_by_file[fid]:
            value=expected[key]
            if value['kind'] in {'FILE','SYMBOL','GAP'}:roots.append(key)
            elif value['kind'] in {'REFERENCE','TYPE'}:
                loc=value['value']['span'] if value['kind']=='REFERENCE' else value['value']['data'].get('location',{})
                if not any(contained(span,loc) for span in spans):roots.append(key)
        wanted,missing=closure(roots,False);model=read(entry['fileRead']);check_values(model)
        require(model['missingDependencies']==missing,'FILE_MISSING_DEPENDENCIES_NOT_PRESERVED')
        require(set(model['requiredFactIds'])==wanted and set(model['facts'])==wanted and not model['sharedFactIds'],'FILE_REQUIRED_COVERAGE_FAILED')
        require(model['fileId']==fid and model['status']==context['status'] and model['environmentId']==context.get('environmentId'),'FILE_READING_IDENTITY_MISMATCH')
        require(model['source']==('archive/'+context['source']['readable'] if context['source'].get('readable') else None),'FILE_READING_SOURCE_MISMATCH')
        require(path(entry['fileReadMarkdown']).read_text(encoding='utf-8')==render_projection(model),'FILE_MARKDOWN_CONTENT_MISMATCH')
        expected_file_sets[fid]=wanted;file_models[fid]=model
        coverage.append({'kind':'FILE','fileId':fid,'required':len(wanted),'restored':len(wanted),'coverage':1.0 if wanted else None,'emptyReason':None if wanted else 'NO_REQUIRED_STATIC_FACTS'})
    unit_lookup={u['fragmentId']:u for u in original_units}
    for entry in stage_units:
        original=unit_lookup[entry['fragmentId']];fid=entry['fileId']
        require(entry['fileRead']==next(f['fileRead'] for f in stage_files if f['fileId']==fid),'SHARED_FILE_LINK_MISMATCH')
        if original['contextMode']=='FILE_ONLY':
            require(entry['fragmentRead'] is None and entry['fragmentReadMarkdown'] is None,'FILE_ONLY_DUPLICATED_CONTEXT');continue
        unit=read('archive/fragments/'+entry['fragmentId']+'/fragment.json');span=unit['span'];owners=set(unit['nestedMembers'])|{unit['ownerSymbolId']};roots=[]
        for key in expected_by_file[fid]:
            value=expected[key]
            kind=value['kind'];raw=value['value']
            if kind=='REFERENCE' and contained(span,raw['span']):roots.append(key)
            elif kind=='TYPE' and contained(span,raw['data'].get('location',{})):roots.append(key)
            elif kind in {'SYMBOL','FLOW','CONTRACT'} and value.get('owner') in owners:roots.append(key)
            elif kind=='GAP':
                if raw.get('span') and contained(span,raw['span']):roots.append(key)
                elif raw.get('testSymbolId') in owners or raw.get('kind') in {'COMPILER_EVIDENCE_UNAVAILABLE','COMPILER_EVIDENCE_INTEGRITY_UNVERIFIED','SOURCE_ONLY_UNVERIFIED_STRUCTURE','COMPILER_DIAGNOSTIC'}:roots.append(key)
        wanted,missing=closure(roots,True);shared=wanted&expected_file_sets[fid];model=read(entry['fragmentRead']);check_values(model)
        require(sorted(map(compact,model['missingDependencies']))==sorted(map(compact,missing)),'FRAGMENT_MISSING_DEPENDENCIES_NOT_PRESERVED')
        require(set(model['facts'])==wanted-shared and set(model['requiredFactIds'])==wanted-shared and set(model['sharedFactIds'])==shared,'FRAGMENT_REQUIRED_COVERAGE_FAILED')
        require(model['sharedFile']==entry['fileRead'] and shared<=set(file_models[fid]['facts']),'SHARED_FACT_CONTENT_NOT_PRESENT')
        require(model['fragmentId']==entry['fragmentId'] and model['fileId']==fid and model['span']==span and model['byteSpan']==unit['byteSpan'],'FRAGMENT_READING_IDENTITY_MISMATCH')
        expected_status='WITH_GAPS' if missing and original['status']=='AVAILABLE' else original['status']
        require(model['source']=='archive/'+original['source'] and model['status']==expected_status and entry.get('projectionStatus')==expected_status,'FRAGMENT_READING_SOURCE_OR_STATUS_MISMATCH')
        require(path(entry['fragmentReadMarkdown']).read_text(encoding='utf-8')==render_projection(model),'FRAGMENT_MARKDOWN_CONTENT_MISMATCH')
        coverage.append({'kind':'FRAGMENT','fragmentId':entry['fragmentId'],'required':len(wanted),'restored':len(wanted),'coverage':1.0 if wanted else None,'emptyReason':None if wanted else 'NO_REQUIRED_STATIC_FACTS'})
    report=read('projection-report.json');require(report['files']==len(stage_files) and report['fragments']==len(stage_units),'PROJECTION_REPORT_COUNT_MISMATCH')
    measurements={(row['kind'],row.get('fragmentId') or row['fileId']):row for row in report['budgets']}
    require(len(measurements)==len(report['budgets']),'DUPLICATE_BUDGET_RECORD')
    for entry in stage_files+[entry for entry in stage_units if entry.get('fragmentRead')]:
        fragment=bool(entry.get('fragmentRead'));model=read(entry['fragmentRead'] if fragment else entry['fileRead'])
        record=measurements[('FRAGMENT',entry['fragmentId']) if fragment else ('FILE',entry['fileId'])]
        mandatory={**model,'optionalFacts':{}}
        actual={'markdown':core.tokens(render_projection(model)),'json':core.tokens(compact(model)+'\n')}
        minimum={'markdown':core.tokens(render_projection(mandatory)),'json':core.tokens(compact(mandatory)+'\n')}
        budget=manifest['fragmentBudget'] if fragment else manifest['fileBudget']
        status='MANDATORY_OVER_BUDGET' if minimum['markdown']>budget else 'OPTIONAL_OMITTED' if record['omittedOptional'] else 'WITHIN_BUDGET'
        require(record['budget']==budget and record['mandatoryTokens']==minimum and record['actualTokens']==actual and record['status']==status,'BUDGET_MEASUREMENT_MISMATCH')
        require(sorted(model['optionalFacts'])==record['selectedOptional'],'OPTIONAL_SELECTION_REPORT_MISMATCH')
        require(minimum['markdown']>budget or actual['markdown']<=budget,'OPTIONAL_SELECTION_EXCEEDS_BUDGET')
        if fragment:
            require(model['environmentId']==contexts[entry['fileId']].get('environmentId'),'FRAGMENT_ENVIRONMENT_MISMATCH')
            shared_tokens=core.tokens(render_projection(file_models[entry['fileId']]));source_tokens=core.tokens(path(model['source']).read_text(encoding='utf-8'))
            require(record['mandatorySharedFileTokens']==shared_tokens and record['sourceTokens']==source_tokens and record['separateReadUpperBound']==actual['markdown']+shared_tokens+source_tokens,'SHARED_READING_COST_MISMATCH')
    require(report['agentInvocation']=='NONE' and report['targetStateRequired'] is False and report['execution']=='NOT_PERFORMED','STATIC_SCOPE_VIOLATION')
    return {'status':'PASS','files':len(stage_files),'fragments':len(stage_units),'normalizedFacts':len(facts),'targets':len(targets),'requiredCoverage':'100_PERCENT_OR_NA',
            'coverage':coverage,'archiveByteRoundtripFiles':archive_result['byteRoundtripFiles'],'originalIndexRequired':False,'agentInvoked':False,'execution':'NOT_PERFORMED'}
