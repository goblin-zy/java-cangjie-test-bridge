"""Persistent evidence; mock skeleton is explicitly a protocol fixture, not a translation."""
import argparse
from pathlib import Path
import subprocess
import sys
import jtcc as j


def run(output):
    out = Path(output).resolve()
    if out.exists():
        raise ValueError('Acceptance output must be new')
    source = j.BASE / 'examples/account'
    analysis = j.analyze(source, out / 'snapshot')
    context = j.contexts(out / 'snapshot')
    fragments = j.read(out / 'snapshot/index/fragments.json')
    chosen = next(f for f in fragments if f['file'].endswith('/AccountTest.java'))
    skeleton = j.skeleton_handoff(out / 'snapshot', chosen['fileId'], out / 'skeleton-handoff')
    task = j.read(out / 'skeleton-handoff/task.json')
    response = {'snapshot': task['snapshot'], 'targetCode': '// PROTOCOL FIXTURE ONLY. Not a translated Cangjie test.\n' + '\n'.join('/* FRAGMENT_BEGIN:T' + str(i) + ' */' for i, _ in enumerate(task['fragmentIds'])),
                'slots': [{'fragmentId': fid, 'slotId': 'T' + str(i), 'targetSignature': 'UNVERIFIED_FIXTURE'} for i, fid in enumerate(task['fragmentIds'])], 'mappings': [], 'unresolved': ['No real Agent output. No Cangjie compilation. Protocol test only.']}
    j.write(out / 'protocol-fixture-response.json', response)
    accepted = j.accept(out / 'snapshot', out / 'skeleton-handoff/task.json', out / 'protocol-fixture-response.json')
    handoff = j.handoff(out / 'snapshot', chosen['id'], out / 'fragment-handoff', budget=8000)
    overflow = j.handoff(out / 'snapshot', chosen['id'], out / 'overflow-handoff', budget=1)
    sig = j.query(out / 'snapshot', chosen['symbolId'], 'signature')
    j.write(out / 'query-signature.json', sig)
    tests = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'unittest', 'discover', '-s', str(j.HOME / 'tests'), '-v'], capture_output=True)
    (out / 'tests.stdout.log').write_bytes(tests.stdout)
    (out / 'tests.stderr.log').write_bytes(tests.stderr)
    result = {'analysis': analysis, 'contexts': context, 'skeleton_handoff': skeleton, 'accepted_protocol_fixture': accepted,
              'handoff': handoff, 'overflow': overflow, 'tests_exit_code': tests.returncode,
              'input_unchanged': j.load_project(source)['source_hashes'] == j.read(out / 'snapshot/project.json')['source_hashes'],
              'translation_validated': False, 'cangjie_runtime_validated': False}
    j.write(out / 'acceptance.json', result)
    print(__import__('json').dumps(result, ensure_ascii=False, indent=2))
    if tests.returncode:
        raise SystemExit(tests.returncode)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    run(parser.parse_args().output)
