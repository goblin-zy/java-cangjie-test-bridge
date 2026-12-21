# Run in a directory with src/ and sample/ as documented in README.md.
from pathlib import Path as P
import sys,json,hashlib,shutil,re
sys.path.insert(0,'src')
from coverage_adapter.common import load,save,sha
from coverage_adapter.consumer import ingest
from coverage_adapter.query import hint
from orchestrator.task_context import assemble
s=P('sample');i=s/'inputs';c=next((i/'runs').iterdir());ctx=c/'context';slot=c/'skeleton-output'; plan=load(ctx/'lookup/task-plan.json')
allhits=[]
for name in ['normal','constant','intermediate']:
 r=s/'verified'/('cj-'+name)
 m=load(r/'run.json')
 raw=load(r/'build/report/coverage.json')
 lines={(a['filepath'].replace(chr(92),'/'),n) for a in raw['fileLists'] if a['filepath'].replace(chr(92),'/') in m['businessSources'] for n in a['hitLines']}
 meth={}
 for p in (r/'build/native').glob('*.gcov'):
  if 'src/'+p.stem not in m['businessSources']:continue
  for fn,t in re.findall(r'^function (.+?) called (\d+)',p.read_text(errors='ignore'),re.M):
   if int(t):meth[p.stem,fn]=int(t)
 allhits.append((lines,meth))
 ev=load(r/'evidence/evidence.json')
 assert ev['testSha256']==sha((c/'variants'/name/'translated_test.cj').read_bytes())
 print(name, len(lines),len(meth),[v for k,v in meth.items() if 'getDeltas' in k[1]],len(ev['members']),sum(set(row['hitLines'])!={n for f,n in lines if f==row['file'] and row['firstLine']<=n<=row['lastLine']} for row in ev['members']))
print('same sets',all(t[0]==allhits[0][0] and t[1].keys()==allhits[0][1].keys() for t in allhits))
def test_assemble(path,tag):
 try:
  out=ad/tag
  a=assemble(i/'java-materials',ctx,i/'java-extraction',out,slot/'member_mapping.json',slot/'translated_test.cj',c/'reviewed-context-expected.json',None,path,c/'variants/normal/translated_test.cj')
  print(tag,a['status'],(out/'fragment-agent-input.md').read_text().splitlines()[-1][:100])
 except Exception as e:print(tag,'CRASH',repr(e))
import tempfile
_tmp=tempfile.TemporaryDirectory()
ad=P(_tmp.name)
save(ad/'broken'/'evidence.json',[])
test_assemble(ad/'broken','broken-doc')
for mode in ['synthetic','other-test','empty-report','array-report']:
 r=ad/('runs-'+mode)
 shutil.copytree(s/'verified/cj-normal',r,ignore=shutil.ignore_patterns('evidence'))
 m=load(r/'run.json');m['provenance']='ARCHIVE'
 if mode=='synthetic':m['provenance']='SYNTHETIC'
 if mode=='other-test':
  m['test']['id']=m['execution']['requestedTest']='TranslatedTask.testDiff_Delete';m['execution']['actualTests']=[m['test']['id']]
 if mode in ('empty-report','array-report'):
  record=m['reports'][0];p=r/record['path'];save(p,{'fileLists':[]} if mode=='empty-report' else [])
  record['sha256']=sha(p.read_bytes()); m['reports']=[record];m['provenance']='LIVE'
 save(r/'modified.json',m)
 try:
  x=ingest(r/'modified.json',ctx,r/'evidence')
  print(mode,x['status'],x['scope'],len(x['members']),x['gaps'][:2])
  test_assemble(r/'evidence',mode)
 except Exception as e:print(mode,'CRASH',repr(e))
