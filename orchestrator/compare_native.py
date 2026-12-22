"""External reviewed comparison. The native generator never imports this module."""
import argparse,json
from pathlib import Path
from cj_context import tool as t
from cj_context.java_tasks import task_data,JavaOrigins,walk_value
from cj_native.tool import task,validate_archive
from cj_native.origins import type_name


def compare(java,native,review,task_id=None):
    r=t.load(review)
    modern=r.get('schema')=='jtcc-comparison-v2'
    if r['review']!='MANUAL_REVIEWED':
        if not modern or r['review']!='EXPERIMENTAL_REBIND':raise ValueError('REVIEW_REQUIRED')
        base=Path(review).parent/r['baseline']['path']
        if t.sha(base.read_bytes())!=r['baseline']['sha256']:raise ValueError('BASELINE_REVIEW_HASH')
        prior=t.load(base)
        if prior['review']!='MANUAL_REVIEWED' or prior['apis']!=r['apis'] or prior['operations']!=r['operations']:raise ValueError('REVIEW_RULES_CHANGED')
    native_idx=validate_archive(native)
    if modern and (r['nativeTestSnapshot']!=native_idx['snapshot'] or r['nativeTestSources']!=native_idx['fingerprint']['tests']):raise ValueError('STALE_NATIVE_TEST_REVIEW')
    if modern and r.get('nativeMaterialHash')!=t.sha((Path(native)/'material-manifest.json').read_bytes()):raise ValueError('REVIEWED_NATIVE_MATERIAL_CHANGED')
    if modern:
        expected_versions=dict(apis=t.sha(json.dumps(r['apis'],sort_keys=True).encode()),operations=t.sha(json.dumps(r['operations'],sort_keys=True).encode()))
        if r.get('ruleVersions')!=expected_versions:raise ValueError('REVIEW_RULE_VERSION_MISMATCH')
    java_idx=t.load(Path(java)/'context-index.json')
    if not r.get('tests'):
        raise ValueError('EMPTY_COMPARISON')
    for side,scope in [('java',[x['fragmentId'] for x in java_idx['fragments']]),
                       ('native',[x['id'] for x in native_idx['tests']])]:
        actual=[pair[side] for pair in r['tests']]
        if len(actual)!=len(set(actual)) or sorted(actual)!=sorted(scope):
            raise ValueError('FULL_UNIQUE_TEST_SCOPE_REQUIRED:'+side)
    # Legacy plans use document-level approval when the operation has no local review.
    keys=[op['javaElementKey'] for op in r['operations']]
    if len(keys)!=len(set(keys)) or set(keys)&set(r['apis']):
        raise ValueError('DUPLICATE_OPERATION')
    for op in r['operations']:
        if 'review' in op and (op.get('review') or {}).get('status')!='MANUAL_REVIEWED':
            raise ValueError('OPERATION_NOT_APPROVED')
    for rule in r['apis'].values():
        if 'review' in rule and (rule.get('review') or {}).get('status')!='MANUAL_REVIEWED':raise ValueError('API_NOT_APPROVED')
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
        if op=='literal':
            result=dict(op='literal',value=str(v.get('value')).lower() if isinstance(v.get('value'),bool) else str(v.get('value')))
            if modern:result['literalKind']=v.get('literalKind')
            return result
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
            if op=='local':return norm(inputs[0])
            if op=='conversion':
                base=values[inputs[0]]
                return norm(inputs[0]) if v['type']=='Int64' and base.get('literalKind')=='INTEGER_LITERAL' else dict(unknown='UNPROVED_CONVERSION',type=v['type'])
            if op=='literal':
                result=dict(op='literal',value=v['literal'])
                if modern:result['literalKind']={'INTEGER_LITERAL':'INTEGER','STRING_LITERAL':'STRING','BOOL_LITERAL':'BOOLEAN'}.get(v.get('literalKind'),'UNKNOWN')
                return result
            if op=='array':return dict(op='collection',elements=[norm(i) for i in inputs])
            if op=='collection':return norm(inputs[0]) if inputs else dict(op='collection',elements=[])
            if op in ('call','construct'):
                call=next(c for c in facts['calls'] if c['id']==v['call'])
                return dict(op='call',member=v['member'],receiver=norm(call['receiver']) if call['receiver'] else None,args=[norm(i) for i in call['arguments']])
            if op in ('count','index'):return dict(op=op,receiver=norm(inputs[0]),args=[norm(i) for i in inputs[1:]])
            return dict(unknown=op)
        expected_pairs=pair['assertions']
        if modern:
            selected_java=[x['java'] for x in expected_pairs if x.get('java') is not None]
            selected_native=[x['native'] for x in expected_pairs if x.get('native') is not None]
            if (len(selected_java)!=len(set(selected_java)) or len(selected_native)!=len(set(selected_native))
                or set(selected_java)!={a['assertionId'] for a in data['assertions']}
                or set(selected_native)!={a['id'] for a in facts['assertions']}):raise ValueError('EXPLICIT_COMPLETE_ASSERTION_SCOPE_REQUIRED')
        if not modern and (not expected_pairs or len(expected_pairs)!=len(facts['assertions'])):
            raise ValueError('ASSERTION_CARDINALITY_MISMATCH')
        if not modern and ({x['java'] for x in expected_pairs}!={a['assertionId'] for a in data['assertions']} or {x['native'] for x in expected_pairs}!={a['id'] for a in facts['assertions']} or len(expected_pairs)!=len(data['assertions'])):raise ValueError('COMPLETE_ONE_TO_ONE_ASSERTIONS_REQUIRED')
        rows=[]
        for match in expected_pairs:
            if match.get('java') is None or match.get('native') is None:
                rows.append(dict(javaAssertion=match.get('java'),nativeAssertion=match.get('native'),status='MISSING' if match.get('native') is None else 'EXTRA',adaptation=None));continue
            a=next(a for a in data['assertions'] if a['assertionId']==match['java']);b=next(a for a in facts['assertions'] if a['id']==match['native']);args=b['arguments']
            expected=graph.value(a['expectedValueId']) if a['expectedValueId'] else None;actual=graph.value(a['actualValueId']);adaptation=None
            is_type=a['kind']=='NOT_NULL' or a['observation']=='EXACT_RUNTIME_CLASS'
            if is_type:
                if len(args) not in (1,2) or (len(args)==2 and not (
                        values[args[1]]['op']=='literal' and values[args[1]]['type']=='Bool'
                        and values[args[1]].get('literal')=='true')):
                    if not modern:raise ValueError('UNREVIEWED_TYPE_PREDICATE_POLARITY')
                    rows.append(dict(javaAssertion=a['assertionId'],nativeAssertion=b['id'],status='MISMATCH',reason='TYPE_PREDICATE_POLARITY_OR_ARITY'));continue
            elif len(args)!=2:
                if not modern:raise ValueError('UNREVIEWED_ASSERTION_ARITY')
                rows.append(dict(javaAssertion=a['assertionId'],nativeAssertion=b['id'],status='MISMATCH',reason='ASSERTION_ARITY'));continue
            if a['kind']=='NOT_NULL':
                v=values[args[0]];target=norm(v['inputs'][0]) if v['op']=='typeTest' else dict(unknown='NULL_ADAPTATION');source=jnorm(actual);adaptation='TYPE_ADAPTED'
                rule=mapping.get(actual.get('api'))
                if not rule or type_name(v.get('targetType',''))!=type_name(doc['members'][rule['member']]['returnType']):target=dict(unknown='NULL_TYPE_ADAPTATION_UNPROVED')
            elif a['observation']=='EXACT_RUNTIME_CLASS':
                v=values[args[0]];target=norm(v['inputs'][0]) if v['op']=='typeTest' else dict(unknown='TYPE_ADAPTATION');source=jnorm(actual.get('receiver',{}));adaptation='PARTIAL_EXACT_CLASS_TO_TYPE_TEST'
                if type_name(v.get('targetType',''))!=expected.get('syntax'):target=dict(unknown='WRONG_TYPE_TARGET')
                inferred={dict(STRING='String',BOOLEAN='Bool').get(x.get('literalKind')) for x in walk_value(actual) if x.get('op')=='literal'}-{None}
                if '<' in v.get('targetType','') and (len(inferred)!=1 or v['targetType'].split('<',1)[1]!=next(iter(inferred))+'>' ):target=dict(unknown='GENERIC_TYPE_NOT_REVIEWED',type=v['targetType'])
            elif a['kind']=='OBJECT_EQUALS':
                v=values[args[0]];event=next((c for c in facts['calls'] if c['id']==v.get('call')),None)
                if (event and event['member']==r['equalsMember'] and event['receiver'] and len(event['arguments'])==1
                        and len(args)==2 and values[args[1]].get('literal')=='true'):
                    target=dict(actual=norm(event['receiver']),expected=norm(event['arguments'][0]));source=dict(actual=jnorm(actual),expected=jnorm(expected));adaptation='PARTIAL_OBJECT_EQUALS_TO_EXPLICIT_EQUALS'
                else:target=dict(unknown='OBJECT_COMPARISON_NOT_REVIEWED');source=jnorm(actual);adaptation='UNKNOWN'
            else:target=dict(actual=norm(args[1]),expected=norm(args[0]));source=dict(actual=jnorm(actual),expected=jnorm(expected))
            def contains_unknown(obj):
                if isinstance(obj,dict):
                    return 'unknown' in obj or any(map(contains_unknown,obj.values()))
                return isinstance(obj,list) and any(map(contains_unknown,obj))
            unknown=contains_unknown([source,target])
            status='UNKNOWN' if unknown else 'PRESERVED_WITH_ADAPTATION' if source==target and adaptation else 'PRESERVED' if source==target else 'MISMATCH'
            row=dict(javaAssertion=a['assertionId'],nativeAssertion=b['id'],status=status,adaptation=adaptation,javaOrigin=source,nativeOrigin=target)
            if modern:
                if (status=='MISMATCH' and isinstance(source,dict) and isinstance(target,dict)
                        and isinstance(source.get('actual'),dict) and isinstance(target.get('actual'),dict)
                        and source['actual'].get('op') in ('count','call','index') and target['actual'].get('op')=='literal'):
                    row['reason']='LOST_BUSINESS_DEPENDENCY'
                def first_difference(left,right,path=()):
                    if type(left)!=type(right):return list(path)
                    if isinstance(left,dict):
                        for key in sorted(set(left)|set(right)):
                            if key not in left or key not in right:return list((*path,key))
                            if left[key]!=right[key]:return first_difference(left[key],right[key],(*path,key))
                    elif isinstance(left,list):
                        for i,(l,r0) in enumerate(zip(left,right)):
                            if l!=r0:return first_difference(l,r0,(*path,i))
                        if len(left)!=len(right):return list((*path,'length'))
                    return list(path)
                anchor=data['facts']['evidenceMap']['entries'][a['sourceAnchorRef']]['anchor'];span=anchor.get('byteSpan')
                row.update(firstDifference=first_difference(source,target) if source!=target else None,javaLocation=anchor,nativeLocation=b['location'],
                           javaSource=data['source'][span['start']:span['end']].decode() if span else None,
                           nativeSource=t.safe(Path(native)/'lookup/test-source',test['file']).read_bytes()[b['location']['span']['start']:b['location']['span']['end']].decode(),
                           reviewAction='Inspect both source expressions and their value chains; adaptations are not equivalence proofs.')
            rows.append(row)
        if modern:
            raw=t.safe(Path(native)/'lookup/test-source',test['file']).read_bytes()
            for row in rows:
                if row.get('javaAssertion'):
                    ja=next(a for a in data['assertions'] if a['assertionId']==row['javaAssertion']);anchor=data['facts']['evidenceMap']['entries'][ja['sourceAnchorRef']]['anchor'];span=anchor.get('byteSpan')
                    row.setdefault('javaLocation',anchor);row.setdefault('javaSource',data['source'][span['start']:span['end']].decode() if span else None)
                if row.get('nativeAssertion'):
                    na=next(a for a in facts['assertions'] if a['id']==row['nativeAssertion']);span=na['location']['span'];row.setdefault('nativeLocation',na['location']);row.setdefault('nativeSource',raw[span['start']:span['end']].decode())
                row.setdefault('firstDifference',row.get('reason','ASSERTION_CARDINALITY') if row['status'] in ('MISSING','EXTRA','MISMATCH','UNKNOWN') else None)
                row['lookup']=dict(nativeTest=test['id'],assertion=row.get('nativeAssertion'),view='brief')
        entry=dict(java=pair['java'],native=test['id'],assertions=rows,gaps=facts['gaps'])
        if modern:entry['denominator']=dict(java=len(data['assertions']),native=len(facts['assertions']))
        results.append(entry)
    reviewed_count=len(results)
    if task_id is not None:
        results=[row for row in results if row['java']==task_id]
        if len(results)!=1:raise ValueError('UNIQUE_REVIEWED_JAVA_TASK_REQUIRED')
    result=dict(status='PARTIAL_STATIC_COMPARISON',tests=results,assertions=sum(len(x['assertions']) for x in results),runtimeEquivalence='NOT_PROVED',coverage='DISABLED',pairing=r['review'])
    # Preserve the byte-equivalent legacy full-review result used by archived controls.
    if modern or task_id is not None:
        result['scope']=dict(kind='SINGLE_TASK_VIEW' if task_id is not None else 'COMPLETE_REVIEW',reviewedTests=reviewed_count,selectedTests=len(results),completeReviewValidated=True)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--java',required=True);p.add_argument('--native',required=True);p.add_argument('--review',required=True);p.add_argument('--output',required=True);p.add_argument('--task');a=p.parse_args()
    try:
        if Path(a.output).exists():raise ValueError('NEW_COMPARISON_OUTPUT_REQUIRED')
        result=compare(a.java,a.native,a.review,a.task);t.save(a.output,result);print(result['status']);return 0
    except Exception as e:print(str(e));return 2


if __name__=='__main__':raise SystemExit(main())
