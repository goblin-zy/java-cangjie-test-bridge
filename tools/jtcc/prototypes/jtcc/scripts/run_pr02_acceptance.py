"""Real PR-02 verification: preserved parser baseline, attributed evidence and repeatability."""
import argparse
import json
from pathlib import Path
import jtcc as core
import jtcc_v03 as native
from compiler_evidence import analyze_snapshot,reference_digest
from build_trust import compare_reference_evidence
from semantic_index import SemanticIndex


def run(parent,output,repeat=False):
    parent=Path(parent).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError('OUTPUT_EXISTS')
    output.mkdir(parents=True)
    result=analyze_snapshot(parent,output/'snapshot');summary=result['summary']
    pair=compare_reference_evidence(parent,output/'snapshot');assert pair['validControlledComparison'],pair
    index=SemanticIndex(output/'snapshot')
    try:
        references=index.db.execute('SELECT count(*) FROM refs').fetchone()[0]
        javac=index.db.execute("SELECT count(DISTINCT reference_id) FROM reference_evidence WHERE backend='JAVAC'").fetchone()[0]
        bound=index.db.execute("SELECT count(*) FROM merged_bindings WHERE json_extract(payload,'$.compilerStatus')='COMPILER_BOUND'").fetchone()[0]
        unknown=index.db.execute("SELECT count(*) FROM refs WHERE evidence='UNKNOWN'").fetchone()[0]
        unknown_bound=index.db.execute("SELECT count(*) FROM refs r JOIN merged_bindings m ON r.id=m.reference_id WHERE r.evidence='UNKNOWN' AND m.trusted=1").fetchone()[0]
        trusted=index.db.execute('SELECT count(*) FROM merged_bindings WHERE trusted=1').fetchone()[0]
        assert references==javac==bound,(references,javac,bound)
        assert unknown_bound==unknown,(unknown_bound,unknown)
        assert all(run['errors']==0 and run['status']=='ATTRIBUTED' for run in summary['compilerRuns'])
        critical=core.read(output/'snapshot/critical-summary.json')
        assert critical['tests']>0 and critical['gaps']==0,critical
        assert index.db.execute("SELECT count(*) FROM merged_bindings WHERE status='CONFLICT' AND trusted=1").fetchone()[0]==0
        sample=index.db.execute('SELECT id,payload FROM refs LIMIT 1').fetchone();assert len(index.get_reference_evidence(sample['id'])[0]['observations'])>=2
    finally:index.close()
    generated=native.generate(output/'snapshot');assert generated['roundtrip']=='PASS' and generated['fragments']>0
    repeat_result=None
    if repeat:
        repeated=analyze_snapshot(parent,output/'repeated-snapshot')
        assert repeated['overlay']['dataHashes']==result['overlay']['dataHashes'],'Compiler facts changed across identical runs'
        assert repeated['overlay']['evidenceRevision']==result['overlay']['evidenceRevision'],'Evidence revision changed across identical runs'
        repeat_result={'sameDataHashes':True,'sameEvidenceRevision':True,'analysisSeconds':repeated['overlay']['analysisSeconds']}
    evidence={'status':'PASS','sourceSnapshotId':result['overlay']['sourceSnapshotId'],'evidenceRevision':result['overlay']['evidenceRevision'],
              'comparison':pair,'originalReferences':references,'compilerMatchedReferences':javac,'compilerBoundReferences':bound,
              'trustedMergedReferences':trusted,'originalUnknown':unknown,'unknownCompilerConfirmed':unknown_bound,
              'summary':summary,'critical':critical,'generation':generated,'repeatability':repeat_result}
    core.write(output/'acceptance.json',evidence)
    print(json.dumps(evidence,ensure_ascii=True,indent=2),flush=True)
    return evidence


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--index',required=True);p.add_argument('--output',required=True);p.add_argument('--repeat',action='store_true');a=p.parse_args();run(a.index,a.output,a.repeat)
