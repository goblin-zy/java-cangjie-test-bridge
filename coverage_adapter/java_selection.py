"""Two conservative promotions from static assertion facts and verified method hits."""
import re
from .java_source import source


def promotions(data, declarations, hits):
    values=data['values'];selected={}
    def value(key,seen=()):
        if key in seen:return {}
        row=values.get(key,{})
        if row.get('kind')=='LOCAL_VERSION':return value(row.get('definitionValueId'),(*seen,key))
        return row
    def literal_type(syntax):
        # Resolve Java import scopes; a globally unique short name is insufficient.
        text=data['source'].decode('utf-8')
        scope=[]
        package=re.search(r'\bpackage\s+([\w.]+)\s*;',text)
        if package:scope.append(package[1]+'.'+syntax)
        scope+=['java.lang.'+syntax,syntax]
        for name in re.findall(r'\bimport\s+(?!static\b)([\w.*]+)\s*;',text):
            if name.endswith('.*'):scope.append(name[:-1]+syntax)
            elif name.rsplit('.',1)[-1]==syntax:scope.append(name)
        owners={k.split('#')[0] for k in declarations}
        found=owners.intersection(scope)
        return next(iter(found)) if len(found)==1 else None
    for assertion in data['assertions']:
        if assertion.get('kind')!='OBJECT_EQUALS':continue
        expected=value(assertion.get('expectedValueId'))
        if expected.get('kind')=='CLASS_LITERAL' and assertion.get('observation')=='EXACT_RUNTIME_CLASS':
            actual=value(assertion.get('actualValueId'))
            if actual.get('bindingStatus')!='TRUSTED' or actual.get('target',{}).get('elementKey')!='java.lang.Object#getClass()Ljava/lang/Class;':continue
            owner=literal_type(expected.get('typeSyntax',''))
            candidates=[k for k in hits if k in declarations and k.startswith(str(owner)+'#<init>(')]
            if len(candidates)==1:
                selected[candidates[0]]=dict(rule='EXACT_RUNTIME_CLASS',assertion=assertion['assertionId'],reason='Static class literal and getClass observation identify this type; its unique observed constructor supplies concrete construction semantics. No per-assertion runtime attribution.')
        elif expected.get('kind')=='CONSTRUCTOR_RESULT' and expected.get('bindingStatus')=='TRUSTED':
            owner=expected.get('target',{}).get('binaryOwner')
            key=str(owner)+'#equals(Ljava/lang/Object;)Z'
            if key in hits and key in declarations and declarations[key]['overridesEquals']:
                selected[key]=dict(rule='OBJECT_EQUALS',assertion=assertion['assertionId'],reason='Static object equality compares an expected object of this compiler-bound type; the run observed its actual equals(Object) override. Preserve its value comparison semantics; no per-assertion runtime attribution.')
    return selected


def choose(data,project,declarations,hits,primary,run):
    promoted=promotions(data,declarations,hits)
    mapped={};unmapped=[];extra=[]
    for key,hit in hits.items():
        row=declarations.get(key)
        if row is None:
            unmapped.append(key);continue
        if row['file']!=hit['file']:raise ValueError('METHOD_SOURCE_IDENTITY_CONFLICT')
        raw=source(project,row)
        retained=raw.replace('\r\n','\n') in primary.replace('\r\n','\n')
        reason=promoted.get(key)
        decision='PRIMARY' if retained or reason else 'LOOKUP'
        mapped[key]=dict(row,decision=decision,reason=reason['reason'] if reason else 'Already retained static dependency.' if retained else 'Run observation without a sufficient static assertion relation; available on demand.',
                        staticRetained=retained,dynamicPromoted=bool(reason and not retained),staticBasis=reason,
                        evidence=dict(runId=run['runId'],member=key))
        if reason and not retained:
            if len(raw.encode())>12000:
                mapped[key].update(decision='LOOKUP',dynamicPromoted=False,reason=reason['reason']+' Large declaration deferred; query this exact member.')
            else:extra.append('\n### '+key+'\n'+reason['reason']+'\n```java\n'+raw+'\n```\n')
    return dict(task=data['fragment']['fragmentId'],snapshot=data['index']['snapshot'],mapped=mapped,unmapped=sorted(unmapped),
                unmappedReasons={k:'No unique explicit source declaration with this binary owner and erased descriptor; implicit constructor, initializer or generated member remains unresolved.' for k in unmapped}),''.join(extra)
