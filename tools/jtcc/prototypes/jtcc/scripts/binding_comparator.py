"""Keep solver/compiler observations independent. Only comparable identities can agree."""
import re

TRUSTED={'AGREED','COMPILER_RESOLVED','COMPILER_CONFIRMED_LOCAL','COMPILER_CONFIRMED_ROLE','LANGUAGE_MEMBER_ADAPTED'}


def normalize_type(value):
    value=value.replace('...','[]').replace('$','.')
    while '<' in value:
        replaced=re.sub(r'<[^<>]*>','',value)
        if replaced==value:break
        value=replaced
    return re.sub(r'\s+','',value)


def split_parameters(signature):
    if '(' not in signature:return None
    inner=signature[signature.index('(')+1:signature.rfind(')')];depth=0;items=[];start=0
    for i,c in enumerate(inner):
        depth+=c=='<';depth-=c=='>'
        if c==',' and depth==0:items.append(inner[start:i]);start=i+1
    if inner:items.append(inner[start:])
    return [normalize_type(x) for x in items]


def compare_target(parser,compiler):
    target=compiler.get('target') or {};signature=parser.get('target_signature');owner=parser.get('target_owner')
    if not signature or not owner:return 'INCOMPARABLE'
    if 'Anonymous-' in owner:return 'INCOMPARABLE'
    if normalize_type(owner)!=normalize_type(target.get('owner','')):return 'CONFLICT'
    if target.get('kind') in {'FIELD','ENUM_CONSTANT'}:
        return 'SAME' if signature.rsplit('.',1)[-1]==target['name'] else 'CONFLICT'
    if target.get('kind') in {'METHOD','CONSTRUCTOR'}:
        head=signature.split('(',1)[0];name=head.rsplit('.',1)[-1]
        if target['kind']=='CONSTRUCTOR':name='<init>'
        if name!=target['name']:return 'CONFLICT'
        parameters=split_parameters(signature)
        alternatives=[[normalize_type(x) for x in target.get(key,[])] for key in ['parameters','erasedParameters']]
        if parameters in alternatives:return 'SAME'
        # A type-variable spelling can differ across the two type systems.
        # Preserve the discrepancy instead of erasing arbitrary type names.
        if any(re.fullmatch(r'[A-Z][A-Z0-9_]*',p or '') for p in (parameters or [])+sum(alternatives,[])):return 'INCOMPARABLE'
        return 'CONFLICT'
    return 'INCOMPARABLE'


def compare_bindings(parser_row,parser,match,compiler_diagnostics,environment):
    base={'parserResolution':parser_row['resolution'],'parserEvidence':parser_row['evidence'],'matchStatus':match['status'],'matchRule':match['rule']}
    if match['status']!='MATCHED':return {**base,'status':'MATCH_UNKNOWN','reason':'ALIGNMENT_'+match['status'],'trusted':False}
    compiler=match['candidates'][0];target=compiler.get('target') or {};role=compiler['role']
    base.update(compilerStatus=compiler['status'],role=role,elementKey=target.get('elementKey'),compilerTarget=target,inferredType=compiler.get('inferredType'))
    if compiler['status']!='COMPILER_BOUND':
        related=[d for d in compiler_diagnostics if d['id'] in compiler.get('diagnosticIds',[])]
        platform=any(d['code'].startswith(('compiler.err.cant.resolve','compiler.err.doesnt.exist')) for d in related) and (parser.get('target_owner','').startswith(('java.','javax.')) or str(compiler.get('sourceText','')).startswith(('java.','javax.')))
        return {**base,'status':'PLATFORM_REJECTED' if platform else 'SOLVER_ONLY' if parser_row['evidence'] in {'RESOLVED','MAY'} else 'UNRESOLVED','reason':'COMPILER_'+compiler['status'],'trusted':False,'diagnostics':related}
    if environment.get('artifactVerification',{}).get('status')!='VERIFIED':return {**base,'status':'ENV_INCOMPLETE','reason':'ARTIFACT_VERIFICATION_FAILED','trusted':False}
    if role in {'TYPE_QUALIFIER','TYPE_REFERENCE','PACKAGE_QUALIFIER'} and parser_row['evidence']=='UNKNOWN':
        return {**base,'status':'COMPILER_CONFIRMED_ROLE','reason':'ROLE_MISMATCH_CONFIRMED','trusted':True}
    if parser_row['resolution']=='LOCAL_OR_PARAMETER':
        # This legacy status also includes array.length, without a target
        # identity. A compiler binding is useful, but agreement is unprovable.
        return {**base,'status':'COMPILER_CONFIRMED_LOCAL','reason':'SOLVER_HAS_NO_TARGET_IDENTITY','trusted':True}
    if parser_row['evidence']=='UNKNOWN':return {**base,'status':'COMPILER_RESOLVED','reason':'SYNTHETIC_MEMBER' if target.get('implicit') else 'SOLVER_LIMIT_CONFIRMED','trusted':True}
    if target.get('origin',{}).get('rule')=='JLS_10.7' and parser.get('target_owner')=='java.lang.Object' and parser.get('name')=='clone':
        return {**base,'status':'LANGUAGE_MEMBER_ADAPTED','reason':'ARRAY_CLONE_COMPILER_AND_LANGUAGE_RULE','comparison':'DECLARATION_DIFFERENCE_RETAINED','trusted':True}
    comparison=compare_target(parser,compiler)
    status='AGREED' if comparison=='SAME' else 'CONFLICT' if comparison=='CONFLICT' else 'COMPARISON_UNKNOWN'
    return {**base,'status':status,'reason':'TARGET_'+comparison,'trusted':status=='AGREED'}
