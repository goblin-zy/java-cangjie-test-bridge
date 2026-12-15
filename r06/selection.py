"""Bounded, source-identity-based task selection above the unchanged candidate closure."""
import json
from collections import defaultdict,deque

UNKNOWN=('UNKNOWN',)

class Syntax:
    def __init__(self,project):self.project=project;self.files={}
    def nodes(self,file_id):
        if file_id not in self.files:
            self.files[file_id]={json.loads(r['payload'])['nodeId']:{**json.loads(r['payload']),'globalId':r['id']} for r in self.project.view.db.execute('SELECT id,payload FROM nodes WHERE file_id=?',(file_id,))}
        return self.files[file_id]
    def node(self,file_id,local):return self.nodes(file_id).get(local,{})
    def body(self,sid):
        s=self.project.symbols[sid];d=s['detail']
        return next((n for n in self.nodes(s['file_id']).values() if n['kind']=='BlockStmt' and n.get('parentId')==d['nodeId'] and n['location']['start']==d.get('body_start')),None)
    def params(self,sid):
        s=self.project.symbols[sid]
        parameters=[n for n in self.nodes(s['file_id']).values() if n['kind']=='Parameter' and n.get('parentId')==s['detail']['nodeId']]
        if any(not isinstance(n.get('location',{}).get('start'),int) for n in parameters):return []
        return sorted(parameters,key=lambda n:n['location']['start'])
    def value(self,fid,nid,env):
        n=self.node(fid,nid);e=n.get('expression',{});kind=n.get('kind')
        if kind=='NullLiteralExpr':return ('NULL',None)
        if kind=='BooleanLiteralExpr':return ('BOOL',e.get('literalValue'))
        if kind=='IntegerLiteralExpr':
            token=e.get('literalValue','')
            if isinstance(token,str) and token.isdecimal():return ('INT',int(token))
        if kind=='NameExpr':return env.get(e.get('declarationId'),UNKNOWN)
        if kind=='EnclosedExpr':return self.value(fid,e.get('innerId'),env)
        if kind=='BinaryExpr':
            a=self.value(fid,e.get('leftId'),env);b=self.value(fid,e.get('rightId'),env);op=e.get('operator')
            if op=='||':
                if a==('BOOL',True) or b==('BOOL',True):return ('BOOL',True)
                if a==b==('BOOL',False):return a
            if op=='&&':
                if a==('BOOL',False) or b==('BOOL',False):return ('BOOL',False)
                if a==b==('BOOL',True):return a
            if UNKNOWN not in (a,b):
                if op=='==':return ('BOOL',a==b)
                if op=='!=':return ('BOOL',a!=b)
                if a[0]==b[0]=='INT' and op in {'<','<=','>','>='}:
                    return ('BOOL',{'<':a[1]<b[1],'<=':a[1]<=b[1],'>':a[1]>b[1],'>=':a[1]>=b[1]}[op])
        return UNKNOWN
    def pure_condition(self,fid,nid,param_ids):
        n=self.node(fid,nid);e=n.get('expression',{});k=n.get('kind')
        if k in {'NullLiteralExpr','IntegerLiteralExpr','BooleanLiteralExpr'}:return True
        if k=='NameExpr':return e.get('declarationId') in param_ids
        if k=='EnclosedExpr':return self.pure_condition(fid,e.get('innerId'),param_ids)
        if k=='BinaryExpr' and e.get('operator') in {'==','!=','||','&&','<','<=','>','>='}:
            if e.get('operator') in {'==','!='}:
                def unwrap(local):
                    node=self.node(fid,local)
                    while node.get('kind')=='EnclosedExpr':node=self.node(fid,node.get('expression',{}).get('innerId'))
                    return node
                # Two parameters may be boxed/reference values. Equal numeric
                # contents do not prove Java reference identity. Stay full.
                if all(unwrap(e.get(side)).get('kind')=='NameExpr' for side in ['leftId','rightId']):return False
            return all(self.pure_condition(fid,e.get(x),param_ids) for x in ['leftId','rightId'])
        return False
    def parameter_writes(self,sid):
        s=self.project.symbols[sid];params={n['nodeId'] for n in self.params(sid)};d=s['detail']
        for n in self.nodes(s['file_id']).values():
            e=n.get('expression',{})
            start=n.get('location',{}).get('start')
            if not isinstance(start,int):
                if n.get('kind')=='AssignExpr' or (n.get('kind')=='UnaryExpr' and e.get('operator') in {'++','--'}):return True
                continue
            if not d['start']<=start<d['end']:continue
            if n['kind']=='AssignExpr':target=self.node(s['file_id'],e.get('assignmentTargetId'))
            elif n['kind']=='UnaryExpr' and e.get('operator') in {'++','--'}:target=self.node(s['file_id'],e.get('operandId'))
            else:continue
            if target.get('expression',{}).get('declarationId') in params:return True
        return False

def call_contexts(project,task,context,syntax):
    """A finite literal/parameter abstraction; all branches are conservatively followed."""
    candidates={i['symbolId'] for i in context['items']};root=task['ownerSymbolId']
    todo=deque([(root,())]) if root else deque();result=defaultdict(set);seen=set()
    while todo:
        sid,args=todo.popleft()
        if (sid,args) in seen:continue
        seen.add((sid,args));s=project.symbols[sid];params=syntax.params(sid)
        env={n['nodeId']:a for n,a in zip(params,args)}
        if syntax.parameter_writes(sid):env={}
        for ref in project.refs[sid]:
            if not ref['trusted']:continue
            dst=project.resolve(ref.get('target'),s['environment_id'])
            if dst not in candidates:continue
            raw=project.rawrefs[ref['id']];node=syntax.node(s['file_id'],raw.get('nodeId'));expr=node.get('expression',{})
            values=tuple(syntax.value(s['file_id'],n,env) for n in expr.get('argumentIds',[]))
            # References to fields are not invocation contexts.
            if project.symbols[dst]['kind'] not in {'method','constructor'}:continue
            result[dst].add(values);todo.append((dst,values))
    return result

def leading_guard(project,sid,contexts,syntax):
    s=project.symbols[sid];body=syntax.body(sid)
    # Later assignments cannot affect a guard that is the very first statement.
    if not body or not body.get('statements') or not contexts:return None
    first=syntax.node(s['file_id'],body['statements'][0])
    if first.get('kind')!='IfStmt' or first.get('elseId') is not None:return None
    branch=syntax.node(s['file_id'],first.get('thenId'))
    if branch.get('kind')=='BlockStmt':
        if len(branch.get('statements',[]))!=1:return None
        branch=syntax.node(s['file_id'],branch['statements'][0])
    if branch.get('kind')!='ThrowStmt':return None
    params=syntax.params(sid);ids={n['nodeId'] for n in params}
    if not syntax.pure_condition(s['file_id'],first['conditionId'],ids):return None
    for args in contexts:
        if len(args)!=len(params):return None
        env={n['nodeId']:a for n,a in zip(params,args)}
        if syntax.value(s['file_id'],first['conditionId'],env)!=('BOOL',True):return None
    a,b=first['location']['start'],first['location']['end']
    return {'rule':'LEADING_PURE_GUARD_ALWAYS_ABRUPT','nodeId':first['globalId'],'span':{'start':a,'end':b,'unit':'utf16'},
            'source':project.source(s['file_id']).slice_text(a,b),'contexts':sorted([list(v) for v in contexts],key=str),
            'condition':'All statically collected invocation contexts satisfy this pure entry guard; invocation itself remains conditional.'}

def select(project,task,context,tests,semantics):
    syntax=Syntax(project);contexts=call_contexts(project,task,context,syntax)
    exception_goal=any(a['comparison'].get('expectedExceptionType') for t in tests for a in t['assertions'])
    result=[]
    for item in context['items']:
        sid=item['symbolId'];s=project.symbols[sid];business=project.envs[s['environment_id']]['sourceSet']=='main'
        decision={'symbolId':sid,'mode':'FULL','reason':'Required support or no verified safe deferral rule.','proof':None}
        if business and s['kind']=='constructor' and sid not in contexts and item['relation']=='DECLARING_TYPE_INITIALIZATION':
            decision.update(mode='OPTIONAL',reason='Constructor declaration is not invoked by any trusted candidate reference; declarations do not execute merely by class initialization.',proof={'rule':'UNINVOKED_CONSTRUCTOR_DECLARATION'})
        if business and s['kind']=='method' and exception_goal and sid in semantics.get('business',{}).get('summaries',{}):
            proof=leading_guard(project,sid,contexts.get(sid),syntax)
            if proof:decision.update(mode='EXCERPT',reason='Pure leading guard is abrupt in all collected contexts; complete method remains queryable.',proof=proof)
        result.append(decision)
    return result
