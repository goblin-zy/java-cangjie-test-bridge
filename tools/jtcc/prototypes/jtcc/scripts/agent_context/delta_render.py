"""Task-local source-first Markdown; D6 Expanded is separate and optional."""
from agent_context.compact_renderer import behavior,body_lines,fenced


def render_task(task,model,contract,business,view):
    frameworks=sorted({t['framework']['style']+'/'+t['framework']['library']['version'] for t in model['tests'] if t['testId'] in task['testIds']})
    env=view.environments[model['environmentId']]
    rows=['# '+model['path'].rsplit('/',1)[-1]+' semantic delta',
        'Read '+task['source']['path']+' first. Static only; '+','.join(frameworks)+'; release '+str(env.get('javaRelease'))+' '+str(env.get('buildMode'))+' (original build not reproduced).']
    if task['taskId']!='file':
        owner=next((m for m in model['members'] if m['id'] in task['members']),None)
        types=[m for m in model['members'] if m['kind']=='type' and owner and m['owner']==owner['owner']]
        for m in types:rows+=['Context: `'+str(m.get('declarationSource') or m['declaredSignature']).strip()+'`']
        for m in model['members']:
            if m['id'] in task['members']:rows+=['Member: `'+str(m.get('declarationSource') or m['declaredSignature']).strip()+'`']
    if task['bindings']:
        rows+=['## Bound declarations']
        for sid in task['bindings']:
            t=contract['symbols'][sid]['target'];result='constructed '+t['owner'] if t.get('kind')=='CONSTRUCTOR' else str(t.get('returnType') or t.get('type'))
            rows+=['`'+t['declaredSignature']+' -> '+result+'`'+(' Site result: `'+', '.join(task['appliedTypes'][sid])+'`' if task['appliedTypes'][sid] else '')]
    notes=[]
    if business.get('applicationConditions'):
        notes.append('Business application proofs permit captured static declaration relations only, never runtime equivalence. A source call must be reached in its body; deferred calls additionally require their original assertion trigger. Initialization, implicit conversions, dispatch and global effects remain unclosed; required source fallback stays mandatory.')
    if 'ASSERTJ_COMPARISON' in task['policies']:
        notes.append('AssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.')
        for test in contract['tests']:
            if test['testId'] not in task['testIds']:continue
            for assertion in test['assertions']:
                c=assertion['comparison']
                if c['kind']=='ASSERTJ_THROWS':notes.append('Exception '+c['expectedExceptionType']+' matches INSTANCE_OF_INCLUDING_SUBTYPES. Callable body remains DEFERRED; conditional trigger: '+c['deferredInvocationLinks'][0]['trigger']+'. User code may write or throw; NOT_EXECUTED.')
    if 'JUNIT_COMPARISON' in task['policies']:
        notes.append('JUnit: primitive equality compares values; object equality calls expected.equals(actual) if expected is non-null; SAME/NOT_SAME compare references. Source operand direction is unchanged.')
    if 'EXACT_CLASS' in task['policies']:notes.append('Class-literal/getClass comparisons require exact runtime class, not instanceof.')
    if notes:rows+=['## Comparison semantics',*notes]
    if task['summaries']:
        rows+=['## Conditional implementation facts',
            'Declared implementations only; overrides not excluded. Implicit equals applies to normally constructed expected objects only if comparison is reached; it is not an extra execution event.']
        for sid in task['summaries']:
            s=business['summaries'][sid];signature=s['signature']
            return_type=view.symbols[sid]['detail'].get('return_type') or 'constructor'
            rows+=['- `'+signature+' -> '+return_type+'`: `'+task['codes'][sid]+'`' if task['codes'][sid] is not None else '- `'+signature+' -> '+return_type+'`: unsupported body; required source/detail fallback.']
            if s['ruleId']=='ASSIGN_PARAMETERS_TO_FIELDS':rows[-1]+=' Direct parameter assignment; reference arguments are retained, not copied.'
            if s['ruleId']=='SORT_THEN_RETURN_FIELD':rows[-1]+=' In-place sort attempt; returns the same internal field reference, not a copy; actual reordering is not guaranteed.'
        if any(business['dependencies'][i]['kind']=='SORT_COMPARATOR' for i in task['dependencies']):rows+=['Comparator linkage is a bounded candidate, not a proof of general overload/override dispatch. Read its conditional returns above.']
    collections={
        'ARRAYS_AS_LIST':'Arrays.asList: fixed-size array view',
        'COLLECTIONS_EMPTY_LIST':'Collections.emptyList: immutable empty list',
        'ARRAYLIST_EMPTY_CONSTRUCTOR':'new ArrayList: independent mutable allocation on normal completion'}
    if task['collectionRules']:rows+=['## Construction / state', '; '.join(collections[k] for k in task['collectionRules'])+'. Construction history is not guaranteed later content.']
    rows+=['Unclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.']
    for i in task['businessGaps']:
        g=business['coverageGaps'][i];s=view.symbols.get(g.get('methodSymbol'),{})
        rows+=['Gap: '+g['kind']+' '+str(s.get('declared_signature') or g.get('reason') or 'unresolved source target')+'. Effects/body remain unknown.']
    if task['fallbackRequired']:rows+=['## Required fallback','; '.join(task['fallbackReasons']),*['Read '+p for p in task['fallbackRequired']]]
    rows+=['Evidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.']
    return '\n\n'.join(rows)+'\n'


def fallback_detail(task,model,contract,business,evidence,view):
    rows=['# Required task detail','Only this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.']
    for t in model['tests']:
        if t['testId'] in task['testIds']:rows.append(behavior(t,model,contract,business,evidence))
    if not task['testIds']:rows+=['No direct test contract for this fixture/helper/initializer. Read required source; effects and nested assertions are not inferred.']
    for sid in task['summaries']:
        s=business['summaries'][sid];label='S'+str(model['summaries'].index(sid)+1)
        rows += [label+' '+s['signature']+'; conditional declaration, global effects not closed.',fenced(body_lines(s['body']))]
    return '\n\n'.join(rows)+'\n'
