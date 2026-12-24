# `cangjie-skeleton-translator` 使用与接口手册

本工具是**完全独立的仓颉测试骨架翻译工具**（仅依赖 Python 3.10+ 标准库，不依赖 `orchestrator/`，与 `fragment-translation/` 零代码耦合）。

你拿到这个目录后，按本文档从第 2 节往下照抄命令，即可独立跑完 **打包（`pack`）→ 调用模型 → 合并落盘（`apply`）→ 结构检查（`check`）** 全流程，或通过第 5 节的 Python 代码直接接入总控。

---

## 一、目录里每个文件是干什么的

```text
cangjie-skeleton-translator/
├── README.md                              # 本手册
├── skeleton_translator.py                 # 主入口：提供 CLI (--action pack|apply|check) 与 Python API
├── skeleton_parts.py                      # 超大类分片合并器（按词法识别类体大括号，合并多片骨架）
├── check_skeleton.py                      # 原版骨架结构校验脚本（一字未改）
├── prompts/
│   └── skeleton_prompt.md                 # 唯一生效的骨架翻译提示词模板
├── schemas/
│   └── skeleton_response.schema.json      # 强制模型输出结构的 JSON Schema
└── docs/                                  # 原版提示词参考归档（不参与运行）
```

---

## 二、调用前：你必须先准备好的输入文件

本工具通过 `--run <工作目录>` 指定一次运行的根目录（支持传 `<RUN_DIR>`，会自动找里面的 `work/`；也支持直接传扁平目录，只要目录下直接有 `02-java-skeleton/` 即可）。

### 1. 输入目录结构要求

```text
<WORK_DIR>/
├── translation_config.json                # [check 必需] 指定 Java 项目根路径与选中测试文件
├── 00-preflight/
│   ├── cangjie_symbols.json               # [pack 必需] 目标仓颉业务公开签名清单（C03）
│   └── selected_tests.json                # [pack 必需] 要翻译哪些 Java 测试文件
└── 02-java-skeleton/
    ├── members.json                       # [pack/check 必需] Java 骨架提取器生成的全量成员表
    └── skeleton/
        └── src/test/java/.../*Test.java   # [pack 必需] Java 骨架提取器生成的去方法体骨架源码
```

### 2. 这 4 个输入文件的最小必填字段示例

**(1) `00-preflight/cangjie_symbols.json`**（决定目标包名与给模型的仓颉 API 列表）
```json
{
  "packages": ["caverphone"],
  "types": [
    {"kind": "class", "name": "Caverphone2", "qualified_name": "caverphone.Caverphone2", "owner": "caverphone", "signature": "class Caverphone2"}
  ],
  "callables": [
    {"kind": "method", "name": "caverphone", "qualified_name": "caverphone.caverphone", "owner": "caverphone", "signature": "caverphone(word: String): String"}
  ]
}
```

**(2) `00-preflight/selected_tests.json`**（决定为哪些 Java 测试类生成骨架包）
```json
{
  "selected_test_files": [
    "src/test/java/org/apache/commons/codec/language/Caverphone2Test.java"
  ],
  "test_support_files": [
    "src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java"
  ]
}
```

**(3) `02-java-skeleton/members.json`**（直接复用 `java-skeleton-extractor` 原版输出，无需修改）
- 必含字段：`input_root`、`files[].{source_file, original_file, skeleton_file, package}`、`members[].{id, name, owner, kind, role, has_body, signature_source, original_body, initializer, source_location.file}`、`test_invocations[].{source_member_id, declaring_class, execution_class, selector}`。

**(4) `translation_config.json`**（第 4 步 `check_skeleton.py` 校验时必需）
```json
{
  "project_root": "D:/cj-platform/benchmarks/projects/06-caverphone/input/java",
  "test_files": [
    "src/test/java/org/apache/commons/codec/language/Caverphone2Test.java"
  ],
  "test_support_files": [
    "src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java"
  ]
}
```

---

## 三、命令行 4 步完整调用流程（照抄可跑通）

### 第 1 步：`--action pack`（生成发给模型的请求包）

**执行命令：**
```powershell
python skeleton_translator.py `
  --run <WORK_DIR> `
  --action pack `
  --target-source <仓颉业务项目根目录> `
  --max-members 25
```

| 参数 | 必填 | 默认值 | 说明 |
| --- | :---: | --- | --- |
| `--run` | 是 | 无 | 工作目录（传 `<RUN_DIR>` 或 `<RUN_DIR>/work` 均可） |
| `--action` | 是 | 无 | 固定填 `pack` |
| `--target-source` | 否 | `None` | 目标仓颉业务目录；若业务只有 1 个 ≤10KB 的 `.cj` 文件，会自动把源码原文附进请求包做证据 |
| `--max-members` | 否 | `25` | 单个测试类超过该成员数时自动拆分成多片，并预分配不重叠的 `slot_id` |
| `--prompt` | 否 | `prompts/skeleton_prompt.md` | 自定义提示词路径（一般不用传） |

**标准输出（stdout）与硬盘产物：**
- 退出码 `0`，stdout 打印：
  ```json
  {"packets": 2, "manifest": "<WORK_DIR>/05-cangjie-skeleton/skeleton_tasks.json"}
  ```
- 硬盘生成两类文件：
  1. `<WORK_DIR>/05-cangjie-skeleton/packets/*.md`：每个测试类（或每个分片）一份完整 Markdown 请求包（内含提示词、目标包名、C03 公开签名 Top-80、成员清单、继承入口与 Java 骨架）；
  2. `<WORK_DIR>/05-cangjie-skeleton/skeleton_tasks.json`：任务清单，**告诉下一步每个请求包对应要写到哪个响应文件**：
     ```json
     [
       {
         "class_name": "MustacheTest",
         "execution_class": "com.samskivert.mustache.MustacheTest",
         "source_file": "src/test/java/com/samskivert/mustache/MustacheTest.java",
         "target_file": "MustacheTest_test.cj",
         "packet": ".../05-cangjie-skeleton/packets/MustacheTest_part01_skeleton_packet.md",
         "response": ".../05-cangjie-skeleton/responses/MustacheTest_part01_skeleton_response.json",
         "part_index": 1,
         "part_count": 6,
         "slots_by_member": {"...#hasDefaultGetFoo()": "C001_T001", "...": "..."},
         "item_count": 25
       }
     ]
     ```

---

### 第 2 步：调用模型（Codex CLI 或任意符合 Schema 的 Agent）

遍历 `skeleton_tasks.json` 里的每一项，把 `task["packet"]` 喂给模型，要求模型按 `schemas/skeleton_response.schema.json` 输出纯 JSON，并保存到 `task["response"]` 指定路径。

**用 Codex CLI 调用单包的真实命令示例：**
```powershell
Get-Content -Raw -Encoding UTF8 "<task.packet 路径>" | codex exec `
  --ephemeral --sandbox read-only --skip-git-repo-check `
  --output-schema "cangjie-skeleton-translator\schemas\skeleton_response.schema.json" `
  -o "<task.response 路径>" `
  -
```

**模型必须返回的 JSON 格式（由 `schemas/skeleton_response.schema.json` 强制校验）：**
```json
{
  "target_file": "Caverphone2Test_test.cj",
  "cangjie_skeleton": "package caverphone\nimport std.unittest.*\nimport std.unittest.testmacro.*\n\n@Test\nclass Caverphone2Test {\n    @TestCase\n    func testEndMb(): Unit {\n        /* FRAGMENT_BEGIN:C002_T008 */\n        @Fail(\"SKELETON_PLACEHOLDER\")\n        /* FRAGMENT_END:C002_T008 */\n    }\n}\n",
  "member_mapping": [
    {
      "source_member_id": "src/test/java/.../Caverphone2Test.java::...#testEndMb()",
      "source_members_file": "02-java-skeleton/members.json",
      "status": "mapped",
      "target_file": "Caverphone2Test_test.cj",
      "target_class": "Caverphone2Test",
      "target_member": "testEndMb",
      "target_signature": "func testEndMb(): Unit",
      "fill_slot": "body",
      "slot_id": "C002_T008",
      "adaptation": "直接映射为仓颉 @TestCase"
    }
  ]
}
```
> 若某成员因仓颉目标库缺少对应能力而无法迁移：`status` 填 `"blocked"`，`target_file`/`target_class`/`target_member`/`target_signature`/`fill_slot`/`slot_id` 均填 `null`，`adaptation` 必须写明具体缺失原因。

---

### 第 3 步：`--action apply`（校验响应、合并分片并落盘骨架）

所有 `responses/*_response.json` 就位后执行：

```powershell
python skeleton_translator.py --run <WORK_DIR> --action apply
```

*(可选参数：`--manifest <自定义任务清单路径>`，默认读 `<WORK_DIR>/05-cangjie-skeleton/skeleton_tasks.json`。)*

**内部自动完成的 4 件事：**
1. 核对每份响应的 `target_file` 与任务清单一致；
2. 若模型在注释里写了短号（如 `T001`）而映射表写了全号（`C001_T001`），自动规范化补全；
3. 对分片任务严格校验：返回的成员集合与预分配一模一样、所有 `slot_id` 与预分配一致、全局无重复、分片序号 `1..N` 连续无缺失；
4. 调 `skeleton_parts.merge_class_parts()` 把多片合并成单个完整 `*_test.cj`。

**标准输出与硬盘产物：**
- 退出码 `0`，stdout 打印：
  ```json
  {"member_mapping": "<WORK_DIR>/05-cangjie-skeleton/member_mapping.json", "tasks": 7}
  ```
- 硬盘生成：
  - `<WORK_DIR>/05-cangjie-skeleton/*_test.cj`（合并完成的完整仓颉测试骨架）
  - `<WORK_DIR>/05-cangjie-skeleton/member_mapping.json`（全量成员映射汇总表）

---

### 第 4 步：`--action check`（执行结构与映射完整性检查）

```powershell
python skeleton_translator.py `
  --run <WORK_DIR> `
  --action check `
  --target-source <仓颉业务项目根目录>
```

调用同目录原版 `check_skeleton.py`，把结果写入 `<WORK_DIR>/05-cangjie-skeleton/skeleton_check.json`，同时打印到 stdout：

```json
{
  "status": "passed",
  "checked_members": 134,
  "required_members": 27,
  "slots": 134,
  "blocked": [],
  "errors": []
}
```

**退出码含义（总控判别红线）：**
| 退出码 | `status` | 含义 | 下游是否可继续 |
| :---: | --- | --- | :---: |
| **`0`** | `passed` | 全部成员均成功映射并建槽，0 结构错误 | **允许继续** |
| **`2`** | `partial` | 存在合理标为 `blocked` 并写明原因的成员，0 结构错误 | **允许继续**（下游跳过受阻项） |
| **`1`** | `failed` | 存在结构错误（如槽位不配对、漏成员、缺 `package`、受阻没写原因等），详见 `errors[]` | **必须阻断** |

---

## 四、最终交付给下游片段翻译的输出契约

本工具运行结束后，下游片段翻译只需以只读方式消费 `<WORK_DIR>/05-cangjie-skeleton/` 下的 3 个文件：

| 文件 | 用途 | 下游依赖的核心约定 |
| --- | --- | --- |
| `*_test.cj` | 仓颉测试骨架源码 | 每个待填位置有且仅有一次 `/* FRAGMENT_BEGIN:<slot_id> */` 与 `/* FRAGMENT_END:<slot_id> */`，不可嵌套 |
| `member_mapping.json` | 全量源目标成员台账 | 筛选 `status == "mapped"` 且 `fill_slot in {"body", "initializer"}` 的记录，按 `slot_id` 拆出翻译单元；用 `source_execution_class` 关联执行测试类 |
| `skeleton_check.json` | 准出质量门禁报告 | `status in {"passed", "partial"}` 且 `errors == []` 才放行进入片段翻译 |

---

## 五、Python 总控直接接入示例（无需走命令行）

如果要在总控（如 `orchestrator.py`）里直接通过 Python 调用，按下面 15 行代码即可接入：

```python
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, "path/to/cangjie-skeleton-translator")
from skeleton_translator import (
    CHECK_SKELETON_PATH,
    DEFAULT_SCHEMA_PATH,
    apply_skeleton_responses,
    build_skeleton_packets,
)

# 1. 打包（>25 成员自动分片）
tasks = build_skeleton_packets(
    run_dir, c03, selected,
    target_source=cangjie_business_dir,
    skeleton_max_members=25,
)

# 2. 用你自己的派发器调用模型：喂 task["packet"]，按 DEFAULT_SCHEMA_PATH 写到 task["response"]
dispatch_your_model(tasks, schema_path=DEFAULT_SCHEMA_PATH)

# 3. 校验并合并落盘 *_test.cj 与 member_mapping.json
mapping_path = apply_skeleton_responses(run_dir, tasks)

# 4. 结构检查（退出码 0 或 2 放行，1 阻断）
work_dir = run_dir / "work" if (run_dir / "work").is_dir() else run_dir
report_path = work_dir / "05-cangjie-skeleton/skeleton_check.json"
rc = subprocess.run([
    sys.executable, str(CHECK_SKELETON_PATH),
    "--run", str(work_dir),
    "--target-source", str(cangjie_business_dir / "src"),
    "--report", str(report_path),
]).returncode
assert rc in (0, 2), json.loads(report_path.read_text(encoding="utf-8"))["errors"]
```

---

## 六、常见报错速查

| 报错信息 | 原因 | 解决方法 |
| --- | --- | --- |
| `FileNotFoundError: .../02-java-skeleton/members.json` | 传给 `--run` 的目录不对，或还没跑 Java 骨架提取器 | 确认目录下存在 `02-java-skeleton/members.json`（或 `<RUN_DIR>/work/02-java-skeleton/members.json`） |
| `骨架分片缺少 package 声明` | 第 1 片（基座分片）的 `cangjie_skeleton` 漏写了顶部的 `package xxx`；增量分片可省略 `package`，若写了必须与基座一致 | 要求模型在第 1 片开头保留 `package` 行 |
| `的源成员超出分片范围或不完整` / `槽位编号与预分配不一致` | 模型改动了分片请求的成员列表或擅自重编了 `slot_id` | 必须启用 `--output-schema schemas/skeleton_response.schema.json` 并按请求包里预分配的 `slot_id` 原样输出 |
| `check_skeleton.py` 报找不到 `translation_config.json` | 单独运行 `--action check` 时工作目录缺配置文件 | 按第 2.2 节在 `<WORK_DIR>/translation_config.json` 补上 `project_root` 和 `test_files` |
| `check_skeleton.py` 退出码 `1` | 存在结构错误（如槽位标记拼错、`blocked` 项未写 `adaptation`、遗漏必选测试方法） | 查看 `<WORK_DIR>/05-cangjie-skeleton/skeleton_check.json` 里的 `errors` 逐条修正 |
