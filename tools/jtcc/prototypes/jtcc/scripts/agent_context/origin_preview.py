"""Debugging projection only. No final L3 contract or token budget claim."""


def render_origin_preview(discovery,assertion_facts,origins):
    values=origins['values'];tests={t['testId']:t for t in origins['tests']}
    def label(value_id):
        if value_id is None:return 'UNKNOWN'
        v=values[value_id]
        if v['kind']=='LITERAL':return repr(v['literalValue'])
        if v['kind']=='CLASS_LITERAL':return v['typeSyntax']+'.class'
        if v['kind']=='LOCAL_VERSION':return 'local v'+str(v['version'])+' -> '+label(v['definitionValueId'])
        if v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
            t=v['target'] or {};target=t.get('owner','?')+'.'+t.get('name','?')
            receiver=label(v['inputs']['receiver'])+'.' if v['inputs']['receiver'] else ''
            return receiver+target+'('+', '.join(label(a) for a in v['inputs']['arguments'])+')'
        return v['kind']+': '+str(v.get('reason'))
    lines=['# D3 origin preview','','Static provenance only; calls and assertions were not executed.','Unknown calls invalidate current contents; original construction evidence remains historical.','']
    for t in discovery['tests']:
        record=tests[t['testId']];lines.extend(['## '+t['className']+'#'+t['name'],''])
        for a in sorted((a for a in assertion_facts['assertions'] if a['testId']==t['testId']),key=lambda a:a['anchor']['span']['start']):
            link=next(r for r in record['assertions'] if r['assertionId']==a['assertionId'])
            lines.append('- '+a['comparison']['kind']+': '+'; '.join(k+' = '+label(v) for k,v in link['roles'].items()))
        lines.append('- retained may-write barriers: '+str(len(record['barriers']))+'; gaps: '+str(len(record['gaps'])))
        lines.append('')
    return '\n'.join(lines)+'\n'
