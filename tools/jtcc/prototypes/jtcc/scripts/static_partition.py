"""PR-03 static delivery units: original UTF-16 spans, no target/Agent state."""
from source_text import SourceError
from semantic_index import uid

VERSION='ast-member-bodies-v1'


def partition_file(file_id,symbols,view,policy='members',position_trusted=True):
    if policy not in {'members','file'}:raise ValueError('UNKNOWN_FRAGMENT_POLICY')
    if policy=='file':
        end=len(view.boundaries)-1;a,b=view.byte_span(0,end)
        return {'policy':'WHOLE_FILE','version':VERSION,'contextMode':'FILE_ONLY','reason':'EXPLICIT_FILE_POLICY',
                'units':[{'id':'F'+uid(file_id,'whole-file')[:20],'ownerSymbolId':None,'kind':'whole_file',
                          'span':{'start':0,'end':end,'unit':'utf16'},'byteSpan':{'start':a,'end':b},'nestedMembers':[],'partitionReason':'EXPLICIT_FILE_POLICY'}],
                'retainedMembers':[],'positionTrusted':position_trusted}
    if not position_trusted:raise SourceError('POSITION_UNTRUSTED','Member partition requires verified source positions')
    candidates=[];retained=[]
    for symbol in symbols:
        raw=symbol['detail'];kind=symbol['kind']
        if kind not in {'method','constructor','initializer','field'}:continue
        start,end=(raw.get('initializer_start'),raw.get('initializer_end')) if kind=='field' else (raw.get('body_start'),raw.get('body_end'))
        if start is None and end is None:
            retained.append({'symbolId':symbol['id'],'kind':kind,'reason':'NO_SEPARATE_EXECUTABLE_BODY'});continue
        if not isinstance(start,int) or not isinstance(end,int) or start>=end:raise SourceError('INVALID_FRAGMENT_RANGE',str(symbol['id']))
        if not isinstance(raw.get('start'),int) or not isinstance(raw.get('end'),int) or not raw['start']<=start<end<=raw['end']:
            raise SourceError('FRAGMENT_OUTSIDE_DECLARATION',str(symbol['id']))
        a,b=view.byte_span(start,end)
        candidates.append({'id':'F'+uid(symbol['id'],'fragment')[:20],'ownerSymbolId':symbol['id'],'kind':kind,
                           'span':{'start':start,'end':end,'unit':'utf16'},'byteSpan':{'start':a,'end':b},'nestedMembers':[],
                           'partitionReason':'FIELD_INITIALIZER_EXPRESSION' if kind=='field' else 'COMPLETE_MEMBER_BODY'})
    outer=[];seen=set()
    for candidate in sorted(candidates,key=lambda r:(r['span']['start'],-r['span']['end'],r['id'])):
        start,end=candidate['span']['start'],candidate['span']['end']
        if (start,end) in seen:
            raise SourceError('DUPLICATE_FRAGMENT_RANGE',candidate['id'])
        seen.add((start,end))
        container=next((unit for unit in outer if unit['span']['start']<=start and end<=unit['span']['end']),None)
        if container:
            container['nestedMembers'].append(candidate['ownerSymbolId']);continue
        if outer and start<outer[-1]['span']['end']:raise SourceError('OVERLAPPING_FRAGMENTS',candidate['id'])
        outer.append(candidate)
    if not outer:
        result=partition_file(file_id,symbols,view,'file',position_trusted)
        result.update(reason='NO_SEPARATE_EXECUTABLE_MEMBERS',retainedMembers=retained)
        result['units'][0]['partitionReason']=result['reason']
        return result
    return {'policy':'MEMBER_BODIES','version':VERSION,'contextMode':'FILE_AND_FRAGMENT','reason':'MAXIMAL_NONOVERLAPPING_MEMBER_BODIES',
            'units':outer,'retainedMembers':retained,'positionTrusted':True}


def reconstruct_skeleton(view,partition):
    """Build a source reference skeleton and verify exact original byte reconstruction."""
    if partition['policy']=='WHOLE_FILE':
        return view.raw,view.text,{'status':'PASS','strategy':'ORIGINAL_FILE_REUSED','fragments':1}
    raw=view.raw;edits=[]
    for unit in partition['units']:
        token='__JTCC_'+unit['id']+'__' if unit['kind']=='field' else '{ /* JTCC_FRAGMENT '+unit['id']+' */ }'
        encoded=token.encode(view.decision['encoding'],errors='strict')
        if encoded in view.raw:raise SourceError('PLACEHOLDER_COLLISION',unit['id'])
        start,end=unit['span']['start'],unit['span']['end'];a,b=view.byte_span(start,end)
        edits.append((a,b,encoded,view.slice_bytes(start,end)))
        unit['sourcePlaceholder']=token
    for a,b,token,_ in reversed(edits):raw=raw[:a]+token+raw[b:]
    restored=raw
    for _,_,token,original in edits:
        if restored.count(token)!=1:raise SourceError('PLACEHOLDER_COLLISION','Skeleton marker is not unique')
        restored=restored.replace(token,original)
    if restored!=view.raw:raise SourceError('BYTE_ROUNDTRIP_FAILED','Reconstructed bytes differ')
    text=raw[view.decision['bomBytes']:].decode(view.decision['encoding'],errors='strict')
    return raw,text,{'status':'PASS','strategy':'EXACT_RAW_BYTE_REPLACEMENT','fragments':len(edits)}
