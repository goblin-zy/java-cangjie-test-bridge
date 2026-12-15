"""R06.1: retain occurrence identity while unifying source and semantic boundaries."""
import hashlib
import json

def stable(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def discovery_boundaries(document,task):
    scope={task['ownerSymbolId'],*task.get('nestedMembers',[])}
    coverage=document.get('assertions',{}).get('discoveryCoverage',{})
    return [{'code':r.get('reason','DISCOVERY_UNSUPPORTED'),**r} for key in ['unresolvedCandidates','unsupportedCandidates'] for r in coverage.get(key,[]) if r.get('symbolId') in scope]

def unsupported_framework_calls(project,task,document):
    """Actual compiler target and pinned framework identity, never a source-name guess."""
    interpreted={json.dumps(a['anchor']['span'],sort_keys=True) for a in document['assertions']['assertions']}
    result=[]
    for sid in {task['ownerSymbolId'],*task.get('nestedMembers',[])}-{None}:
        for ref in project.refs[sid]:
            target=ref.get('target') or {}
            if not ref['trusted'] or target.get('owner')!='org.junit.jupiter.api.Assertions':continue
            if not project.view.libraries.identity(target,project.symbols[sid]['environment_id']):continue
            if json.dumps(ref['span'],sort_keys=True) in interpreted:continue
            result.append({'code':'UNSUPPORTED_ASSERTION','referenceId':ref['id'],'signature':target.get('declaredSignature'),
                           'reason':'Pinned Jupiter assertion call has no supported D2 interpretation.','span':ref['span']})
    return result

def unified_gaps(context,tests,unsupported=(),initialization=(),discovery=(),fragment_id=None):
    records={}
    def add(scope,kind,value):
        code=value.get('code') or value.get('status') or 'UNSUPPORTED_ASSERTION'
        payload={'scope':scope,'kind':kind,'code':code,'origin':value}
        identity='G'+stable(payload)
        rid=value.get('resourceId')
        records[identity]={**payload,'id':identity,'reason':value.get('reason',code),
            'impact':'Interpretation is bounded; this record does not establish execution or state.',
            'queryResource':rid,'availability':'REQUIRED_QUERY' if rid else 'UNPROVEN',
            'blocksSelfContainedClaim':True}
    for gap in context.get('gaps',[]):add('source','source',gap)
    for test in tests:
        scope=test['testId']
        for gap in test.get('coverageGaps',[]):add(scope,'semantic',gap)
        for gap in test.get('discoveryBoundaries',[]):add(scope,'discovery',gap)
    ids={t['testId'] for t in tests}
    for row in unsupported:
        if row.get('testId') in ids:add(row['testId'],'unsupported_assertion',row)
    for row in initialization:add('preparation','initialization',row)
    for row in discovery:add(fragment_id,'unsupported_assertion' if row.get('code')=='UNSUPPORTED_ASSERTION' else 'discovery',row)
    return [records[key] for key in sorted(records)]

def reading_summary(gaps):
    return {'requiredQueries':sorted({g['queryResource'] for g in gaps if g['queryResource']}),
            'unavailable':sorted({g['code'] for g in gaps if g['availability']=='UNPROVEN'}),
            'gapCount':len(gaps),'gapKinds':{kind:sum(g['kind']==kind for g in gaps) for kind in sorted({g['kind'] for g in gaps})}}

def initialization_boundaries(project,task,context):
    """Declaration roles only. No statement here claims initialization happened."""
    rows=[];ids={task['ownerSymbolId'],*[i['symbolId'] for i in context['items']]}
    fixture_ids={s for s,_ in project.preparation(task) if s in project.fixture_ids}
    for sid in sorted(ids-{None}):
        s=project.symbols[sid];d=s['detail'];kind=s['kind']
        if sid in fixture_ids:code='FIXTURE_EFFECT_NOT_ANALYZED'
        elif kind=='constructor':code='INSTANCE_INITIALIZATION_NOT_EXECUTED'
        elif kind in {'field','initializer'} and (kind=='initializer' or d.get('initializer_start') is not None):
            modifiers=d.get('modifiers',[])
            code='CLASS_INITIALIZATION_NOT_EXECUTED' if 'static' in modifiers else 'INSTANCE_INITIALIZATION_NOT_EXECUTED'
        else:continue
        rows.append({'code':code,'symbolId':sid,'reason':'Declaration/source is available; effects and runtime ordering are not proved.'})
    return rows
