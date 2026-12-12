"""Explicit reading closures; source and shared files are accounted for once."""
import jtcc as core


def plan(model):
    return {'schemaVersion':'jtcc-reading-plan-v1','file':model['path'],'sourceRequiredForTranslation':True,
        'optionalEvidence':['projection-map.json','parents/business/manifest.json'],
        'modes':{'skeleton':{'required':['skeleton.read.md','source.skeleton.java'],'sourceRequired':True},
                 'file':{'required':['agent-context.md','file.read.md','source.java'],'sourceRequired':True},
                 'fragments':{u['id']:{'required':['agent-context.md','fragments/'+u['id']+'/fragment.read.md','fragments/'+u['id']+'/source.java'],
                                     'sourceRequired':True,'otherFragmentsRequired':False} for u in model['partition']['units']}}}


def measure(reading,texts,soft_budget=1000):
    def stats(paths):
        if len(paths)!=len(set(paths)):raise ValueError('READ_PLAN_DUPLICATE_REQUIRED_FILE')
        sizes={p:core.tokens(texts[p]) for p in paths};md=sum(n for p,n in sizes.items() if p.endswith('.md'));source=sum(n for p,n in sizes.items() if p.endswith('.java'))
        return {'required':paths,'tokensByFile':sizes,'markdownTokens':md,'sourceTokens':source,'totalTokens':sum(sizes.values())}
    modes=reading['modes'];fragments={k:stats(v['required']) for k,v in modes['fragments'].items()}
    all_paths=list(dict.fromkeys(p for k,v in sorted(modes['fragments'].items()) for p in v['required']))
    file=stats(modes['file']['required'])
    return {'tokenizer':'cl100k_base','scope':'ACTUAL_UNIQUE_REQUIRED_CLOSURES; SOURCE_REPORTED_SEPARATELY',
        'skeleton':stats(modes['skeleton']['required']),'file':file,'fragments':fragments,'allFragmentsSharedOnce':stats(all_paths),
        'allFragmentsReloadingSharedEachTimeTokens':sum(r['totalTokens'] for r in fragments.values()),
        'repeatFragmentSharedCached':{k:{'incrementalRequired':[p for p in v['required'] if p!='agent-context.md'],
                                      'incrementalTokens':sum(n for p,n in v['tokensByFile'].items() if p!='agent-context.md')} for k,v in fragments.items()},
        'fileMarkdownSoftTarget':soft_budget,'softTargetStatus':'MET' if file['markdownTokens']<=soft_budget else 'EXCEEDED_WITH_REQUIRED_SEMANTICS_RETAINED',
        'sourcePlusMarkdownStatus':'MET' if file['totalTokens']<=soft_budget else 'EXCEEDED',
        'overBudgetReasons':[] if file['markdownTokens']<=soft_budget else ['All call occurrences, assertions, conditional summaries, source anchors and unknown effects retained; D7 optimizations deferred'],
        'agentApiUsageMeasured':False}
