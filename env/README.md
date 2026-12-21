# Windows x64 环境

根目录运行初始化环境.bat。脚本从 [版本附件](https://github.com/goblin-zy/java-cangjie-test-bridge/releases/tag/hzy-week15-new_SA-v1) 获取 env-windows-x64.zip，按 manifest.json 校验 SHA-256 后解压。私有仓库或下载失败时，登录 GitHub 手动下载到根目录再执行。已有任一工具目录时停止，避免覆盖。

离线安装也可手动将压缩包内六个目录放到 env 下，保持以下布局，运行检查环境.bat。各组件保留其自身的许可条件。

| 子目录 | 试跑配置 |
|---|---|
| python | Python 3.11.9，项目约定依赖见 repo/tools/translation/project-materials/src/requirements.txt |
| jdk17 | JDK 17.0.8，包含 java 和 javac |
| cangjie | 仓颉 SDK 1.2.0，包含 bin/cjc.exe |
| stdx | 1.2.0.1，windows_x86_64_cjnative/dynamic |
| pm-ast | ast_dump.exe |
| jars | JUnit Console 1.13.4、JaCoCo agent 和 CLI、Gson 2.9.1、SnakeYAML 2.7 |

检查脚本验证环境文件、Python 导入和 Java 版本命令，生成仅在本机使用的 check-profile.json。不会登录模型或验证全部基准项目。其他工程可能需要附加 JAR。Codex CLI 另行安装和登录。

首次检查还会使用仓库已有的 Java 依赖离线编译项目约定助手，输出到被 Git 忽略的 .build 目录。
