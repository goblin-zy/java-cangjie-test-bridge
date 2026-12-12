"""Deterministic marginal-gain selection measuring the actual serialized packet."""
import jtcc as core
from semantic_index import encoded


def select(mandatory,candidates,budget):
    prefix='# FCF V0.3\n'+encoded(mandatory)
    required=core.tokens(prefix);selected={}
    def render(items):
        return prefix+('' if not items else '\nOPTIONAL\n'+encoded([items[k]['value'] for k in sorted(items)]))
    if required<=budget:
        while True:
            cost=core.tokens(render(selected));feasible=[]
            for candidate in candidates:
                key=candidate['symbolId'];previous=selected.get(key)
                gain=candidate['gain']-(previous['gain'] if previous else 0)
                if gain<=0:continue
                replacement={**selected,key:candidate};new_cost=core.tokens(render(replacement))
                if new_cost<=budget:feasible.append((gain/max(1,new_cost-cost),key,candidate['value']['level'],candidate))
            if not feasible:break
            _,key,_,choice=sorted(feasible,key=lambda x:(-x[0],x[1],x[2]))[0]
            selected[key]=choice
    packet=render(selected)
    omissions=[{'symbolId':key,'reason':'OPTIONAL_BUDGET','levelsConsidered':sorted({x['value']['level'] for x in candidates if x['symbolId']==key})} for key in sorted({x['symbolId'] for x in candidates}-set(selected))]
    return packet,required,omissions
