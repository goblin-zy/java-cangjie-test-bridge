"""Align independent ASTs in original decoded UTF-16 coordinates; no nearest-span guesses."""
from collections import defaultdict


class EvidenceMatcher:
    def __init__(self,rows):
        self.exact=defaultdict(list);self.by_start=defaultdict(list)
        for row in rows:
            loc=row['location'];key=(loc['file'],loc['start'],loc['end'],row['family'])
            self.exact[key].append(row);self.by_start[key[:2]+key[3:]].append(row)

    def match(self,path,reference,source_text):
        loc=reference['location'];family=reference['kind'];key=(path,loc['start'],loc['end'],family)
        candidates=self.exact.get(key,[]);rule='EXACT_SPAN_AND_FAMILY'
        if not candidates and family=='method' and reference.get('dispatch')=='CONSTRUCTOR':
            # JavaParser emits an ExplicitConstructorInvocationStmt with ';';
            # javac's MethodInvocationTree ends before that one semicolon.
            candidates=[r for r in self.by_start.get((path,loc['start'],family),[]) if r['location']['end']<loc['end'] and source_text(r['location']['end'],loc['end']).strip()==';']
            rule='EXPLICIT_CONSTRUCTOR_SEMICOLON'
        # Anonymous NewClass has the same extent in both backends. Any other
        # endpoint disagreement remains a gap, even if its name looks plausible.
        return {'status':'MATCHED' if len(candidates)==1 else 'AMBIGUOUS' if candidates else 'UNMATCHED','rule':rule,'candidates':candidates}
