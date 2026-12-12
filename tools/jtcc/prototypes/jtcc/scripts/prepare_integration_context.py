"""Build/verify external-extractor auxiliary contexts after a complete D1-D7 release."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import tempfile
import jtcc as core
from publish_agent_context import verify_release, safe_file
from member_bridge import bind_members, verify_links
from skeleton_context import build_context, render
from skeleton_context_verify import verify_context


def verify_integration(output, release, index, external, source, expected):
    output = Path(output)
    release_report = verify_release(release, index, expected)
    manifest = core.read(output / 'manifest.json')
    if manifest['contentId'] != core.digest({k: v for k, v in manifest.items() if k != 'contentId'}):
        raise ValueError('INTEGRATION_MANIFEST_ID')
    for rel, h in manifest['artifacts'].items():
        if hashlib.sha256(safe_file(output, rel).read_bytes()).hexdigest() != h:
            raise ValueError('INTEGRATION_ARTIFACT_HASH')
    links = core.read(output / 'member-link-map.json')
    verify_links(links, release, index, external, source)
    entries = core.read(output / 'integration-index.json')
    if entries['memberLinksContentId'] != links['contentId']:
        raise ValueError('INTEGRATION_MEMBER_ID')
    native = {f['fileId']: f for f in core.read(Path(release) / 'delivery-index.json')['files']}
    if len(entries['files']) != len(native) or {f['fileId'] for f in entries['files']} != set(native):
        raise ValueError('INTEGRATION_FILE_COVERAGE')
    reports = []
    for f in entries['files']:
        prefix = 'files/' + f['fileId'] + '/'
        if f['skeletonContextTask'] != {'required': [prefix + 'skeleton-context.md'], 'format': 'AUXILIARY_ONLY_EXTERNAL_SKELETON_REQUIRED'}:
            raise ValueError('INTEGRATION_READ_PLAN')
        if f['sourcePath'] != native[f['fileId']]['sourcePath']:
            raise ValueError('INTEGRATION_FILE_IDENTITY')
        doc = core.read(safe_file(output, prefix + 'skeleton-context.json'))
        md = safe_file(output, prefix + 'skeleton-context.md').read_bytes().decode('utf-8')
        reports.append(verify_context(index, Path(release) / native[f['fileId']]['bundlePath'], doc, md, links))
    return {'status': 'PASS_INTEGRATION_CONTEXT_COMPONENTS', 'scope': release_report['scope'],
            'files': reports, 'executionStatus': 'NOT_EXECUTED'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ('release', 'index', 'external-members', 'source', 'expected-scope', 'output'):
        p.add_argument('--' + flag, required=True)
    p.add_argument('--verify-only', action='store_true')
    args = p.parse_args()
    if args.verify_only:
        print(json.dumps(verify_integration(args.output, args.release, args.index, args.external_members, args.source, args.expected_scope), ensure_ascii=False))
        return 0
    out = Path(args.output).resolve()
    inputs = [Path(x).resolve() for x in (args.release, args.index, args.external_members, args.source)]
    if out.exists() or any(out.is_relative_to(i) or i.is_relative_to(out) for i in inputs):
        raise ValueError('INTEGRATION_OUTPUT_NOT_NEW_OR_DISJOINT')
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.jtcc-integration-', dir=out.parent))
    # Validate transport/scope before building a non-dispatchable staged view.
    # The final independent verification below performs the full static replay once.
    verify_release(args.release, expected_scope=args.expected_scope)
    links = bind_members(args.release, args.index, args.external_members, args.source)
    core.write(stage / 'member-link-map.json', links)
    files = []
    for entry in core.read(Path(args.release) / 'delivery-index.json')['files']:
        doc = build_context(args.index, Path(args.release) / entry['bundlePath'], links, entry['sourcePath'])
        prefix = 'files/' + entry['fileId'] + '/'
        core.write(stage / (prefix + 'skeleton-context.json'), doc)
        core.md(stage / (prefix + 'skeleton-context.md'), render(doc))
        files.append({'fileId': entry['fileId'], 'sourcePath': entry['sourcePath'],
                      'skeletonContextTask': {'required': [prefix + 'skeleton-context.md'], 'format': 'AUXILIARY_ONLY_EXTERNAL_SKELETON_REQUIRED'}})
    core.write(stage / 'integration-index.json', {'schemaVersion': 'jtcc-integration-context-v1',
        'memberLinksContentId': links['contentId'], 'files': files})
    artifacts = {f.relative_to(stage).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in stage.rglob('*') if f.is_file()}
    manifest = {'schemaVersion': 'jtcc-integration-manifest-v1', 'artifacts': artifacts}
    manifest['contentId'] = core.digest(manifest)
    core.write(stage / 'manifest.json', manifest)
    report = verify_integration(stage, args.release, args.index, args.external_members, args.source, args.expected_scope)
    core.write(stage / 'verification.json', report)
    os.replace(stage, out)
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
