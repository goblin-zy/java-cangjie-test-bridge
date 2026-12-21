"""JaCoCo XML METHOD is a hit flag, never an invocation count."""
import xml.etree.ElementTree as ET
import re
from .common import require, key


def parse(raw, source_map):
    require(b'<!ENTITY' not in raw.upper(), 'XML_ENTITY_NOT_SUPPORTED')
    root = ET.fromstring(raw)
    require(root.tag == 'report', 'NOT_JACOCO_XML')
    methods = {}; files = {}; unresolved = []
    for package in root.findall('.//package'):
        for source in package.findall('sourcefile'):
            report_file = '/'.join(x for x in (package.get('name'), source.get('name')) if x)
            file = source_map.get(key(report_file))
            if not file:
                unresolved.append('UNMAPPED_SOURCE:' + report_file); continue
            require(file not in files, 'DUPLICATE_SOURCEFILE:' + file, 'MISMATCH')
            values = {}
            for line in source.findall('line'):
                row = {n:int(line.get(n, '0')) for n in ('nr','mi','ci','mb','cb')}
                require(row['nr'] > 0 and min(row.values()) >= 0 and row['nr'] not in values, 'INVALID_LINE_COUNTER')
                values[row['nr']] = row
            files[file] = values
        for cls in package.findall('class'):
            for method in cls.findall('method'):
                identity = cls.get('name') + '#' + method.get('name') + method.get('desc')
                require(identity not in methods, 'DUPLICATE_JVM_METHOD:' + identity, 'MISMATCH')
                counters = {}
                for counter in method.findall('counter'):
                    kind = counter.get('type'); missed = int(counter.get('missed')); covered = int(counter.get('covered'))
                    require(kind not in counters and min(missed, covered) >= 0, 'INVALID_METHOD_COUNTER')
                    counters[kind] = dict(missed=missed, covered=covered)
                c = counters.get('METHOD')
                require(c is None or c['missed'] + c['covered'] == 1, 'INVALID_METHOD_HIT_COUNTER')
                report_file = '/'.join(x for x in (package.get('name'), cls.get('sourcefilename')) if x)
                methods[identity] = dict(hit='UNKNOWN' if not c else 'HIT' if c['covered'] else 'NOT_HIT',
                                         counters=counters, file=source_map.get(key(report_file)))
    return dict(files=files, methods=methods, unresolved=unresolved)


def class_ids(reports):
    """Use JaCoCo's own classinfo/execinfo; do not reimplement its class IDs."""
    by_tool={r['tool']:raw.decode('utf-8') for r,raw in reports if r['tool'] in ('jacoco-classinfo','jacoco-execinfo')}
    require(set(by_tool)=={'jacoco-classinfo','jacoco-execinfo'},'CLASS_ID_PROOF_MISSING')
    classes={};executed={}
    for identity,name in re.findall(r'(?m)class 0x([0-9a-f]{16})\s+(\S+)',by_tool['jacoco-classinfo']):
        require(name not in classes,'DUPLICATE_CLASS_ID','MISMATCH');classes[name]=identity
    for identity,name in re.findall(r'(?m)^([0-9a-f]{16})\s+\d+ of\s+\d+\s+(\S+)',by_tool['jacoco-execinfo']):
        require(name not in executed,'MULTIPLE_EXEC_CLASS_VERSIONS','MISMATCH');executed[name]=identity
    require(classes and executed,'EMPTY_CLASS_ID_PROOF')
    for name in classes.keys() & executed.keys():require(classes[name]==executed[name],'JACOCO_CLASS_ID_MISMATCH:'+name,'MISMATCH')
    return classes.keys() & executed.keys()
