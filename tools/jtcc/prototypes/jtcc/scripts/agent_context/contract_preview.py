"""Once-bound tables: references denote one static occurrence, never re-evaluation."""
import json


def render_contract_preview(document):
    rows=['# D4 uncompressed contract preview','','NOT_EXECUTED. Each event/value is bound once; later IDs refer to that binding.','Regions have local potential order only. MAY_WRITE is not an observed modification.','Business implementations, including equals and sorting, are not summarized.','']
    for test in document['tests']:
        rows.extend(['## '+test['className']+'#'+test['name'],''])
        event_ids=[i for r in test['regions'].values() for i in (r['eventSequence'] if r['eventSequence'] is not None else r['eventSet'])]
        values=[document['events'][i]['originValueId'] for i in event_ids];alias={v:'V'+str(i+1) for i,v in enumerate(values)}
        assertions={a['callEventRef']:a for a in test['assertions']}
        def label(v):return alias.get(v,'UNKNOWN') if v else 'NONE'
        for rid,r in test['regions'].items():
            rows.extend(['Region '+rid[:10]+': '+r['entryCondition']+'; '+r['sequenceScope'],'','| Binding | Operation / origin |','|---|---|'])
            for event_id in (r['eventSequence'] if r['eventSequence'] is not None else r['eventSet']):
                event=document['events'][event_id];v=document['values'][event['originValueId']];literal=v['literal'];target=document['symbols'].get(v['symbolRef'],{}).get('target',{})
                if literal:
                    text=json.dumps(literal['typedValue'],ensure_ascii=False) if literal['status']!='PRESERVED_JAVA_TOKEN' else literal['literalKind']+'_TOKEN('+str(literal['javaToken'])+')'
                    text=literal['literalKind']+' '+text
                elif v['kind']=='CLASS_LITERAL':text='CLASS_LITERAL '+str(v['classLiteralSyntax'])+'.class'
                elif v['kind']=='LOCAL_VERSION':text=str(v['origin']['operation'])+' version '+str(v['origin']['version'])+' <- '+label(v['origin']['definitionValueId'])
                elif v['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
                    target_name=target.get('owner','UNRESOLVED')+'.'+target.get('name','?')
                    text=v['kind']+' '+target_name+'(receiver='+label(event['receiverValueId'])+'; args='+', '.join(label(a) for a in event['orderedArgumentValueIds'])+')'
                else:text=v['kind']+' '+str(v['origin']['operation'] or v['origin']['reason'])
                if event_id in assertions:
                    a=assertions[event_id];text+='; ASSERT '+a['kind']+' '+', '.join(k+'='+label(i) for k,i in a['roleValueIds'].items())
                    if a['observation']!='NONE':text+='; '+a['observation']
                rows.append('| '+label(event['originValueId'])+' | '+text.replace('|','\\|').replace('\n',' ')+' |')
            rows.append('')
        rows.extend(['Root-call inputs (construction is historical; current state is at invocation):',''])
        for i in test['setupInputs']:
            state=i['stateAtInvocation']['state'];rows.append('- '+label(document['events'][i['entryEventRef']]['originValueId'])+' arg['+str(i['argumentIndex'])+']='+label(i['valueId'])+'; current='+(state['contentStatus'] if state else 'UNKNOWN'))
        rows.extend(['','Potential effects: '+str(len(test['effects']))+'; coverage gaps: '+str(len(test['coverageGaps']))+'. No additional assertions inferred.',''])
    return '\n'.join(rows)+'\n'
