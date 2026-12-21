"""离线验证上下文交付、拒收失败响应和符号消歧。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestrator"))
from orchestrator import tools
from common import RunLayout, read_json, write_json
from codex_runner import response_ready
from context_workflow import match_symbols
from material_scheduler import MaterialScheduler, compact_material
from materials import Materials


class ContextDelivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.layout = layout = RunLayout(Path(tmp.name))
        layout.ensure_base_dirs()
        self.scheduler = MaterialScheduler(Materials(layout.root, {"rules_file": "rules.json"}))
        write_json(layout.materials / "target_signatures.json", {"callables": [{"signature": "func pay()"}]})
        for name in ["Alpha", "Beta"]:
            write_json(layout.context_dir / "suites" / name / "agent_context.json",
                       {"records": [{"content": f"class {name} {{}}"}]})

    def test_delivery(self):
        def dispatch(stage, jobs, schema):
            self.assertEqual(len(jobs), 2)
            for name, job in zip(["Alpha", "Beta"], jobs):
                text = job["packet"].read_text(encoding="utf-8")
                self.assertIn("class " + name, text)
                self.assertIn("func pay()", text)
                self.assertNotIn("coverage_index.json", text)
                self.assertNotIn(str(self.layout.context_dir), text)
                finding = dict(subject=name, note="业务调用", evidence=name + ".java:1")
                write_json(job["response"], dict(findings=[finding], unresolved=[]))
                self.assertTrue(response_ready(job["response"], schema))
        tools.summarize_context(self.layout, {}, Mock(request_material=self.scheduler.request, request_agents=dispatch))
        result = read_json(self.layout.materials / "context.json")
        self.assertEqual([f["subject"] for f in result["findings"]], ["Alpha", "Beta"])

    def test_read_failure_is_not_published(self):
        def fail(stage, jobs, schema):
            write_json(jobs[0]["response"], {"findings": [], "unresolved": ["未能读取材料"]})
            self.assertFalse(response_ready(jobs[0]["response"], schema))
        with self.assertRaises(RuntimeError):
            tools.summarize_context(self.layout, {}, Mock(request_material=self.scheduler.request, request_agents=fail))
        self.assertFalse((self.layout.materials / "context.json").exists())

    def test_symbols(self):
        ids = ["p.PayloadTrie#parseText(String)", "p.PayloadTrie#parseText(int)",
               "p.Trie#parseText(String)", "p.Trie#parseText(int)"]
        rows = [{"id": name} for name in ids]
        self.assertEqual(match_symbols("Trie.parseText", rows), rows[2:])
        self.assertEqual(match_symbols("p.Trie#parseText(int)", rows), rows[-1:])
        self.assertEqual(match_symbols("Other.parseText", rows), [])
        self.assertEqual(match_symbols("parseText", rows), rows)
        self.assertEqual(match_symbols("Trie.parseText(java.lang.String)", rows), rows[2:3])

    def test_query_disambiguation_across_pages(self):
        def result(**fields):
            return Mock(returncode=0, stdout=json.dumps(fields))
        first = result(records=[dict(id="p.PayloadTrie#parseText(String)", key="wrong")], next_offset=1)
        second = result(records=[dict(id="p.Trie#parseText(String)", key="correct"),
                                 dict(id="p.Trie#parseText(int)", key="other")], next_offset=None)
        content = "x" * 4500
        with patch.object(tools, "build_runtime_env", return_value={}), patch.object(
                tools, "run_cmd", side_effect=[first, second, first, second, result(content=content)]) as run:
            hits = tools.query_context_symbols(self.layout.context_dir,
                ["Trie.parseText", "Trie.parseText(String)"], {"context_tool_v2_py": "context_tool.py"})
        self.assertNotIn("PayloadTrie", hits[0]["detail"])
        self.assertIn("p.Trie#parseText(int)", hits[0]["detail"])
        self.assertIn("correct", run.call_args.args[0])
        self.assertEqual(hits[1]["detail"], content)

    def test_compact(self):
        path = self.layout.materials / "sample.json"
        data = {"内容": ["  keep spaces  ", {"nested": ["x", "x"]}]}
        write_json(path, data)
        text = compact_material(path)
        self.assertEqual(json.loads(text), data)
        self.assertLess(len(text.encode()), path.stat().st_size)
