"""Evidence-based triage of remaining discrepancies; never promotes an unproven identity."""
from collections import Counter
import json
from pathlib import Path
from semantic_index import SemanticIndex
from binding_comparator import split_parameters
from static_delivery import hashfile
import jtcc as core


def review_bindings(index_root,output):
    root=Path(index_root);output=Path(output)
    if output.exists() or output.resolve().is_relative_to(root.resolve()):raise ValueError('OUTPUT_EXISTS_OR_WITHIN_INDEX')
    before=hashfile(root/'index/semantic.db');index=SemanticIndex(root,read_only=True)
    try:
        records=[]
        for row in index.db.execute('SELECT m.reference_id,m.status,m.payload,r.payload AS original,f.path,f.environment_id FROM merged_bindings m JOIN refs r ON r.id=m.reference_id JOIN files f ON f.id=r.file_id WHERE m.trusted=0 ORDER BY f.path,m.reference_id'):
            merged=json.loads(row['payload']);raw=json.loads(row['original']);target=merged.get('compilerTarget') or {};owner=raw.get('target_owner','');compiler_owner=target.get('owner','');name=raw.get('name','')
            if 'Anonymous-' in owner:
                category='ANONYMOUS_CONSTRUCTOR_IDENTITY';explanation='Parser anonymous declaration and Object.<init> do not establish the same executable identity; retain unknown.'
            elif name=='flip' and owner.startswith('java.nio.'):
                category='PLATFORM_DECLARATION_VIEW';explanation='CharBuffer/Buffer declaration ownership differs. Compare both declarations under the same --release platform view before equivalence.'
            elif owner!=compiler_owner and name in {'containsKey','remove'}:
                category='INHERITED_DECLARING_OWNER';explanation='Properties/Hashtable inherited ownership may denote the same declaration, but name and ancestor relation alone are insufficient identity proof.'
            elif name=='create':
                category='VARARGS_SIGNATURE_DIFFERENCE';explanation='Varargs spelling can be normalized, but an additional RandomSource parameter cannot be erased without matching invocation/declaration evidence.'
            else:
                category='OVERLOAD_PARAMETER_DIFFERENCE';explanation='Observed parameter lists differ; selecting by method name or trusting one backend would hide an overload/signature discrepancy.'
            env=json.loads(index.db.execute('SELECT payload FROM environments WHERE id=?',(row['environment_id'],)).fetchone()[0])
            records.append({'referenceId':row['reference_id'],'sourceAnchor':raw.get('sourceAnchor'),'file':row['path'],'span':raw.get('location'),
                            'originalStatus':row['status'],'reviewDecision':'RETAIN_UNTRUSTED','category':category,'explanation':explanation,
                            'parser':{'owner':owner,'signature':raw.get('target_signature'),'parameters':split_parameters(raw.get('target_signature') or '')},
                            'compiler':target,'comparison':merged,'environment':{'id':row['environment_id'],'release':env['javaRelease'],'platformApiHash':env.get('platformApiHash')},
                            'promotionEvidence':'NOT_ESTABLISHED'})
        report={'schemaVersion':'binding-discrepancy-review-v1','sourceSnapshotId':core.read(root/'project.json')['snapshot'],
                'compilerEvidenceRevision':core.read(root/'compiler-evidence.json')['evidenceRevision'],'inputIndexHash':before,
                'remaining':len(records),'categories':dict(Counter(r['category'] for r in records)),'promoted':0,'records':records,'status':'REPRODUCED_AND_CLASSIFIED'}
    finally:index.close()
    if hashfile(root/'index/semantic.db')!=before:raise ValueError('INDEX_CHANGED_DURING_BINDING_REVIEW')
    core.write(output,report);return report
