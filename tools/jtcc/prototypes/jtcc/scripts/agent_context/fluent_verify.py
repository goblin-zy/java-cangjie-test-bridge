"""Independent AssertJ specification, using original AST and compiler evidence."""
from semantic_index import uid
ALLOW_THROWS=True


def expected_fluent(view,test,x,data):
    exprs=data['expressions'];by_node={v['nodeId']:v for v in exprs.values()}
    event={v['exprId']:v for v in data['events'].values()}
    def bound(v):
        rows=[b for b in v['bindings'] if b.get('merged',{} ) and b['merged'].get('trusted') and b['merged'].get('role')=='METHOD_CALL']
        return rows[0] if len(rows)==1 else None
    b=bound(x)
    if not b:return None
    target=b['merged'].get('compilerTarget') or {};lib=view.libraries.identity(target,x['anchor']['environmentId'])
    receiver=by_node.get(x['links'].get('receiverId'))
    if not lib or lib['coordinate']!='org.assertj:assertj-core' or lib['version']!='3.25.3' or not receiver or receiver['kind']!='MethodCallExpr':return None
    rb=bound(receiver);rt=rb['merged'].get('compilerTarget') or {} if rb else {}
    rl=view.libraries.identity(rt,receiver['anchor']['environmentId']) if rb else None
    a=event.get(x['exprId']);p=event.get(receiver['exprId'])
    if not a or not p or receiver['memberId']!=test['symbolId'] or receiver['anchor']['environmentId']!=x['anchor']['environmentId'] or not rl or rl['sha256']!=lib['sha256']:return None
    if data['regions'][a['regionId']]['kind']!='DIRECT':return None
    if p['regionId']!=a['regionId'] or p['executionMode']!=a['executionMode'] or p['orderWithinRegion'] is None or a['orderWithinRegion'] is None or not p['orderWithinRegion']<a['orderWithinRegion']:return None
    key=target.get('elementKey');factory=rt.get('elementKey');roles={};role_refs={}
    def role(name,node,origin,index,mode):
        e=by_node[node];roles[name]={'exprId':e['exprId'],'nodeId':node,'source':e['source'],'anchor':e['anchor']}
        role_refs[name]={'roleSource':mode,'originEventId':origin['eventId'],'argumentIndex':index,'observationEventId':a['eventId']}
    if factory=='org.assertj.core.api.Assertions#assertThat(Ljava/lang/Integer;)Lorg/assertj/core/api/AbstractIntegerAssert;':
        if key=='org.assertj.core.api.AbstractIntegerAssert#isEqualTo(I)Lorg/assertj/core/api/AbstractIntegerAssert;':
            c={'kind':'ASSERTJ_INTEGER_EQUALS','actualNullPolicy':'FAIL_NOT_ZERO','direction':'ACTUAL_TO_EXPECTED','strategy':'DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON'}
            role('expected',x['links']['argumentIds'][0],a,0,'TERMINAL_ARG')
        elif key=='org.assertj.core.api.AbstractAssert#isNull()V':c={'kind':'ASSERTJ_IS_NULL','actualNullPolicy':'MUST_BE_NULL'}
        else:return None
        role('actual',receiver['links']['argumentIds'][0],p,0,'PRODUCER_ARG');policy='KNOWN_BOUNDED'
    elif ALLOW_THROWS and factory=='org.assertj.core.api.Assertions#assertThatIllegalArgumentException()Lorg/assertj/core/api/ThrowableTypeAssert;' and key=='org.assertj.core.api.ThrowableTypeAssert#isThrownBy(Lorg/assertj/core/api/ThrowableAssert$ThrowingCallable;)Lorg/assertj/core/api/ThrowableAssertAlternative;':
        node=x['links']['argumentIds'][0];call=by_node[node]
        matches=[r for r in data['regions'].values() if r['memberId']==test['symbolId'] and r['kind']=='DEFERRED' and r['ownerNodeId']==node]
        if call['kind']!='LambdaExpr' or len(matches)!=1:return None
        link={'terminalEventId':a['eventId'],'callableExprId':call['exprId'],'bodyNodeId':call['links']['bodyId'],
            'deferredRegionId':matches[0]['regionId'],'trigger':'IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE',
            'executionStatus':'NOT_EXECUTED','effects':'USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED'}
        c={'kind':'ASSERTJ_THROWS','expectedExceptionType':'java.lang.IllegalArgumentException','matching':'INSTANCE_OF_INCLUDING_SUBTYPES','deferredInvocationLinks':[link]}
        role('callable',node,a,0,'CALLABLE');policy='MAY_WRITE'
    else:return None
    rule={'ruleId':'assertj-direct-v1:'+lib['version']+':'+key,'ruleVersion':'assertj-direct-v1',
        'parameterRoles':{k:v['argumentIndex'] for k,v in role_refs.items() if v['originEventId']==a['eventId']},
        'roleSources':role_refs,'producerEventIds':[p['eventId']],'comparison':c,'effectPolicy':policy,
        'descriptor':key.partition('#')[2][len(target['name']):]}
    arguments=[]
    for node in x['links']['argumentIds']:
        e=by_node[node];arguments.append({'exprId':e['exprId'],'nodeId':node,'source':e['source'],'anchor':e['anchor']})
    return {'assertionId':uid(test['testId'],a['eventId'],'assertion'),'testId':test['testId'],'testName':test['name'],
        'exprId':x['exprId'],'eventId':a['eventId'],'regionId':a['regionId'],'executionMode':a['executionMode'],
        'orderWithinRegion':a['orderWithinRegion'],'source':x['source'],'anchor':x['anchor'],'arguments':arguments,
        'roles':roles,'comparison':c,'observation':'NONE','rule':rule,'binding':b,'library':lib,'status':'STATIC_BOUND','executionStatus':'NOT_EXECUTED'}
