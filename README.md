# Java → 仓颉测试迁移统一架构仓库（`repo`）

仓颉独立测试上下文：[cj_native](cj_native/README.md)，输入本端源码与SDK，支持 generate/list/read/verify，不依赖Java或覆盖率。本轮范围和未完成项见[评估报告](docs/native/开发评估报告.md)。

可选双端覆盖率证据入口：[coverage_adapter](coverage_adapter/README.md)。Java 使用 JaCoCo，仓颉使用 cjcov 和可选 LLVM gcov；默认关闭，不改变静态选材或两层材料，完整用法见[使用说明](docs/coverage/使用说明.md)。

R06 独立静态工具入口：[`python -m r06`](r06/README.md)。输入 Java 工程或冻结索引，输出片段源码、必要源码上下文和语义补充，以及按需查询的完整材料；不依赖模型、目标骨架或总控。见 [控制与命令](docs/r06/01_控制流程与命令行.md)、[算法与双层材料](docs/r06/02_算法与材料结构.md)、[配置和片段协议](docs/r06/03_配置与片段接口.md)。研发恢复入口为 [R06_DEVELOPMENT_STATE.md](R06_DEVELOPMENT_STATE.md)。下文为保留的整体翻译系统兼容说明。

JTCC 最新入口：[R05 工具调用、材料格式和交付文件用途](docs/R05_工具使用与交付文件说明.md)。R05 保留 R04 接线和默认格式，增加可选阅读视图；验收与限制见 [阶段报告](docs/R05_阶段成果与诊断报告.md)。

JTCC R04 V3 接在原骨架提取器后面，给骨架阶段补充声明上下文，给片段阶段提供完整必读材料。大家使用时先看 [工具使用、总控调用和文件用途](docs/JTCC_使用与总控调用说明.md)；参数和边界见 [详细手册](docs/USAGE_STATIC_RELEASE.md)。无模型、无业务测试的准备入口是 `prepare-static` / `batch-static`。本轮目标交付分支为 `蒋逸舟week13`，实际结果以验收记录为准。

本仓库将团队此前分散在不同分支的工具与新增的总控、切片、运行验证及反馈重翻译模块统一收口，采用**四大纯 ASCII 根目录**标准布局，支持**一条命令端到端运行、断点续跑与分模块独立优化**。

---

## 一、四大根目录标准布局（`D:/cj-platform/`）

```text
D:/cj-platform/
├── env/                        # 1. ENV_ROOT：离线执行环境（JDK 17、Cangjie 1.2.0、stdx、Python、ast_dump、JARs）
├── repo/                       # 2. REPO_ROOT：本代码仓库（薄总控 + 新增补齐工具 + 原样复用的现有工具）
│   ├── configs/                #    便携相对路径配置（env_profile.json + 8 组项目 task_config.json）
│   ├── orchestrator/           #    唯一总控入口与 6 个新增补齐工具（前置门控、Batch切片、运行验证、反馈重译等）
│   ├── tools/                  #    原样复用的 8 个现有核心工具（含各自 GitHub 原版单元测试，供成员继续优化）
│   └── docs/                   #    架构说明、各工具接口规约与队友优化指南、SubAgent 协议规约
├── benchmarks/                 # 3. BENCH_ROOT：只读 8 组双语评测项目输入（projects/01-jsoup ... 08-base32）
└── runs/                       # 4. RUN_DIR：纯 ASCII 运行目录，每轮固定拆为 results/（最终结果）、work/（中间产物与断点）、logs/（日志审计）
```

> `configs/` 中全部采用**相对路径**（`../../env`、`../../benchmarks`、`../../runs`），团队成员将整个 `cj-platform` 放到任意纯英文路径下均可直接运行，无需逐个改绝对路径。

---

## 二、3 分钟快速运行（PowerShell）

```powershell
cd D:\cj-platform\repo
$PY = "..\env\python\python.exe"

# 1. 仅跑 Step 0 前置门控与 C03 签名自动抽取（0 Token，几秒验通环境与过滤效果）
& $PY orchestrator\orchestrator.py preflight --config configs\task_06_caverphone.json

# 2. 跑完所有纯程序备料阶段（Step 0 前置过滤 + Step 1 Java 骨架 + Step 2 上下文 v2/按需覆盖 + Step 3 Java 基准）
& $PY orchestrator\orchestrator.py prepare --config configs\task_06_caverphone.json

# 3. 全流程自动运行（含无状态 Codex SubAgent 骨架生成、Batch 翻译、编译实跑与报错单槽位重译；中断后原命令续跑）
& $PY orchestrator\orchestrator.py run --config configs\task_06_caverphone.json

# 4. 附加运行轻量变异故障检出测试 / 查看当前进度状态
& $PY orchestrator\orchestrator.py mutate --config configs\task_06_caverphone.json
& $PY orchestrator\orchestrator.py status --config configs\task_06_caverphone.json
```

---

## 三、团队协作阅读导航（必读）

1. **[01_总体架构与数据流说明.md](docs/01_总体架构与数据流说明.md)**：了解 Step 0 → Step 9 完整流水线与 `<RUN_DIR>` 输出目录约定。
2. **[02_各工具接口规约与队友优化指南.md](docs/02_各工具接口规约与队友优化指南.md)**：**（队友开发必看）** 逐个模块写清当前调用命令、输入输出 JSON 字段、**不可破坏的接口兼容红线**以及推荐优化清单与单测命令。
3. **[03_Codex_SubAgent协议与输出处理规约.md](docs/03_Codex_SubAgent协议与输出处理规约.md)**：了解无状态 `codex exec` / 桌面端 `chat_handoff` 调用协议、3–10 KB 切片模板与 5 道输出清洗回填规则。
4. **[tools/README.md](tools/README.md)**：`tools/` 下 8 个原样复用工具的来源版本与单元测试回归命令。
