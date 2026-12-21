"""片段工具自行组织基建批次、测试批次及缺失上下文补查。"""
from batch_slicer import pack_and_slice_batches, process_batch_responses
from common import ORCHESTRATOR_DIR


def translate_fragments(root, task, state, channel):
    while True:
        jobs = pack_and_slice_batches(root, task, state, channel.request_material)
        if not jobs:
            return
        stage = "07_batch_" + jobs[0]["batch_id"]
        channel.progress(stage, batches=len(jobs))
        # 仅在完整响应落盘后处理，正常结束和中断使用同一套补查规则。
        def consume(job):
            report = process_batch_responses(root, [job], state)
            for sid, queries in report["need_context"].items():
                if not channel.request_material("symbols", slot=sid, queries=queries):
                    state.update_slot(sid, status="deferred", note="补查未获得新证据，停止重复请求")

        try:
            channel.request_agents(stage, jobs, ORCHESTRATOR_DIR / "schemas/batch_response.schema.json",
                                   translation=True)
        except RuntimeError:
            from pathlib import Path
            for job in jobs:
                if Path(job["response"]).is_file():
                    consume(job)
            raise
        for job in jobs:
            consume(job)
