# JTCC 怎么用，怎么接到总控里

R05 新增可选材料阅读视图。新字段、实际两步调用和文件用途见 [R05 使用说明](R05_工具使用与交付文件说明.md)，本页原有操作继续有效。

我们这次主要做的是把 Java 项目整理成 Agent 能直接阅读的材料。大家实际使用时，可以先记住三个分工：

| 谁来做 | 负责的事情 |
|---|---|
| 已有 Java 骨架提取器 | 提取 Java 骨架，保存原成员和 `members.json` |
| JTCC | 补充骨架翻译需要的声明信息；整理片段的断言、来源、业务摘要和必要源码 |
| 总控 | 传配置、调用工具、检查文件范围和成员映射，再把材料装成骨架 packet 和 Batch packet |

所以，**骨架还是用团队原来的提取器；JTCC 提供辅助上下文。** 工具整理出来的是 Java 源侧材料，仓颉接口和翻译规则由总控补充。本轮的验收到静态材料准备为止，没有调用模型，也没有运行 Java 或仓颉业务测试。

## 1. 第一次使用，先把配置准备好

代码需要同时保留这两个目录：

```text
tools/jtcc/prototypes/jtcc/
tools/jtcc/prototypes/java-test-context-v2/
```

它们是配套的，不能只拷贝 `publish_agent_context.py` 一个脚本。

接着用团队已经确定的 Python 安装依赖：

```powershell
$PY = '<团队 Python 路径>'
& $PY -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
```

已经有离线 wheel 包的话，在 pip 命令中加上 `--no-index --find-links '<wheel目录>'`。依赖版本已经写在 requirements 里；不用自己换一套 JDK 或 Python 环境。

环境仍然填在原来的 `env_profile.json`。除了原有的 Python、JDK、骨架提取器、AST 工具和规则文件路径，使用 BUILD_MODEL 时还要填 `maven_bin`、`maven_repository`。这些都填团队实际使用的位置，本机配置可以放到仓库外，或命名为 `*.local.json`。

任务配置主要检查下面几项：

| 配置项 | 要填什么 |
|---|---|
| `paths.java_project` | 完整 Java 工程，不能只拿一个测试文件代替工程 |
| `paths.cangjie_business` | 已有仓颉业务工程，供总控提取 C03 |
| `paths.run_dir` | 本次新的运行目录，使用简短的纯英文路径，不带空格 |
| `scope.test_files` | 本次要处理的测试源文件，相对 Java 工程填写 |
| `scope.test_support_files` | 一起交付的基类、helper 等支撑源文件 |
| `scope.java_release` | 这个项目实际使用的 Java 语言/API 级别 |
| `context.provider` | 填 `jtcc`，启用本次接线 |
| `context.mode` | Maven 工程一般用 BUILD_MODEL；无 POM 小工程可用 STATIC_ONLY |

`configs/task_07_levenshtein_jtcc.json` 可以作为配置参考。07 工程的实际 POM 是 Java 8、ISO-8859-1；JDK 用 17 并不代表项目 release 也填 17。STATIC_ONLY 模式还要明确编码及完整、有序的 JAR 列表。

## 2. 先跑静态准备，查看骨架材料

在仓库根目录执行：

```powershell
& $PY orchestrator/orchestrator.py prepare-static --config '<任务配置 JSON>'
```

这一步的实际流程如下：

```text
总控 Step 0 选定文件和 support，记录原文件哈希
   ├─ 原骨架提取器 → Java 骨架 + members.json
   └─ JTCC → 全工程分析 → D2—D7 → 按文件交付
                ↓
         对齐外部成员和 JTCC 源片段
                ↓
         生成骨架辅助上下文
                ↓
总控组合：原 Java 骨架 + 辅助上下文 + C03 + 规则
                ↓
          骨架 Agent 的输入 packet
```

这里的 D2—D7 可以理解为：先识别断言，再追踪数据来源，形成完整测试契约，补充有限的业务摘要，最后整理成文件和片段阅读材料。原有静态分析能力继续使用，不需要另搭一套分析器。

跑完先看 `results/reports/jtcc-static-preparation.json` 和 `work/05-cangjie-skeleton/packets/`。一个骨架 packet 中只放一份团队提取器生成的 Java 骨架，再加 JTCC 的辅助信息。

## 3. 有了骨架响应，再准备片段 Batch

骨架响应继续使用原来的 `skeleton_response.schema.json`。其中的 `source_member_id` 必须来自真实 `members.json`，不能临时编一个方法编号。

把外部响应文件准备好后运行：

```powershell
& $PY orchestrator/orchestrator.py batch-static --config '<任务配置 JSON>' --responses '<响应目录>' --response-origin EXTERNAL_RESPONSE
```

文件名要对应 `work/03-context/jtcc/skeleton-packet-tasks.json` 中的 response 名称。总控会检查响应格式、目标声明、全部成员和槽位，然后生成片段 packet。

本轮为了验收这条路径，使用的是明确标记的协议 fixture：

```powershell
& $PY orchestrator/orchestrator.py batch-static --config '<任务配置 JSON>' --responses '<fixture目录>' --response-origin PROTOCOL_FIXTURE
```

**fixture 只用来验证接口，不能当作真实译文。** 它的来源会保存在目标骨架身份和 packet 中。已经绑定过响应后，同一轮可以省略 `--responses`，重新核对和装箱。

## 4. 三种 ID 分别是什么

| ID | 从哪里来 | 用途 |
|---|---|---|
| 外部 `source_member_id` | 原骨架提取器 | 找到原始字段、方法、构造器或其他成员 |
| JTCC `fragmentId` | JTCC 对原源码的分区 | 找到该成员对应的源片段和上下文 |
| 目标 `slot_id` | 仓颉骨架及其响应映射 | 确定之后把译文填到哪个目标位置 |

总控通过 `member-link-map.json` 和 `target-slot-map.json` 把三者连起来。关联时会核对源文件哈希、完整 owner、种类、声明位置和原文，方法重载也按真实区间区分。字段会分别核对整个声明和初始化表达式。

这里不能按方法名相同、列表顺序相同来猜。源文件改了、映射过期了、槽位重复了，或者目标骨架被增删改过，都会阻断这一轮派发。

## 5. 交付文件分别给谁用

| 文件 | 谁主要使用 | 能提供什么 |
|---|---|---|
| `delivery-index.json` | 总控 | 每个文件的实际 `bundlePath`、状态和必读任务 |
| `expected-scope.json` | 总控校验程序 | 本轮原本就应交付哪些文件，包含 support，防止漏项 |
| `members.json` | 总控、骨架阶段 | 原提取器给出的源成员和原文位置，是外部成员目录 |
| `member-link-map.json` | 总控 | 外部成员对应哪个 JTCC 声明、哪个源片段 |
| `skeleton-context.md` | 骨架 Agent，通过 packet 阅读 | 源声明类型、框架角色、初始化注意项和未知边界 |
| `skeleton-context.json` | 程序和审查人员 | 辅助上下文的证据、覆盖和身份，供独立核验 |
| `target-slot-map.json` | 总控 | 源成员、片段与目标 slot 的对应关系及骨架哈希 |
| `fragmentTasks[id].required` | 总控打包程序 | 这个片段必须读的完整、有序文件清单 |
| `*_packet.md` | 对应 Agent | 总控已经拼好的完整输入，按既有协议只读这个包 |
| `packet-material-map.json` | 总控和验收人员 | 每个 slot 读了哪些原文件、哈希和去重后的内容块 |
| `packet-preparation-report.json` | 使用者 | 实际字节数、超限或阻断原因；每批另记本地 Token |
| `logs/jtcc/` | 排查问题的人 | 实际命令、退出码、耗时及原始输出 |

`files/` 下的目录名不一定等于 fileId，程序要按 `bundlePath` 找。大数据库和审计 JSON 用来追溯，不默认整份塞给 Agent。

## 6. 片段包超预算时怎么办

一个片段除了原方法体，还可能需要 Delta、事件条件和业务方法正文。历史 Commons 异常断言样例的成员体只有 118 B，但五个必读文件合计 15,057 B，所以不能只按方法体长度估计成本。

总控会完整内联 required 文件，按相同内容和材料类型精确去重，再计算整个 packet 的 UTF-8 字节数。默认预算是 10,000 B，也就是十进制的 10 KB。

多槽包超限会先拆批；单槽仍超限时：

- `allow_complete`：保留完整材料，标记 OVERSIZE_REQUIRED。
- `block`：标记 BLOCKED_BUDGET，并停止相关派发。

这两种方式都不会截断必要源码或回退。计量记录中的 Token 是官方 cl100k_base 本地统计，不是模型账单。基建批先于依赖它的测试批；本轮使用保守的角色依赖，没有实现任意源调用图的调度。

## 7. 哪些状态要特别注意

READY_WITH_GAPS 表示材料已经准备好，但仍有未知或有限支持范围，要把 required 中的回退一起交出去。它不表示测试语义已经完全理解，也不表示运行通过。

缺文件、错 proof、子进程失败或超时、源成员对不上、旧骨架、硬预算超限，都会停止相应派发。原始失败目录和日志会保留，修复输入后使用新的 RUN_DIR。

正常续跑会核对源、依赖顺序、JDK/平台、工具、规则、不可变索引及交付物的身份。原始证据中暂时还保留随机 staging 路径，所以同源码重新分析的 contentId 可能不同，不能直接套用旧缓存。

普通工程没有 proof 时，JTCC 继续保守输出。只有精确匹配的 proof 才能补充对应声明关系；这仍不是运行等价证明。已有冻结索引或发布的复用方法、完整参数及回归命令，见 [详细使用与约束](USAGE_STATIC_RELEASE.md)。

## 8. 这次 Git 交付怎么看

本轮目标远端分支是 **`蒋逸舟week13`**。验收通过后再推送，推送结果和从远端新检出的验证结果分别记录，不能把本地 commit 当作远端交付成功。

源码、使用说明和小型工具测试放在仓库中。大索引、原始运行数据、模型凭据、JDK/SDK 安装包和本机环境配置不提交。最终实际验收情况以本轮阶段报告和 Git 交付记录为准。
