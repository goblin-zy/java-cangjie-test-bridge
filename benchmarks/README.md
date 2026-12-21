> 本分支随附八组基准源码与资源，各自的 LICENSE、NOTICE 和交付说明保存在子目录。03 用于主试跑，02 用于静态回归。下文关于外部分发的描述属于旧版。

# `benchmarks/` 基准测试项目目录说明

## 一、为什么不把 `benchmarks/` 上传到 GitHub？

1. **外部开源代码与归属清晰**：本目录下存放的是多个第三方 Java 与仓颉开源对照项目（各自带有独立的开源协议与大量测试资源文件），不应混入平台自身的代码仓库。
2. **保持仓库轻量化**：将只读输入数据集与平台源码解耦，方便随时增删或替换待迁移项目。

---

## 二、标准目录布局

[../repo/configs/](../repo/configs) 中预置的 8 份 `task_XX_*.json` 默认按如下路径读取只读双语源码：

```text
benchmarks/
└── projects/
    ├── 01-jsoup/
    │   └── input/
    │       ├── java/       # 原 Java 项目源码（含 src/main/java 与 src/test/java）
    │       └── cangjie/    # 目标仓颉业务项目源码（含 cjpm.toml 与 src/*.cj）
    ├── 02-aho-corasick/
    │   └── input/{java, cangjie}
    ├── 03-jmustache/
    │   └── input/{java, cangjie}
    ├── 04-chardet/
    │   └── input/{java, cangjie}
    ├── 05-diff-utils/
    │   └── input/{java, cangjie}
    ├── 06-caverphone/
    │   └── input/{java, cangjie}
    ├── 07-levenshtein/
    │   └── input/{java, cangjie}
    └── 08-base32/
        └── input/{java, cangjie}
```

---

## 三、如何接入新的待迁移项目？

1. 按上面格式将新项目的 Java 与仓颉业务源码分别放入 `benchmarks/projects/<project_id>/input/java/` 和 `input/cangjie/`；
2. 复制一份 `repo/configs/task_06_caverphone.json` 并修改其中的 `project_id`、`paths.java_project`、`paths.cangjie_business` 和 `paths.run_dir`；
3. 重新启动 Web 工作台或通过 `orchestrator.py run --config ...` 运行即可自动识别。
