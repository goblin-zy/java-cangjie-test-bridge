"""Readable projections only; inference remains in normative facts and selection rules."""

def assertion_text(assertion,number):
    c=assertion['comparison'];kind=c.get('kind',assertion['kind']);pieces=[]
    if c.get('expectedExceptionType'):
        pieces.append('expect '+c['expectedExceptionType'])
        pieces.append('including subtypes' if c.get('matching')=='INSTANCE_OF_INCLUDING_SUBTYPES' else 'matching '+str(c.get('matching','UNKNOWN')))
    else:
        names={'PRIMITIVE_EQUALS':'primitive value equality','OBJECT_EQUALS':'object equals comparison',
               'REFERENCE_SAME':'reference identity','ASSERTJ_IS_NULL':'actual must be null','ASSERTJ_IS_NOT_NULL':'actual must be non-null',
               'ASSERTJ_INTEGER_EQUALS':'boxed integer value comparison','ASSERTJ_EQUALS':'equality comparison'}
        pieces.append(names.get(kind,kind))
        for key in ['actualNullPolicy','expectedNullPolicy','comparisonDirection','direction','matching','equalityPolicy','valueType','nonNullPolicy','strategy']:
            if key in c:pieces.append(key+'='+str(c[key]))
    return 'Assertion '+str(number)+': '+'; '.join(pieces)+'.'

def semantic_text(tests,bindings):
    lines=[]
    styles=sorted({t['framework']['style'] for t in tests})
    if styles:lines.append('Test framework: '+', '.join(styles)+'.')
    for binding in bindings:lines.append(binding)
    assertions=[a for t in tests for a in t['assertions']]
    groups={}
    for i,a in enumerate(assertions):groups.setdefault(assertion_text(a,0),[]).append(i+1)
    # Group only repeated comparison explanations. Events, assertion identities,
    # arguments and evaluation order remain distinct in source and the contract.
    for text,indices in groups.items():
        label=('Assertion ' if len(indices)==1 else 'Assertions ')+', '.join(map(str,indices))+':'
        lines.append(text.replace('Assertion 0:',label,1))
    if any(a['comparison'].get('deferredInvocationLinks') for a in assertions):
        lines.append('DEFERRED: the lambda body runs only when the assertion terminal is reached and the framework invokes it, not when the lambda is created.')
    if any(t.get('effects') for t in tests):lines.append('MAY_WRITE: calls, constructors or callbacks may modify state or throw; resulting state is not proved.')
    lines.append('Static only: execution, dispatch and full effects unproved.')
    return list(dict.fromkeys(lines))

def direct_bindings(project,task):
    result=[]
    for ref in project.refs.get(task['ownerSymbolId'],[]):
        t=ref.get('target') or {}
        if not ref['trusted'] or t.get('origin',{}).get('kind')!='SOURCE' or t.get('kind') not in {'METHOD','CONSTRUCTOR'}:continue
        owner=t.get('owner','').rsplit('.',1)[-1];name=t.get('name','?')
        args=', '.join(t.get('parameters',[]));returned=t.get('returnType','void')
        result.append('Bound call: '+owner+'.'+name+'('+args+') → '+returned+'.')
    return sorted(set(result))

def render_fragment(title,source,header,items,decisions,tests,bindings,gaps,resources,required,owner_headers=None):
    from r06.reading62 import reason,gap_text
    by_id={d['symbolId']:d for d in decisions}
    lines=['# '+title.split('#',1)[-1],'','## Source','','```java',source,'```','','## Required source context','','```java',header,'```','']
    groups={}
    for item in items:
        decision=by_id[item['symbolId']]
        if decision['mode']=='OPTIONAL':continue
        groups.setdefault((item['sourcePath'],item['signature'].split('#',1)[0]),[]).append(item)
    if groups:
        lines+=['Supporting declarations; not additional translation targets.',
                'Retention reasons across these declarations:',
                *sorted({reason(item) for members in groups.values() for item in members}),'']
    for (path,owner),members in groups.items():
        lines+=['### '+path+' — '+owner.rsplit('.',1)[-1],'']
        if (owner_headers or {}).get((path,owner)):lines+=['```java',owner_headers[(path,owner)],'```','']
        full=[item for item in members if by_id[item['symbolId']]['mode']=='FULL']
        if full:lines+=['```java','\n\n'.join(item['source'] for item in sorted(full,key=lambda i:i['span']['start'])),'```','']
        excerpts=[item for item in members if by_id[item['symbolId']]['mode']=='EXCERPT']
        if excerpts:lines+=['Entry excerpts only, conditional on this task’s verified argument contexts; complete methods remain in lookup.','']
        for item in excerpts:lines+=[item['signature'].split('#',1)[-1]+':','','```java',by_id[item['symbolId']]['proof']['source'],'```','']
    for resource in resources:
        if resource['display'] is not None:lines+=['Resource '+resource['path']+':','','````text',resource['display'],'````','']
    lines+=['## Additional semantics','',*['- '+line for line in semantic_text(tests,bindings)],'','## Gaps and lookup','']
    counts={}
    for gap in gaps:counts[gap['code']]=counts.get(gap['code'],0)+1
    if counts:lines += ['- '+line for line in sorted({gap_text(gap) for gap in gaps})]
    if required:lines.append('- MUST QUERY: '+str(len(required))+' resources remain necessary; run the Mandatory supporting material query below before relying on completeness.')
    lines+=['- Full sources, contract, events, origins and evidence: this fragment’s [lookup](../../context-index.json).','']
    return '\n'.join(lines)

def render_skeleton(path,skeleton,roles,types):
    # Leading comments stay in the authoritative raw source, outside the default declaration view.
    text=skeleton.lstrip()
    while text.startswith('/*') and '*/' in text:text=text[text.index('*/')+2:].lstrip()
    return '\n'.join(['# '+path,'','## Source','','```java',text,'```','','## Required source context','',
        'Original declaration order, generic parameters and annotations are retained. Full source, including original license comments, is queryable.','',
        '## Additional semantics','',*['- '+r for r in roles],*['- '+t for t in types],
        '- Declarations do not establish initialization or runtime framework behavior.','','## Gaps and lookup','',
        '- Fragment gaps, complete declarations, type bindings and full source are registered in [context-index.json](../../context-index.json).',''])
