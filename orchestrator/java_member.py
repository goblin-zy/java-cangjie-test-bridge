"""Retrieve one observed declaration with source/snapshot identity checks."""
import argparse
import sys
from pathlib import Path
from cj_context import tool as t
from coverage_adapter.java_source import source


def query(run,project,member,snapshot=None):
    run=Path(run);manifest=t.load(run/'assembly-manifest.json')
    raw=(run/'lookup/selection.json').read_bytes()
    if t.sha(raw)!=manifest['selectionSha256']:raise ValueError('SELECTION_HASH')
    selection=t.load(run/'lookup/selection.json')
    if selection['task']!=manifest['task']:raise ValueError('SELECTION_TASK_MISMATCH')
    if selection['snapshot']!=manifest['javaSnapshot'] or (snapshot and snapshot!=selection['snapshot']):raise ValueError('STALE_SELECTION_SNAPSHOT')
    if member not in selection['mapped']:raise ValueError('NO_EXPLICIT_DECLARATION:'+selection.get('unmappedReasons',{}).get(member,'UNKNOWN_MEMBER'))
    row=selection['mapped'][member]
    return dict(member=member,snapshot=selection['snapshot'],decision=row['decision'],reason=row['reason'],source=source(project,row))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('run','project','member'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--snapshot');args=parser.parse_args()
    try:result=query(args.run,args.project,args.member,args.snapshot);code=0
    except (ValueError,OSError,KeyError) as exc:result=dict(status='BLOCKED',reason=str(exc));code=2
    sys.stdout.buffer.write(t.encode_response(result));return code


if __name__=='__main__':raise SystemExit(main())
