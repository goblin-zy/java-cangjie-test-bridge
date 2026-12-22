"""Standalone launcher: python TOOL_ROOT/orchestrator/query_run.py --run ... ."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from orchestrator.lookup import main
if __name__=='__main__':raise SystemExit(main())
