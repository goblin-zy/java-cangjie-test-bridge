# SA 框架接入说明

默认从 repo 目录使用 Python 3.10+。完整运行命令供后续试跑时使用。

```powershell
python orchestrator/orchestrator.py run --config configs/task_06_caverphone.json
```

先在任务配置里选择未使用的 ASCII 路径作为 paths.run_dir。完整 run 不恢复历史任务，也不覆盖已有目录。配置中的相对路径分别以任务文件、环境文件所在目录为准。沿用 codex.mode=cli 和 concurrency。translation_model 未设置时沿用 draft_model，再由 CLI 使用默认模型。chat_handoff 仅导出待交接包并返回 2，完整 run 不支持从中断点继续。

## 七个模块

| 文件 | 入口与职责 |
|---|---|
| orchestrator.py | Pipeline 控制并行准备、骨架检查、翻译装配与复验 |
| tool_adapters.py | call 统一调用，Python 函数直接接入，外部命令处理路径、参数和退出码 |
| codex_runner.py | agent_dispatcher 绑定任务配置，按批次并发启动、收集响应或交接 |
| materials.py | Materials 管理本轮材料位置，把可用路径写入 materials/index.json |
| material_scheduler.py | 统一获取材料、组织五类模型输入包、补查 Java 符号 |
| communication.py | Channel 提供进度、模型请求与材料请求，结果同步返回 |
| common.py | 配置、目录、读写、日志、进程与结果汇总 |

覆盖率工具与运行验证共用 [Java 测试构建函数](../tools/support/java_test_build.py)。UI 暂未适配。

骨架翻译使用 [独立工具](../tools/translation/cangjie-skeleton-translator/README.md)（feat/skeleton-translator，871e196）。SA 调用时统一使用 orchestrator/prompts 和 schemas，工具自带文件仅供单独运行。调度器将提示词、装配约束与规则摘要写入 shared_prompt.md，调用工具原生打包函数。检查仍走配置中的 check_skeleton_py。

重翻译通过验证报告、日志和槽位文件获取反馈。仓颉导入清洗、断言识别和日志匹配规则共用 [cangjie_text.py](../tools/support/cangjie_text.py)。

## 材料调度

工具决定处理哪些单元，通过 `channel.request_material(...)` 向 `material_scheduler.py` 请求材料包。调度器读取材料、组合正文并写出输入包，返回任务列表。调用方将列表交给 `channel.request_agents(...)`，自行处理模型响应。

| 请求 | 工具负责 | 调度器交付 |
|---|---|---|
| `project_packets` | 扫描、生成草稿与证据分片，合并和检查贡献 | 按模块组织的证据与跨模块候选 |
| `context_packets` | 解析、导出套件、检查并合并分析结果 | 每个测试类的上下文正文、目标签名和可用覆盖记录 |
| `skeleton_packets` | 确定成员分片及槽位编号，应用并检查骨架 | 骨架、成员、项目约定、规则和签名 |
| `fragment_packets` | 先处理基建，再按方法数和行数切分片段 | 每批的原文、骨架、已译辅助成员、项目约定、规则和补查结果 |
| `fix_packets` | 定位问题槽位、归纳错误、应用修复 | 每个槽位的原文、当前译文、反馈及相关签名 |

`fragment_inputs` 为分批提供成员表、映射和目标证据。分批后将这些输入与单元列表一起交给调度器，避免重复读取。普通材料仍可单独按名称查询路径。所有打包函数集中在调度模块，工具目录无需添加材料规则文件。

## 执行顺序与工具边界

项目约定工具用 `query` 获取文件和模块，用 `packet` 导出证据。调度器按清单读取各分片后，为每个模块生成一个 `work/project_materials/analysis_N.md`，内含该模块可审阅正文和跨模块候选、引用所需的证据。模型不需要自行打开本地文件。工具保留各模块原始响应；同号不同内容的问题另存为带新编号的补充说明，原记录保留。标有成员的引文若行号越界，只收窄到该成员与原行号的交集，引文原文不变。完成范围核对后统一执行 `merge --mark-complete`、`check --live` 和导出。

CLI 模式将输入交给所配置的模型服务。请确认项目允许使用源码，输入包与日志均可能包含源码。任务配置可用 `codex.stage_timeouts` 按阶段指定秒数，例如 `{"project_materials": 600}`，未指定的阶段沿用原有预算。CLI 继承启动进程的代理环境变量。

调度器按测试类读取上下文工具导出的 `agent_context.json`，将正文、来源、目标签名和可用的覆盖记录写入 `work/03-context/analysis/<类名>.md`，模型无需访问文件系统。每个类的响应分别保存。全部获得带证据的发现后才发布 `materials/context.json`。输入包和日志同样可能包含源码。

1. 发现输入后，同时生成项目约定、提取 Java 骨架、解析 Java 源码。上下文入口可选 --members-ready，在导入成员表时再等待，沿用工具的来源和 original_body 校验。拿到项目签名及 Java 上下文后生成上下文摘要。
2. 骨架使用装配约束、规则摘要和签名。骨架检查为 passed，或为 partial 且结构错误为 0、受阻成员均写明原因、仍有有效槽位时进入填充；受阻成员记为 blocked 槽位并保留在原范围分母。需要严格门禁时配置 policy.skeleton_partial="block"。片段读取共享设施、装配约束、特殊处理及按批选择的接口和规则。
3. 装配后并行验证。Java 基线每次 verify 只生成一次。两路结果收齐才做修复，运行诊断优先，静态反馈按 slot_id 补充。只应用有效槽位响应，重新装配后再走两路。默认最多两轮，由 codex.max_fix_rounds 调整。没有可修复槽位或有效改动时保留当前译文并报告。
4. 分步入口保留 discover、prepare、skeleton、translate、assemble、verify、mutate、status。分步命令仅供同一输入、同一目录内调试。输入变化请使用新目录。

工具接入示例见 tools/translation 下的 project_workflow.py、context_workflow.py 和 fragment_workflow.py。工具可多次调用 channel.request_agents(stage, jobs, schema)，每个 job 指定 packet 和 response 文件，按响应文件收集结果。普通材料用 channel.request_material("project") 等返回路径。片段缺少 Java 定义时用 channel.request_material("symbols", slot=sid, queries=queries)，复用已有查询，缺失时调用上下文工具并保存 extra_context.json。符号补查按类名、成员名和参数签名匹配。存在多个候选时返回完整候选名，下一轮可用 `包名.类名#方法名(参数类型)` 消歧。其他必需交付物由上游产生，缺失时报告位置。

## 静态验证接入与结果

现有 static_validation_py 是多阶段工具，仍需分侧会话和仓颉上下文。可选环境字段 static_driver_py 指向负责该流程的 Python 驱动，调用约定为 python driver.py request.json response.json。每轮请求放在 work/08-runtime-build/review-*/round_*/，列出本轮译文和材料路径。路径指向工作文件，驱动必须在返回前完成读取，不能改写译文。驱动负责获取或更新仓颉上下文。旧 policy.static_validation=on_warning 不再控制是否启动静态分支。

响应示例

```json
{"status":"failed","issues":[{"slot_id":"C001_S001","message":"遗漏异常断言"}]}
```

允许 passed、failed、incomplete。无法定位的问题可省略 slot_id，保留报告。未配置驱动时为 unavailable，仍执行运行验证。综合通过返回 0，存在未解决错误返回 1，仅静态未完成或等待交接返回 2。结果见 results/tests、results/reports/verification.json、results/summary_report.md，轮次记录见 work/08-runtime-build/verification_history.json。当前未进行试跑，实际工具联通性待确认。

## 用量和耗时控制

- codex.usage_limits 同时指定 packet_bytes、per_call、total。启用后串行调用，每次预留 per_call，日志缺少用量、超限或额度不足时停止派发。用量取自本次目录 logs/agent_metrics.jsonl 的 tokens_used，CLI 退出后才能计量，不能硬截断已发送的请求。多个目录的消耗需合计。
- policy.context_static_only 使用各套件的程序索引和按需查询，跳过上下文模型摘要。policy.coverage_workers 设置独立 Java 进程的并行数，默认 1。
- policy.project_static_only 仅在程序事实足够时使用，保留 program_draft 状态。需要审查补充时可指定 policy.reviewed_project_dir 为原项目约定工作目录绝对路径，复查配置、草稿、原始索引与源文件后再导出。两项均不指定则照常进行模型审查。
