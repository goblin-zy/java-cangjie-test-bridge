# `env/` 离线执行环境说明

## 一、为什么不把 `env/` 上传到 GitHub？

1. **体积与 GitHub 单文件硬限制**：本机完整 `env/` 目录未压缩约 **1.16 GB**，其中 `jdk17/lib/modules` 单文件达 **122.5 MB**，直接超过 GitHub 普通仓库 **100 MB** 单文件推送上限。
2. **平台相关二进制文件**：包含 Windows 可执行文件、DLL 与编译器套件，不适合进入源码版本控制，建议通过网盘 / 群文件 / GitHub Releases 压缩包（`env.zip`）分发，或复用本机已安装工具链。

---

## 二、目录结构与所需组件清单

平台默认通过 [../repo/configs/env_profile.json](../repo/configs/env_profile.json) 按相对路径读取以下 6 个子目录：

```text
env/
├── cangjie/        # (~818 MB) 仓颉编译器 SDK 1.2.0（含 bin/cjc.exe 与 runtime/lib/windows_x86_64_cjnative/*.dll）
├── stdx/           # (~23 MB)  仓颉 1.2.0 对应的 stdx 扩展库（如 stdx.serialization / stdx.encoding 等）
├── jdk17/          # (~179 MB) JDK 17（含 bin/java.exe、bin/javac.exe，用于编译运行 Java 基准与骨架提取器）
├── python/         # (~47 MB)  Python 3.10+ 便携运行环境（标准库即可运行总控、工具与 Web 工作台，无第三方 pip 依赖）
├── pm-ast/         # (~3 MB)   仓颉 AST 导出可执行程序 ast_dump.exe（供 Step 0 0-Token 抽取 C03 签名）
└── jars/           # (~90 MB)  JUnit Console、JaCoCo 及 8 组基准测试所需的 Java 依赖 JAR
```

此外，命令行需能调用已登录的 **Codex CLI**（默认 `codex`，可在 `env_profile.json` 的 `codex_bin` 中修改）。

---

## 三、`pm-ast/ast_dump.exe` 如何自行编译？

`ast_dump.exe` 源码已包含在本仓库中，装好 Cangjie 1.2.0 SDK 后一行命令即可编出：

```powershell
cjc repo\tools\project-materials\src\adapters\cangjie\ast_dump.cj -o env\pm-ast\ast_dump.exe
```

---

## 四、`env/jars/` 依赖清单

### 1. 平台核心必需 JAR（3 个）
- `junit-platform-console-standalone-1.13.4.jar`（Java JUnit 4/5 基准运行与覆盖执行）
- `jacocoagent.jar`（JaCoCo 运行时插桩代理）
- `jacococli.jar`（JaCoCo 覆盖报告生成器）

### 2. 8 组基准项目测试依赖 JAR（37 个，按所跑项目按需准备）
- **JUnit 4 / 断言 / Mock**：`junit-4.11.jar`、`junit-4.13.1.jar`、`junit-4.13.2.jar`、`hamcrest-2.2.jar`、`hamcrest-core-1.3.jar`、`assertj-core-3.25.3.jar`、`mockito-core-4.11.0.jar`、`mockito-inline-4.11.0.jar`、`byte-buddy-1.14.13.jar`、`byte-buddy-agent-1.14.13.jar`、`objenesis-3.3.jar`
- **Apache Commons / 工具库**：`commons-codec-1.10.jar`、`commons-io-2.16.1.jar`、`commons-lang3-3.14.0.jar`、`commons-rng-client-api-1.5.jar`、`commons-rng-core-1.5.jar`、`commons-rng-simple-1.5.jar`、`gson-2.10.1.jar`、`jsr305-3.0.2.jar`、`slf4j-api-1.7.36.jar`、`snakeyaml-2.7.jar`
- **Web / Jetty（供 `01-jsoup` 集成测试）**：`javax.servlet-api-3.1.0.jar`、`jetty-http-9.4.50.v20221201.jar`、`jetty-io-9.4.50.v20221201.jar`、`jetty-security-9.4.50.v20221201.jar`、`jetty-server-9.4.50.v20221201.jar`、`jetty-servlet-9.4.50.v20221201.jar`、`jetty-util-9.4.50.v20221201.jar`、`jetty-util-ajax-9.4.50.v20221201.jar`
- **脚本引擎 / 编码 / 基准（供复杂项目扩展测试）**：`icu4j-72.1.jar`、`graal-sdk-22.0.0.2.jar`、`js-22.0.0.2.jar`、`js-scriptengine-22.0.0.2.jar`、`regex-22.0.0.2.jar`、`truffle-api-22.0.0.2.jar`、`jmh-core-1.37.jar`、`jmh-generator-annprocess-1.37.jar`

---

## 五、两种配置方式

1. **零配置方式（推荐）**：直接将团队分发的 `env.zip` 解压到本目录（保证 `env/cangjie`、`env/jdk17`、`env/python`、`env/stdx`、`env/pm-ast`、`env/jars` 路径存在），无需改任何配置文件。
2. **复用本机已有环境**：如果本机已安装 JDK 17、Python 3.10+ 或 Cangjie 1.2.0，仅需放好 `pm-ast/`、`stdx/`、`jars/`，并将 [../repo/configs/env_profile.json](../repo/configs/env_profile.json) 中对应的 `java_home`、`python_bin`、`cangjie_home` 改为本机绝对或相对路径即可。
