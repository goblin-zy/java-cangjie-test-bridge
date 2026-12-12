"""Lexical identity in the producing OS, separate from host filesystem access."""
import ntpath
import posixpath
from urllib.parse import urlsplit,unquote


def artifact_path_key(value):
    if not isinstance(value,str) or not value or '\x00' in value:raise ValueError('ARTIFACT_PATH_INVALID')
    text=value;uri=text.lower().startswith('file:')
    if uri:
        parsed=urlsplit(text)
        if parsed.query or parsed.fragment or parsed.username or parsed.password:raise ValueError('ARTIFACT_URI_AMBIGUOUS')
        for component in [parsed.path,parsed.netloc]:
            for i,c in enumerate(component):
                if c=='%' and (len(component)<i+3 or any(x not in '0123456789abcdefABCDEF' for x in component[i+1:i+3])):raise ValueError('ARTIFACT_URI_ESCAPE_INVALID')
        lower=(parsed.path+parsed.netloc).lower()
        if any(code in lower for code in ['%2f','%5c']):raise ValueError('ARTIFACT_URI_ENCODED_SEPARATOR')
        text=unquote(parsed.path,errors='strict');host=unquote(parsed.netloc,errors='strict')
        if host and host.lower()!='localhost':
            if len(host)==2 and host[1]==':':text=host+text
            else:text='//'+host+text
        if len(text)>=4 and text[0]=='/' and text[1].isascii() and text[1].isalpha() and text[2:4]==':/':text=text[1:]
    if '\x00' in text:raise ValueError('ARTIFACT_PATH_INVALID')
    if len(text)>=2 and text[0].isascii() and text[0].isalpha() and text[1]==':':
        if len(text)<3 or text[2] not in '/\\':raise ValueError('ARTIFACT_DRIVE_RELATIVE_UNSUPPORTED')
        return ('WINDOWS_DRIVE',ntpath.normcase(ntpath.normpath(text)).replace('\\','/'))
    if text.startswith(('\\\\','//')):
        normalized=ntpath.normcase(ntpath.normpath(text)).replace('\\','/')
        if len([p for p in normalized.split('/') if p])<2:raise ValueError('ARTIFACT_UNC_SHARE_MISSING')
        return ('WINDOWS_UNC',normalized)
    if text.startswith('/'):
        return ('POSIX',posixpath.normpath(text))
    raise ValueError('ARTIFACT_RELATIVE_PATH_UNSUPPORTED')
