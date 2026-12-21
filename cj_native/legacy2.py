from cj_context import tool as t

def render(root,test,facts,doc):
    from .tool import member_source
    if doc.get('_presentationVersion',1)==1:
        from .legacy import render as old_render
        return old_render(root,test,facts,doc)
    raw=t.safe(root/'lookup/test-source',test['file']).read_bytes();span=test['span'];current=raw[span['start']:span['end']].decode('utf-8')
    lines=['# '+test['qualifiedName'],'','## Source','','```cangjie',current,'```','','## Required source context','']
    fallbacks={doc['members'][mid]['file'] for mid in facts['requiredMembers'] if not doc['members'][mid].get('span')}
    for file in sorted(fallbacks):
        lines+=['Full file retained: declaration range unavailable. '+file,'```cangjie',t.safe(root/'lookup/index/source',file).read_text(encoding='utf-8'),'```','']
    defaults=set(facts['directMembers'])
    for mid in facts['directMembers']:
        defaults.update(c for r in doc['members'][mid]['references'] for c in r['candidates'] if doc['members'][c]['kind'] in ('VarDecl','PropDecl') or doc['members'][c]['name'] in ('sort','deltaComparator'))
    defaults.update(mid for mid in facts['requiredMembers'] if doc['members'][mid].get('support'))
    for field in facts.get('fieldSources',[]):
        sp=field['span'];lines+=['Class field initialization (not an executed-state proof):','```cangjie',raw[sp['start']:sp['end']].decode(),'```','']
    for mid in sorted(defaults):
        m=doc['members'][mid]
        if m['file'] in fallbacks:continue
        why='Used by current source expression; syntax/type candidate.' if mid in facts['directMembers'] else 'Conservative support dependency; syntax candidate, not confirmed dispatch.'
        lines += [m['owner']+'.'+m['signature']+' — '+why,'```cangjie',member_source(root,doc,mid),'```','']
    lines += ['## Additional semantics','','Both assertion argument positions retain independent value chains; no fixed expected/actual side.','ArrayList count/index/get and Option unwrap are limited library models; index values are retained.','Project calls are syntax/type candidates, not compiler-confirmed overload or dynamic-dispatch bindings.','Type predicates do not prove exact runtime-class equality; runtime effects and fixture execution are not proved.','','## Gaps and lookup','']
    lines += [str(g) for g in facts['gaps']] or ['No supported-expression gaps; full compiler/effects proof remains unavailable.']
    lines+=['Remaining conservative dependencies are queryable. Initialization, helper effects and dispatch are not execution proofs.']
    for assertion in facts['assertions']:
        lines += ['','Assertion '+assertion['id']+': `python -m cj_native read --bundle . --test '+test['id']+' --assertion '+assertion['id']+'`']
    lines+=['','Full members: `python -m cj_native read --bundle . --test '+test['id']+' --view members`','']
    return '\n'.join(lines).encode('utf-8')

