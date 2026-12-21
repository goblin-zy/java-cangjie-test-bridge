"""Bounded native value graph. Candidate declarations never become compiler bindings."""
from cj_context.decoder import token_value,spelling
from .backend import tree


def type_name(s):
    return s.split('<',1)[0].strip().split('.')[-1]


def element_type(s):
    return s[s.index('<')+1:-1] if '<' in s and s.endswith('>') else None


def syntax_type(node):
    if not node:return ''
    name=token_value(node.first('identifier'))
    args=node.children_named('typeArguments')
    return name+('<'+','.join(syntax_type(a) for a in args)+'>' if args else '')


class Origins:
    def __init__(self,doc,envelope,test):
        self.doc,self.envelope,self.test=doc,envelope,test
        self.values={};self.locals={};self.calls=[];self.assertions=[];self.gaps=[];self.current=None;self.assignments={}
        self.imports=set(envelope['imports']);self.package=envelope['package']

    def value(self,op,type_=None,inputs=(),**extra):
        vid='V'+str(len(self.values));self.values[vid]=dict(id=vid,op=op,type=type_,inputs=list(inputs),
            location=dict(statement=self.current['ordinal'],span=self.current['span']),**extra);return vid

    def unknown(self,reason,inputs=()):
        self.gaps.append(reason);return self.value('unknown',inputs=inputs,reason=reason)

    def project_owner(self,name):
        owners={m['owner'] for m in self.doc['members'].values() if m['owner'].split('.')[-1]==name}
        allowed={o for o in owners if '.' not in o or o.rsplit('.',1)[0]==self.package or o in self.imports or o.rsplit('.',1)[0]+'.*' in self.imports}
        return next(iter(allowed)) if len(allowed)==1 else None

    def expr(self,node,path=()):
        if node is None:return self.unknown('MISSING_EXPRESSION')
        kind=node.kind
        child=lambda field:self.expr(node.first(field),(*path,field))
        if kind=='RefExpr':
            name=token_value(node.first('identifier'))
            if name in self.locals:return self.value('local',self.values[self.locals[name]]['type'],[self.locals[name]],name=name)
            if name in getattr(self,'fields',{}):return self.value('field',self.values[self.fields[name]]['type'],[self.fields[name]],name=name)
            return self.unknown('NONLOCAL_OR_UNASSIGNED:'+name)
        if kind=='LitConstExpr':
            token=node.first('literal')
            if token is None:return self.unknown('UNSUPPORTED_LITERAL_FORM')
            text=token_value(token);tk=token.attributes.get('kind')
            ty='String' if tk=='STRING_LITERAL' else 'Int64' if tk=='INTEGER_LITERAL' else 'Bool' if tk=='BOOL_LITERAL' else None
            if not ty:return self.unknown('UNSUPPORTED_LITERAL:'+str(tk))
            return self.value('literal',ty,literal=text,literalKind=tk)
        if kind=='ArrayLiteral':
            items=[self.expr(n,(*path,i)) for i,n in enumerate(node.children_named('elements'))]
            et=self.values[items[0]]['type'] if items else 'Unknown'
            return self.value('array','Array<'+str(et)+'>',items)
        if kind in ('ParenExpr','TypeConvExpr'):
            base=child('expr');return self.value('conversion',spelling(node.first('targetType')) or self.values[base]['type'],[base])
        if kind=='MemberAccess':
            name=token_value(node.first('field'));base_node=node.first('baseExpr')
            if base_node and (base_node.kind=='ThisExpr' or (base_node.kind=='RefExpr' and token_value(base_node.first('identifier'))=='this')) and name in getattr(self,'fields',{}):
                return self.value('field',self.values[self.fields[name]]['type'],[self.fields[name]],name=name,scope='this')
            base=child('baseExpr');ty=self.values[base]['type'] or ''
            if type_name(ty) in ('ArrayList','Array') and name=='size':return self.value('count','Int64',[base])
            return self.unknown('MEMBER_ACCESS_UNRESOLVED:'+name,[base])
        if kind=='SubscriptExpr':
            base=child('baseExpr');indices=[self.expr(n,(*path,'index',i)) for i,n in enumerate(node.children_named('indexList'))]
            ty=self.values[base]['type'] or ''
            if type_name(ty) in ('ArrayList','Array') and len(indices)==1:
                return self.value('index',element_type(ty),[base,*indices],indexValue=self.values[indices[0]].get('literal'))
            return self.unknown('INDEX_RECEIVER_UNPROVED',[base,*indices])
        if kind=='IsExpr':
            base=child('expr');return self.value('typeTest','Bool',[base],targetType=syntax_type(node.first('shiftType')))
        if kind=='AsExpr':
            base=child('expr');self.gaps.append('CHECKED_CAST_MAY_FAIL')
            return self.value('checkedCast','Option<'+syntax_type(node.first('shiftType'))+'>',[base])
        if kind in ('BinaryExpr','BinaryOperation'):
            args=[self.expr(c,(*path,i)) for i,c in enumerate(node.children) if c.kind!='Token']
            return self.value('binary','Bool',args,operator=spelling(node.first('operator')))
        if kind=='CallExpr':
            callee=node.first('callFunc');name=token_value(callee.first('identifier') or callee.first('field')) if callee else ''
            arguments=node.children_named('arguments')
            args=[self.expr(a.first('expr'),(*path,'arg',i)) for i,a in enumerate(arguments)]
            if any(a.first('identifier') for a in arguments):return self.unknown('NAMED_ARGUMENTS_UNSUPPORTED',args)
            syntax=syntax_type(callee);receiver=None;owner=None;constructor=False
            if callee and callee.kind=='RefExpr':
                if (name=='Array' or (name=='ArrayList' and ('std.collection.*' in self.imports or 'std.collection.ArrayList' in self.imports))):
                    ty=name+'<'+(element_type(syntax) or 'Unknown')+'>'
                    if args and self.values[args[0]]['op']=='array' and element_type(ty)=='Unknown':ty='ArrayList<'+str(element_type(self.values[args[0]]['type']))+'>'
                    return self.value('collection' if name=='ArrayList' else 'array',ty,args)
                owner=self.project_owner(name);constructor=True
            elif callee and callee.kind=='MemberAccess':
                n=callee.first('baseExpr');simple=token_value(n.first('identifier')) if n and n.kind=='RefExpr' else None
                owner=self.project_owner(simple) if simple and simple not in self.locals else None
                if not owner:
                    receiver=self.expr(n,(*path,'receiver'));ty=self.values[receiver]['type'] or ''
                    if type_name(ty) in ('ArrayList','Array') and name in ('get','isEmpty','toArray','toString'):
                        out='Option<'+str(element_type(ty))+'>' if name=='get' else 'Bool' if name=='isEmpty' else 'Array<'+str(element_type(ty))+'>' if name=='toArray' else 'String'
                        return self.value(name,out,[receiver,*args])
                    if type_name(ty)=='Option' and name=='getOrThrow':
                        self.gaps.append('OPTION_UNWRAP_MAY_THROW')
                        return self.value('unwrap',element_type(ty),[receiver],gap='OPTION_UNWRAP_MAY_THROW')
                    owner=self.project_owner(type_name(ty))
            candidates=[m for m in self.doc['members'].values() if owner and m['owner']==owner
                        and m['name']==('init' if constructor else name) and len(m.get('parameters',[]))==len(args)
                        and m['kind'] in ('FuncDecl','PrimaryCtorDecl')]
            if len(candidates)>1 or (candidates and self.envelope.get('nativeProfile',1)>=3):
                def compatible(actual,formal):
                    if not actual:return True
                    if type_name(actual)==type_name(formal):
                        farg=element_type(formal)
                        return farg in (None,'T','V','E') or element_type(actual)==farg
                    classes=[m for m in self.doc['members'].values() if m['kind'] in ('ClassDecl','InterfaceDecl') and m['name']==type_name(actual)]
                    from cj_context.decoder import decode_dump
                    return any(type_name(formal) in [syntax_type(s) .split('<')[0] for s in decode_dump(m['ast']).children[0].children_named('superTypes')] for m in classes)
                candidates=[m for m in candidates if all(not self.values[a]['type'] or type_name(p['type']) in ('T','V','E')
                    or compatible(self.values[a]['type'],p['type']) for p,a in zip(m['parameters'],args))]
            if constructor and not candidates and owner:
                classes=[m for m in self.doc['members'].values() if (m['owner']+'.'+m['name']).strip('.')==owner and m['kind']=='ClassDecl']
                if len(classes)==1 and not args:
                    event=dict(id='C'+str(len(self.calls)),member=classes[0]['id'],owner=owner,name=name,receiver=None,arguments=[],constructor=True,nodePath=list(path),location=dict(statement=self.current['ordinal'],span=self.current['span']),binding='IMPLICIT_CONSTRUCTOR_SYNTAX')
                    self.calls.append(event);return self.value('construct',owner,member=classes[0]['id'],call=event['id'])
            if len(candidates)!=1:return self.unknown('CALL_CANDIDATE_UNRESOLVED:'+str(owner)+'.'+name,[*([receiver] if receiver else []),*args])
            member=candidates[0];ty=owner if constructor else member['returnType']
            if constructor and self.envelope.get('nativeProfile') and element_type(syntax):ty=owner+'<'+element_type(syntax)+'>'
            if 'T' in ty:
                inferred={element_type(self.values[a]['type'] or '') for a in ([receiver] if receiver else args)}-{None,'Unknown'}
                element=next(iter(inferred)) if len(inferred)==1 else None
                if element:ty=ty.replace('<T>','<'+element+'>')
            event=dict(id='C'+str(len(self.calls)),member=member['id'],owner=owner,name=name,
                       receiver=receiver,arguments=args,constructor=constructor,nodePath=list(path),
                       location=dict(statement=self.current['ordinal'],span=self.current['span']),binding='SYNTAX_TYPE_CANDIDATE')
            self.calls.append(event)
            if self.envelope.get('nativeProfile'):
                event.update(argumentTypes=[self.values[a]['type'] for a in args],parameterTypes=[p['type'] for p in member['parameters']],resolution='UNIQUE_VISIBLE_TYPE_CANDIDATE_NOT_COMPILER_PROOF')
            return self.value('construct' if constructor else 'call',ty,[*([receiver] if receiver else []),*args],member=member['id'],call=event['id'])
        return self.unknown('UNSUPPORTED_AST:'+kind)

    def run(self):
        self.fields={};field_sources=[]
        for f in self.envelope.get('fields',[]):
            if f['owner']!=self.test['owner']:continue
            self.current=dict(ordinal=-1,span=f['span']);node=tree(f['ast']);name=token_value(node.first('identifier'))
            self.fields[name]=self.expr(node.first('expr'));field_sources.append(dict(name=name,span=f['span'],value=self.fields[name]))
        macro_import=('std.unittest.testmacro.*' in self.imports or 'std.unittest.testmacro.Assert' in self.imports)
        for record in self.test['nodes']:
            self.current=record;node=tree(record['ast'])
            if record['kind']=='MACRO:Assert' and macro_import:
                args=[self.expr(n.first('expr'),('assertion',len(self.assertions),i)) for i,n in enumerate(node.children_named('arguments'))]
                self.assertions.append(dict(id='A'+str(len(self.assertions)),arguments=args,location=dict(statement=record['ordinal'],span=record['span']),macro='std.unittest.testmacro.Assert',binding='IMPORTED_MACRO_SYNTAX'))
            elif node.kind=='VarDecl':
                name=token_value(node.first('identifier'))
                if name in self.assignments:self.locals[name]=self.unknown('REASSIGNED_LOCAL:'+name)
                else:self.locals[name]=self.expr(node.first('expr'))
                self.assignments[name]=1
            elif node.kind=='AssignExpr' and node.first('leftExpr') and node.first('leftExpr').kind=='RefExpr':
                name=token_value(node.first('leftExpr').first('identifier'));self.locals[name]=self.unknown('REASSIGNED_LOCAL:'+name)
            else:
                self.gaps.append('UNSUPPORTED_STATEMENT:'+node.kind)
                self.locals={k:self.unknown('CONTROL_OR_EFFECT_BOUNDARY:'+k) for k in self.locals}
                self.fields={k:self.unknown('FIELD_EFFECT_BOUNDARY:'+k) for k in self.fields}
        result=dict(values=self.values,calls=self.calls,assertions=self.assertions,gaps=sorted(set(self.gaps)))
        if field_sources:result['fieldSources']=field_sources
        return result


def closure(values,root):
    result=[];seen=set()
    def visit(vid):
        if vid in seen:return
        seen.add(vid);node=values[vid]
        for child in node['inputs']:visit(child)
        result.append(node)
    visit(root);return result
