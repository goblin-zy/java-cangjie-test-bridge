"""Human reading routes over the existing two layers; index is read by code only."""
from pathlib import Path
import json
from r06.context import load
from r06.lookup import query61

REASONS={
 'SOURCE_REFERENCE':'Direct source dependency: retained to interpret calls and data used by this task.',
 'POTENTIAL_INITIALIZER_EFFECT':'Initialization support: retained because initialization may affect this task; effects are not proved.',
 'DECLARING_TYPE_INITIALIZATION':'Declaring-type initialization support: retained because initialization may affect this task; effects are not proved.',
 'FRAMEWORK_PREPARATION_DECLARATION':'Lifecycle support: retained because the test framework may invoke this fixture before the task.',
}
def reason(item):
    return REASONS.get(item['relation'],'Conservative support: retained because independence from this task is not proved.')

def gap_text(gap):
    code=gap['code'];kind=gap['kind']
    if code=='CLASS_INITIALIZATION_NOT_EXECUTED':return 'Class initialization source is available; this tool has not executed it or proved its effects and ordering.'
    if code=='INSTANCE_INITIALIZATION_NOT_EXECUTED':return 'Instance initialization source is available; this tool has not executed it or proved its effects and ordering.'
    if code=='FIXTURE_EFFECT_NOT_ANALYZED':return 'Fixture declarations are available; their complete effects have not been analyzed.'
    if code=='DEFERRED_ENTRY_UNKNOWN':return 'Deferred code is conditional on the framework reaching and invoking the callback; actual execution is not proved.'
    if code=='MAY_WRITE_BARRIER':return 'Calls may change state or throw; complete effects and resulting state are not proved.'
    if kind=='discovery':return 'Test discovery is based on supported static declarations; runtime extensions and execution are not proved.'
    if kind=='unsupported_assertion':return 'An assertion candidate lacks a supported semantic interpretation; inspect its source and detailed facts.'
    if kind=='source':return 'Some supporting source or binding remains unavailable or bounded; inspect the gap detail before relying on completeness.'
    return 'Some static semantics remain unproved; inspect the gap detail before relying on this interpretation.'

def route(out,primary,lookup,max_bytes=2000000,_index=None):
    index=_index if _index is not None else load(Path(out)/'context-index.json')
    def query(rid):return query61(out,rid,fragment=fid,max_bytes=max_bytes,_index=index)
    tasks=[t for t in index['fragments'] if t['primary']==primary]
    if len(tasks)!=1:raise ValueError('UNKNOWN_READING_TASK')
    task=tasks[0];fid=task['fragmentId']
    if lookup=='required':
        response={'kind':'required_queries','snapshot':index['snapshot'],'fragmentId':fid,
                  'content':[query(rid) for rid in task['reading']['requiredQueries']]}
        if len(json.dumps(response,ensure_ascii=False).encode())>max_bytes:raise ValueError('QUERY_TOO_LARGE_REQUEST_EXPLICIT_MAX_BYTES')
        return response
    if lookup=='contract':return query(task['lookup']['contract'])
    if lookup=='source-file':return query(task['lookup']['sourceFile'])
    if lookup.startswith('source:'):
        rid=task['lookup']['members'].get(lookup[7:])
        if rid is None:raise ValueError('UNKNOWN_READING_MEMBER')
        return query(rid)
    kind,_,number=lookup.partition(':')
    if kind not in {'gap','event','value','origin','evidence','business'} or not number.isdecimal() or int(number)<1:raise ValueError('UNKNOWN_READING_LOOKUP')
    resources=sorted(rid for rid,r in index['resources'].items() if r['kind']==kind and fid in r['fragmentIds'])
    if int(number)>len(resources):raise ValueError('UNKNOWN_READING_LOOKUP')
    return query(resources[int(number)-1])

def entries(index,task,detail):
    result=[('Complete current source file','source-file')]
    if task['reading']['requiredQueries']:result.insert(0,('Mandatory supporting material','required'))
    for choice in detail['selection']:
        if choice['mode']=='FULL':continue
        item=next(i for i in detail['items'] if i['symbolId']==choice['symbolId'])
        result.append(('Complete '+item['signature'].split('#',1)[-1],'source:'+item['signature']))
    fid=task['fragmentId']
    for kind in ['gap','event','value','origin','evidence','business']:
        if any(r['kind']==kind and fid in r['fragmentIds'] for r in index['resources'].values()):result.append(('First '+kind+' detail',kind+':1'))
    result.append(('Complete fragment contract (deep inspection)','contract'))
    return result

def lookup_text(index,task,detail):
    lines=['Run from the extracted context bundle root. Python and the JTCC source package must be installed. The index is routed by the tool; it is not required reading.','']
    lines += ['```powershell',"$task = "+quote(task['primary']),'```','']
    for label,lookup in entries(index,task,detail):
        args=['python -m r06 read --output . --primary $task --lookup '+quote(lookup)+(' --max-bytes 64000000' if lookup in {'required','contract'} else '')]
        lines += [label+':','```shell',args[0],'```','']
    return '\n'.join(lines)

def quote(value):return "'"+value.replace("'","''")+"'"
