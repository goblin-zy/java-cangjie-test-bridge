"""Short control/operator codec; bound identities stay mapped. Unknown forms fall back."""
import json


def expr(n):
    if n is None:return 'this'
    op=n['op'];t=n.get('binding',{}).get('target',{})
    if op=='ThisExpr':return 'this'
    if 'literalKind' in n:
        text=json.dumps(n['literalValue'],ensure_ascii=False) if n['representation']=='DECODED_VALUE' else str(n['literalValue'])
        return 'CHAR('+text+')' if n['literalKind'] in {'CHAR','CHARACTER'} else text
    if op in {'NameExpr','FieldAccessExpr'}:
        if t.get('kind')=='FIELD':return expr(n.get('receiver'))+'.'+t['name']
        return t.get('name',n.get('name','?'))
    if op in {'MethodCallExpr','ObjectCreationExpr'}:
        args=','.join(expr(a) for a in n['arguments'])
        return 'new '+t['owner'].rsplit('.',1)[-1]+'('+args+')' if op=='ObjectCreationExpr' else expr(n['receiver'])+'.'+t['name']+'('+args+')'
    if op in {'BinaryExpr','AssignExpr'}:return '('+expr(n['left'])+n['operator']+expr(n['right'])+')'
    if op=='CastExpr':return '('+str(n['typeSyntax'])+')('+expr(n['value'])+')'
    if op in {'UnaryExpr','EnclosedExpr'}:return (str(n.get('operator')) if n.get('operator') else '')+'('+expr(n['value'])+')'
    raise ValueError('DELTA_BODY_FALLBACK_REQUIRED: '+op)


def statements(n):
    op=n['op']
    if op=='BlockStmt':return ''.join(statements(v) for v in n['statements'])
    if op=='IfStmt':return 'if('+expr(n['condition'])+'){'+statements(n['then'])+'}'+('else{'+statements(n['otherwise'])+'}' if n['otherwise'] else '')
    if op in {'ReturnStmt','ThrowStmt'}:return ('return ' if op=='ReturnStmt' else 'throw ')+expr(n['value'])+';'
    if op=='ExpressionStmt':
        e=n['value']
        if e['op']=='VariableDeclarationExpr':return ''.join(str(d['name'])+'='+expr(d['initializer'])+';' for d in e['declarations'])
        return expr(e)+';'
    raise ValueError('DELTA_STATEMENT_FALLBACK_REQUIRED: '+op)


def encode(summary):
    if summary['status']!='BOUNDED_STRUCTURAL_RELATIONS' or summary['unresolved']:return None
    try:return statements(summary['body'])
    except (ValueError,KeyError):return None
