"""D3 region-local provenance and conservative heap barriers; not a Java evaluator."""
from collections import defaultdict
import copy
from semantic_index import uid
from agent_context.collection_origins import factory_rule

PRIMITIVES={'void','boolean','byte','char','short','int','long','float','double'}


class TestTracer:
    def __init__(self,query,test,assertions):
        self.q=query;self.test=test;self.assertions={a['exprId']:a for a in assertions}
        self.values={};self.references={};self.barriers=[];self.gaps=[];self.role_links=[]
        self.ids={e['exprId']:uid(test['testId'],e['eventId'],'origin') for e in query.data['events'].values() if e['memberId']==test['symbolId']}
        self.regions=[r for r in query.data['regions'].values() if r['memberId']==test['symbolId']]

    def input_value(self,node_id):
        expr=self.q.expression_by_node(node_id)
        return self.ids.get(expr['exprId']) if expr else None

    def inputs(self,expr):
        links=expr['links'];kind=expr['kind']
        receiver=self.input_value(links.get('receiverId'))
        args=[self.input_value(n) for n in links.get('argumentIds',[])]
        operands=[]
        if kind=='VariableDeclarator':operands=[self.input_value(links.get('initializerId'))]
        elif kind=='AssignExpr':operands=[self.input_value(links.get('valueId'))]
        else:
            for key in ['operandId','innerId','leftId','rightId','arrayId','indexId']:operands.append(self.input_value(links.get(key)))
            operands.extend(self.input_value(n) for n in links.get('valueIds',[]))
        return {'receiver':receiver,'arguments':args,'operands':[v for v in operands if v is not None]}

    def gap(self,code,event,**extra):
        self.gaps.append({'code':code,'testId':self.test['testId'],'eventId':event['eventId'],'anchor':event['anchor'],**extra})

    def snapshot(self,reference,heap):
        if reference is None:return None
        return copy.deepcopy(heap.get(reference,{'contentStatus':'UNKNOWN','epoch':None,'barrierEventIds':[]}))

    def observe(self,value_id,heap):
        value=self.values.get(value_id,{})
        ref=value.get('referenceIdentityId')
        return {'valueId':value_id,'referenceIdentityId':ref,'state':self.snapshot(ref,heap)}

    def barrier(self,event,heap,reason,linear):
        identifier=uid(self.test['testId'],event['eventId'],'may-write')
        refs=sorted(heap) if linear else []
        self.barriers.append({'barrierId':identifier,'eventId':event['eventId'],'regionId':event['regionId'],
                              'reason':reason,'affectedReferenceIds':refs,'policy':'INVALIDATE_ALL_KNOWN_REFERENCES',
                              'status':'POSSIBLE_EFFECT_NOT_EXECUTION'})
        for ref in refs:
            heap[ref]['epoch']+=1;heap[ref]['contentStatus']='UNKNOWN';heap[ref]['barrierEventIds'].append(event['eventId'])
        self.gap('MAY_WRITE_BARRIER',event,reason=reason)

    def trace(self):
        for region in sorted(self.regions,key=lambda r:r['regionId']):
            linear=region['kind']=='DIRECT' and region['status']=='STRUCTURED'
            state={};versions=defaultdict(int);heap={}
            if not linear:
                self.gaps.append({'code':'DEFERRED_ENTRY_UNKNOWN' if region['kind']=='DEFERRED' else 'REGION_ORDER_UNSUPPORTED',
                                  'testId':self.test['testId'],'regionId':region['regionId'],'anchor':region['anchor']})
            for event in self.q.events_in_region(region['regionId']):self.apply_event(event,state,versions,heap,linear)
        if self.test.get('fixtures'):
            self.gaps.append({'code':'FIXTURE_EFFECT_NOT_ANALYZED','testId':self.test['testId'],'fixtures':self.test['fixtures']})
        return {'testId':self.test['testId'],'classId':self.test['classId'],'name':self.test['name'],
                'regionIds':[r['regionId'] for r in sorted(self.regions,key=lambda r:r['regionId'])],
                'valueIds':sorted(self.values),'assertions':self.role_links,'barriers':self.barriers,'gaps':self.gaps,
                'status':'PROVENANCE_WITH_CONSERVATIVE_EFFECTS','executionStatus':'NOT_EXECUTED'}

    def apply_event(self,event,state,versions,heap,linear):
        before_call=copy.deepcopy(heap)
        expr=self.q.expression(event['exprId']);kind=expr['kind'];inputs=self.inputs(expr)
        binding=self.q.binding(expr['exprId']);target=(binding['merged'].get('compilerTarget') or {}) if binding else None
        value={'valueId':self.ids[expr['exprId']],'testId':self.test['testId'],'classId':self.test['classId'],
               'exprId':expr['exprId'],'eventId':event['eventId'],'regionId':event['regionId'],'memberId':event['memberId'],
               'anchor':expr['anchor'],'source':expr['source'],'kind':'SYMBOLIC','status':'SYMBOLIC_ORIGIN',
               'type':self.q.expression_type(expr['exprId']),'inputs':inputs,'dependencies':[],
               'referenceIdentityId':None,'stateAtEvaluation':None,'binding':binding,'target':target,
               'bindingStatus':'TRUSTED' if binding else 'NO_TRUSTED_BINDING','referenceEvidenceIds':[b['referenceId'] for b in expr['bindings']],
               'definitionValueId':None,'declarationNodeId':None,'version':None,'operation':None,
               'collection':None,'argumentObservations':[],'receiverObservation':None,'reason':None}
        dependencies=[inputs['receiver'],*inputs['arguments'],*inputs['operands']]
        value['dependencies']=list(dict.fromkeys(d for d in dependencies if d is not None))
        assertion=self.assertions.get(expr['exprId']);rule=factory_rule(self.q,expr) if kind in {'MethodCallExpr','ObjectCreationExpr'} and linear else None
        if kind in {'MethodCallExpr','ObjectCreationExpr','ExplicitConstructorInvocationStmt'} and binding is None:self.gap('UNTRUSTED_CALL_BINDING',event)
        if not linear:
            value['kind']='CALL_RESULT' if kind=='MethodCallExpr' else 'CONSTRUCTOR_RESULT' if kind=='ObjectCreationExpr' else 'UNKNOWN'
            value['status']='UNKNOWN_REGION_CONTEXT';value['reason']='DEFERRED_OR_UNSUPPORTED_REGION'
            if kind in {'MethodCallExpr','ObjectCreationExpr','AssignExpr','ExplicitConstructorInvocationStmt'}:self.barrier(event,heap,'REGION_EFFECT_UNKNOWN',False)
        elif 'literalKind' in expr:
            value.update(kind='LITERAL',status='LITERAL_SYNTAX',literalKind=expr['literalKind'],literalValue=expr['literalValue'],literalRepresentation=expr['literalRepresentation'])
        elif kind=='ClassExpr':
            value.update(kind='CLASS_LITERAL',status='LITERAL_SYNTAX',typeNodeId=expr['links']['typeId'],typeSyntax=self.q.source_for_node(expr['links']['typeId']))
        elif kind=='NameExpr':
            declaration=expr['links'].get('declarationId');value['declarationNodeId']=declaration
            previous=state.get(declaration) if self.q.is_local(declaration) else None
            if previous:
                definition=self.values[previous]
                value.update(kind='LOCAL_VERSION',status='LINKED_DEFINITION',operation='READ',definitionValueId=previous,
                             version=definition['version'],dependencies=[previous],referenceIdentityId=definition['referenceIdentityId'])
            else:
                value.update(kind='UNKNOWN',status='UNKNOWN',reason='NO_REACHING_LOCAL_DEFINITION')
                self.gap('UNKNOWN_LOCAL_FIELD_OR_ENTRY',event,declarationNodeId=declaration)
        elif kind in {'VariableDeclarator','AssignExpr'}:
            declaration=expr['links'].get('declarationId') if kind=='VariableDeclarator' else None
            if kind=='AssignExpr':
                lhs=self.q.expression_by_node(expr['links']['assignmentTargetId'])
                declaration=lhs['links'].get('declarationId') if lhs and lhs['kind']=='NameExpr' else None
            if self.q.is_local(declaration):
                incoming=inputs['operands'][0] if inputs['operands'] else None
                versions[declaration]+=1
                value.update(kind='LOCAL_VERSION',status='LINKED_DEFINITION',operation='DEFINE' if kind=='VariableDeclarator' else 'ASSIGN',
                             declarationNodeId=declaration,definitionValueId=incoming,version=versions[declaration],
                             referenceIdentityId=self.values.get(incoming,{}).get('referenceIdentityId'))
                state[declaration]=value['valueId']
            else:
                value.update(kind='UNKNOWN',status='UNKNOWN',reason='HEAP_OR_NONLOCAL_WRITE')
                self.barrier(event,heap,'HEAP_WRITE',True)
        elif kind in {'MethodCallExpr','ObjectCreationExpr','ExplicitConstructorInvocationStmt'}:
            value['kind']='CONSTRUCTOR_RESULT' if kind!='MethodCallExpr' else 'CALL_RESULT'
            value['status']='SYMBOLIC_RESULT'
            value['argumentObservations']=[self.observe(i,heap) for i in inputs['arguments']]
            value['receiverObservation']=self.observe(inputs['receiver'],heap) if inputs['receiver'] else None
            if target and target.get('origin',{}).get('kind')=='SOURCE':
                location=target['origin'].get('declaration',{}).get('file')
                mains={p for env in self.q.view.environments.values() if env['sourceSet']=='main' for p in env['files']}
                value['callRole']='PROJECT_MAIN_CALL' if location in mains else 'PROJECT_TEST_HELPER_CALL'
                if value['callRole']=='PROJECT_TEST_HELPER_CALL':self.gap('HELPER_BODY_NOT_ANALYZED',event)
            else:value['callRole']='LIBRARY_OR_UNRESOLVED_CALL'
            if rule:
                value['collection']={**rule,'elements':inputs['arguments'] if rule['elementsKnown'] and rule['construction']=='ARRAYS_AS_LIST' else [] if rule['elementsKnown'] else None}
                if not rule['elementsKnown']:self.gap('UNSUPPORTED_COLLECTION_ARGUMENT_SHAPE',event)
            else:
                pure=self.q.platform_target(expr['exprId'])
                pure=bool(pure and pure.get('elementKey')=='java.lang.Object#getClass()Ljava/lang/Class;')
                if assertion and assertion['comparison']['kind'] in {'IS_NULL','NOT_NULL','BOOLEAN_EQUALS','REFERENCE_SAME','REFERENCE_DIFFERENT','PRIMITIVE_EQUALS','ASSERTJ_INTEGER_EQUALS','ASSERTJ_IS_NULL'}:pure=True
                if not pure:self.barrier(event,heap,'ASSERTION_USER_CALLBACK' if assertion and assertion['comparison']['kind']=='ASSERTJ_THROWS' else 'ASSERTION_OBJECT_EQUALS_CALLBACK' if assertion else 'UNKNOWN_CALL_OR_CONSTRUCTOR',True)
            returns_reference=kind=='ObjectCreationExpr' or kind=='MethodCallExpr' and (target is None or target.get('returnType') not in PRIMITIVES)
            if returns_reference:
                ref=uid(self.test['testId'],event['eventId'],'reference')
                value['referenceIdentityId']=ref
                self.references[ref]={'referenceIdentityId':ref,'originValueId':value['valueId'],'eventId':event['eventId'],'regionId':event['regionId'],
                                      'identityPolicy':'FRESH_IF_CONSTRUCTION_COMPLETES' if kind=='ObjectCreationExpr' else 'CALL_RESULT_TOKEN_NOT_PROVEN_DISTINCT',
                                      'initialCollection':copy.deepcopy(value['collection'])}
                heap[ref]={'epoch':0,'contentStatus':'KNOWN_INITIAL_ELEMENTS' if rule and rule['elementsKnown'] else 'UNKNOWN','barrierEventIds':[]}
        elif kind in {'EnclosedExpr','CastExpr'}:
            inner=inputs['operands'][0] if inputs['operands'] else None
            ref=self.values.get(inner,{}).get('referenceIdentityId')
            type_node=self.q.data['nodes'].get(expr['links'].get('typeId'),{})
            if kind=='EnclosedExpr' or type_node.get('kind') not in {'PrimitiveType','VoidType'}:value['referenceIdentityId']=ref
            value['operation']=kind
        elif kind=='UnaryExpr' and expr.get('operator') in {'++','--'}:
            operand=self.q.expression_by_node(expr['links']['operandId']);declaration=operand['links'].get('declarationId') if operand else None
            value.update(kind='UNKNOWN',status='UNKNOWN',reason='PREFIX_POSTFIX_UPDATE_NOT_INTERPRETED',declarationNodeId=declaration,operation='UPDATE_UNKNOWN')
            if self.q.is_local(declaration):
                versions[declaration]+=1;value['version']=versions[declaration];state[declaration]=value['valueId']
            self.barrier(event,heap,'UNMODELED_UPDATE',True)
        elif kind in {'LambdaExpr','MethodReferenceExpr'}:
            value.update(kind='SYMBOLIC',status='SYMBOLIC_ORIGIN',reason='DEFERRED_TARGET_NOT_INVOKED',operation=kind)
        else:
            value.update(kind='SYMBOLIC',status='SYMBOLIC_ORIGIN',reason='EXPRESSION_NOT_EVALUATED',operation=kind)
        value['stateAtEvaluation']=self.snapshot(value['referenceIdentityId'],heap)
        self.values[value['valueId']]=value
        if assertion:
            roles={role:self.ids.get(argument['exprId']) for role,argument in assertion['roles'].items()}
            # Observations precede the assertion's own possible equals callback.
            snapshots={role:self.observe(vid,heap) for role,vid in roles.items()}
            if linear and kind=='MethodCallExpr':
                for role,index in assertion['rule']['parameterRoles'].items():snapshots[role]=copy.deepcopy(value['argumentObservations'][index])
            self.role_links.append({'assertionId':assertion['assertionId'],'eventId':event['eventId'],'regionId':event['regionId'],
                                    'roles':roles,'observations':snapshots,'status':'REGION_LOCAL_LINKS' if linear else 'UNKNOWN_REGION_CONTEXT'})
            if assertion['rule'].get('roleSources'):
                origins={}
                for role,ref in assertion['rule']['roleSources'].items():
                    origin_event=self.q.data['events'][ref['originEventId']]
                    v=self.values[self.ids[origin_event['exprId']]]
                    origins[role]=copy.deepcopy(v['argumentObservations'][ref['argumentIndex']])
                    snapshots[role]=self.observe(roles[role],before_call)
                self.role_links[-1]['originObservations']=origins
                self.role_links[-1]['roleSources']=copy.deepcopy(assertion['rule']['roleSources'])


def trace_origins(query,discovery,assertion_facts):
    values={};references={};tests=[]
    for test in discovery['tests']:
        assertions=[a for a in assertion_facts['assertions'] if a['testId']==test['testId']]
        tracer=TestTracer(query,test,assertions);record=tracer.trace()
        for candidate in assertion_facts['uninterpretedCandidates']:
            if candidate['testId']==test['testId']:
                record['gaps'].append({'code':'UNINTERPRETED_ASSERTION_CALL','testId':test['testId'],'exprId':candidate['exprId'],
                                       'anchor':candidate['anchor'],'status':candidate['status']})
        tests.append(record)
        values.update(tracer.values);references.update(tracer.references)
    return {'schemaVersion':'jtcc-value-origins-v1','sourceSnapshotId':query.data['sourceSnapshotId'],
            'compilerEvidenceRevision':query.data['compilerEvidenceRevision'],'tests':tests,'values':values,'references':references,
            'scope':'REGION_LOCAL_STATIC_PROVENANCE; NO_RUNTIME_RESULTS_OR_BUSINESS_CONTRACTS'}
