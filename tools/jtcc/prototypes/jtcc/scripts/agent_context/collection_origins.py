"""Finite trusted JDK factory descriptions; no Java execution or list operations."""
FACTORIES={
 'java.util.Arrays#asList([Ljava/lang/Object;)Ljava/util/List;':('ARRAYS_AS_LIST','FIXED_SIZE_ARRAY_VIEW'),
 'java.util.Collections#emptyList()Ljava/util/List;':('COLLECTIONS_EMPTY_LIST','IMMUTABLE_EMPTY'),
 'java.util.ArrayList#<init>()V':('ARRAYLIST_EMPTY_CONSTRUCTOR','MUTABLE'),
}


def factory_rule(query,expr):
    if expr['kind']=='ObjectCreationExpr' and expr.get('anonymousBody'):return None
    target=query.platform_target(expr['exprId'])
    if not target:return None
    pair=FACTORIES.get(target.get('elementKey'))
    if not pair:return None
    args=[query.expression_by_node(n) for n in expr['links']['argumentIds']]
    known=not args
    if pair[0]=='ARRAYS_AS_LIST':
        known=all(a and 'literalKind' in a for a in args) and not (len(args)==1 and args[0].get('literalKind')=='NULL')
    return {'ruleId':'jdk-collection-origins-v1:'+target['elementKey'],'construction':pair[0],
            'mutability':pair[1],'elementsKnown':known,'shapeStatus':'LITERAL_VARARGS_OR_EMPTY' if known else 'UNSUPPORTED_VARARGS_SHAPE',
            'platformEvidence':target['origin']}
