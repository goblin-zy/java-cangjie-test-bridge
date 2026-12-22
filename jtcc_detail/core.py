"""Protocol construction only. No language parser, comparison or dynamic evidence."""
from pathlib import Path
import hashlib,json


def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(Path(path).read_bytes())
def wire(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf-8')
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(wire(value))
def safe(root,path):
    if not isinstance(path,str) or not path or '\\' in path or ':' in path or Path(path).is_absolute() or '..' in Path(path).parts:raise ValueError('DETAIL_RESOURCE_PATH')
    result=(Path(root)/path).resolve()
    if not result.is_relative_to(Path(root).resolve()):raise ValueError('DETAIL_RESOURCE_PATH')
    return result


class Document:
    def __init__(self,language,snapshot,task_id,output):
        self.output=Path(output);self.tid=task_id;self.raw={};self.refs={}
        self.doc=dict(schema='jtcc-detail-v1',language=language,snapshot=snapshot,task={},sources=[],spans=[],declarations=[],assertions=[],values=[],dependencies=[],gaps=[],evidence=[],extensions={})

    def identity(self,kind,native):return self.tid+':'+kind+':'+str(native)

    def source(self,path,raw,encoding='utf-8'):
        sid='S:'+sha(path.encode()+b'\0'+raw)
        if sid not in self.raw:
            storage='source/'+sha(raw)+'.bin';target=self.output/storage;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            self.doc['sources'].append(dict(id=sid,path=path,encoding=encoding,sha256=sha(raw),bytes=len(raw),storage=storage));self.raw[sid]=raw
        return sid

    def span(self,source,start,end,native=None,precision='EXPRESSION'):
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(self.raw[source]):raise ValueError('DETAIL_NATIVE_RANGE')
        row=dict(source=source,start=start,end=end,unit='BYTE',native=native or dict(unit='BYTE',start=start,end=end),precision=precision,sha256=sha(self.raw[source][start:end]))
        key=self.identity('span',sha(wire(row))[:24])
        if key not in self.refs:self.refs[key]=row;self.doc['spans'].append(dict(id=key,**row))
        return key

    def evidence(self,native,location,description,kind='SOURCE'):
        key=self.identity('evidence',sha(wire([native,location,description]))[:24])
        if key not in self.refs:
            self.refs[key]=True;self.doc['evidence'].append(dict(id=key,task=self.tid,kind=kind,location=location,description=description,nativeRef=str(native)))
        return key

    def gap(self,native,code,reason,affects=(),evidence=(),status='UNKNOWN'):
        key=self.identity('gap',native)
        if key not in self.refs:
            self.refs[key]=True;self.doc['gaps'].append(dict(id=key,task=self.tid,code=code,reason=reason,status=status,affects=list(dict.fromkeys(affects)),evidence=list(dict.fromkeys(evidence))))
        return key

    def finish_values(self):
        # Missing native links remain explicit unknown nodes; do not invent a value.
        known={v['id'] for v in self.doc['values']};needed=set()
        for row in self.doc['values']:
            needed.update(row['inputs']);needed.update(row['arguments'])
            if row['receiver']:needed.add(row['receiver'])
        for row in self.doc['assertions']:
            needed.update(x['value'] for x in row['parameters']);needed.update(row['arguments'])
            if row['receiver']:needed.add(row['receiver'])
        for row in self.doc['dependencies']:
            needed.update(row['arguments'])
            for key in ['fromValue','receiver']:
                if row[key]:needed.add(row[key])
        for vid in sorted(needed-known):
            e=self.evidence(vid,None,'Native value reference has no available task-local definition.','UNAVAILABLE')
            self.doc['values'].append(dict(id=vid,task=self.tid,operation='UNKNOWN',type=None,inputs=[],receiver=None,arguments=[],declarations=[],location=None,binding='UNRESOLVED',literal=None,properties={},evidence=[e]))
            self.gap(vid,'VALUE_DEFINITION_UNAVAILABLE','The native analysis did not provide this value definition.',[vid],[e],'UNAVAILABLE')
