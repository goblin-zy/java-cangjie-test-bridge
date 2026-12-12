"""Occurrence-preserving lookup by original identity and source coordinates."""
from collections import defaultdict


class SemanticFactIndex:
    def __init__(self,facts,targets):
        self.facts=facts;self.targets=targets;self.by_file=defaultdict(list);self.by_owner=defaultdict(list);self.declarations=defaultdict(list)
        for identifier,fact in facts.items():
            self.by_file[fact['fileId']].append(identifier)
            if fact.get('owner'):self.by_owner[fact['owner']].append(identifier)
            if fact['kind']=='SYMBOL':self.declarations[fact['value']['file']].append(fact)

    def source_declaration(self,target):
        raw=target['value'];location=raw.get('origin',{}).get('declaration')
        if not location:return None
        kind={'METHOD':'method','CONSTRUCTOR':'constructor','FIELD':'field','ENUM_CONSTANT':'field','CLASS':'type','INTERFACE':'type','ENUM':'type','ANNOTATION_TYPE':'type','RECORD':'type'}.get(raw.get('kind'))
        if kind is None:return None
        start,end=location.get('start'),location.get('end')
        if not isinstance(start,int) or not isinstance(end,int):return None
        candidates=[]
        for symbol in self.declarations.get(location.get('file'),[]):
            value=symbol['value'];span=value.get('span',{})
            if value.get('kind')!=kind:continue
            if isinstance(span.get('start'),int) and start<=span['start']<end and (value.get('name')==raw.get('name') or value.get('kind')=='constructor' and raw.get('name')=='<init>'):
                candidates.append(symbol['id'])
        return candidates[0] if len(candidates)==1 else None
