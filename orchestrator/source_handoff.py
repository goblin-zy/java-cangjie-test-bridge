"""Recompute the existing extractor's declaration/body policy from original bytes."""
import functools,os,shutil,subprocess,tempfile,json
from pathlib import Path
from cj_context import tool as t


@functools.lru_cache(maxsize=16)
def canonical(inputs,extractor,extractor_hash,java):
    with tempfile.TemporaryDirectory(prefix='jtcc-source-handoff-') as tmp:
        tmp=Path(tmp);original=tmp/'input';original.mkdir()
        for name,raw in inputs:
            p=t.safe(original,name);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        cmd=[java,extractor,'--input',str(original),'--output',str(tmp/'output')]
        try:q=subprocess.run(cmd,capture_output=True,timeout=120)
        except subprocess.TimeoutExpired as e:raise ValueError('SOURCE_HANDOFF_EXTRACTOR_TIMEOUT') from e
        if q.returncode:raise ValueError('SOURCE_HANDOFF_EXTRACTOR_FAILED:'+q.stderr.decode('utf-8',errors='replace')[-2000:])
        table=t.load(tmp/'output/members.json')
        return table,{f['skeleton_file']:t.safe(tmp/'output',f['skeleton_file']).read_bytes() for f in table['files'] if f.get('skeleton_file')}


def verify_extraction(extraction):
    extraction=Path(extraction);table=t.load(extraction/'members.json');inputs=[]
    if not isinstance(table.get('files'),list) or not table['files']:raise ValueError('EXTRACTION_FILES_REQUIRED')
    for file in table['files']:
        raw=t.safe(extraction,file['original_file']).read_bytes()
        if t.sha(raw)!=file['source_sha256']:raise ValueError('EXTRACTION_ORIGINAL_HASH')
        inputs.append((file['source_file'],raw))
    if len({n for n,_ in inputs})!=len(inputs):raise ValueError('DUPLICATE_EXTRACTION_SOURCE')
    tool=Path(__file__).resolve().parents[1]/'tools/java-skeleton-extractor/src/JavaTestSkeletonExtractor.java'
    home=os.environ.get('JAVA_HOME');java=str(Path(home)/'bin'/('java.exe' if os.name=='nt' else 'java')) if home else shutil.which('java')
    if not java:raise ValueError('FULL_JDK_REQUIRED_FOR_SOURCE_HANDOFF')
    expected,skeletons=canonical(tuple(sorted(inputs)),str(tool),t.sha(tool.read_bytes()),java)
    if table.get('members')!=expected['members'] or table.get('classes')!=expected['classes']:raise ValueError('EXTRACTION_DECLARATION_IDENTITY_MISMATCH')
    for f in expected['files']:
        actual=[r for r in table['files'] if r['source_file']==f['source_file']]
        if len(actual)!=1 or any(actual[0].get(k)!=f.get(k) for k in ['original_file','source_sha256','skeleton_file','skeleton_sha256']):raise ValueError('EXTRACTION_FILE_IDENTITY_MISMATCH')
        if t.safe(extraction,f['skeleton_file']).read_bytes()!=skeletons[f['skeleton_file']]:raise ValueError('EXTERNAL_SKELETON_CHANGED')
    return dict(schema='jtcc-extraction-proof-v1',extractorSha256=t.sha(tool.read_bytes()),files={f['original_file']:f['source_sha256'] for f in expected['files']},declarations=len(expected['members']))
