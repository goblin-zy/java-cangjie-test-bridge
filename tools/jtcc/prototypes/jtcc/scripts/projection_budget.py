"""Actual marginal-token budgeting. Mandatory semantics are never discarded."""
import copy
import jtcc as core
from projection_render import compact,render_projection


def measure_projection_tokens(model):return {'markdown':core.tokens(render_projection(model)),'json':core.tokens(compact(model)+'\n')}


def select_optional_facts(model,candidates,budget):
    if budget<0:raise ValueError('NEGATIVE_PROJECTION_BUDGET')
    current=copy.deepcopy(model);current['optionalFacts']={};mandatory=measure_projection_tokens(current);selected=[]
    remaining={row['id']:row for row in candidates}
    if mandatory['markdown']<=budget:
        while remaining:
            current_cost=measure_projection_tokens(current)['markdown'];feasible=[]
            for identifier,candidate in sorted(remaining.items()):
                probe={**current,'optionalFacts':{**current['optionalFacts'],identifier:candidate['value']}}
                cost=measure_projection_tokens(probe)['markdown']
                if cost<=budget:feasible.append((candidate['gain']/max(1,cost-current_cost),identifier,probe))
            if not feasible:break
            _,identifier,current=sorted(feasible,key=lambda r:(-r[0],r[1]))[0];selected.append(identifier);remaining.pop(identifier)
    measurements=measure_projection_tokens(current)
    report={'budget':budget,'mandatoryTokens':mandatory,'actualTokens':measurements,'tokenizer':'cl100k_base','tokenizerVersion':'0.12.0',
            'status':'MANDATORY_OVER_BUDGET' if mandatory['markdown']>budget else 'OPTIONAL_OMITTED' if remaining else 'WITHIN_BUDGET',
            'selectedOptional':sorted(selected),'omittedOptional':[{'factId':identifier,'reason':'OPTIONAL_BUDGET'} for identifier in sorted(remaining)],
            'measurementScope':'This Markdown text only; shared file/source/evidence costs reported separately; no Agent/API measurement'}
    return current,report


def build_budget_report(model,budget):return select_optional_facts(model,[],budget)[1]
