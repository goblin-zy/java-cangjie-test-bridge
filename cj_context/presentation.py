"""Deterministic consumer blocks; no binding inference or dependency selection."""
import json
from . import tool as t


def render(bundle,doc,ctx):
    root=bundle/'lookup/index';entry=doc['members'][ctx['entry']]
    def section(mid):
        m=doc['members'][mid]
        if m['span'] is None:
            value=t.safe(root/'source',m['file']).read_bytes().decode()
            reason='WITH_GAPS: precise range unavailable; complete original file '+m['file']
        else:
            value=t.source(root,doc,mid)
            reason='Explicit business entry' if mid==ctx['entry'] else 'Syntax candidate only; binding unproved'
        return '### '+m['owner']+'.'+m['signature']+'\n\n'+reason+'\n\n```cangjie\n'+value+'\n```'
    mapping=ctx['mapping']
    semantics='MODE: '+ctx['mode']+'\nBINDING: SYNTAX_ONLY\nEQUIVALENCE: NOT_PROVED\n'
    semantics+=('Parameter adaptation: '+mapping['parameterAdaptation']) if mapping is not None else 'No Java mapping supplied.'
    query=[{'member':ctx['entry']} if entry['span'] else {'file':entry['file']}]
    for mid in ctx['defaultMembers']:
        if mid==ctx['entry']:continue
        m=doc['members'][mid];q={'member':mid} if m['span'] else {'file':m['file']}
        if q not in query:query.append(q)
    commands=[]
    for q in query:
        commands.append('python -m cj_context read --bundle . --task '+json.dumps(ctx['task'])+' --snapshot '+ctx['snapshot']+' '+(' --member '+q['member'] if 'member' in q else ' --file '+json.dumps(q['file'])))
    lines=['# '+ctx['task'],'## Source',section(ctx['entry']),'## Required source context']
    lines += [section(mid) for mid in ctx['defaultMembers'] if mid!=ctx['entry']]
    lines += ['## Additional semantics',semantics,'## Gaps and lookup',
              'Candidates are not compiler bindings. Type, overload, dynamic dispatch, initialization and runtime results remain unproved. '+
              'Unresolved names may be locals or libraries; detailed counts do not denote business errors.',
              'Deferred details: --view contract. Per-member facts/references/evidence remain queryable.',
              'GAPS: '+', '.join(ctx['gaps']), '```sh\n'+'\n'.join(commands)+'\n```']
    header=entry.get('originalHeader') or entry['owner']+'.'+entry['signature']
    skeleton='# Target business declaration\n\nOWNER: '+entry['owner']+'\nBINDING: SYNTAX_ONLY\n\n```cangjie\n'+header+'\n```\n\nExternal test skeleton and slot mapping remain authoritative. This is a business declaration, not a test skeleton.\n'
    return {'primary/fragment.md':('\n\n'.join(lines)+'\n').encode(),'primary/skeleton.md':skeleton.encode()}
