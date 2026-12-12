# Java → 仓颉自动化测试迁移平台（`cj-platform`）

本分支提供完整的 **Java → Cangjie (仓颉 1.2.0) 测试迁移与运行验证平台** 标准根目录结构，采用纯 ASCII 四分区设计，集成**命令行总控流水线**与**零 CDN 本地实时 Web 工作台**。

---

## 一、根目录结构

```text
cj-platform/
├── 启动工作台.bat              # Windows 一键双击启动本地 Web 工作台
├── env/                        # 离线执行环境（体积过大不入 Git，详见 env/README.md）
│   └── README.md
├── benchmarks/                 # 只读基准评测项目集（外部项目源码不入 Git，详见 benchmarks/README.md）
│   └── README.md
├── runs/                       # 运行产物与日志目录（按项目/轮次自动生成，不入 Git，详见 runs/README.md）
│   └── README.md
└── repo/                       # 平台全部源码、配置、前端与技术文档（完整托管在本仓库）
    ├── README.md
    ├── configs/                # 便携相对路径配置（env_profile.json + 8 组 task_config.json）
    ├── orchestrator/           # 纯总控调度层（orchestrator.py / common.py / codex_runner.py / tool_adapters.py / prompts / schemas）
    ├── tools/                  # 全部 11 个独立阶段工具（Step 0 → Step 9 完整归位）
    ├── ui/                     # 本地实时演示 Web 工作台（HTTP + SSE）
    └── docs/                   # 架构说明、队友工具接口规约、SubAgent 协议与运行验证文档
```

> **为什么 `env/`、`benchmarks/`、`runs/` 只保留 `README.md`？**  
> 三者分别属于超大二进制工具链（~1.16 GB）、外部第三方评测代码库与本地运行产物，已通过根目录 `.gitignore` 排除，避免撑爆 Git 仓库；每个目录内均附详细 `README.md` 说明获取与摆放方式。

---

## 二、快速上手

1. **拉取本仓库到纯英文（ASCII）路径**（如 `D:\cj-platform`），避免仓颉 `cjc`/`cjpm` 对中文路径不兼容。
2. **准备本地环境与项目**：分别参照 [env/README.md](env/README.md) 与 [benchmarks/README.md](benchmarks/README.md) 放置工具链与基准项目（或修改 `repo/configs/env_profile.json` 指向本机已安装路径）。
3. **启动方式**：
   - **可视化 Web 工作台**：直接双击根目录 `启动工作台.bat`（或 `repo/ui/start_ui.bat`）。
   - **命令行端到端运行**：详见 [repo/README.md](repo/README.md)。

---

## 三、核心文档索引

- [平台代码仓库说明](repo/README.md)
- [01 总体架构与数据流说明](repo/docs/01_总体架构与数据流说明.md)
- [02 各工具接口规约与队友对接清单](repo/docs/02_各工具接口规约与队友优化指南.md)
- [03 Codex SubAgent 协议与输出处理规约](repo/docs/03_Codex_SubAgent协议与输出处理规约.md)
- [04 运行验证模块说明](repo/docs/04_运行验证模块说明.md)
- [tools/ 11 个独立工具导航](repo/tools/README.md)
