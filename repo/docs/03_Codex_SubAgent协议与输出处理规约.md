# 03 Codex SubAgent 调用协议与输出处理规约

本规约定义总控脚本如何驱动无状态 Codex SubAgent，以及收到 SubAgent 输出后执行的确定性处理步骤。

---

## 一、支持的两套执行协议（由 `task_config.json` 中 `codex.mode` 切换）

### 1. `codex.mode = "cli"`（默认推荐：全自动、零工具往返税）
`orchestrator/codex_runner.py` 通过标准输入直接喂入切片文本，开启临时会话、只读沙箱与 JSON Schema 强约束：

```powershell
codex exec `
  --skip-git-repo-check `
  --ephemeral `
  --sandbox read-only `
  --color never `
  -C <RUN_DIR> `
  --output-schema <SCHEMA_JSON> `
  -o <RESPONSE_JSON> `
  - < <PACKET_MD>
```
- 每次调用耗时、包字节数、重试次数与退出码自动追加记录到 `<RUN_DIR>/logs/agent_metrics.jsonl`（原始命令行日志保存在 `logs/codex/`），可结合 `ccusage` 进行精确成本核算。

### 2. `codex.mode = "chat_handoff"`（兼容无 CLI 环境：桌面客户端内置 SubAgent）
当设为 `"chat_handoff"` 时，总控自动跑完所有前置纯程序步骤与切片生成，并在 `<RUN_DIR>/work/handoff_prompts/` 下生成标准化短指令清单（`*_handoff.md` / `*_handoff.json`）。桌面端主会话按清单派发内置 SubAgent 写回 `responses/*.json` 后，再次执行同一条 `orchestrator.py` 命令即可自动断点接续完成装配与编译实跑。

---

## 二、三类 SubAgent 任务的数据契约

| 调用阶段 | 输入包路径 | 强制 JSON Schema | 输出文件路径 |
| --- | --- | --- | --- |
| **Step 4 骨架生成** | `work/05-cangjie-skeleton/packets/<Class>_skeleton_packet.md` | `orchestrator/schemas/skeleton_response.schema.json` | `work/05-cangjie-skeleton/responses/<Class>_skeleton_response.json` |
| **Step 6 Batch 翻译** | `work/07-fragment-translation/batches/Bxxx_packet.md`（单包 3–10 KB） | `orchestrator/schemas/batch_response.schema.json` | `work/07-fragment-translation/responses/Bxxx_response.json` |
| **Step 9 单槽位重译** | `work/08-runtime-build/fix_packets/R<N>_<slot>_packet.md` | `orchestrator/schemas/fix_response.schema.json` | `work/08-runtime-build/fix_packets/R<N>_<slot>_response.json` |

---

## 三、SubAgent 输出的 5 道确定性处理规则

1. **JSON 完整性检查与自动退避重试**：检查文件非空与合法 JSON；遇瞬时限流自动指数退避重试（默认最多 2 次）。
2. **按 `slot_id` 拆包与漏翻差集保留**：已返回的有效槽位立即独立落盘，绝不因同批个别槽位漏翻而作废整批；缺失槽位留在待办队列下一轮自动小批补齐。
3. **三态分流与静态清洗**：
   - `status == "ok"`：剥离多余代码块围栏与外层重复 `func` 壳；拒绝空实现或含 `FRAGMENT_` / `SKELETON_PLACEHOLDER` 残留的代码；清洗并校验仓颉 1.2.0 `imports`（支持 `org::pkg.*`、`pkg.{A, B}`、`as`）；检测原 Java 有断言而译文无仓颉断言宏时打上 `weak_assertion_flag`。
   - `status == "need_context"`：读取 `queries` 列表，自动调用 `context_tool.py search/read` 检索定义并注入下一轮补查包（上限 2 轮，超限自动转 `deferred`）。
   - `status == "blocked"`：记录不可迁移原因至 `work/state.json`（最终汇总到 `results/reports/slot_status.json`）。
4. **保缩进装配、受阻隔离与行号表生成**：合并去重 `imports`（记录每条 `import` 来源槽位）；按占位符所在行前导空格对齐缩进；将 `blocked`/`deferred` 槽位的空壳方法安全注释隔离以确保同测试类其余方法正常编译；生成 1-based 起止行号表 `work/07-fragment-translation/slot_lines.json`，并将干净的最终 `.cj` 测试文件同步发布至 `results/tests/`。
5. **编译/运行对账与单槽位熔断重译**：`cjc` 编译报错通过 `slot_lines.json` 毫秒级反推具体 `slot_id`，仅对失败槽位生成修复包（上限 2 轮，连续相同报错立即熔断；若模型判定 `verdict == "target_behavior_diff"`，严禁削弱断言，直接归档为目标业务库行为差异）。
