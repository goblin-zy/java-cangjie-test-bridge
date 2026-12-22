"""One source/reference validator and reader, independent of both native formats."""
from pathlib import Path
import jsonschema
from .core import load,sha,safe,wire


def validate_document(root,doc):
    jsonschema.Draft202012Validator(load(Path(__file__).with_name('schema.json'))).validate(doc)
    tid=doc['task']['id'];registries={}
    for kind in ['sources','spans','declarations','assertions','values','dependencies','gaps','evidence']:
        rows=doc[kind];ids=[x['id'] for x in rows]
        if len(ids)!=len(set(ids)):raise ValueError('DETAIL_DUPLICATE_ID:'+kind)
        registries[kind]={x['id']:x for x in rows}
        if kind not in ('sources','spans') and any(x['task']!=tid or not x['id'].startswith(tid+':') for x in rows):raise ValueError('DETAIL_CROSS_TASK_ID')
    all_ids={key for table in registries.values() for key in table}
    def ref(key,kind):
        if key not in registries[kind]:raise ValueError('DETAIL_MISSING_REFERENCE:'+kind+':'+str(key))
    raw={}
    for source in doc['sources']:
        safe(root,source['path'])
        blob=safe(root,source['storage']).read_bytes()
        if sha(blob)!=source['sha256'] or len(blob)!=source['bytes']:raise ValueError('DETAIL_SOURCE_HASH')
        blob.decode(source['encoding']);raw[source['id']]=blob
    for span in doc['spans']:
        ref(span['source'],'sources');blob=raw[span['source']]
        if not 0<=span['start']<span['end']<=len(blob) or sha(blob[span['start']:span['end']])!=span['sha256']:raise ValueError('DETAIL_DECLARATION_OR_EXPRESSION_RANGE')
        source=registries['sources'][span['source']]
        blob[:span['start']].decode(source['encoding']);blob[:span['end']].decode(source['encoding'])
        native=span['native']
        if native.get('unit')=='UTF16':
            encoded=blob.decode(source['encoding']).encode('utf-16-le')
            for edge in ('start','end'):
                if type(native.get(edge)) is not int or native[edge]<0 or native[edge]*2>len(encoded):raise ValueError('DETAIL_NATIVE_COORDINATE')
                if len(encoded[:native[edge]*2].decode('utf-16-le').encode(source['encoding']))!=span[edge]:raise ValueError('DETAIL_NATIVE_COORDINATE')
        elif native.get('unit')=='BYTE':
            if any(native.get(k)!=span[k] for k in ('start','end')):raise ValueError('DETAIL_NATIVE_COORDINATE')
        else:raise ValueError('DETAIL_NATIVE_COORDINATE_UNIT')
    ref(doc['task']['location'],'spans')
    for kind in ['declarations','values','assertions','dependencies','gaps']:
        for row in doc[kind]:
            if not row['evidence']:raise ValueError('DETAIL_EVIDENCE_REQUIRED')
            for key in row['evidence']:ref(key,'evidence')
            if row.get('location'):ref(row['location'],'spans')
            for key in row.get('inputs',[])+row.get('arguments',[]):ref(key,'values')
            for key in row.get('declarations',[]):ref(key,'declarations')
            for key in ['receiver','fromValue']:
                if row.get(key):ref(row[key],'values')
    for e in doc['evidence']:
        if e['location']:ref(e['location'],'spans')
        elif e['kind']=='SOURCE':raise ValueError('DETAIL_SOURCE_EVIDENCE_LOCATION_REQUIRED')
    if len(doc['assertions'])!=doc['task']['assertionCount'] or [x['order'] for x in doc['assertions']]!=list(range(len(doc['assertions']))):raise ValueError('DETAIL_ASSERTION_COUNT_OR_ORDER')
    for a in doc['assertions']:
        for param in a['parameters']:ref(param['value'],'values')
        if doc['language']=='CANGJIE' and a['exactness']=='EXACT_RUNTIME_CLASS':raise ValueError('DETAIL_FALSE_EXACT_CLASS_CLAIM')
    for gap in doc['gaps']:
        if any(key not in all_ids for key in gap['affects']):raise ValueError('DETAIL_GAP_REFERENCE')
    return doc


def catalog(root):
    root=Path(root);manifest=load(root/'manifest.json');index=load(root/'index.json')
    if manifest.get('schema')!='jtcc-detail-manifest-v1' or index.get('schema')!='jtcc-detail-index-v1':raise ValueError('DETAIL_BUNDLE_VERSION')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'manifest.json'}
    if actual!=set(manifest['files']):raise ValueError('DETAIL_BUNDLE_FILE_SET')
    for name,digest in manifest['files'].items():
        if sha(safe(root,name).read_bytes())!=digest:raise ValueError('DETAIL_BUNDLE_HASH')
    ids=[x['task'] for x in index['tasks']]
    if not ids or len(ids)!=len(set(ids)):raise ValueError('DETAIL_DUPLICATE_OR_EMPTY_TASKS')
    for entry in index['tasks']:
        doc=validate_document(root,load(safe(root,entry['path'])))
        if (doc['task']['id'],doc['language'],doc['snapshot'])!=(entry['task'],index['language'],index['snapshot']):raise ValueError('DETAIL_TASK_IDENTITY')
    return index


def read(root,task=None,view='summary',node=None,max_bytes=2000000):
    index=catalog(root)
    if task is None:
        if node:raise ValueError('DETAIL_TASK_REQUIRED')
        result=index
    else:
        matches=[x for x in index['tasks'] if x['task']==task]
        if len(matches)!=1:raise ValueError('DETAIL_UNKNOWN_TASK')
        doc=load(safe(root,matches[0]['path']))
        if view=='contract':result=doc
        elif view=='summary':result={k:doc[k] for k in ['schema','language','snapshot','task','gaps']}
        elif view in ['assertions','values','dependencies','declarations','gaps','evidence','sources','spans']:
            rows=doc[view]
            if node is not None:
                rows=[x for x in rows if x['id']==node]
                if len(rows)!=1:raise ValueError('DETAIL_UNKNOWN_OR_CROSS_TASK_NODE')
            result=dict(task=task,language=doc['language'],kind=view,items=rows)
        else:raise ValueError('DETAIL_UNKNOWN_VIEW')
    if max_bytes<=0 or len(wire(result))>max_bytes:raise ValueError('DETAIL_QUERY_TOO_LARGE')
    return result
