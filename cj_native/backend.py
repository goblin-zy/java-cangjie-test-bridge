"""Fresh SDK extraction only. The public CLI deliberately has no AST-cache input."""
from pathlib import Path
import re
from cj_context import tool as t
from orchestrator.cj_origin_backend import decode, tree
from cj_context.decoder import decode_dump, token_value

BRIDGE=Path(__file__).with_name('bridge.cj')


def parse(raw, dump, version):
    envelope=decode(raw,dump,version)
    program=decode_dump(dump.split('CJA_PROGRAM\n',1)[1].split('CJA_FUNCTIONS\n',1)[0])
    header=program.first('packageHeader')
    package='.'.join(token_value(tk) for tk in header.tokens() if tk.attributes.get('kind')=='IDENTIFIER') if header else ''
    envelope['package']='' if package=='default' else package
    blocks=re.split(r'(?m)^CJA_FUNCTION\|',dump.split('CJA_FUNCTIONS\n',1)[1])[1:]
    if len(blocks)!=len(envelope['functions']):raise ValueError('NATIVE_FUNCTION_RECORD_COUNT')
    for f,block in zip(envelope['functions'],blocks):
        meta=re.search(r'(?m)^CJN_META\|([^|\n]*)\|(\d+)$',block)
        if not meta:raise ValueError('NATIVE_FUNCTION_IDENTITY_MISSING')
        points=[]
        for line in block.splitlines():
            if not line.startswith('CJN_TOKEN|'):continue
            _,ln,col,kind,value=line.split('|',4);literal=bytes(int(b) for b in value.split(',') if b)
            if int(ln) and literal.strip():points.append((t.offset(raw,int(ln),int(col)),literal))
        if not points:raise ValueError('NATIVE_DECLARATION_RANGE_MISSING')
        first,last=min(points),max(points)
        if not raw[first[0]:].startswith(first[1]) or not raw[last[0]:].startswith(last[1]):raise ValueError('NATIVE_DECLARATION_RANGE_MISMATCH')
        f.update(span=dict(start=first[0],end=last[0]+len(last[1])),annotations=[x for x in meta[1].split(',') if x],arity=int(meta[2]))
    envelope['bridgeHash']=t.sha(BRIDGE.read_bytes())
    fields=[]
    for match in re.finditer(r'(?ms)^CJN_FIELD\|([^\n]*)\n(.*?)^CJN_FIELD_END',dump):
        tokens,ast=match[2].split('CJN_FIELD_AST\n',1);points=[]
        for line in tokens.splitlines():
            if line.startswith('CJN_FTOKEN|'):
                _,ln,col,kind,value=line.split('|',4);literal=bytes(int(x) for x in value.split(',') if x)
                if int(ln) and literal.strip():points.append((t.offset(raw,int(ln),int(col)),literal))
        if points:
            first,last=min(points),max(points)
            fields.append(dict(owner=match[1].strip('.'),span=dict(start=first[0],end=last[0]+len(last[1])),ast=__import__('dataclasses').asdict(decode_dump(ast).children[0])))
    envelope['fields']=fields
    envelope['nativeProfile']=3
    return envelope


def build(cjc, work):
    version=t.run([cjc,'--version']).decode()
    if '1.2.0' not in version:raise ValueError('NATIVE_REQUIRES_SDK_1_2_0')
    p=Path(work)/'native-bridge.cj';p.write_bytes(BRIDGE.read_bytes());exe=Path(work)/'native-bridge.exe'
    t.run([cjc,p,'-o',exe]);return exe,version


def extract(raw, exe, version, work):
    p=Path(work)/'native-input.cj';p.write_bytes(raw)
    return parse(raw,t.run([exe,p]).decode('utf-8').replace('\r\n','\n'),version)
