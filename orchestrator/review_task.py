"""One optional offline orchestration interface; no model calls or implicit coverage."""
import argparse,json,sys,tempfile
from pathlib import Path
from cj_context import tool as t


def run(request,output):
    request=Path(request).resolve();root=request.parent;r=t.load(request);output=Path(output).resolve()
    if output.exists():raise ValueError('NEW_REVIEW_OUTPUT_REQUIRED')
    if not isinstance(r,dict) or r.get('mode') not in ('native','before','after','java_before'):raise ValueError('INVALID_REVIEW_MODE')
    if r['mode']=='java_before':
        from .java_before import run as java_before
        return java_before(r,root,output)
    def path(value):return (root/value).resolve() if value else None
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.review-',dir=output.parent) as temporary:
        stage=Path(temporary)/'ready';stage.mkdir()
        if r['mode']=='native':
            from cj_native.tool import generate
            result=generate(path(r['project']),stage/'native',r['tests'],str(path(r['cjc'])),r.get('support',[]));entry='native/context-index.json';denominator=dict(tests=result['tests'],assertions=result['assertions']);status='PARTIAL_STATIC'
        elif r['mode']=='before':
            from .task_context import main as unused,assemble
            from cj_context.tasks import select
            select(path(r['java']),r['task'],path(r['index']),path(r['registry']),path(r['extraction']),stage/'context')
            result=assemble(path(r['java']),stage/'context',path(r['extraction']),stage/'inputs',path(r.get('slotMap')),path(r.get('skeleton')),path(r.get('expected')),
                path(r.get('dynamicJava')),None,None,published_output=output/'inputs');entry='inputs/skeleton-agent-input.md';denominator=dict(tests=1,assertions=None);status='PARTIAL_STATIC'
        else:
            from .compare_native import compare
            if bool(r.get('assembly'))!=bool(r.get('translatedSource')):raise ValueError('ASSEMBLY_AND_TRANSLATED_SOURCE_TOGETHER')
            native=path(r.get('native'))
            if not native:
                from cj_native.tool import generate
                generate(path(r['project']),stage/'native',r['tests'],str(path(r['cjc'])),r.get('support',[]));native=stage/'native'
            comparison=compare(path(r['java']),native,path(r['review']),r.get('task'));t.save(stage/'comparison.json',comparison);entry='comparison.json';denominator=dict(tests=len(comparison['tests']),assertions=comparison['assertions'],javaAssertions=sum(t0.get('denominator',{}).get('java',len(t0['assertions'])) for t0 in comparison['tests']),nativeAssertions=sum(t0.get('denominator',{}).get('native',len(t0['assertions'])) for t0 in comparison['tests']))
            if r.get('assembly'):
                from .handoff import verify_after
                comparison['handoff']=verify_after(path(r['assembly']),path(r['java']),native,comparison,path(r.get('translatedSource')))
                t.save(stage/'comparison.json',comparison)
            counts={s:sum(a['status']==s for test in comparison['tests'] for a in test['assertions']) for s in ['PRESERVED','PRESERVED_WITH_ADAPTATION','MISMATCH','UNKNOWN','MISSING','EXTRA']}
            status='DIFFERENCES' if any(counts[s] for s in ('MISMATCH','MISSING','EXTRA')) else 'PARTIAL_STATIC'
            result=dict(status=status,counts=counts,pairing=comparison['pairing'],scope=comparison.get('scope',dict(kind='COMPLETE_REVIEW',selectedTests=len(comparison['tests']),completeReviewValidated=True)))
        response=dict(status=status,mode=r['mode'],denominator=denominator,result=result,entry=entry,
                      evidence='DISABLED' if not r.get('dynamicJava') else 'OPTIONAL',unresolved=['STATIC_STRUCTURE_IS_NOT_RUNTIME_EQUIVALENCE'])
        if r.get('dynamicEvidence'):
            from coverage_adapter.query import read
            response['evidence']={}
            for language,record in r['dynamicEvidence'].items():
                try:
                    if r['mode']=='native':raise ValueError('NATIVE_CONTEXT_HAS_NO_DYNAMIC_PREREQUISITE')
                    if language=='CANGJIE':
                        idx=t.load(native/'context-index.json')
                        if record['snapshot']!=idx['fingerprint']['businessSnapshot']:raise ValueError('STALE_DYNAMIC_SNAPSHOT')
                        if record['testSha256'] not in idx['fingerprint']['tests'].values():raise ValueError('STALE_TEST_TRANSLATION')
                    elif language=='JAVA':
                        idx=t.load(path(r['java'])/'context-index.json')
                        if record['snapshot']!=idx['snapshot']:raise ValueError('STALE_DYNAMIC_SNAPSHOT')
                        if record['testSha256'] not in {f['sourceHash'] for f in idx['fragments']}:raise ValueError('STALE_JAVA_TEST')
                    else:raise ValueError('DYNAMIC_LANGUAGE_UNKNOWN')
                    doc,_=read(path(record['bundle']),record['runId'],record['testId'],test_sha=record['testSha256'],snapshot=record['snapshot'])
                    if doc['provenance']=='SYNTHETIC':raise ValueError('SYNTHETIC_NOT_FOR_AGENT')
                    response['evidence'][language]=dict(status=doc['status'],scope=doc['scope'],testId=doc['testId'])
                except Exception as exc:response['evidence'][language]=dict(status='UNAVAILABLE',reason=str(exc))
        from .consumption import describe
        if r['mode']=='native':
            response['materials']=describe('native',stage,native=stage/'native')
            response['entry']=response['materials']['primary']['native'][0]
        elif r['mode']=='before':
            response['materials']=describe('before',output,path(r['java']),r['task'])
            response['materials']['primary']['fragment']=['inputs/fragment-agent-input.md'] if (stage/'inputs/fragment-agent-input.md').is_file() else []
        else:
            published_native=output/'native' if native==stage/'native' else native
            response['materials']=describe('after',output,path(r['java']),native=published_native,comparison=comparison)
            if comparison.get('handoff'):response['handoff']=comparison['handoff']
        t.save(stage/'result.json',response)
        if not stage.resolve().is_relative_to(output.parent.resolve()) or output.exists():raise ValueError('PUBLICATION_CONFLICT')
        stage.rename(output)
    return response


def main():
    p=argparse.ArgumentParser();p.add_argument('--request',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    try:sys.stdout.buffer.write(t.encode_response(run(a.request,a.output)));return 0
    except Exception as e:
        sys.stdout.buffer.write(t.encode_response(dict(status='BLOCKED' if isinstance(e,(ValueError,KeyError,FileNotFoundError)) else 'INTERNAL_ERROR',reason=str(e))));return 2


if __name__=='__main__':raise SystemExit(main())
