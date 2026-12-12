"""Bounded symbolic statement summaries, never Java execution or CFG synthesis."""
import jtcc as core
from semantic_index import uid


def summarize(query,symbol):
    member=query.members[symbol];proof={};unresolved=[];budget=[0]
    def lower(node):
        if node is None:return None
        budget[0]+=1
        if budget[0]>400:raise ValueError('BUSINESS_METHOD_NODE_BUDGET')
        raw=query.nodes[node];kind=raw['kind'];p=raw['data'];children=query.children[node]
        proof[node]=query.anchor(node);record={'nodeId':node,'op':kind}
        e=query.query.expression_by_node(node)
        def child(key):return lower(e['links'].get(key))
        try:
            if kind=='BlockStmt':
                ids=[query.local[(raw['file_id'],i)] for i in p['statements']]
                if ids!=children:raise ValueError('BUSINESS_BLOCK_COVERAGE')
                record['statements']=[lower(n) for n in ids]
            elif kind=='IfStmt':record.update(condition=lower(query.role(node,'conditionId')),then=lower(query.role(node,'thenId')),otherwise=lower(query.role(node,'elseId')))
            elif kind in {'ReturnStmt','ThrowStmt','ExpressionStmt'}:
                if len(children)!=1:raise ValueError('BUSINESS_STATEMENT_ARITY')
                record['value']=lower(children[0])
            elif kind=='ThisExpr':pass
            elif kind in {'NameExpr','FieldAccessExpr'}:
                declaration=e['links'].get('declarationId')
                if declaration and query.query.is_local(declaration):
                    record.update(declarationId=declaration,name=e['name'])
                else:record.update(binding=query.binding(node),receiver=child('receiverId'))
            elif kind.endswith('LiteralExpr'):record.update(literalKind=e['literalKind'],literalValue=e.get('literalValue'),representation=e['literalRepresentation'])
            elif kind in {'MethodCallExpr','ObjectCreationExpr'}:
                record.update(binding=query.binding(node),receiver=child('receiverId'),arguments=[lower(n) for n in e['links'].get('argumentIds',[])])
                if kind=='ObjectCreationExpr' and e.get('anonymousBody'):raise ValueError('BUSINESS_ANONYMOUS_UNSUPPORTED')
            elif kind in {'BinaryExpr','AssignExpr'}:
                keys=('leftId','rightId') if kind=='BinaryExpr' else ('assignmentTargetId','valueId')
                record.update(operator=e['operator'],left=child(keys[0]),right=child(keys[1]))
            elif kind in {'UnaryExpr','CastExpr','EnclosedExpr'}:
                if kind=='UnaryExpr' and e.get('operator') not in {'!','-','+','~'}:raise ValueError('BUSINESS_UNARY_WRITE_UNSUPPORTED')
                type_node=e['links'].get('typeId')
                record.update(operator=e.get('operator'),typeSyntax=query.query.source_for_node(type_node) if type_node else e.get('typeSyntax'),value=child('operandId' if kind=='UnaryExpr' else 'innerId'))
            elif kind=='VariableDeclarationExpr':record['declarations']=[lower(n) for n in e['links']['declarationIds']]
            elif kind=='VariableDeclarator':record.update(name=p.get('defines'),initializer=child('initializerId'))
            else:raise ValueError('BUSINESS_NODE_UNSUPPORTED: '+kind)
        except (ValueError,KeyError) as error:
            unresolved.append({'nodeId':node,'reason':str(error),'sourceAnchor':query.anchor(node)})
            record={'nodeId':node,'op':'UNKNOWN','originalKind':kind}
        return record
    body=lower(query.body(symbol));nodes=list(walk(body));calls=[n for n in nodes if n['op'] in {'MethodCallExpr','ObjectCreationExpr'}]
    fields=[n for n in nodes if n.get('binding',{}).get('target',{}).get('kind')=='FIELD']
    assignments=[n for n in nodes if n['op']=='AssignExpr'];writes=[n['left']['binding']['target']['elementKey'] for n in assignments if n['left'].get('binding',{}).get('target',{}).get('kind')=='FIELD']
    direct_write_nodes={n['left']['nodeId'] for n in assignments if n['operator']=='='}
    for call in calls:
        target=call['binding']['target'];args=call['arguments']
        if target.get('owner')=='java.util.Collections' and target.get('name')=='sort' and target.get('origin',{}).get('kind')=='PLATFORM' and args and args[0].get('binding',{}).get('target',{}).get('kind')=='FIELD':writes.append(args[0]['binding']['target']['elementKey'])
    statements=body.get('statements',[]);rule='GUARDED_SYMBOLIC_BODY'
    relation={'kind':'CONDITIONAL_BODY','bodyRef':body['nodeId']};aliases=[]
    def own_field(n):return n.get('binding',{}).get('target',{}).get('kind')=='FIELD' and 'static' not in n['binding']['target'].get('modifiers',[]) and (n.get('receiver') is None or n['receiver']['op']=='ThisExpr')
    if len(statements)==1 and statements[0]['op']=='ReturnStmt' and own_field(statements[0]['value']):
        rule='RETURN_FIELD';relation={'kind':'SAME_FIELD_VALUE','field':statements[0]['value']['binding']['target']['elementKey'],'receiver':'THIS_ON_NORMAL_COMPLETION'}
    elif member['kind']=='constructor' and statements and all(n['op']=='ExpressionStmt' and n['value']['op']=='AssignExpr' and n['value']['operator']=='=' and own_field(n['value']['left']) and 'declarationId' in n['value']['right'] and query.nodes[n['value']['right']['declarationId']]['kind']=='Parameter' for n in statements):
        rule='ASSIGN_PARAMETERS_TO_FIELDS'
        aliases=[{'field':n['value']['left']['binding']['target']['elementKey'],'parameterDeclarationId':n['value']['right']['declarationId'],'relation':'SAME_VALUE; REFERENCE_VALUES_NOT_COPIED'} for n in statements]
        relation={'kind':'CONSTRUCTED_THIS_ON_NORMAL_COMPLETION'}
    elif len(statements)==2 and statements[0]['op']=='ExpressionStmt' and statements[0]['value']['op']=='MethodCallExpr' and statements[1]['op']=='ReturnStmt':
        call=statements[0]['value'];t=call['binding']['target'];arg=call['arguments'][0] if call['arguments'] else {}
        returned=statements[1]['value']
        if t.get('owner')=='java.util.Collections' and t.get('name')=='sort' and t.get('origin',{}).get('kind')=='PLATFORM' and len(call['arguments'])==2 and own_field(arg) and own_field(returned) and arg['binding']['target'].get('elementKey')==returned['binding']['target'].get('elementKey'):
            rule='SORT_THEN_RETURN_FIELD';field=arg['binding']['target']['elementKey'];writes.append(field)
            relation={'kind':'SAME_INTERNAL_FIELD_REFERENCE','field':field,'order':'SORT_ATTEMPT_BEFORE_RETURN','direction':'REQUIRES_COMPARATOR_SUMMARY'}
    # Calls retain callbacks and exceptions; no claim of purity, global effects or outcome.
    fingerprint=query.fingerprint(symbol);sid=uid(fingerprint)
    return {'summaryId':sid,**fingerprint,'ruleId':rule,'status':'PARTIAL' if unresolved else 'BOUNDED_STRUCTURAL_RELATIONS',
        'preconditions':['DECLARED_IMPLEMENTATION_ONLY; DYNAMIC_DISPATCH_MAY_OVERRIDE','NORMAL_COMPLETION_FOR_RETURN_RELATIONS'],
        'body':body,'returnRelation':relation,'readPaths':sorted({n['binding']['target']['elementKey'] for n in fields if n['nodeId'] not in direct_write_nodes}),
        'mayWritePaths':sorted(set(writes)), 'aliasRelations':aliases,
        'calls':[{'nodeId':n['nodeId'],'target':n['binding']['target'],'effect':'CALLEE_AND_USER_CALLBACK_EFFECTS_NOT_CLOSED','sourceSymbolId':n['binding']['sourceSymbolId']} for n in calls],
        'possibleThrows':'EXPLICIT_THROW_PATHS_AND_UNMODELED_IMPLICIT_OR_CALLEE_EXCEPTIONS',
        'unresolved':unresolved,'effectClosure':'UNKNOWN_GLOBAL_EFFECTS_RETAINED','evidenceRefs':sorted(proof)},proof


def walk(value):
    if isinstance(value,dict):
        if 'op' in value:yield value
        for k,v in value.items():
            if k not in {'binding','sourceAnchor'}:yield from walk(v)
    elif isinstance(value,list):
        for v in value:yield from walk(v)
