"""Finite P0 JUnit rules keyed by verified artifact, owner and JVM signature."""
OWNERS={'junit.framework.TestCase','junit.framework.Assert','org.junit.Assert'}
PRIMITIVES={'boolean':'Z','byte':'B','char':'C','short':'S','int':'I','long':'J'}
DESCRIPTORS={**PRIMITIVES,'java.lang.Object':'Ljava/lang/Object;','java.lang.String':'Ljava/lang/String;'}


def match_rule(target,library):
    if library and library['coordinate']=='org.junit.jupiter:junit-jupiter-api' and target.get('owner')=='org.junit.jupiter.api.Assertions':return match_jupiter(target,library)
    if not library or target.get('owner') not in OWNERS or target.get('kind')!='METHOD' or target.get('returnType')!='void':return None
    params=target.get('erasedParameters');name=target.get('name');owner=target['owner']
    if not isinstance(params,list) or any(p not in DESCRIPTORS for p in params):return None
    descriptor='('+''.join(DESCRIPTORS[p] for p in params)+')V'
    if target.get('elementKey')!=owner+'#'+name+descriptor:return None
    if target.get('declaredSignature')!=owner+'.'+name+'('+','.join(params)+')':return None
    message=None;offset=0;args=params
    if name in {'assertNull','assertNotNull','assertSame','assertNotSame','assertTrue','assertFalse','assertEquals'}:
        base=1 if name in {'assertNull','assertNotNull','assertTrue','assertFalse'} else 2
        if len(params)==base+1 and params[0]=='java.lang.String':message=0;offset=1;args=params[1:]
        elif len(params)!=base:return None
    else:return None
    roles={};comparison={}
    if name in {'assertNull','assertNotNull'} and args==['java.lang.Object']:
        roles={'actual':offset};comparison={'kind':'IS_NULL' if name=='assertNull' else 'NOT_NULL'}
    elif name in {'assertTrue','assertFalse'} and args==['boolean']:
        roles={'actual':offset};comparison={'kind':'BOOLEAN_EQUALS','expectedBoolean':name=='assertTrue'}
    elif name in {'assertSame','assertNotSame'} and args==['java.lang.Object','java.lang.Object']:
        roles={'expected':offset,'actual':offset+1};comparison={'kind':'REFERENCE_SAME' if name=='assertSame' else 'REFERENCE_DIFFERENT'}
    elif name=='assertEquals' and len(args)==2 and args[0]==args[1]:
        roles={'expected':offset,'actual':offset+1}
        if args[0] in PRIMITIVES:comparison={'kind':'PRIMITIVE_EQUALS','valueType':args[0]}
        elif args[0] in {'java.lang.Object','java.lang.String'}:comparison={'kind':'OBJECT_EQUALS','direction':'EXPECTED_TO_ACTUAL','expectedNullPolicy':'ACTUAL_MUST_BE_NULL','nonNullPolicy':'EXPECTED_EQUALS_ACTUAL'}
        else:return None
    else:return None
    if message is not None:roles['message']=message
    return {'ruleId':'junit-p0-v1:'+library['version']+':'+owner+'#'+name+descriptor,
            'ruleVersion':'junit-p0-v1','parameterRoles':roles,'comparison':comparison,'descriptor':descriptor}


def match_jupiter(target,library):
    if target.get('kind')!='METHOD' or target.get('returnType')!='void':return None
    params=target.get('erasedParameters',[]);name=target.get('name');message=bool(params and params[-1]=='java.lang.String')
    args=params[:-1] if message else params;roles={};c=None
    if name in {'assertNull','assertNotNull'} and args==['java.lang.Object']:roles={'actual':0};c={'kind':'IS_NULL' if name=='assertNull' else 'NOT_NULL'}
    elif name in {'assertTrue','assertFalse'} and args==['boolean']:roles={'actual':0};c={'kind':'BOOLEAN_EQUALS','expectedBoolean':name=='assertTrue'}
    elif name in {'assertSame','assertNotSame'} and args==['java.lang.Object','java.lang.Object']:roles={'expected':0,'actual':1};c={'kind':'REFERENCE_SAME' if name=='assertSame' else 'REFERENCE_DIFFERENT'}
    elif name=='assertEquals' and len(args)==2 and args[0]==args[1]:
        roles={'expected':0,'actual':1}
        if args[0] in PRIMITIVES:c={'kind':'PRIMITIVE_EQUALS','valueType':args[0]}
        elif args[0]=='java.lang.Object':c={'kind':'OBJECT_EQUALS','direction':'EXPECTED_TO_ACTUAL','expectedNullPolicy':'ACTUAL_MUST_BE_NULL','nonNullPolicy':'EXPECTED_EQUALS_ACTUAL'}
    if c is None or any(p not in DESCRIPTORS for p in params):return None
    descriptor='('+''.join(DESCRIPTORS[p] for p in params)+')V'
    if target.get('elementKey')!='org.junit.jupiter.api.Assertions#'+name+descriptor or target.get('declaredSignature')!='org.junit.jupiter.api.Assertions.'+name+'('+','.join(params)+')':return None
    if message:roles['message']=len(params)-1
    return {'ruleId':'jupiter-basic-v1:'+library['version']+':'+target['elementKey'],'ruleVersion':'jupiter-basic-v1','parameterRoles':roles,'comparison':c,'descriptor':descriptor}
