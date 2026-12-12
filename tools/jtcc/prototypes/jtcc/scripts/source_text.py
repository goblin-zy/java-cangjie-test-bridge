"""Strict source decoding and reversible BOM-less UTF-16 -> raw-byte boundaries."""
import codecs
import hashlib
from dataclasses import dataclass

VERSION='utf16-bomless-byte-map-v1'


class SourceError(ValueError):
    def __init__(self,code,message,offset=None):
        super().__init__(message);self.code=code;self.offset=offset


def canonical(encoding):
    name=codecs.lookup(encoding).name
    return 'utf-8' if name=='utf-8-sig' else name


def java_charset(encoding):
    return {'utf-8':'UTF-8','iso8859-1':'ISO-8859-1','utf-16-le':'UTF-16LE','utf-16-be':'UTF-16BE','ascii':'US-ASCII','cp1252':'windows-1252','gb18030':'GB18030','gbk':'GBK'}.get(canonical(encoding),encoding)


def resolve_encoding(raw,build_encoding=None,override=None):
    provenance='FILE_OVERRIDE' if override else 'BUILD_CONFIGURATION' if build_encoding else 'POLICY_DEFAULT'
    name=canonical(override or build_encoding or 'UTF-8')
    bom=next(((prefix,charset) for prefix,charset in [(codecs.BOM_UTF32_LE,'utf-32-le'),(codecs.BOM_UTF32_BE,'utf-32-be'),(codecs.BOM_UTF8,'utf-8'),(codecs.BOM_UTF16_LE,'utf-16-le'),(codecs.BOM_UTF16_BE,'utf-16-be')] if raw.startswith(prefix)),(b'',None))
    if bom[1]:
        if provenance=='POLICY_DEFAULT' or name in {'utf-16','utf-32'} and bom[1].startswith(name):name=bom[1]
        elif name!=bom[1]:raise SourceError('BOM_ENCODING_CONFLICT',f'BOM={bom[1]}, configured={name}',0)
    elif name in {'utf-16','utf-32'}:raise SourceError('ENDIANNESS_REQUIRED','UTF-16/32 without BOM needs explicit endianness',0)
    return {'encoding':name,'javaEncoding':java_charset(name),'provenance':provenance,'bomBytes':len(bom[0]),'offsetMappingVersion':VERSION}


@dataclass
class SourceText:
    raw:bytes
    text:str
    decision:dict
    boundaries:list

    @classmethod
    def decode(cls,raw,build_encoding=None,override=None):
        decision=resolve_encoding(raw,build_encoding,override);prefix=decision['bomBytes'];encoding=decision['encoding']
        try:text=raw[prefix:].decode(encoding,errors='strict')
        except UnicodeDecodeError as exc:raise SourceError('DECODE_FAILED',str(exc),prefix+exc.start) from exc
        rebuilt=bytearray();boundaries=[prefix]
        for char in text:
            try:chunk=char.encode(encoding,errors='strict')
            except UnicodeError as exc:raise SourceError('UNSUPPORTED_OFFSET_MAPPING',str(exc)) from exc
            rebuilt.extend(chunk)
            if ord(char)>0xffff:boundaries.append(None)
            boundaries.append(prefix+len(rebuilt))
        if bytes(rebuilt)!=raw[prefix:]:raise SourceError('UNSUPPORTED_OFFSET_MAPPING','Encoding is not independently reversible per code point')
        return cls(raw,text,decision,boundaries)

    def byte_span(self,start,end):
        if not 0<=start<=end<len(self.boundaries):raise SourceError('POSITION_OUT_OF_RANGE',f'{start}:{end}')
        a,b=self.boundaries[start],self.boundaries[end]
        if a is None or b is None:raise SourceError('SURROGATE_BOUNDARY','Range splits a surrogate pair')
        return a,b

    def slice_bytes(self,start,end):
        a,b=self.byte_span(start,end);return self.raw[a:b]

    def slice_text(self,start,end):return self.slice_bytes(start,end).decode(self.decision['encoding'],errors='strict')

    def manifest(self):
        return {**self.decision,'rawHash':hashlib.sha256(self.raw).hexdigest(),'rawBytes':len(self.raw),'utf16Units':len(self.boundaries)-1,
                'decodedHash':hashlib.sha256(self.text.encode('utf-16-le')).hexdigest(),'decodeStatus':'DECODED','positionTrusted':True}


def read_view(root,file_path,environment=None,overrides=None):
    from pathlib import Path
    root=Path(root);path=root/'source'/file_path
    return SourceText.decode(path.read_bytes(),(environment or {}).get('sourceEncoding'),(overrides or {}).get(file_path))
