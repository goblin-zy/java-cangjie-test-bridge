"""本轮共享材料按用途登记，保留工具原始交付文件。"""
from pathlib import Path

from common import RunLayout, read_json, write_json


class Materials:
    def __init__(self, root, env):
        self.layout = layout = RunLayout(root)
        self.env = dict(env or {})
        self.index = layout.materials / "index.json"
        self.paths = {
            "scope": layout.scope_dir / "selected_tests.json",
            "candidate_audit": layout.scope_dir / "candidate_audit.json",
            "members": layout.java_skeleton_dir / "members.json",
            "project": layout.materials / "project_materials.json",
            "signatures": layout.materials / "target_signatures.json",
            "rules": Path(env["rules_file"]),
            "java_index": layout.context_dir / "index" / "project_schema.json",
            "coverage": layout.context_dir / "coverage_index.json",
            "suites": layout.context_dir / "suites",
            "context": layout.materials / "context.json",
            "mapping": layout.cangjie_skeleton_dir / "member_mapping.json",
            "member_audit": layout.cangjie_skeleton_dir / "member_audit.json",
            "delivery_manifest": layout.fragment_dir / "delivery_manifest.json",
            "symbol_lookup_audit": layout.fragment_dir / "symbol_lookup_audit.json",
            "extra_context": layout.fragment_dir / "extra_context.json",
            "slots": layout.fragment_dir / "results",
            "tests": layout.results_tests,
            "lines": layout.fragment_dir / "slot_lines.json",
        }
        self.symbols = {}

    def locate(self, name):
        path = self.paths[name]
        if not path.exists():
            raise FileNotFoundError(f"缺少材料 {name}，预期位置 {path}")
        return path

    def publish(self, **outputs):
        self.paths.update(outputs)
        write_json(self.index, {k: str(p) for k, p in self.paths.items() if p.exists()})

    def read(self, name):
        return read_json(self.locate(name))
