"""One lossless reading model, deterministic JSON and Markdown presentations."""
import json


def compact(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))


def reading_value(identifier,store,environment_id=None):
    if identifier in store.targets:
        target=store.targets[identifier];raw=target['value']
        keys=['elementKey','kind','declaredSignature','parameters','erasedParameters','type','implicit','modifiers']
        value={k:raw[k] for k in keys if k in raw and raw[k] not in ([],{})};origin=raw.get('origin',{})
        value['originKind']=origin.get('kind')
        if origin.get('declaration'):value['declaration']={k:origin['declaration'].get(k) for k in ['file','start','end']}
        value['environmentId']='$file' if target['environmentId']==environment_id else target['environmentId']
        return {'kind':'TARGET','value':value}
    fact=store.facts[identifier];raw=fact['value'];kind=fact['kind']
    if kind=='SYMBOL':
        keys=['kind','role','declaredSignature','resolvedSignature','declarationSource','span','annotations','modifiers','parameters','return_type','field_type','type_parameters','extends_types','implements','throws','type_kind']
        value={k:raw[k] for k in keys if k in raw and raw[k] not in (None,[],{})}
        if value.get('resolvedSignature')==str(value.get('declaredSignature','')).replace('#','.'):
            value.pop('resolvedSignature');value['resolvedSignatureFromDeclared']=True
    elif kind=='TYPE':
        data=raw.get('data',{});value={'kind':raw['kind'],'status':raw['status']}
        value.update({k:data[k] for k in ['role','typeRepresentation','semanticPath','targetId','diagnosticIds'] if k in data and data[k] not in (None,[],{})})
        value['span']={k:data.get('location',{}).get(k) for k in ['start','end']}
    elif kind=='FILE':
        value={k:v for k,v in raw.items() if k not in {'fileId','source'} and v not in (None,[],{})}
    elif kind=='REFERENCE':
        value={k:v for k,v in raw.items() if k not in {'id','byteSpan','bindingProof','evidenceIds','sourceAnchor'} and v not in (None,[],{})}
        if raw.get('bindingProof'):
            value['comparison']={k:v for k,v in raw['bindingProof'].items() if k in {'reason','matchStatus','comparison','diagnostics'} and v not in (None,[],{})}
    else:value=raw
    return {'kind':kind,'value':value}


def render_projection(model):
    title='文件阅读投影' if model['kind']=='FILE' else '片段阅读投影'
    lines=['# '+title,'','文件：'+model['file'],'','范围：完整文件结构' if model['kind']=='FILE' else '范围：'+compact(model['span']),
           '', '来源：'+str(model['source']),'','环境：'+str(model.get('environmentId')),'', '静态质量：'+model['status'],'']
    if model.get('sharedFile'):lines.extend(['必读共享文件投影：'+model['sharedFile'],'','共享事实：'+compact(model['sharedFactIds']),''])
    lines.extend(['以下为必读的规范化事实；所有调用点、契约和未知项按身份保留。完整原始证据另行归档，不会自动计为已读取。',''])
    identifiers=set(model['facts'])|set(model.get('optionalFacts',{}))
    def alias(identifier):
        stem,_,tail=identifier.rpartition(':');prefix=(stem+':') if stem else '';tail=tail if stem else identifier
        length=min(6,len(tail))
        while length<len(tail) and sum(key.startswith(prefix+tail[:length]) for key in identifiers)>1:length+=1
        return prefix+tail[:length]
    lines.extend(['事实标题使用当前投影内无歧义的短 ID；完整 ID 和原始来源在同名 JSON 及事实索引中。',''])
    for identifier,value in sorted(model['facts'].items()):lines.extend(['## '+alias(identifier),'','```json',compact(value),'```',''])
    if model.get('optionalFacts'):
        lines.extend(['## 可选补充',''])
        for identifier,value in sorted(model['optionalFacts'].items()):lines.extend(['### '+alias(identifier),'','```json',compact(value),'```',''])
    lines.extend(['## 静态分析边界','',compact(model.get('boundaries',[])),'','缺失依赖：'+compact(model.get('missingDependencies',[])),
                  '', '本文件不证明运行时效果、目标映射或译文正确性。',''])
    return '\n'.join(lines)
