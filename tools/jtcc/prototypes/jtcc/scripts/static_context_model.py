"""Read-only static material view. No target skeleton, mapping registry or task execution."""
from collections import defaultdict
import json
import hashlib
from pathlib import Path
from semantic_index import SemanticIndex
from source_text import SourceText,SourceError


class StaticMaterialView:
    def __init__(self,root):
        self.root=Path(root).resolve();self.index=SemanticIndex(self.root,read_only=True);self.db=self.index.db
        self.manifest=json.loads((self.root/'project.json').read_text(encoding='utf-8'))
        self.tables={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.environments={r['id']:json.loads(r['payload']) for r in self.db.execute('SELECT * FROM environments')}
        self.files={r['id']:dict(r) for r in self.db.execute('SELECT * FROM files')}
        self.paths={r['path']:r for r in self.files.values()}
        self.overlay=json.loads((self.root/'compiler-evidence.json').read_text(encoding='utf-8')) if (self.root/'compiler-evidence.json').exists() else None
        self.tests={r['symbol_id']:dict(r) for r in self.db.execute('SELECT * FROM tests')}
        self.contracts={r['symbol_id']:json.loads(r['payload']) for r in self.db.execute('SELECT * FROM test_semantic_contracts')} if 'test_semantic_contracts' in self.tables else {}

    def close(self):self.index.close()

    def selected_files(self):
        lock=self.manifest.get('scopeLock');selected=set(lock['translationFiles']) if lock else None
        return [file for file in sorted(self.files.values(),key=lambda r:(r['path'],r['id']))
                if self.environments[file['environment_id']]['sourceSet']=='test' and (selected is None or file['path'] in selected)]

    def source(self,file):
        metadata=json.loads(file['payload']);decision=metadata.get('encodingDecision',{})
        env=self.environments[file['environment_id']]
        raw=(self.root/'source'/file['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=file['source_hash']:raise ValueError('SOURCE_HASH_MISMATCH: '+file['path'])
        view=SourceText.decode(raw,env.get('sourceEncoding'),decision.get('encoding') or env.get('encodingOverrides',{}).get(file['path']))
        if decision.get('decodedHash') and view.manifest()['decodedHash']!=decision['decodedHash']:raise SourceError('DECODED_HASH_MISMATCH',file['path'])
        return view,metadata

    def symbols(self,file_id):
        result=[]
        for row in self.db.execute('SELECT * FROM symbols WHERE file_id=? AND external=0 ORDER BY id',(file_id,)):
            raw=json.loads(row['payload']);annotations=raw.get('annotations',[]);kind=row['kind']
            role='TYPE' if kind=='type' else 'FIELD' if kind=='field' else 'CONSTRUCTOR' if kind=='constructor' else 'INITIALIZER' if kind=='initializer' else 'HELPER'
            if row['id'] in self.tests:role='TEST'
            elif any(a.rsplit('.',1)[-1] in {'BeforeEach','BeforeAll','Before','BeforeClass','AfterEach','AfterAll','After','AfterClass'} for a in annotations):role='LIFECYCLE_CANDIDATE'
            elif any(a.rsplit('.',1)[-1] in {'Test','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate'} for a in annotations):role='TEST_CANDIDATE'
            result.append({'id':row['id'],'kind':kind,'name':raw.get('name'),'declaredSignature':row['declared_signature'],
                           'resolvedSignature':row['resolved_signature'],'owner':raw.get('owner'),'role':role,
                           'roleEvidence':'INDEXED_TEST_DECLARATION' if row['id'] in self.tests else 'SOURCE_STRUCTURE_OR_ANNOTATION',
                           'annotations':annotations,'detail':raw})
        return sorted(result,key=lambda s:(s['detail'].get('start',-1),s['detail'].get('end',-1),s['id']))

    def references(self,file_id):
        merged='merged_bindings' in self.tables
        query='SELECT r.*'+(',m.payload AS merged_payload' if merged else '')+' FROM refs r'+(' LEFT JOIN merged_bindings m ON m.reference_id=r.id' if merged else '')+' WHERE r.file_id=? ORDER BY r.id'
        result=[]
        for row in self.db.execute(query,(file_id,)):
            raw=json.loads(row['payload']);loc=raw.get('location',{});binding=json.loads(row['merged_payload']) if merged and row['merged_payload'] else None
            target=binding.get('compilerTarget') if binding else None
            if target is None and row['target_symbol_id']:
                symbol=self.db.execute('SELECT s.*,f.path FROM symbols s LEFT JOIN files f ON s.file_id=f.id WHERE s.id=?',(row['target_symbol_id'],)).fetchone()
                if symbol:
                    item=json.loads(symbol['payload']);origin={'kind':'SOURCE','declaration':{'file':symbol['path'],'start':item.get('start'),'end':item.get('end')}} if symbol['path'] else {'kind':'SOLVER_EXTERNAL_UNVERIFIED'}
                    target={'elementKey':None,'declaredSignature':symbol['resolved_signature'] or symbol['declared_signature'],'origin':origin}
            result.append({'id':row['id'],'sourceAnchor':raw.get('sourceAnchor'),'sourceSymbolId':row['source_symbol_id'],
                           'kind':row['kind'],'name':raw.get('name'),'span':{'start':loc.get('start'),'end':loc.get('end'),'unit':'utf16'},
                           'byteSpan':{'start':loc.get('byteStart'),'end':loc.get('byteEnd')},
                           'status':binding['status'] if binding else 'SOLVER_ONLY','trusted':bool(binding and binding['trusted']),
                           'role':binding.get('role','UNKNOWN') if binding else 'UNKNOWN','target':target,
                           'inferredType':binding.get('inferredType') if binding else None,
                           'bindingEvidence':binding,
                           'cause':binding.get('primaryCause') if binding else 'COMPILER_EVIDENCE_UNAVAILABLE',
                           'parserObservation':{'resolution':row['resolution'],'evidence':row['evidence'],'reason':row['unresolved_reason'],
                                                'targetOwner':raw.get('target_owner'),'targetSignature':raw.get('target_signature')}})
        return sorted(result,key=lambda r:(r['span']['start'] if r['span']['start'] is not None else -1,r['span']['end'] or -1,r['id']))

    def facts(self,symbol_ids):
        result=[]
        for sid in symbol_ids:
            result.extend({'id':row['id'],'symbolId':sid,'kind':row['kind'],'evidence':row['evidence'],'data':json.loads(row['payload'])}
                          for row in self.db.execute('SELECT * FROM facts WHERE symbol_id=? ORDER BY id',(sid,)))
        return result

    def type_edges(self,file_id):
        if 'type_edges' not in self.tables:return []
        return [{'id':r['id'],'kind':r['kind'],'status':r['status'],'targetKey':r['target_key'],'data':json.loads(r['payload'])}
                for r in self.db.execute('SELECT * FROM type_edges WHERE file_id=? ORDER BY id',(file_id,))]

    def compiler_diagnostics(self,file_id):
        if 'compiler_diagnostics' not in self.tables:return []
        return [json.loads(r[0]) for r in self.db.execute('SELECT payload FROM compiler_diagnostics WHERE file_id=? ORDER BY id',(file_id,))]

    def compiler_evidence(self,file_id):
        if 'compiler_observations' not in self.tables:return {'observations':[],'referenceEvidence':[],'diagnostics':[]}
        observations=[{'id':r['id'],'data':json.loads(r['payload'])} for r in self.db.execute('SELECT id,payload FROM compiler_observations WHERE file_id=? ORDER BY id',(file_id,))]
        evidence=[]
        for r in self.db.execute('SELECT e.* FROM reference_evidence e JOIN refs r ON r.id=e.reference_id WHERE r.file_id=? ORDER BY e.id',(file_id,)):
            data=json.loads(r['payload'])
            if isinstance(data.get('payload'),str):
                original=json.loads(data.pop('payload'))
                for key in ['location','target_location']:
                    location=original.get(key) or {}
                    if location.get('file'):
                        location['file']=location['file'].replace('\\','/').rsplit('/source/',1)[-1]
                data['observation']=original
            evidence.append({k:r[k] for k in ['id','reference_id','backend','stable_anchor','observation_id','status']}|{'data':data})
        return {'observations':observations,'referenceEvidence':evidence,'diagnostics':self.compiler_diagnostics(file_id)}


def contains(span,other):
    return isinstance(other.get('start'),int) and isinstance(other.get('end'),int) and span['start']<=other['start']<=other['end']<=span['end']


def gap_for_reference(reference):
    return {'kind':'REFERENCE_EVIDENCE_GAP','referenceId':reference['id'],'sourceAnchor':reference['sourceAnchor'],
            'status':reference['status'],'cause':reference['cause'],'span':reference['span']}


def member_summary(symbol,units,view):
    raw=symbol['detail'];container=next((u for u in units if symbol['id']==u['ownerSymbolId'] or symbol['id'] in u['nestedMembers']),None)
    result={k:v for k,v in symbol.items() if k!='detail'}
    result.update(span={'start':raw.get('start'),'end':raw.get('end'),'unit':'utf16'},fragmentId=container['id'] if container else None,
                  bodySpan={'start':raw.get('body_start'),'end':raw.get('body_end')},initializerSpan={'start':raw.get('initializer_start'),'end':raw.get('initializer_end')})
    for key in ['parameters','return_type','field_type','type_parameters','extends_types','implements','throws','modifiers','type_kind','structure_boundary']:
        if key in raw:result[key]=raw[key]
    end=raw.get('signature_end',raw.get('header_end'))
    if view and isinstance(raw.get('start'),int) and isinstance(end,int):
        try:result['declarationSource']=view.slice_text(raw['start'],end)
        except SourceError:result['declarationSource']=None
    return result


def fragment_context(file_context,unit,file_path,fragment_path):
    span=unit['span'];members={unit['ownerSymbolId'],*unit['nestedMembers']}
    refs=[r for r in file_context['references'] if contains(span,r['span'])]
    crossing=[r for r in file_context['references'] if isinstance(r['span']['start'],int) and isinstance(r['span']['end'],int) and r['span']['start']<span['end'] and r['span']['end']>span['start'] and not contains(span,r['span'])]
    edges=[r for r in file_context['typeEdges'] if contains(span,r['data']['location'])]
    contracts=[c for c in file_context['testContracts'] if c.get('testSymbolId') in members]
    facts=[f for f in file_context['memberFacts'] if f['symbolId'] in members]
    gaps=[gap_for_reference(r) for r in refs if not r['trusted']]
    gaps.extend(g for g in file_context['gaps'] if g['kind'] in {'COMPILER_EVIDENCE_UNAVAILABLE','COMPILER_EVIDENCE_INTEGRITY_UNVERIFIED','SOURCE_ONLY_UNVERIFIED_STRUCTURE','COMPILER_DIAGNOSTIC'})
    gaps.extend({'kind':'CROSS_BOUNDARY_REFERENCE','referenceId':r['id'],'span':r['span']} for r in crossing)
    gaps.extend({'kind':'TYPE_EVIDENCE_GAP','edgeId':edge['id'],'status':edge['status']} for edge in edges if edge['status']!='COMPILER_BOUND')
    gaps.extend({'kind':'TEST_SEMANTIC_GAP','testSymbolId':c['testSymbolId'],'detail':gap} for c in contracts for gap in c['gaps'])
    return {'schemaVersion':'jtcc-fragment-context-v1','sourceSnapshotId':file_context['sourceSnapshotId'],
            'compilerEvidenceRevision':file_context['compilerEvidenceRevision'],'fileId':file_context['fileId'],'fragmentId':unit['id'],
            'fileContext':file_path,'source':fragment_path,'ownerSymbolId':unit['ownerSymbolId'],'nestedMemberIds':unit['nestedMembers'],
            'kind':unit['kind'],'span':span,'byteSpan':unit['byteSpan'],'partitionReason':unit['partitionReason'],
            'references':refs,'typeEdges':edges,'memberFacts':facts,'testContracts':contracts,'gaps':gaps,
            'sharedMaterial':['package/imports','type hierarchy and annotations','field/Fixture/helper declarations','file-level test context','project resource inventory'],
            'semantics':'Complete original member body/expression; not an executable statement slice',
            'status':'WITH_GAPS' if gaps else 'AVAILABLE','targetStatus':'NOT_REQUIRED'}
