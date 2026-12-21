"""工具通过同步请求交接任务，进度写入现有事件日志。"""
from common import emit_event


class Handoff(Exception):
    """手工交接模式下，任务包已生成，等待外部响应。"""

    def __init__(self, result):
        self.result = result
        super().__init__(result.get("stage"))


class Channel:
    def __init__(self, run_dir, agents, materials):
        self.run_dir = run_dir
        self.agents = agents
        self.materials = materials

    def progress(self, stage, **details):
        emit_event(self.run_dir, "tool_progress", stage=stage, **details)

    def request_agents(self, stage, jobs, schema, **options):
        result = self.agents(stage, jobs, schema, **options)
        if result.get("failed"):
            raise RuntimeError(f"{stage} 子代理失败：{result['failed']}")
        if result.get("pending"):
            raise Handoff(result)
        return result

    def request_material(self, name, **params):
        return self.materials(name, **params)
