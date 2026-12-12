"""D2 argument roles and comparison semantics; no value propagation."""
from semantic_index import uid
from agent_context.assertion_registry import match_rule


def interpret_assertions(view,discovery,data):
    by_node={e['nodeId']:e for e in data['expressions'].values()}
    event_by_expr={e['exprId']:e for e in data['events'].values()}
    assertions=[];candidates=[]
    for test in discovery['tests']:
        expressions=[e for e in data['expressions'].values() if e['memberId']==test['symbolId'] and e['kind']=='MethodCallExpr']
        expressions.sort(key=lambda e:(e['anchor']['span']['start'],e['anchor']['span']['end'],e['exprId']))
        for expr in expressions:
            bound=[b for b in expr['bindings'] if b.get('merged') and b['merged'].get('trusted') and b['merged'].get('role')=='METHOD_CALL']
            binding=bound[0] if len(bound)==1 else None
            merged=binding['merged'] if binding else {};target=merged.get('compilerTarget') or {}
            library=view.libraries.identity(target,expr['anchor']['environmentId']) if binding else None
            if library and library['coordinate']=='org.assertj:assertj-core' or ({target.get('name')}|{b.get('sourceName') for b in expr['bindings']}) & {'isEqualTo','isNull','isNotNull','isThrownBy','isNotEqualTo','isInstanceOf'}:
                from agent_context.fluent_assertions import interpret
                fluent=interpret(view,test,expr,data)
                if fluent:
                    assertions.append(fluent);continue
                names={target.get('name')}|{b.get('sourceName') for b in expr['bindings']}
                if names & {'isEqualTo','isNull','isNotNull','isThrownBy','isNotEqualTo','isInstanceOf'}:
                    candidates.append({'testId':test['testId'],'exprId':expr['exprId'],'source':expr['source'],'anchor':expr['anchor'],
                        'status':'UNSUPPORTED_FLUENT_TERMINAL' if library else 'UNCONFIRMED_FLUENT_FRAMEWORK','bindings':expr['bindings']})
                    continue
                if library and library['coordinate']=='org.assertj:assertj-core':continue
            rule=match_rule(target,library)
            if not rule:
                # Names only identify diagnostic candidates, never assertions.
                if target.get('name','').startswith('assert') or any((b.get('sourceName') or '').startswith('assert') for b in expr['bindings']):
                    candidates.append({'testId':test['testId'],'exprId':expr['exprId'],'source':expr['source'],'anchor':expr['anchor'],
                                       'status':'UNTRUSTED_BINDING' if not binding else 'UNSUPPORTED_SIGNATURE' if library else 'NOT_RECOGNIZED_FRAMEWORK','bindings':expr['bindings']})
                continue
            event=event_by_expr.get(expr['exprId']);argument_nodes=expr['links']['argumentIds']
            if not event or len(argument_nodes)!=len(target['erasedParameters']):raise ValueError('ASSERTION_EVENT_OR_ARGUMENT_MISMATCH')
            def argument(node):
                e=by_node[node]
                return {'exprId':e['exprId'],'nodeId':e['nodeId'],'source':e['source'],'anchor':e['anchor']}
            roles={role:argument(argument_nodes[i]) for role,i in rule['parameterRoles'].items()}
            observation='NONE'
            if rule['comparison']['kind']=='OBJECT_EQUALS' and 'expected' in roles:
                expected=by_node[roles['expected']['nodeId']];actual=by_node[roles['actual']['nodeId']]
                if expected['kind']=='ClassExpr' and actual['kind']=='MethodCallExpr':
                    targets=[b['merged'].get('compilerTarget') or {} for b in actual['bindings'] if b.get('merged') and b['merged'].get('trusted')]
                    if any(t.get('owner')=='java.lang.Object' and t.get('name')=='getClass' and t.get('erasedParameters')==[] for t in targets):observation='EXACT_RUNTIME_CLASS'
            assertions.append({'assertionId':uid(test['testId'],event['eventId'],'assertion'),'testId':test['testId'],'testName':test['name'],
                               'exprId':expr['exprId'],'eventId':event['eventId'],'regionId':event['regionId'],
                               'executionMode':event['executionMode'],'orderWithinRegion':event['orderWithinRegion'],
                               'source':expr['source'],'anchor':expr['anchor'],'arguments':[argument(n) for n in argument_nodes],
                               'roles':roles,'comparison':rule['comparison'],'observation':observation,'rule':rule,
                               'binding':binding,'library':library,'status':'STATIC_BOUND','executionStatus':'NOT_EXECUTED'})
    assertions.sort(key=lambda a:(a['testId'],a['regionId'],a['orderWithinRegion'] if a['orderWithinRegion'] is not None else a['anchor']['span']['start'],a['assertionId']))
    result={'schemaVersion':'jtcc-assertion-facts-v1','sourceSnapshotId':data['sourceSnapshotId'],
            'compilerEvidenceRevision':data['compilerEvidenceRevision'],'assertions':assertions,'uninterpretedCandidates':candidates,
            'scope':'D2_BOUND_ASSERTION_CALLS_AND_ARGUMENT_ROLES; NO_VALUE_ORIGINS_OR_BUSINESS_CONTRACTS'}
    if discovery['schemaVersion'].endswith('v2'):
        result['schemaVersion']='jtcc-assertion-facts-v2'
        result['terminalCoverage']=[{'testId':a['testId'],'exprId':a['exprId'],'status':'INTERPRETED'} for a in assertions]+[
            {'testId':c['testId'],'exprId':c['exprId'],'status':'UNSUPPORTED'} for c in candidates]
        result['discoveryCoverage']=discovery['coverageLedger']
    return result
