"""Bound, direct AssertJ 3.25.3 chains only. No text parsing or evaluation."""
from semantic_index import uid

EXCEPTION_RULES=True


def interpret(view,test,expr,data):
    nodes={e['nodeId']:e for e in data['expressions'].values()};events={e['exprId']:e for e in data['events'].values()}
    def binding(e):
        rows=[b for b in e['bindings'] if b.get('merged') and b['merged'].get('trusted') and b['merged'].get('role')=='METHOD_CALL']
        return rows[0] if len(rows)==1 else None
    b=binding(expr);target=(b['merged'].get('compilerTarget') or {}) if b else {}
    lib=view.libraries.identity(target,expr['anchor']['environmentId']) if b else None
    if not lib or lib['coordinate']!='org.assertj:assertj-core' or lib['version']!='3.25.3':return None
    p=nodes.get(expr['links'].get('receiverId'));pe=events.get(p['exprId']) if p else None;te=events.get(expr['exprId'])
    if not p or p['kind']!='MethodCallExpr' or p['memberId']!=test['symbolId'] or not pe or not te:return None
    if data['regions'][te['regionId']]['kind']!='DIRECT':return None
    if pe['regionId']!=te['regionId'] or pe['executionMode']!=te['executionMode'] or pe['orderWithinRegion'] is None or te['orderWithinRegion'] is None or pe['orderWithinRegion']>=te['orderWithinRegion']:return None
    pb=binding(p);pt=(pb['merged'].get('compilerTarget') or {}) if pb else {}
    pl=view.libraries.identity(pt,p['anchor']['environmentId']) if pb else None
    if not pl or pl['sha256']!=lib['sha256'] or p['anchor']['environmentId']!=expr['anchor']['environmentId']:return None
    key=target.get('elementKey');pk=pt.get('elementKey');roles={};sources={};links=[]
    if pk=='org.assertj.core.api.Assertions#assertThat(Ljava/lang/Integer;)Lorg/assertj/core/api/AbstractIntegerAssert;':
        if key=='org.assertj.core.api.AbstractIntegerAssert#isEqualTo(I)Lorg/assertj/core/api/AbstractIntegerAssert;':
            comparison={'kind':'ASSERTJ_INTEGER_EQUALS','actualNullPolicy':'FAIL_NOT_ZERO','direction':'ACTUAL_TO_EXPECTED','strategy':'DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON'}
            roles['expected']=expr['links']['argumentIds'][0];sources['expected']=(te,0,'TERMINAL_ARG')
        elif key=='org.assertj.core.api.AbstractAssert#isNull()V':comparison={'kind':'ASSERTJ_IS_NULL','actualNullPolicy':'MUST_BE_NULL'}
        else:return None
        roles['actual']=p['links']['argumentIds'][0];sources['actual']=(pe,0,'PRODUCER_ARG');effect='KNOWN_BOUNDED'
    elif EXCEPTION_RULES and pk=='org.assertj.core.api.Assertions#assertThatIllegalArgumentException()Lorg/assertj/core/api/ThrowableTypeAssert;' and key=='org.assertj.core.api.ThrowableTypeAssert#isThrownBy(Lorg/assertj/core/api/ThrowableAssert$ThrowingCallable;)Lorg/assertj/core/api/ThrowableAssertAlternative;':
        callable=nodes.get(expr['links']['argumentIds'][0])
        regions=[r for r in data['regions'].values() if callable and r['ownerNodeId']==callable['nodeId'] and r['kind']=='DEFERRED' and r['memberId']==test['symbolId']]
        if not callable or callable['kind']!='LambdaExpr' or len(regions)!=1:return None
        links=[{'terminalEventId':te['eventId'],'callableExprId':callable['exprId'],'bodyNodeId':callable['links']['bodyId'],
            'deferredRegionId':regions[0]['regionId'],'trigger':'IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE',
            'executionStatus':'NOT_EXECUTED','effects':'USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED'}]
        comparison={'kind':'ASSERTJ_THROWS','expectedExceptionType':'java.lang.IllegalArgumentException','matching':'INSTANCE_OF_INCLUDING_SUBTYPES','deferredInvocationLinks':links}
        roles['callable']=callable['nodeId'];sources['callable']=(te,0,'CALLABLE');effect='MAY_WRITE'
    else:return None
    def argument(n):
        e=nodes[n];return {'exprId':e['exprId'],'nodeId':n,'source':e['source'],'anchor':e['anchor']}
    role_sources={k:{'roleSource':mode,'originEventId':e['eventId'],'argumentIndex':i,'observationEventId':te['eventId']} for k,(e,i,mode) in sources.items()}
    rule={'ruleId':'assertj-direct-v1:'+lib['version']+':'+key,'ruleVersion':'assertj-direct-v1',
        'parameterRoles':{k:i for k,(e,i,mode) in sources.items() if e==te},'roleSources':role_sources,
        'producerEventIds':[pe['eventId']],'comparison':comparison,'effectPolicy':effect,'descriptor':key.split('#',1)[1][len(target['name']):]}
    return {'assertionId':uid(test['testId'],te['eventId'],'assertion'),'testId':test['testId'],'testName':test['name'],
        'exprId':expr['exprId'],'eventId':te['eventId'],'regionId':te['regionId'],'executionMode':te['executionMode'],
        'orderWithinRegion':te['orderWithinRegion'],'source':expr['source'],'anchor':expr['anchor'],
        'arguments':[argument(n) for n in expr['links']['argumentIds']],'roles':{k:argument(n) for k,n in roles.items()},
        'comparison':comparison,'observation':'NONE','rule':rule,'binding':b,'library':lib,'status':'STATIC_BOUND','executionStatus':'NOT_EXECUTED'}
