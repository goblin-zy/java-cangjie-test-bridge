from cj_context import tool as t

def render(root,test,facts,doc):
    raw=t.safe(root/'lookup/test-source',test['file']).read_bytes();span=test['span'];current=raw[span['start']:span['end']].decode('utf-8')
    lines=['# '+test['qualifiedName'],'','## Source','','```cangjie',current,'```','','## Required source context','']
    fallbacks={doc['members'][mid]['file'] for mid in facts['requiredMembers'] if not doc['members'][mid].get('span')}
    for file in sorted(fallbacks):
        lines+=['Full file retained: declaration range unavailable. '+file,'```cangjie',t.safe(root/'lookup/index/source',file).read_text(encoding='utf-8'),'```','']
    for mid in facts['requiredMembers']:
        m=doc['members'][mid]
        if m['file'] in fallbacks:continue
        why='Used by current source expression; syntax/type candidate.' if mid in facts['directMembers'] else 'Conservative support dependency; syntax candidate, not confirmed dispatch.'
        lines += [m['owner']+'.'+m['signature']+' — '+why,'```cangjie',t.source(root/'lookup/index',doc,mid),'```','']
    lines += ['## Additional semantics','','Both assertion argument positions retain independent value chains; no fixed expected/actual side.','ArrayList count/index/get and Option unwrap are limited library models; index values are retained.','Project calls are syntax/type candidates, not compiler-confirmed overload or dynamic-dispatch bindings.','Type predicates do not prove exact runtime-class equality; runtime effects and fixture execution are not proved.','','## Gaps and lookup','']
    lines += [str(g) for g in facts['gaps']] or ['No supported-expression gaps; full compiler/effects proof remains unavailable.']
    for assertion in facts['assertions']:
        lines += ['','Assertion '+assertion['id']+': `python -m cj_native read --bundle . --test '+test['id']+' --assertion '+assertion['id']+'`']
    lines+=['','Full members: `python -m cj_native read --bundle . --test '+test['id']+' --view members`','']
    return '\n'.join(lines).encode('utf-8')

