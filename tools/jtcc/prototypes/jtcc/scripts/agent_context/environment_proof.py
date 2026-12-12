"""Bounded static evidence comparison; never proves runtime or classloader equivalence."""
import copy,json
import jtcc as core


def canonical(record):
    """Transport normalization shared by independent validators, not a proof rule."""
    result=copy.deepcopy(record);result.pop('id',None)
    def visit(value):
        if isinstance(value,dict):
            if value.get('kind')=='PLATFORM':
                for k in ['release','platformApiHash','uriPurpose']:value.pop(k,None)
            for item in value.values():visit(item)
        elif isinstance(value,list):
            for item in value:visit(item)
    visit(result);return json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def load_stream(path):
    rows=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    summaries=[r['payload'] for r in rows if r['entity']=='summary']
    if len(summaries)!=1:raise ValueError('ATTRIBUTION_SUMMARY_NOT_UNIQUE')
    return rows,summaries[0]


def inspect_comparison(view,directory):
    directory=__import__('pathlib').Path(directory);manifest=core.read(directory/'comparison-manifest.json')
    if manifest['sourceSnapshotId']!=view.manifest['snapshot'] or manifest['compilerEvidenceRevision']!=view.material.overlay['evidenceRevision'] or manifest['databaseSha256']!=view.databaseHash:raise ValueError('COMPARISON_PARENT_IDENTITY')
    result={}
    for name,entry in manifest['jobs'].items():
        from agent_context.expression_facts import hashfile
        for kind in ['job','stream']:
            if hashfile(core.safe(directory,entry[kind]))!=entry[kind+'Sha256']:raise ValueError('COMPARISON_INPUT_HASH')
        rows,summary=load_stream(directory/entry['stream'])
        result[name]={'environmentId':entry['environmentId'],'summary':summary,
            'references':sorted(set(canonical(r['payload']) for r in rows if r['entity']=='reference')),
            'types':sorted(set(canonical(r['payload']) for r in rows if r['entity']=='type_edge')),
            'unbound':sum(r['payload'].get('status')!='COMPILER_BOUND' for r in rows if r['entity'] in {'reference','type_edge'}),
            'referenceCount':sum(r['entity']=='reference' for r in rows),'typeCount':sum(r['entity']=='type_edge' for r in rows),
            'streamSha256':entry['streamSha256'],'jobSha256':entry['jobSha256']}
    original_refs=[];original_types=[]
    for path in manifest['watchedFiles']:
        file=next(f for f in view.files.values() if f['path']==path and f['environment_id']==result['main']['environmentId'])
        original_refs += [canonical(json.loads(r[0])) for r in view.db.execute('SELECT payload FROM compiler_observations WHERE file_id=?',(file['id'],))]
        original_types += [canonical(json.loads(r[0])) for r in view.db.execute('SELECT payload FROM type_edges WHERE file_id=?',(file['id'],))]
    return {'manifest':manifest,'main':result['main'],'test':result['test'],
        'originalAgreement':sorted(set(original_refs))==result['main']['references'] and sorted(set(original_types))==result['main']['types']}


def prove(view,match,caller_id,comparison):
    callee_id=match['declarationEnvironmentId'];caller=view.environments[caller_id];callee=view.environments.get(callee_id,{})
    rows=lambda env:[{'path':p,'sha256':view.manifest.get('dependencyHashes',{}).get(p)} for p in env.get('classpath',[])]
    proof={'rulesVersion':'source-application-proof-v1','sourceSnapshotId':view.manifest['snapshot'],
        'compilerEvidenceRevision':view.material.overlay['evidenceRevision'],'inputDatabaseSha256':view.databaseHash,
        'callerEnvironmentId':caller_id,'declarationEnvironmentId':callee_id,'declarationElementKey':match['declarationElementKey'],
        'sourceAnchor':match['sourceAnchor'],'callerOrderedArtifacts':rows(caller),'declarationOrderedArtifacts':rows(callee),
        'callerRoots':caller['sourceRoots'],'declarationRoots':callee.get('sourceRoots',[]),
        'callerPlatform':{k:caller.get(k) for k in ['moduleId','javaRelease','platformApiHash','toolchainJdk']},
        'declarationPlatform':{k:callee.get(k) for k in ['moduleId','javaRelease','platformApiHash','toolchainJdk']},
        'verdict':'UNPROVEN','reason':'DECLARATION_NOT_EXACT','permitsConditionalDeclarationReference':False,
        'permitsRuntimeEquivalence':False,'coverage':None,
        'unclosed':['DYNAMIC_DISPATCH','CLASS_INITIALIZATION','IMPLICIT_CONVERSIONS_NOT_SEPARATELY_EMITTED','EXCEPTIONS_AND_GLOBAL_EFFECTS','RUNTIME_CLASSLOADING'],
        'applicationStatus':'NOT_ATTACHED_R03_1_CHECKPOINT'}
    if match['status']=='EXACT':
        if proof['callerPlatform']!=proof['declarationPlatform']:proof['reason']='ENV_PLATFORM_OR_MODULE_CONFLICT'
        elif caller_id==callee_id:
            proof.update(verdict='SAME_ENV',reason='SAME_FROZEN_ENVIRONMENT',permitsConditionalDeclarationReference=True)
        elif caller['sourceSet']!='test' or callee.get('sourceSet')!='main':proof['reason']='CROSS_SOURCESET_DIRECTION_UNSUPPORTED'
        elif comparison['main']['environmentId']!=callee_id or comparison['test']['environmentId']!=caller_id or match['sourceAnchor']['path'] not in comparison['manifest']['watchedFiles']:proof['reason']='COMPARISON_SCOPE_MISSING'
        else:
            a,b=comparison['main'],comparison['test']
            proof['coverage']={'watchedFiles':comparison['manifest']['watchedFiles'],'originalMainAgreement':comparison['originalAgreement'],
                'mainReferenceCount':a['referenceCount'],'callerReferenceCount':b['referenceCount'],'mainTypeCount':a['typeCount'],'callerTypeCount':b['typeCount'],
                'mainStreamSha256':a['streamSha256'],'callerStreamSha256':b['streamSha256'],
                'mainJobSha256':a['jobSha256'],'callerJobSha256':b['jobSha256'],
                'scope':'ALL_CAPTURED_REFERENCE_AND_TYPE_TARGETS_FOR_WHOLE_DECLARATION_FILE; NOT_CONVERSION_OR_RUNTIME_EQUIVALENCE'}
            if not comparison['originalAgreement']:proof['reason']='ORIGINAL_DECLARATION_BINDING_CONFLICT'
            elif any(s['summary']['status']!='ATTRIBUTED' or s['summary']['errors'] or s['unbound'] for s in [a,b]):proof['reason']='ENV_ATTRIBUTION_INCOMPLETE'
            elif a['references']!=b['references'] or a['types']!=b['types']:proof['reason']='ENV_BINDING_CONFLICT'
            else:proof.update(verdict='PROVEN_BOUNDED_COMPATIBILITY',reason='ISOLATED_REATTRIBUTION_ALL_CAPTURED_TARGETS_MATCH',permitsConditionalDeclarationReference=True)
    proof['proofId']=core.digest(proof);return proof
