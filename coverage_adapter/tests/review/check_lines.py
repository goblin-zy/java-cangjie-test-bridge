"""Usage: python check_lines.py <sample/verified/java-original> [other run roots...]"""
import json,sys,xml.etree.ElementTree as ET
from pathlib import Path
def check(root):
    xml=ET.parse(root/'build/jacoco.xml')
    doc=json.loads((root/('after.json' if '--after' in sys.argv else 'evidence/evidence.json')).read_bytes())
    manifest=json.loads((root/'run.json').read_bytes())
    sm={k.replace(chr(92),'/'):v for k,v in manifest['sourceMap'].items()}
    data={}
    for pkg in xml.findall('.//package'):
        for src in pkg.findall('sourcefile'):
            path='/'.join(x for x in (pkg.get('name'),src.get('name')) if x)
            if path in sm:
                data[sm[path]]={int(x.get('nr')):int(x.get('ci','0')) for x in src.findall('line')}
    extra=set();missing=set();wrong=0;miss_method=0
    print(root,doc['status'],doc['testId'])
    for row in doc['members']:
        f=row['file']
        expected={n for n,c in data.get(f,{}).items() if row['firstLine']<=n<=row['lastLine'] and c>0}
        shown=set(row['hitLines'])
        extra.update((f,n) for n in shown-expected)
        missing.update((f,n) for n in expected-shown)
        if expected!=shown:
            wrong+=1
            if row['methodHit']=='NOT_HIT' and shown:miss_method+=1
            print(row['memberId'],row['methodHit'],'actual',sorted(shown),'expected',sorted(expected))
    print('members',len(doc['members']),'wrong',wrong,'NOT_HIT_nonempty',miss_method,'extra_unique',len(extra),'missing_unique',len(missing))
    return not (wrong or extra or missing)
if __name__=='__main__':
    results=[check(Path(r)) for r in sys.argv[1:] if r != '--after']
    sys.exit(0 if results and all(results) else 1)
