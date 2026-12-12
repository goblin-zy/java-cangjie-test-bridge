"""Deterministic Markdown codec only; no selection, Java parsing or inference."""
import json


def fenced(lines,language='text'):
    text='\n'.join(lines);fence='```'
    while fence in text:fence+='`'
    return fence+language+'\n'+text+'\n'+fence+'\n'


def atom(a):
    if a is None:return 'this/none'
    if a['kind']=='ref':return a['label']
    if a['kind']=='class':return a['syntax']+'.class'
    if a['status']=='PRESERVED_JAVA_TOKEN':return a['literalKind']+'_TOKEN('+a['javaToken']+')'
    value=json.dumps(a['typedValue'],ensure_ascii=False)
    return 'CHAR('+value+')' if a['literalKind']=='CHAR' else value


def body_expression(n):
    if n is None:return 'this'
    op=n['op'];target=n.get('binding',{}).get('target',{})
    if op=='ThisExpr':return 'this'
    if 'literalKind' in n:
        return json.dumps(n['literalValue'],ensure_ascii=False) if n['representation']=='DECODED_VALUE' else str(n['literalValue'])
    if op in {'NameExpr','FieldAccessExpr'}:
        if target.get('kind')=='FIELD':return body_expression(n.get('receiver'))+'.'+target['name']
        return target.get('name',n.get('name','?'))
    if op in {'MethodCallExpr','ObjectCreationExpr'}:
        args=', '.join(body_expression(a) for a in n['arguments'])
        if op=='ObjectCreationExpr':return 'new '+target['owner']+'('+args+')'
        return body_expression(n['receiver'])+'.'+target.get('name','?')+'('+args+')'
    if op in {'BinaryExpr','AssignExpr'}:return '('+body_expression(n['left'])+' '+n['operator']+' '+body_expression(n['right'])+')'
    if op in {'CastExpr','UnaryExpr','EnclosedExpr'}:return str(n.get('operator') or n.get('typeSyntax') or op)+'('+body_expression(n['value'])+')'
    return 'UNKNOWN('+op+')'


def body_lines(n):
    op=n['op']
    if op=='BlockStmt':return [line for s in n['statements'] for line in body_lines(s)]
    if op=='IfStmt':
        result=['if '+body_expression(n['condition'])+' {']+['  '+line for line in body_lines(n['then'])]+['}']
        if n['otherwise']:result+=['else {']+['  '+line for line in body_lines(n['otherwise'])]+['}']
        return result
    if op in {'ReturnStmt','ThrowStmt'}:return [('return ' if op=='ReturnStmt' else 'throw ')+body_expression(n['value'])]
    if op=='ExpressionStmt':
        if n['value']['op']=='VariableDeclarationExpr':return [str(d['name'])+' = '+body_expression(d['initializer']) for d in n['value']['declarations']]
        return [body_expression(n['value'])]
    return ['UNKNOWN('+op+'); 原文回查']


def source_location(anchor):
    return anchor['path']+':'+str(anchor['span']['start'])+'..'+str(anchor['span']['end'])+' (UTF-16)'


def skeleton(model):
    rows=['# 骨架阅读入口','',model['path'],'','静态声明材料；与 source.skeleton.java 一起阅读。方法体在片段中，未执行项目。',
          '包：'+model['package'],'','导入：']
    rows+=['- '+('static ' if i['static'] else '')+i['name'] for i in model['imports']]
    for i,m in enumerate(model['members'],1):
        rows+=['','## M'+str(i)+' '+str(m['name'])+' / '+m['role'],
               fenced([m.get('declarationSource') or m['declaredSignature']],'java'),
               '注解：'+', '.join(m['annotations'])+'；位置 '+str(m['span']['start'])+'..'+str(m['span']['end'])+' (UTF-16)。']
    rows+=['','fixture/helper 只确认声明；执行影响以片段缺口为准。泛型、继承与 throws 保留在声明原文。']
    return '\n'.join(rows)+'\n'


def behavior(t,model,contract,business,evidence):
    rows=['## '+t['label']+' '+t['className']+'#'+t['name'],'',
          '源码：'+source_location(evidence['entries'][next(p['sourceAnchorRef'] for p in contract['tests'] if p['testId']==t['testId'])]['anchor'])]
    original=next(test for test in contract['tests'] if test['testId']==t['testId']);effect_events={e['eventRef'] for e in original['effects']}
    summary_labels={s:'S'+str(i+1) for i,s in enumerate(model['summaries'])}
    event_apps={business['applications'][i]['eventRef']:business['applications'][i] for i in model['applications'] if business['applications'][i]['eventRef']}
    assertion_apps={business['applications'][i]['assertionRef']:business['applications'][i] for i in model['applications'] if business['applications'][i]['assertionRef']}
    for i,r in enumerate(t['regions'],1):
        rows+=['','R'+str(i)+': '+r['condition']+'; '+('区域内潜在顺序，正常完成条件' if r['ordered'] else '无已证实全序；下面仅列出现集合')]
        code=[]
        for eid in r['operations']:
            o=t['operations'][eid];target=contract['symbols'].get(o['symbolRef'],{}).get('target',{})
            args=', '.join(atom(a) for a in o['arguments']);receiver=atom(o['receiver'])
            if o['kind']=='ASSERTION':
                keys=[k for k in ['expected','actual','message'] if k in o['roles']]+sorted(set(o['roles'])-{'expected','actual','message'})
                roles=', '.join(k+'='+atom(o['roles'][k]) for k in keys)
                line=o['label']+': assert '+o['comparison']['kind']+'('+roles+')'
                if o['comparison']['kind'].startswith('ASSERTJ_'):line+='; '+json.dumps(o['comparison'],ensure_ascii=False)
                if o['observation']!='NONE':line+='; '+o['observation']
            elif o['kind'] in {'CALL_RESULT','CONSTRUCTOR_RESULT'}:
                name=target.get('owner','?')+'.'+target.get('name','?') if o['receiver'] is None else receiver+'.'+target.get('name','?')
                if o['kind']=='CONSTRUCTOR_RESULT':name=target.get('owner','?')
                line=o['label']+' = '+('new ' if o['kind']=='CONSTRUCTOR_RESULT' else '')+name+'('+args+')'
            elif o['kind']=='LOCAL_VERSION':line=o['label']+' = '+str(o['originOperation'])+' version '+str(o['version'])+' ← '+(atom(o['definition']) if o['definition'] else 'UNKNOWN_DEFINITION')
            else:line=o['label']+' = '+o['kind']+'('+str(o['reason'] or o['status'])+')'
            if eid in effect_events:line+=' *'
            states=o['invocationContent'];state_names={'UNKNOWN':'U','KNOWN_INITIAL_ELEMENTS':'K'}
            if states['receiver'] is not None or any(s is not None for s in states['arguments']):
                line+=' [recv='+state_names.get(states['receiver'],states['receiver'] or '-')+'; args='+','.join(state_names.get(s,s or '-') for s in states['arguments'])+']'
            app=event_apps.get(eid) or assertion_apps.get(o['assertionId'])
            if app:line+=' ['+('implicit equals ' if app['kind']=='EXPECTED_EQUALS' else '')+summary_labels.get(app['methodSymbol'],'摘要未解析')+':条件]'
            condition=business.get('applicationConditions',{}).get(eid)
            if condition:line+=' ['+condition['scope']+'; '+condition['condition']+('; DEFERRED_TRIGGER_REQUIRED' if condition['executionMode']=='DEFERRED' else '')+']'
            code.append(line)
        rows+=[fenced(code)]
    grouped={}
    for e in original['effects']:grouped.setdefault((e['reason'],e['policy']),[]).append(t['operations'].get(e['eventRef'],{}).get('label','源事件'))
    if grouped:
        rows+=['潜在修改（非实际执行/修改证明）：']
        for (reason,policy),labels in grouped.items():rows+=['- '+reason+' / '+policy+'：'+', '.join(labels)]
    gaps={}
    for g in original['coverageGaps']:gaps.setdefault((g.get('code','UNKNOWN'),g.get('reason') or ''),[]).append(g)
    for (code,reason),items in gaps.items():
        anchor=next((g.get('anchor') for g in items if g.get('anchor')),None)
        rows+=['- gap '+code+' ×'+str(len(items))+(': '+reason if reason else '')+('; '+source_location(anchor) if anchor else '; 回查原测试/事件锚点')]
    if original['fixtures']:rows+=['- fixture 未展开：'+', '.join(next((m['declaredSignature'] for m in model['members'] if m['id']==f.get('symbolId')),'fixture（源锚点回查）') for f in original['fixtures'])+'；不能据此确定执行影响。']
    for b in original['discoveryBoundaries']:rows+=['- 发现边界：'+str(b.get('code') or b.get('kind') or b.get('reason') or '未闭合发现规则')]
    apps=[a for i,a in enumerate(business['applications']) if i in model['applications'] and a['assertionRef'] in {o['assertionId'] for o in t['operations'].values() if o['assertionId']}]
    if apps:rows+=['- 隐式 expected→actual equals：'+', '.join(next(o['label'] for o in t['operations'].values() if o['assertionId']==a['assertionRef']) for a in apps)+'；共享声明条件适用时关联，不新增执行事件。']
    return '\n'.join(rows)+'\n'


def shared(model,contract,business,view):
    env=view.environments[model['environmentId']]
    rows=['# 文件共享上下文','',model['path'],'','静态材料，NOT_EXECUTED。原 UNKNOWN 与 may-write 屏障不变。',
        '兼容环境：release '+str(env.get('javaRelease'))+' / '+str(env.get('buildMode'))+('；构建模型不是项目编译测试执行。' if any(t['framework']['style']=='JUnit5' for t in model['tests']) else '；不证明原 Maven/Java5 环境已恢复。'),
        '包：'+model['package'],'','类型/公共声明：']
    for m in model['members']:
        if m['kind']=='type' or m['role']!='TEST':rows.append(fenced([m.get('declarationSource') or m['declaredSignature']],'java'))
    frameworks=sorted({t['framework']['style']+' / JUnit '+t['framework']['library']['version'] for t in model['tests']})
    rows+=['框架：'+', '.join(frameworks),'',
        '读法：vN 是同一源码出现的一次绑定，各测试独立命名；同签名调用不合并。不同结果 token 不证明对象必不相同。',
        '字面量保持类型；局部读/定义仅折叠引用，版本与时点在 projection-map.json/父证据回查。',
        'Arrays.asList=定长数组视图；Collections.emptyList=不可变空表；new ArrayList=每次独立可变构造。均只指构造历史。',
        '行末 * 为潜在修改；K=调用开始前已知初始元素，U=内容未知，-=不适用。后续未知效果可使先前内容失效。',
        '断言 OBJECT_EQUALS 为 expected→actual；EXACT_RUNTIME_CLASS 是精确类观测，不增加排序/字段断言。','',
        '## API（可信声明签名；实例泛型取源码/绑定，不猜测结果）']
    used={o['symbolRef'] for t in model['tests'] for o in t['operations'].values() if o['symbolRef']}
    for sid in sorted(used,key=lambda k:contract['symbols'][k]['target'].get('elementKey','')):
        target=contract['symbols'][sid]['target']
        if target.get('origin',{}).get('kind')=='SOURCE':rows+=['- '+target.get('declaredSignature','?')+' → '+target.get('returnType',target.get('type','?'))]
    rows+=['','## 测试索引（其他片段为可选导航）']
    for t in model['tests']:rows+=['- '+t['label']+' '+t['name']+'：fragments/'+t['fragmentId']+'/fragment.read.md']
    rows+=['','## 共享实现事实（条件声明；非调用结果）',
        '显式调用只确认声明实现，OVERRIDES_NOT_EXCLUDED；隐式 equals 仅对已正常构造的 expected 精确类型关联。',
        '全局效果、用户回调及隐式异常未闭合；不把 getter、equals、sort 或算法调用视为纯。',
        'SORT_COMPARATOR 关系沿用 D5 的受限候选证据，不证明一般重载/继承分派；比较方向须连同声明条件阅读。']
    for i,symbol in enumerate(model['summaries'],1):
        s=business['summaries'][symbol];rows+=['','### S'+str(i)+' '+s['signature']+' / '+s['status'],
            '源码：'+source_location(s['sourceAnchor'])+'；规则 '+s['ruleId'],fenced(body_lines(s['body']))]
        if s['aliasRelations']:rows+=['参数赋值：'+', '.join(a['field']+' ← 对应声明参数（同值，引用不复制）' for a in s['aliasRelations'])]
        if s['mayWritePaths']:rows+=['可能写入字段或该引用对象：'+', '.join(s['mayWritePaths'])+'；不证明实际发生重排/写入。']
        if s['ruleId']=='SORT_THEN_RETURN_FIELD':rows+=['sort 尝试后返回同一内部字段引用；不能合并多次调用。']
        if s['unresolved']:rows+=['未覆盖节点：'+', '.join(u['reason'] for u in s['unresolved'])]
    labels={s:'S'+str(i+1) for i,s in enumerate(model['summaries'])}
    rows+=['','应用/依赖：'+str(len(model['applications']))+' 个应用保留各自 D4 event/assertion 身份；'+str(len(model['dependencies']))+' 条条件依赖。具体 ID 在投影映射按需回查。']
    for i in model['dependencies']:
        d=business['dependencies'][i];rows+=['- '+labels[d['fromMethod']]+' → '+labels.get(d['toMethod'],'未解析正文')+'：'+d['kind']+'；'+d['condition']]
    for i in model['businessGapIndices']:
        g=business['coverageGaps'][i];s=view.symbols.get(g.get('methodSymbol'),{})
        rows+=['- business gap：'+g['kind']+'；'+str(s.get('declared_signature') or g.get('reason') or '回查父证据')+'；正文/效果未闭合。']
    return '\n'.join(rows)+'\n'


def render_files(model,contract,business,evidence,view):
    result={'skeleton.read.md':skeleton(model),'agent-context.md':shared(model,contract,business,view)}
    blocks={t['testId']:behavior(t,model,contract,business,evidence) for t in model['tests']}
    result['file.read.md']='# 文件整体行为\n\n先读 agent-context.md；翻译还需 source.java。无需重复读取各片段。\n\n'+'\n'.join(blocks.values())
    for unit in model['partition']['units']:
        tests=[t for t in model['tests'] if t['fragmentId']==unit['id']]
        prefix='# 片段阅读入口\n\n必读 agent-context.md 与本目录 source.java；无需其他片段。\n\n'
        owner=next((m for m in model['members'] if m['id']==unit['ownerSymbolId']),None)
        if owner:prefix+=fenced([owner.get('declarationSource') or str(owner.get('field_type',''))+' '+owner['declaredSignature']],'java')+'\n'
        if not tests:prefix+='本成员没有 D4 直接测试契约；按原文处理，不猜测 fixture/helper/初始化效果。\n'
        result['fragments/'+unit['id']+'/fragment.read.md']=prefix+'\n'.join(blocks[t['testId']] for t in tests)
    return result
