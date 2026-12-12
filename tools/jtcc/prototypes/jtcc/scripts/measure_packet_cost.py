"""Measure exact serialized packets with the existing pinned local tokenizer; no model usage."""
import argparse
from pathlib import Path
import jtcc as core
from agent_context.delta_preflight import preflight

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--packet', action='append', default=[])
p.add_argument('--output', required=True)
a = p.parse_args()
metadata = preflight()
rows = []
for value in a.packet:
    path = Path(value)
    raw = path.read_bytes()
    rows.append({'path': str(path), 'bytes': len(raw), 'localTokens': core.tokens(raw.decode('utf-8'))})
core.write(a.output, {'tokenizer': metadata['tokenizer'], 'packages': metadata['packages'], 'packets': rows, 'modelUsage': None})
