"""Compiler-bound source identity, with no shared mutable run cache."""
import os
import subprocess
import tempfile
from pathlib import Path
from .common import safe, sha, require


def source(project, row):
    raw=safe(project,row['file']).read_bytes()
    require(sha(raw)==row['sourceSha256'],'BUSINESS_SOURCE_CHANGED')
    units=raw.decode(row.get('encoding','utf-8')).encode('utf-16-le')
    a,b=row['start'],row['end']
    require(0<=a<b<=len(units)//2,'INVALID_DECLARATION_RANGE')
    return units[2*a:2*b].decode('utf-16-le')


def index(project, files, analysis):
    project=Path(project).resolve()
    encoding=analysis.get('encoding','utf-8')
    for file in files:safe(project,file).read_bytes()
    options=[]
    if analysis.get('release'):options+=['--release',str(analysis['release'])]
    if analysis.get('classpath'):
        cp=[str(Path(p).resolve()) for p in analysis['classpath']]
        require(all(Path(p).exists() for p in cp),'INDEX_CLASSPATH_MISSING')
        options+=['-classpath',os.pathsep.join(cp)]
    home=analysis.get('javaHome')
    exe=lambda name:str(Path(home)/'bin'/(name+('.exe' if os.name=='nt' else ''))) if home else name
    with tempfile.TemporaryDirectory(prefix='jtcc-declarations-') as tmp:
        tmp=Path(tmp);listing=tmp/'sources.txt';listing.write_text('\n'.join(sorted(files)),encoding='utf-8')
        compiler=Path(__file__).with_name('DeclarationIndex.java')
        for command in ([exe('javac'),'-encoding','UTF-8','-d',str(tmp),str(compiler)],
                        [exe('java'),'-Dfile.encoding=UTF-8','-cp',str(tmp),'DeclarationIndex',str(project),str(listing),encoding,*options]):
            try:proc=subprocess.run(command,capture_output=True,timeout=120)
            except subprocess.TimeoutExpired as exc:
                from .common import EvidenceError
                raise EvidenceError('DECLARATION_COMPILER_TIMEOUT') from exc
            require(proc.returncode==0,'DECLARATION_COMPILER_FAILED:'+proc.stderr.decode('utf-8',errors='replace')[:2000])
        result={}
        for line in proc.stdout.decode('utf-8').splitlines():
            key,file,a,b,eq=line.split('\t')
            require(key not in result,'AMBIGUOUS_DECLARATION:'+key)
            result[key]=dict(file=file,start=int(a),end=int(b),sourceSha256=sha(safe(project,file).read_bytes()),
                             encoding=encoding,overridesEquals=eq=='true')
            source(project,result[key])
        return result
