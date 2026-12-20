"""Independent requirements first, canonical presentation consistency second."""
from . import tool as t
from .presentation import render


def validate_material(bundle,doc,ctx,e,independent):
    if e.get('mode') not in ('mapped','standalone'):raise ValueError('EXPECTED_MODE_REQUIRED')
    if ctx.get('mode')!=e['mode']:raise ValueError('EXPECTED_MODE_MISMATCH')
    if e.get('snapshot')!=doc['snapshot'] or ctx['snapshot']!=doc['snapshot']:raise ValueError('EXPECTED_SNAPSHOT_MISMATCH')
    for mid in ctx['allowedMembers']:
        if doc['members'][mid]['binding']!='SYNTAX_ONLY':raise ValueError('FALSE_CANGJIE_BINDING')
    for mid,fields in e.get('declarations',{}).items():
        if any(doc['members'][mid].get(k)!=v for k,v in fields.items()):raise ValueError('EXPECTED_DECLARATION_MISMATCH')
    if ctx['mode']=='mapped':
        mapping=ctx.get('mapping')
        if not mapping or mapping!=e.get('mapping') or mapping['javaSnapshot']!=e.get('javaSnapshot'):raise ValueError('EXPECTED_MAPPING_MISMATCH')
        proof=t.load(bundle/'lookup/business-mapping-evidence.json');t.validate_call(proof['javaBinding'])
        if (t.sha((bundle/'lookup/business-mapping-evidence.json').read_bytes())!=e.get('mappingEvidenceHash')
            or proof['javaBinding']['target']['elementKey']!=mapping['javaElementKey']
            or proof['javaSnapshot']!=mapping['javaSnapshot'] or mapping['cangjieSnapshot']!=ctx['snapshot']
            or mapping['cangjieMember']!=ctx['entry']):raise ValueError('MAPPING_PROOF_MISMATCH')
    elif ctx.get('mapping') is not None:raise ValueError('STANDALONE_MAPPING_PRESENT')
    manifest=t.load(bundle/'material-manifest.json')
    mandatory=['primary/fragment.md','primary/skeleton.md','context-index.json']+(['lookup/business-mapping-evidence.json'] if ctx['mode']=='mapped' else [])
    for rel in mandatory:
        if manifest.get(rel)!=t.sha(t.safe(bundle,rel).read_bytes()):raise ValueError('MATERIAL_HASH_MISMATCH')
    for rel,data in render(bundle,doc,ctx).items():
        if t.safe(bundle,rel).read_bytes()!=data:raise ValueError('PRIMARY_PRESENTATION_MISMATCH')
    # Execute commands actually printed for consumers, rather than accepting a label.
    text=(bundle/'primary/fragment.md').read_text(encoding='utf-8')
    import shlex
    for line in text.splitlines():
        if not line.startswith('python -m cj_context read '):continue
        args=shlex.split(line);opts=dict(zip(args[4::2],args[5::2]))
        t.read(bundle,opts['--task'],mid=opts.get('--member'),file=opts.get('--file'),snapshot=opts['--snapshot'])
