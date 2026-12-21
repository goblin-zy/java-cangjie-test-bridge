> 历史实验移至 [experiments](../experiments/README.md)。本目录仅用于本地新任务。

# `runs/` 运行记录与产物目录说明

## 一、为什么不把 `runs/` 上传到 GitHub？

- `runs/` 属于本地运行时的动态输出目录，包含编译生成的 `.class`、仓颉可执行文件、大量中间切片与模型调用日志；
- 每次执行迁移任务时由平台自动按 `<project_id>/run-XX/` 创建，不纳入 Git 版本控制。

---

## 二、单次运行的目录结构

当执行完某次任务（例如 `runs/02-aho-corasick/run-01/`）后，目录会自动组织为以下目录：

```text
runs/<project_id>/run-XX/
├── results/                         # 【最终交付区】查看迁移成果、答辩与评测只看这里
│   ├── summary_report.md            #   一页汇总报告（通过率、7 档分级、耗时、变异得分）
│   ├── tests/                       #   最终生成的仓颉测试代码（*_test.cj）
│   └── reports/                     #   结构化 JSON 评测报告
│       ├── comparison_report.json   #     Java vs 仓颉 7 档对账与可迁移通过率
│       ├── compile_report.json      #     cjc 编译结果与出错槽位诊断
│       ├── cangjie_run.json         #     仓颉实跑结果明细
│       ├── java_baseline.json       #     Java JUnit 原生基准结果
│       ├── slot_status.json         #     全部槽位状态台账
│       └── mutation_report.json     #     （执行 mutate 后生成）轻量变异故障检出报告
│
├── materials/                      # 通过 Schema 校验的项目约定与上下文 JSON
├── work/                            # 【中间产物与断点区】流水线内部流转与断点续跑
│   ├── state.json                   #   阶段状态机（中断后重新运行自动续跑）
│   ├── task_config.snapshot.json    #   本轮冻结的配置快照
│   ├── translation_config.json      #   工具兼容配置
│   ├── 01-test-scope/                #   Java 测试与辅助文件清单
│   ├── 02-java-skeleton/            #   Step 1：Java 骨架与 members.json
│   ├── 03-context/                  #   Step 2：静态索引、suites/ 与按需覆盖 coverage.jsonl
│   ├── 05-cangjie-skeleton/         #   Step 4：仓颉骨架、分片响应、member_mapping.json 与校验报告
│   ├── 07-fragment-translation/     #   Step 5–7：Batch 请求包、响应、单槽译文与 slot_lines.json
│   ├── context-coverage/           # 按需覆盖编译及 JaCoCo 原始产物
│   ├── material_agents/            # 材料子代理请求及原始响应
│   └── 08-runtime-build/            #   Step 8–9：Java 基准、仓颉编译包、变异体与单槽修复包
│
└── logs/                            # 【日志与审计区】排错与性能分析
    ├── events.jsonl                 #   供 Web 工作台实时推送的生命周期事件流
    ├── agent_metrics.jsonl          #   每次 SubAgent 调用耗时、字节数、重试与挽救记录
    ├── java_javac.log / java_junit.log
    ├── cjc_compile.log / cangjie_run.log
    ├── check_skeleton.log / context_build.log
    └── codex/*.codex.log            #   Codex CLI 原始日志
```

## 三、工作区中的文件何时使用

| 用途 | 文件或目录 |
| --- | --- |
| 后续阶段直接读取 | 前置筛选清单与 C03 签名、Java 成员表及骨架、上下文索引及套件、覆盖率索引、仓颉骨架与成员映射、单槽译文、槽位行号表 |
| 续跑和复核 | 状态与配置快照、子代理请求与响应、批次历史、验证及修复历史、JUnit 和 JaCoCo 原始报告 |
| 可重建的编译产物 | 工具缓存、覆盖率编译类、Java 基准编译类与仓颉编译工作包 |

保留续跑或复核所需的目录。可以在本次运行结束后清理可重建的编译产物，重新验证时由工具生成。
