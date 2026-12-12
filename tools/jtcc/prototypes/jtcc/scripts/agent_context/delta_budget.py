"""Measure all actual reading files, including required fallbacks and source."""
import jtcc as core


def make_plan(tasks,expanded):
    delta={key:{'required':[t['source']['path'],t['deltaPath'],*t['fallbackRequired']],'sourceRequired':True,'otherFragmentsRequired':False} for key,t in tasks.items()}
    def prefix(mode):return {**mode,'required':['expanded/'+p for p in mode['required']]}
    return {'schemaVersion':'jtcc-reading-plan-v2','defaultProfile':'DELTA_SOURCE_FIRST','skeleton':prefix(expanded['modes']['skeleton']),
        'delta':delta,'expanded':{'file':prefix(expanded['modes']['file']),'fragments':{k:prefix(v) for k,v in expanded['modes']['fragments'].items()}},
        'optionalEvidence':['coverage-map.json','expanded/projection-map.json','expanded/parents/business/manifest.json']}


def measure(plan,texts,soft_budget):
    def stats(paths):
        if len(paths)!=len(set(paths)):raise ValueError('DELTA_DUPLICATE_REQUIRED_PATH')
        tokens={p:core.tokens(texts[p]) for p in paths}
        return {'required':paths,'tokensByFile':tokens,'markdownTokens':sum(v for p,v in tokens.items() if p.endswith('.md')),
            'sourceTokens':sum(v for p,v in tokens.items() if p.endswith('.java')),'totalTokens':sum(tokens.values())}
    delta={k:stats(v['required']) for k,v in plan['delta'].items()};expanded={'file':stats(plan['expanded']['file']['required']),
        'fragments':{k:stats(v['required']) for k,v in plan['expanded']['fragments'].items()}}
    fragments=[v for k,v in sorted(delta.items()) if k!='file'];unique=list(dict.fromkeys(p for v in fragments for p in v['required']))
    expanded_paths=list(dict.fromkeys(p for k,v in sorted(plan['expanded']['fragments'].items()) for p in v['required']))
    return {'tokenizer':'cl100k_base','measurement':'ACTUAL_REQUIRED_TEXTS; NO_API_OR_AGENT_USAGE','skeleton':stats(plan['skeleton']['required']),
        'delta':delta,'expanded':expanded,'deltaAllFragmentsSharedOnce':stats(unique),'deltaFragmentsReloadEveryTimeTokens':sum(v['totalTokens'] for v in fragments),
        'expandedAllFragmentsSharedOnce':stats(expanded_paths),'expandedFragmentsReloadEveryTimeTokens':sum(v['totalTokens'] for v in expanded['fragments'].values()),
        'optionalLookupFiles':{p:core.tokens(texts[p]) for p in plan['optionalEvidence']},'fileMarkdownSoftTarget':soft_budget,
        'softTargetStatus':'MET' if delta['file']['markdownTokens']<=soft_budget else 'EXCEEDED_WITH_REQUIRED_SEMANTICS_RETAINED',
        'overBudgetReasons':[] if delta['file']['markdownTokens']<=soft_budget else ['Conditional business semantics, bindings, policies or required fallback retained'],
        'agentBenefitMeasured':False}
