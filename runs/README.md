# `runs/` 运行记录与产物目录说明

## 一、为什么不把完整 `runs/` 全部上传到 GitHub？

- `runs/` 属于本地运行时的动态输出目录，其中的 `work/` 与 `logs/` 包含编译生成的 `.class`、仓颉可执行文件（`.exe` / `.dll`）、工具缓存、大型静态索引 JSON 及模型调用日志（单项目可达数百 MB 至 GB 级），**不纳入 Git 版本控制**；
- 仅对已完成试跑的项目保留轻量的 `results/` 最终交付区（`summary_report.md`、仓颉测试代码 `tests/*.cj` 与结构化评测报告 `reports/*.json`），通过 `.gitignore` 白名单按需上传存档。

---

## 二、单次运行的三分区标准结构

当执行完某次任务（例如 `runs/02-aho-corasick/run-01/`）后，目录会自动组织为以下三个清晰分区：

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
├── work/                            # 【中间产物与断点区】流水线内部流转与断点续跑
│   ├── state.json                   #   阶段状态机（中断后重新运行自动续跑）
│   ├── task_config.snapshot.json    #   本轮冻结的配置快照
│   ├── translation_config.json      #   工具兼容配置
│   ├── 00-preflight/                #   Step 0：C03 签名（cangjie_symbols.json）与测试筛选清单
│   ├── 01-java-baseline/            #   Step 3：Java 编译产物与 JUnit 原始报告
│   ├── 02-java-skeleton/            #   Step 1：Java 骨架与 members.json
│   ├── 03-context/                  #   Step 2：静态索引、suites/ 与按需覆盖 coverage.jsonl
│   ├── 05-cangjie-skeleton/         #   Step 4：仓颉骨架、分片响应、member_mapping.json 与校验报告
│   ├── 07-fragment-translation/     #   Step 5–7：Batch 请求包、响应、单槽译文与 slot_lines.json
│   └── 08-runtime-build/            #   Step 8–9：临时编译包、变异体与单槽修复包
│
└── logs/                            # 【日志与审计区】排错与性能分析
    ├── events.jsonl                 #   供 Web 工作台实时推送的生命周期事件流
    ├── agent_metrics.jsonl          #   每次 SubAgent 调用耗时、字节数、重试与挽救记录
    ├── java_javac.log / java_junit.log
    ├── cjc_compile.log / cangjie_run.log
    ├── check_skeleton.log / context_build.log
    └── codex/*.codex.log            #   Codex CLI 原始日志
```
