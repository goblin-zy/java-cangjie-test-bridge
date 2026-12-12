# Java → 仓颉测试迁移统一架构仓库（`repo`）

本仓库按**总控与工具解耦**的架构组织，将调度引擎留在 `orchestrator/`、全部 11 个独立阶段工具统一归入 `tools/`、实时答辩工作台放在 `ui/`，配合四大纯 ASCII 根目录布局，支持**一键可视化演示、命令行端到端运行、断点续跑与分模块独立维护**。

---

## 一、四大根目录标准布局（`D:/cj-platform/`）

```text
D:/cj-platform/
├── 启动工作台.bat              # 一键双击启动本地 Web 工作台
├── env/                        # 1. ENV_ROOT：离线执行环境（JDK 17、Cangjie 1.2.0、stdx、Python、ast_dump、JARs）
├── repo/                       # 2. REPO_ROOT：本代码仓库
│   ├── configs/                #    便携相对路径配置（env_profile.json + 8 组项目 task_config.json）
│   ├── orchestrator/           #    纯总控调度层（orchestrator.py、common.py、codex_runner.py、tool_adapters.py、prompts/、schemas/）
│   ├── tools/                  #    11 个独立工具模块（按 Step 0–9 完整覆盖）
│   ├── ui/                     #    零 CDN 本地实时演示 Web 工作台（HTTP + SSE）
│   └── docs/                   #    架构说明、工具接口规约、SubAgent 协议与运行验证说明
├── benchmarks/                 # 3. BENCH_ROOT：只读 8 组双语评测项目输入（projects/01-jsoup ... 08-base32）
└── runs/                       # 4. RUN_DIR：纯 ASCII 运行目录（每轮固定分为 results/、work/、logs/）
```

> `configs/` 中全部采用**相对路径**（`../../env`、`../../benchmarks`、`../../runs`），将整个 `cj-platform` 放到任意纯英文路径下均可直接运行。

---

## 二、快速启动

### 方式 1：一键启动 Web 工作台（推荐答辩与交互运行）
直接双击根目录的 `启动工作台.bat`（或 `repo/ui/start_ui.bat`），浏览器会自动打开本地工作台。

### 方式 2：命令行运行（PowerShell）

```powershell
cd D:\cj-platform\repo
$PY = "..\env\python\python.exe"

# 1. 仅跑 Step 0 前置门控与 C03 签名自动抽取（0 Token）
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

## 三、文档导航

1. **[01_总体架构与数据流说明.md](docs/01_总体架构与数据流说明.md)**：Step 0 → Step 9 完整流水线与 `<RUN_DIR>` 三分区约定。
2. **[02_各工具接口规约与队友优化指南.md](docs/02_各工具接口规约与队友优化指南.md)**：各工具输入输出契约、兼容红线与回归测试。
3. **[03_Codex_SubAgent协议与输出处理规约.md](docs/03_Codex_SubAgent协议与输出处理规约.md)**：无状态 `codex exec` / 桌面端交接协议与 5 道输出清洗规则。
4. **[04_运行验证模块说明.md](docs/04_运行验证模块说明.md)**：`runtime_verifier.py` 编译执行、7 档对账与轻量变异验证详解。
5. **[tools/README.md](tools/README.md)**：`tools/` 下全部 11 个工具模块的流水线位置与回归测试导航。
