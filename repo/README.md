> 新版入口见[根目录](../README.md)及[七模块设计](docs/架构设计.md)。下文是旧版参考，断点恢复和工作台支持不适用于新版。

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
│   ├── tools/                  #    翻译、验证和辅助工具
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

# 1. 仅发现 Java 测试和辅助文件
& $PY orchestrator\orchestrator.py discover --config configs\task_06_caverphone.json

# 2. 测试发现、Java 骨架、上下文采集与材料子代理
& $PY orchestrator\orchestrator.py prepare --config configs\task_06_caverphone.json

# 3. 全流程自动运行（含无状态 Codex SubAgent 骨架生成、Batch 翻译、编译实跑与报错单槽位重译；中断后原命令续跑）
& $PY orchestrator\orchestrator.py run --config configs\task_06_caverphone.json

# 4. 附加运行轻量变异故障检出测试 / 查看当前进度状态
& $PY orchestrator\orchestrator.py mutate --config configs\task_06_caverphone.json
& $PY orchestrator\orchestrator.py status --config configs\task_06_caverphone.json
```

---

## 三、文档导航

1. **[01_总体架构与数据流说明.md](docs/01_总体架构与数据流说明.md)**：测试发现至反馈修复 完整流水线与 `<RUN_DIR>` 三分区约定。
2. **[02_各工具接口规约与队友优化指南.md](docs/02_各工具接口规约与队友优化指南.md)**：各工具输入输出契约、兼容红线与回归测试。
3. **[03_Codex_SubAgent协议与输出处理规约.md](docs/03_Codex_SubAgent协议与输出处理规约.md)**：无状态 `codex exec` / 桌面端交接协议与 5 道输出清洗规则。
4. **[04_运行验证模块说明.md](docs/04_运行验证模块说明.md)**：`runtime_verifier.py` 编译执行、7 档对账与轻量变异验证详解。
5. **[tools/README.md](tools/README.md)**：`tools/` 下全部 11 个工具模块的流水线位置与回归测试导航。

项目任务书的字段、生成方式和核对要求见 [配置说明](configs/README.md)。工具按 [翻译、验证和框架辅助](tools/README.md) 三类组织。

## 项目约定 4.0

`discover` 只依赖 Java 输入确定测试范围，显式清单优先。自动模式按测试目录和源代码标记识别入口，并追踪测试辅助文件。目标接口缺失不会缩小翻译范围。切换旧版运行时使用新的运行目录，避免复用旧骨架和旧响应。

`prepare` 在 Java 骨架和上下文准备后运行完整的项目材料阶段。请按 [工具说明](tools/translation/project-materials/src/README.md) 为配置中的 Python 准备 Pydantic 和 Java 解析助手，确认 JDK 与 `cj_ast_dump` 路径。`chat_handoff` 模式按 `work/handoff_prompts/project_materials_handoff.md` 完成贡献后重新执行 `prepare`，再处理上下文任务。输出见 `materials/project_materials.json`、`materials/project_materials.md` 和 `materials/target_signatures.json`。
