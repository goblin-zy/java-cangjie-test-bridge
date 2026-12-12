"""Evidence-derived causes. Exceptions alone never establish a root cause."""


def classify_reference(reference,merged,environment):
    labels=[];status=merged['status']
    if environment.get('artifactVerification',{}).get('status')!='VERIFIED':labels.append('MISSING_ARTIFACT_CONFIRMED')
    elif environment.get('completeness') not in {'MODEL_RESOLVED'}:labels.append('ENV_INCOMPLETE')
    if status=='CONFLICT':labels.append('BINDING_CONFLICT')
    if status=='COMPARISON_UNKNOWN':labels.append('TARGET_IDENTITY_UNCONFIRMED')
    if status=='PLATFORM_REJECTED':labels.append('PLATFORM_REJECTED')
    if merged.get('reason')=='ROLE_MISMATCH_CONFIRMED':labels.append('ROLE_MISMATCH_CONFIRMED')
    if (merged.get('compilerTarget') or {}).get('implicit'):labels.append('SYNTHETIC_MEMBER')
    if status=='COMPILER_RESOLVED':labels.append('SOLVER_LIMIT_CONFIRMED')
    if reference['evidence']=='MAY' and not merged['trusted']:labels.append('PLATFORM_UNVERIFIED')
    if status=='MATCH_UNKNOWN':labels.append('ALIGNMENT_UNCONFIRMED')
    if not labels:labels.append('BOUND' if merged['trusted'] else 'UNKNOWN_CAUSE')
    return {'primaryCause':labels[0],'labels':labels,'confidence':'EVIDENCE_BACKED' if merged['trusted'] or status in {'CONFLICT','PLATFORM_REJECTED'} else 'LIMITED','action':{
        'BINDING_CONFLICT':'Review both canonical targets; do not auto-select a backend',
        'PLATFORM_REJECTED':'Use an API available at the frozen Java release',
        'ALIGNMENT_UNCONFIRMED':'Inspect original UTF-16 spans and compiler candidates',
        'UNKNOWN_CAUSE':'Inspect compiler diagnostics and source; no confirmed cause',
        'MISSING_ARTIFACT_CONFIRMED':'Restore the exact frozen artifact before re-analysis',
    }.get(labels[0],'Retain evidence and use only compiler-confirmed facts')}
