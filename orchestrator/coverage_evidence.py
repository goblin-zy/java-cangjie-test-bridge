"""Disabled collector compatibility. Actual test execution lives in external orchestration."""
from coverage_adapter.common import load # legacy import surface; the disabled shim never reads config


def collect(config,output,enabled=False):
    if not enabled:return dict(status='DISABLED',releaseGate=False)
    raise ValueError('EXTERNAL_RUNTIME_TOOL_MOVED: see docs/legacy_migration.md; static coverage report ingestion remains in coverage_adapter')


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('--config');p.add_argument('--output');p.add_argument('--enabled',action='store_true');a=p.parse_args()
    try:print(json.dumps(collect(a.config,a.output,a.enabled)));code=0
    except ValueError as exc:print(json.dumps(dict(status='BLOCKED',reason=str(exc))));code=2
    raise SystemExit(code)
