def preview(document):
    import json
    rows=['# D5 受限业务与副作用摘要','','静态条件关系；未执行项目。D4 的未知状态、事件和屏障保持原样。','']
    def expression(n):
        if n is None:return 'this/none'
        op=n['op']
        if op=='ThisExpr':return 'this'
        if 'literalKind' in n:return str(n['literalValue'])+' ['+n['literalKind']+']'
        if op in {'NameExpr','FieldAccessExpr'}:
            target=n.get('binding',{}).get('target',{})
            if target.get('kind')=='FIELD':return expression(n.get('receiver'))+'.'+target['elementKey']
            return target.get('elementKey',n.get('name','?'))
        if op in {'MethodCallExpr','ObjectCreationExpr'}:return ('new ' if op=='ObjectCreationExpr' else '')+n['binding']['target']['declaredSignature']+'('+', '.join(expression(a) for a in n['arguments'])+'); receiver='+expression(n['receiver'])
        if op in {'BinaryExpr','AssignExpr'}:return '('+expression(n['left'])+' '+n['operator']+' '+expression(n['right'])+')'
        if op in {'CastExpr','UnaryExpr','EnclosedExpr'}:return str(n.get('operator') or n.get('typeSyntax') or op)+'('+expression(n['value'])+')'
        return op
    def statements(n,indent=''):
        op=n['op']
        if op=='BlockStmt':
            for v in n['statements']:statements(v,indent)
        elif op=='IfStmt':
            rows.append(indent+'- IF '+expression(n['condition']));statements(n['then'],indent+'  ')
            if n['otherwise']:rows.append(indent+'- ELSE');statements(n['otherwise'],indent+'  ')
        elif op in {'ReturnStmt','ThrowStmt'}:rows.append(indent+'- '+op+': '+expression(n['value']))
        elif op=='ExpressionStmt' and n['value']['op']=='VariableDeclarationExpr':
            for d in n['value']['declarations']:rows.append(indent+'- DEFINE '+str(d['name'])+' = '+expression(d['initializer']))
        elif op=='ExpressionStmt':rows.append(indent+'- '+expression(n['value']))
        else:rows.append(indent+'- UNKNOWN '+op)
    for _,s in sorted(document['summaries'].items()):
        rows.extend(['## '+s['signature'],'',s['ruleId']+' / '+s['status'],
                     '','Return: '+json.dumps(s['returnRelation'],ensure_ascii=False,sort_keys=True),'May-write: '+str(s['mayWritePaths']),
                     'Alias: '+json.dumps(s['aliasRelations'],ensure_ascii=False,sort_keys=True),'Effects: '+s['effectClosure'],''])
        statements(s['body']);rows.append('')
    rows.extend(['应用次数：'+str(len(document['applications']))+'；隐式依赖：'+str(len(document['dependencies']))+'；缺口：'+str(len(document['coverageGaps']))+'。',
                 '原始断言保持不变；比较器/排序事实不新增排序断言。对象 equals 与 sort 可调用用户代码并抛异常。'])
    return '\n'.join(rows)+'\n'


