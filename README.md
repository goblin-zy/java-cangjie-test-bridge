# 独立仓颉骨架翻译工具（`cangjie-skeleton-translator`）提交审查包

> **给组长的 30 秒速览**
>
> 1. **已完成解耦**：原来散落在 `orchestrator/`、`fragment-translation/`、`skeleton-checker/` 三处的骨架翻译逻辑，已全部收口为独立目录 `cangjie-skeleton-translator/`。
> 2. **彻底零耦合**：新工具只依赖 Python 标准库，**不导入 `orchestrator/`，也不导入 `fragment-translation/`**。后续重写或删除片段翻译工具，不会影响本工具一行代码。
> 3. **已做真实试跑并当场修掉一处筛选缺陷**：今天（2026-12-15 20:36–20:59）用独立工具现场实跑了 **`06-caverphone`（整类模式）** 和 **`03-jmustache`（超大类 6 分片模式）**，期间发现并修复了“仅按去方法体骨架筛 C03 Top-35 导致 3 个并发方法误标受阻”的缺陷，修复重跑后 `03-jmustache` 达到 **134/134 全部 `passed`（0 受阻、0 错误）**。

---

## 本目录里有什么？

```text
cangjie-skeleton-translator-submit/
├── README.md                                # 本页：审查导航与一键复验命令
├── cangjie-skeleton-translator/             # 【直接可提交的独立工具本体】
│   ├── README.md                            #   工具自身命令行与接口说明
│   ├── skeleton_translator.py               #   核心入口：打包、超大类分片、响应合并落盘、独立 CLI
│   ├── skeleton_parts.py                    #   大类分片代码合并器（已从 fragment-translation 迁出）
│   ├── check_skeleton.py                    #   原版骨架结构检查器（代码一字未改，完整并入）
│   ├── prompts/skeleton_prompt.md           #   唯一生效的骨架翻译提示词（不再与总控重复）
│   ├── schemas/skeleton_response.schema.json#   模型返回 JSON Schema 契约
│   └── docs/                                #   原版两份骨架翻译提示词归档参考
├── docs/                                    # 【写给组长看的说明文档】
│   ├── 01_工具说明与解耦方案.md              #   为什么这样拆、改前改后对比、怎么跟片段翻译交接
│   └── 02_现场真实试跑报告.md                #   两组真实试跑的完整过程、产出摘录与真实问题观察
└── trial-runs/                              # 【两组今天现场实跑的完整数据】
    ├── 01-caverphone-live/                  #   整类翻译 + 受阻项记录（2 包 / 71 秒 / partial / 0 错误）
    └── 02-jmustache-live/                   #   超大类 6 分片合并（7 包 / 134/134 全通过 / passed / 0 错误）
```

---

## 推荐阅读顺序（约 3 分钟）

1. **想直接上手调用/接进总控** → 看 **[cangjie-skeleton-translator/README.md](cangjie-skeleton-translator/README.md)**（含输入目录要求、4 个输入 JSON 样例、4 步完整 CLI 命令与 Codex 调用命令、模型返回样例、退出码、Python 接入代码与报错速查）；
2. **想看解耦思路与前后对比** → 看 **[docs/01_工具说明与解耦方案.md](docs/01_工具说明与解耦方案.md)**；
3. **想看本次现场真实试跑结果** → 看 **[docs/02_现场真实试跑报告.md](docs/02_现场真实试跑报告.md)**（含 `06-caverphone` 和 `03-jmustache` 134/134 全通过实测数据与骨架代码摘录）。

---

## 本地 1 秒复验（无需再调大模型）

两组试跑目录内保留了完整输入与今天现场拿到的真实模型响应，可以直接运行下方命令复验合并与校验逻辑：

```powershell
$PY = "D:\cj-platform\env\python\python.exe"

# 复验 03-jmustache 超大类 6 分片合并与结构检查
& $PY -B cangjie-skeleton-translator\skeleton_translator.py --run trial-runs\02-jmustache-live --action apply
& $PY -B cangjie-skeleton-translator\skeleton_translator.py --run trial-runs\02-jmustache-live --action check --target-source D:\cj-platform\benchmarks\projects\03-jmustache\input\cangjie

# 复验 06-caverphone 整类落盘与结构检查
& $PY -B cangjie-skeleton-translator\skeleton_translator.py --run trial-runs\01-caverphone-live --action apply
& $PY -B cangjie-skeleton-translator\skeleton_translator.py --run trial-runs\01-caverphone-live --action check --target-source D:\cj-platform\benchmarks\projects\06-caverphone\input\cangjie
```
