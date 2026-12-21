"""External reviewed comparison. The native generator never imports this module."""
import argparse,json
from pathlib import Path
from cj_context import tool as t
from cj_context.java_tasks import task_data,JavaOrigins
from cj_native.tool import task
from cj_native.origins import type_name


def compare(java,native,review):
    r=t.load(review)
    if r['review']!='MANUAL_REVIEWED':raise ValueError('REVIEW_REQUIRED')
    doc=t.load(Path(native)/'lookup/index/index.json');mapping=r['apis'];results=[]
    t.check_sources(Path(native)/'lookup/index',doc)
    eq=doc['members'][r['equalsMember']]
    if eq['sourceHash']!=r['equalsSourceHash'] or eq['owner'].split('.')[-1]!='Chunk' or eq['name']!='equals':raise ValueError('EQUALITY_REVIEW_MISMATCH')
    def jnorm(v):
        op=v.get('op')
        if op=='api':
            rule=mapping.get(v['api'])
            if not rule:return dict(unknown='UNREVIEWED_JAVA_API:'+v['api'])
            return dict(op='call',member=rule['member'],receiver=jnorm(v['receiver']) if v.get('receiver') else None,args=[jnorm(a) for a in v['args']])
        if op=='collection':return dict(op='collection',elements=[jnorm(x) for x in v['elements']])
        if op=='literal':return dict(op='literal',value=str(v.get('value')).lower() if isinstance(v.get('value'),bool) else str(v.get('value')))
        if op in ('count','first','runtimeType'):return dict(op={'first':'index','runtimeType':'type','count':'count'}[op],receiver=jnorm(v['receiver']),args=[jnorm(a) for a in v['args']])
        return dict(unknown=v)
    for pair in r['tests']:
        data=task_data(java,pair['java']);_,test,facts=task(native,pair['native']);values=facts['values']
        if data['index']['snapshot']!=r['javaSnapshot'] or doc['snapshot']!=r['cangjieSnapshot']:raise ValueError('STALE_COMPARISON_REVIEW')
        graph=JavaOrigins(data,dict(apis=[dict(javaElementKey=k) for k in mapping],operations=r['operations']))
        for binding in data['bindings'].values():
            target=binding.get('target') or {};rule=mapping.get(target.get('elementKey'))
            if rule and (target['origin']['declaration']['sourceHash']!=rule['javaSourceHash']
                         or doc['members'][rule['member']]['sourceHash']!=rule['cangjieSourceHash']):raise ValueError('STALE_API_SOURCE_REVIEW')
        def norm(vid):
            v=values[vid];op=v['op'];inputs=v['inputs']
            if op in ('local','conversion'):return norm(inputs[0])
            if op=='literal':return dict(op='literal',value=v['literal'])
            if op=='array':return dict(op='collection',elements=[norm(i) for i in inputs])
            if op=='collection':return norm(inputs[0]) if inputs else dict(op='collection',elements=[])
            if op in ('call','construct'):
                call=next(c for c in facts['calls'] if c['id']==v['call'])
                return dict(op='call',member=v['member'],receiver=norm(call['receiver']) if call['receiver'] else None,args=[norm(i) for i in call['arguments']])
            if op in ('count','index'):return dict(op=op,receiver=norm(inputs[0]),args=[norm(i) for i in inputs[1:]])
            return dict(unknown=op)
        expected_pairs=pair['assertions']
        if {x['java'] for x in expected_pairs}!={a['assertionId'] for a in data['assertions']} or {x['native'] for x in expected_pairs}!={a['id'] for a in facts['assertions']} or len(expected_pairs)!=len(data['assertions']):raise ValueError('COMPLETE_ONE_TO_ONE_ASSERTIONS_REQUIRED')
        rows=[]
        for match in expected_pairs:
            a=next(a for a in data['assertions'] if a['assertionId']==match['java']);b=next(a for a in facts['assertions'] if a['id']==match['native']);args=b['arguments']
            expected=graph.value(a['expectedValueId']) if a['expectedValueId'] else None;actual=graph.value(a['actualValueId']);adaptation=None
            if a['kind']=='NOT_NULL':
                v=values[args[0]];target=norm(v['inputs'][0]) if v['op']=='typeTest' else dict(unknown='NULL_ADAPTATION');source=jnorm(actual);adaptation='TYPE_ADAPTED'
                rule=mapping.get(actual.get('api'))
                if not rule or type_name(v.get('targetType',''))!=type_name(doc['members'][rule['member']]['returnType']):target=dict(unknown='NULL_TYPE_ADAPTATION_UNPROVED')
            elif a['observation']=='EXACT_RUNTIME_CLASS':
                v=values[args[0]];target=norm(v['inputs'][0]) if v['op']=='typeTest' else dict(unknown='TYPE_ADAPTATION');source=jnorm(actual.get('receiver',{}));adaptation='PARTIAL_EXACT_CLASS_TO_TYPE_TEST'
                if type_name(v.get('targetType',''))!=expected.get('syntax'):target=dict(unknown='WRONG_TYPE_TARGET')
            elif a['kind']=='OBJECT_EQUALS':
                v=values[args[0]];event=next((c for c in facts['calls'] if c['id']==v.get('call')),None)
                if (event and event['member']==r['equalsMember'] and event['receiver'] and len(event['arguments'])==1
                        and len(args)==2 and values[args[1]].get('literal')=='true'):
                    target=dict(actual=norm(event['receiver']),expected=norm(event['arguments'][0]));source=dict(actual=jnorm(actual),expected=jnorm(expected));adaptation='PARTIAL_OBJECT_EQUALS_TO_EXPLICIT_EQUALS'
                else:target=dict(unknown='OBJECT_COMPARISON_NOT_REVIEWED');source=jnorm(actual);adaptation='UNKNOWN'
            else:target=dict(actual=norm(args[1]),expected=norm(args[0]));source=dict(actual=jnorm(actual),expected=jnorm(expected))
            unknown='unknown' in json.dumps([source,target])
            status='UNKNOWN' if unknown else 'PRESERVED_WITH_ADAPTATION' if source==target and adaptation else 'PRESERVED' if source==target else 'MISMATCH'
            rows.append(dict(javaAssertion=a['assertionId'],nativeAssertion=b['id'],status=status,adaptation=adaptation,javaOrigin=source,nativeOrigin=target))
        results.append(dict(java=pair['java'],native=test['id'],assertions=rows,gaps=facts['gaps']))
    return dict(status='PARTIAL_STATIC_COMPARISON',tests=results,assertions=sum(len(x['assertions']) for x in results),runtimeEquivalence='NOT_PROVED',coverage='DISABLED',pairing='MANUAL_REVIEWED')


def main():
    p=argparse.ArgumentParser();p.add_argument('--java',required=True);p.add_argument('--native',required=True);p.add_argument('--review',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    try:
        if Path(a.output).exists():raise ValueError('NEW_COMPARISON_OUTPUT_REQUIRED')
        result=compare(a.java,a.native,a.review);t.save(a.output,result);print(result['status']);return 0
    except Exception as e:print(str(e));return 2


if __name__=='__main__':raise SystemExit(main())
