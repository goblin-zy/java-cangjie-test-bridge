"""D1 read-only adapter for the additive Java expression-facts-v1 ABI."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

if __package__ in {None, ''}:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jtcc as core
from semantic_index import SemanticIndex, uid
from source_text import SourceText

VERSION='jtcc-expression-evidence-v1'
NODE_FIELDS={'receiverId','typeId','initializerId','assignmentTargetId','valueId','declarationId',
             'arrayId','indexId','leftId','rightId','operandId','innerId','conditionId','thenId','elseId','bodyId'}
NODE_LIST_FIELDS={'argumentIds','typeArgumentIds','parameterIds','valueIds','dimensionIds','declarationIds'}


def hashfile(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_expressions(root, files=None):
    """Read only; retain the parser/compiler binding statuses without promotion."""
    root=Path(root).resolve();manifest=core.read(root/'project.json')
    revision=core.read(root/'compiler-evidence.json').get('evidenceRevision') if (root/'compiler-evidence.json').is_file() else None
    index=SemanticIndex(root,read_only=True)
    output={'schemaVersion':VERSION,'sourceSnapshotId':manifest['snapshot'],'compilerEvidenceRevision':revision,
            'scope':'STRUCTURED_SYNTAX_AND_REGION_LOCAL_EVALUATION; NOT_TEST_CONTRACTS',
            'files':{},'nodes':{},'expressions':{},'regions':{},'events':{},'gaps':[]}
    try:
        selected=index.db.execute('SELECT * FROM files ORDER BY path,id').fetchall()
        if files is not None:
            requested=set(files);known={r['path'] for r in selected}
            if requested-known:raise ValueError('UNKNOWN_SOURCE_FILE: '+str(sorted(requested-known)))
            selected=[r for r in selected if r['path'] in requested]
        has_merged=index.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='merged_bindings'").fetchone() is not None
        for file in selected:
            fid=file['id'];eid=file['environment_id'];snapshot=manifest['snapshot']
            path=core.safe(root/'source',file['path']);raw=path.read_bytes()
            if hashfile(path)!=file['source_hash'] or manifest['sourceHashes'].get(file['path'])!=file['source_hash']:raise ValueError('SOURCE_HASH_MISMATCH')
            metadata=json.loads(file['payload']);view=SourceText.decode(raw,override=metadata.get('encodingDecision',{}).get('encoding'))
            if metadata.get('expressionFactsVersion')!='expression-facts-v1':raise ValueError('EXPRESSION_FACTS_MISSING: rerun Java analysis; '+file['path'])
            if metadata.get('positionTrusted') is False or metadata.get('encodingDecision',{}).get('positionTrusted') is False:raise ValueError('POSITION_UNTRUSTED')
            rows=index.db.execute('SELECT * FROM nodes WHERE file_id=? ORDER BY id',(fid,)).fetchall()
            local={json.loads(r['payload'])['nodeId']:r['id'] for r in rows}
            parents={r['id']:r['parent_id'] for r in rows}
            symbols={r['node_id']:r['id'] for r in index.db.execute("SELECT id,node_id FROM symbols WHERE file_id=? AND kind IN ('method','constructor','initializer','field')",(fid,))}
            bindings={}
            for ref in index.db.execute('SELECT * FROM refs WHERE file_id=? ORDER BY id',(fid,)):
                evidence=json.loads(ref['payload']);merged=None
                if has_merged:
                    m=index.db.execute('SELECT payload FROM merged_bindings WHERE reference_id=?',(ref['id'],)).fetchone()
                    if m:merged=json.loads(m[0])
                bindings.setdefault(ref['source_node_id'],[]).append({
                    'referenceId':ref['id'],'targetSymbolId':ref['target_symbol_id'],
                    'sourceName':evidence.get('name'),
                    'parserResolution':ref['resolution'],'parserEvidence':ref['evidence'],
                    'parserTargetSignature':evidence.get('target_signature'),'parserTargetOwner':evidence.get('target_owner'),
                    'parserStatic':evidence.get('static'),'receiverType':evidence.get('receiver_type'),
                    'merged':merged})
            def node_id(value):
                if value is not None and value not in local:raise ValueError('EXPRESSION_NODE_LINK_MISSING: '+str(value))
                return local.get(value)
            def identity(kind,value):return uid(snapshot,eid,fid,kind,value) if value is not None else None
            def expr_id(value):return identity('expression',value)
            def member(nid):
                while nid is not None:
                    if nid in symbols:return symbols[nid]
                    nid=parents.get(nid)
                return None
            output['files'][fid]={'path':file['path'],'environmentId':eid,'sourceHash':file['source_hash'],'parseStatus':file['status']}
            for row in rows:
                value=json.loads(row['payload']);nid=row['id'];loc=value['location']
                anchor={'snapshotId':snapshot,'environmentId':eid,'fileId':fid,'path':file['path'],
                        'sourceHash':file['source_hash'],'span':{'start':row['start'],'end':row['end'],'unit':'utf16'}}
                if row['start'] is not None and row['end'] is not None:
                    a,b=view.byte_span(row['start'],row['end']);anchor['byteSpan']={'start':a,'end':b}
                    text=view.slice_text(row['start'],row['end'])
                else:text=None
                output['nodes'][nid]={'kind':row['kind'],'anchor':anchor,'parentId':row['parent_id']}
                roles=value.get('expression')
                if roles:
                    if roles.get('schemaVersion')!='expression-facts-v1':raise ValueError('EXPRESSION_VERSION_UNSUPPORTED')
                    links={k:node_id(v) for k,v in roles.items() if k in NODE_FIELDS}
                    links.update({k:[node_id(v) for v in values] for k,values in roles.items() if k in NODE_LIST_FIELDS})
                    item={k:v for k,v in roles.items() if k not in NODE_FIELDS|NODE_LIST_FIELDS}
                    item.update(exprId=expr_id(value['nodeId']),nodeId=nid,memberId=member(nid),kind=row['kind'],
                                anchor=anchor,source=text,links=links,bindings=bindings.get(nid,[]))
                    output['expressions'][item['exprId']]=item
                    if item['status']=='UNSUPPORTED':output['gaps'].append({'code':'EXPRESSION_UNSUPPORTED','nodeId':nid,'anchor':anchor})
                if value.get('executionRegion'):
                    r=dict(value['executionRegion']);r['regionId']=identity('region',r['regionId'])
                    r['ownerNodeId']=node_id(r['ownerNodeId']);r['parentRegionId']=identity('region',r['parentRegionId'])
                    r['anchor']=anchor;r['memberId']=member(nid)
                    output['regions'][r['regionId']]=r
                    if r['status']=='PARTIAL':output['gaps'].append({'code':'REGION_ORDER_UNSUPPORTED','regionId':r['regionId'],'anchor':anchor})
                if value.get('evaluation'):
                    event=dict(value['evaluation']);event['eventId']=identity('event',event['eventId'])
                    event['resultId']=identity('result',event['resultId']);event['regionId']=identity('region',event['regionId'])
                    event['predecessors']=[identity('event',p) for p in event['predecessors']]
                    event['memberNodeId']=node_id(event['memberNodeId']);event['exprId']=expr_id(value['nodeId'])
                    event['anchor']=anchor;event['memberId']=member(nid)
                    output['events'][event['eventId']]=event
        validate_relations(output)  # reject broken raw links before normalization
        refine_qualifier_roles(output)
        validate_relations(output)
        return output
    finally:index.close()


def refine_qualifier_roles(data):
    """A compiler-confirmed type qualifier has no evaluated receiver value.

    This is a binding-to-syntax mapping, not expression parsing or trust inference.
    Keep the Java syntax ordinal separately when removing these syntax markers.
    """
    for identifier,event in list(data['events'].items()):
        expr=data['expressions'][event['exprId']]
        merged=[b['merged'] for b in expr['bindings'] if b.get('merged')]
        if expr['kind'] in {'NameExpr','FieldAccessExpr'} and any(b.get('trusted') and b.get('role')=='TYPE_QUALIFIER' for b in merged):
            expr['evaluationClassification']='TYPE_QUALIFIER_NO_EVALUATION'
            del data['events'][identifier]
        else:
            event['evaluationStatus']='UNRESOLVED_NAME_ROLE' if expr['kind']=='NameExpr' and not expr['links'].get('declarationId') and not any(b.get('trusted') and b.get('role') in {'VALUE_REFERENCE','FIELD_ACCESS'} for b in merged) else 'POTENTIAL_EVALUATION'
            event['sourceOrderWithinRegion']=event['orderWithinRegion']
    for region_id,region in data['regions'].items():
        if region['status']!='STRUCTURED':continue
        events=sorted((e for e in data['events'].values() if e['regionId']==region_id),key=lambda e:e['sourceOrderWithinRegion'])
        for i,event in enumerate(events):
            event['orderWithinRegion']=i;event['predecessors']=[events[i-1]['eventId']] if i else []


def validate_relations(data):
    """Check graph invariants; behavioral correctness is checked by independent fixtures."""
    nodes=data['nodes'];events=data['events'];regions=data['regions'];results=set();orders={}
    for expr in data['expressions'].values():
        for key,value in expr['links'].items():
            for target in value if isinstance(value,list) else [value]:
                if target is not None and (target not in nodes or nodes[target]['anchor']['fileId']!=expr['anchor']['fileId']):raise ValueError('INVALID_EXPRESSION_LINK: '+key)
    for region in regions.values():
        if region['parentRegionId'] is not None and region['parentRegionId'] not in regions:raise ValueError('INVALID_PARENT_REGION')
        seen=set();current=region['regionId']
        while current is not None:
            if current in seen:raise ValueError('REGION_PARENT_CYCLE')
            seen.add(current);current=regions[current]['parentRegionId']
    for event in events.values():
        if event['exprId'] not in data['expressions'] or event['regionId'] not in regions:raise ValueError('INVALID_EVENT_LINK')
        region=regions[event['regionId']]
        expr=data['expressions'][event['exprId']]
        if event['memberId']!=expr['memberId'] or event['memberId']!=region['memberId'] or event['memberNodeId']!=region['ownerNodeId']:raise ValueError('EVENT_MEMBER_MISMATCH')
        if event['anchor']!=expr['anchor'] or event['anchor']['fileId']!=region['anchor']['fileId']:raise ValueError('EVENT_ANCHOR_MISMATCH')
        node=expr['nodeId'];seen=set();ancestors=[]
        if event['eventKind']=='LAMBDA_CREATION':node=nodes[node]['parentId']
        while node is not None:
            if node in seen or node not in nodes:raise ValueError('INVALID_NODE_ANCESTRY')
            seen.add(node);ancestors.append(node);node=nodes[node]['parentId']
        owners={r['ownerNodeId']:r['regionId'] for r in regions.values()}
        nearest=next((owners[n] for n in ancestors if n in owners),None)
        if nearest!=event['regionId']:raise ValueError('EVENT_REGION_OWNERSHIP_MISMATCH')
        if event['resultId']:
            if event['resultId'] in results:raise ValueError('RESULT_ID_REUSED')
            results.add(event['resultId'])
        order=event['orderWithinRegion']
        if region['status']=='PARTIAL' and (order is not None or event['predecessors']):raise ValueError('UNSUPPORTED_REGION_HAS_LINEAR_ORDER')
        if region['status']=='STRUCTURED' and (not isinstance(order,int) or isinstance(order,bool) or order<0):raise ValueError('STRUCTURED_REGION_ORDER_MISSING')
        for p in event['predecessors']:
            if order is None or p not in events or events[p]['regionId']!=event['regionId'] or events[p]['orderWithinRegion']!=order-1:raise ValueError('INVALID_EVENT_PREDECESSOR')
        if order is not None:orders.setdefault(event['regionId'],[]).append(order)
    for region_id,values in orders.items():
        if sorted(values)!=list(range(len(values))):raise ValueError('NON_CONTIGUOUS_EVENT_ORDER')
        sequence=sorted((e for e in events.values() if e['regionId']==region_id),key=lambda e:e['orderWithinRegion'])
        for i,event in enumerate(sequence):
            expected=[] if i==0 else [sequence[i-1]['eventId']]
            if event['predecessors']!=expected:raise ValueError('INVALID_EVENT_PREDECESSOR: required unique immediate predecessor missing')


def export_expressions(root,output,files=None):
    root=Path(root).resolve();out=Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):raise ValueError('OUTPUT_NOT_DISJOINT_OR_EXISTS')
    before=hashfile(root/'index/semantic.db');data=read_expressions(root,files)
    core.validate(data,'expression-evidence.schema.json')
    report={'status':'PASS','scope':data['scope'],'files':len(data['files']),'expressions':len(data['expressions']),
            'events':len(data['events']),'regions':len(data['regions']),
            'gapCounts':dict(sorted(Counter(g['code'] for g in data['gaps']).items())),
            'inputDatabaseSha256':before,'inputDatabaseUnchanged':before==hashfile(root/'index/semantic.db'),
            'sourceSnapshotId':data['sourceSnapshotId'],'compilerEvidenceRevision':data['compilerEvidenceRevision'],
            'indexRequiredForEvidenceRecheck':True,'testContracts':'NOT_IMPLEMENTED'}
    if not report['inputDatabaseUnchanged']:raise ValueError('INPUT_DATABASE_CHANGED')
    out.parent.mkdir(parents=True,exist_ok=True)
    with core.staging_directory(out.parent) as temporary:
        stage=Path(temporary)/'published';stage.mkdir()
        core.write(stage/'expression-facts.json',data);core.write(stage/'report.json',report)
        core.write(stage/'manifest.json',{'schemaVersion':VERSION,'contentId':core.digest(data),
                    'sourceSnapshotId':data['sourceSnapshotId'],'artifacts':{p.name:hashfile(p) for p in sorted(stage.iterdir())}})
        os.replace(stage,out)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--file',action='append');args=parser.parse_args()
    print(json.dumps(export_expressions(args.index,args.output,args.file),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
