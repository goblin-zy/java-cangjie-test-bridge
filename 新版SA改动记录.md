# 新版 SA 改动记录（持续维护）

- **代码仓库**：`D:\cj-new-sa`（分支 `hzy-week15-new_SA`，起始基线 `feed76c`）
- **分类说明**：按改动来源拆分为 **第一部分：组长指定改动**（对应《新版SA优化交接》12 项优化清单与《新SA交接》覆盖率轻量化要求，共 13 项：`CHG-02`～`CHG-14`）与 **第二部分：自己实跑修改**（在基线/新版端到端试跑、新基准接入及工作台可视化实测中发现并按通用原则修复的问题，共 11 项：`CHG-01`、`CHG-15`～`CHG-24`）；保留原始 `CHG-01`～`CHG-24` 编号不变，便于对照时间线与历史记录。
- **记录规范**：每条改动均按《新SA交接》第五节四段式（现象与影响 / 证据与定位 / 判断与改动 / 验证结果）登记，便于提交 PR 与向组长交接。

---

## 改动总览

### 一、组长指定改动（共 13 项：`CHG-02`～`CHG-14`）

> 来源：《新版SA优化交接》A 组（01～05）、B 组（06/07/08/12）、C 组（09/10/11）全部 12 项优化，以及《新SA交接》第四节问题 3（动态覆盖率关闭态轻量化）。

| 编号 | 日期 | 模块 / 主题 | 状态 | 改动文件 | 验证状态 |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **CHG-02** | 2026-12-22 | **优化 02**：把共同策略与项目差异分开（纯配置计算函数 + `defaults.json` + `projects/*.json`） | 已完成 | `common.py`、`defaults.json`、`projects/*.json`、`configs/README.md`、`test_sa_workflow.py` | 离线单测 **`41/41`** 通过（含 8 份旧任务逐字段对照 0 差异、最小新项目自动发现、假值与按来源路径覆盖） |
| **CHG-03** | 2026-12-22 | **优化 03**：新建与继续运行分开，原子递增 `run-001` 并保护历史快照 | 已完成 | `common.py`、`orchestrator.py`、`test_sa_workflow.py` | 离线单测 **`44/44`** 通过（并发占位、跳号、首轮哈希不变、只读零写盘、原快照锁定）+ CLI 实测通过 |
| **CHG-04** | 2026-12-22 | **优化 04**：项目预检查前置到首次模型调用之前（独立 `check` + `prepare` 前置门控） | 已完成 | `project_precheck.py`、`runtime_verifier.py`、`common.py`、`tool_adapters.py`、`orchestrator.py`、`test_sa_workflow.py` | 离线单测 **`46/46`** 通过（`04` 缺依赖 / 损坏 Java / 缺 JAR 均拦截且 0 模型请求；`03` 预编译通过且不占正式轮次）+ CLI 实测通过 |
| **CHG-05** | 2026-12-22 | **优化 01**：根目录统一薄入口 `sa.py` + `启动SA.bat`（CLI + 交互菜单） | 已完成 | `sa.py`、`启动SA.bat`、`test_sa_workflow.py` | 离线单测 **`48/48`** 通过（非仓库目录启动 BAT、未知/重复/缺环境提示、`list`/`check`/`status` 零模型调用与零建目录）+ BAT 实测通过 |
| **CHG-06** | 2026-12-22 | **优化 05**：消除 UI 与 CLI 配置分歧，对齐新版产物与自定义轮次 | 已完成 | `ui/artifacts.py`、`ui/server.py`、`ui/live_jobs.py`、`ui/workbench.py`、`ui/static/{app,workbench}.js`、`ui/start_ui.ps1`、`test_ui_workflow.py` | 离线单测 **`51/51`** 通过（含过期历史快照隔离、UI/CLI 配置一致、续跑保留旧模型、模拟执行器进入 `run`/`check`、`materials/` 预览、`review-*/round_*/fix_packets/` 与 `prepare`/`verification` 对齐） |
| **CHG-07** | 2026-12-22 | **优化 06**：测试候选审计清单与已编译 JUnit 参数化实例发现 | 已完成 | `test_scope.py`、`orchestrator.py`、`tool_adapters.py`、`materials.py`、`test_sa_workflow.py` | 离线单测 **`53/53`** 通过（`03` 保持 2 入口 + 4 支持不变且两子类 `CustomSpecTest`/`OfficialSpecTest` 去向与复核提示明确；显式/抽象父类/排除规则/普通测试与 JUnit 参数化实例数实测通过） |
| **CHG-08** | 2026-12-22 | **优化 07**：源成员→仓颉骨架全量左连接审计、继承执行入口对账与辅助调用链追踪 | 已完成 | `skeleton-checker/check_skeleton.py`、`materials.py`、`test_sa_workflow.py` | 离线单测 **`55/55`** 通过（`03` 全部 175 源成员 / 126 执行入口 / 3 构造器 / 15 字段与 `context`/`test`/`check` 辅助链对账通过；多执行类继承映射缺失阻塞、辅助缺口仅告警） |
| **CHG-09** | 2026-12-22 | **优化 08**：组包材料交付清单（批次共享去重、可见性/筛选计数、四态链路追踪） | 已完成 | `material_scheduler.py`、`materials.py`、`test_context_delivery.py` | 离线单测 **`57/57`** 通过（含缺失/已生成未登记/已登记未选中/已交付/清单正文失配验证、跨包 `protected` 拦截、待确认与冲突标记保留、45 槽位 `execute` 批次可见 vs 槽位相关回归） |
| **CHG-10** | 2026-12-22 | **优化 12**：结构化汇总报告（同一份 JSON + Markdown，覆盖中断/部分阶段/历史复验成本口径与状态语义） | 已完成 | `common.py`、`orchestrator.py`、`test_sa_workflow.py` | 离线单测 **`59/59`** 通过（3 份 `experiments/` 历史归档离线复算全对账、复用 64148 Token 防误标、静态关闭 `incomplete` 口径、日志缺失不填 0、异常中断落盘且不掩盖主异常） |
| **CHG-11** | 2026-12-22 | **优化 09**：按批次按需投放第三方库知识（`stdx` 最小实现 + 版本/同名类型防误导 + 本机 SDK 编译实测） | 已完成 | `stdx.serialization.serialization.md`、`material_scheduler.py`、`materials.py`、`test_context_delivery.py` | 离线单测 **`60/60`** 通过 + `cjc 1.2.0` 编译 `stdx` 示例通过（按批次命中、无关批次减体积、自定义同名类型拦截、短名未确认标不确定、版本不匹配拦截） |
| **CHG-12** | 2026-12-22 | **优化 10**：按槽位记录补查归因、检索范围与止损原因（复用 08 交付清单与 07 审计） | 已完成 | `material_scheduler.py`、`materials.py`、`common.py`、`test_context_delivery.py` | 离线单测 **`61/61`** 通过（单槽位多符号独立归类、同符号重复查止损、跨包 `protected` 隔离、有新证据仅重试受影响槽位、中断保留已完成响应） |
| **CHG-13** | 2026-12-22 | **优化 11**：验证失败先归因定位再决定离线重装配、定点重翻译或安全停止 | 已完成 | `feedback_retranslator.py`、`tool_adapters.py`、`orchestrator.py`、`test_sa_workflow.py` | 离线单测 **`63/63`** 通过（`C001_T117` 局部函数 `showWhitespace` 离线重装配 0 模型调用、单槽位定点修复、共享骨架共因拦截、`max_fix_rounds=0`/同错熔断/计数差异安全停止） |
| **CHG-14** | 2026-12-22 | **覆盖率模块轻量化 + `02-aho-corasick` 零额度预检**：关闭态延迟导入并放宽 JaCoCo 强校验 | 已完成 | `tool_adapters.py`、`check_env.py`、`project_precheck.py`、`test_sa_workflow.py` | 离线单测 **`64/64`** 通过（关闭态不导入 `dynamic_coverage`、缺 `jacoco` 不阻断、开启 `on_demand` 仍严格拦截）+ `启动SA.bat check 02` 8/8 全通过 |

### 二、自己实跑修改（共 11 项：`CHG-01`、`CHG-15`～`CHG-24`）

> 来源：在 `03-jmustache`、`02-aho-corasick` 端到端真实试跑与本地前端工作台实测中暴露出的阻塞/误判/界面缺陷，均按通用框架原则修复并补齐离线回归单测。

| 编号 | 日期 | 模块 / 主题 | 状态 | 改动文件 | 验证状态 |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **CHG-01** | 2026-12-21 | `project_materials` 成员短编号映射与引文 `member_id` 边界校正 | 已完成并端到端实跑通过 | `material_scheduler.py`、`project_workflow.py`、`test_project_pipeline.py` | 离线单测 `38/38`；`03`/`02` 离线重放通过；`03` 单命令从零端到端实跑 **`96/126`**（`96/99` = `96.97%`） |
| **CHG-15** | 2026-12-22 | **跨项目实跑 `run-001` 与工作台实测修复**：骨架增量分片允许省略重复 `package`、`sa.py` 中断落盘汇总报告、前端 `#pipeline` 状态与窄屏/图标排版修复 | 已完成 | `skeleton_parts.py`、`sa.py`、`ui/static/{app.js,styles.css}`、`test_sa_workflow.py`、`test_ui_workflow.py` | 离线单测 **`67/67`** 通过；`02/run-001` 0 Token 离线重放 11 分片合并 0 错误；浏览器复验前端 0 控制台/HTTP 报错 |
| **CHG-16** | 2026-12-22 | **跨项目实跑 `run-002` 通用门禁修复**：按骨架工具契约默认放行 0 错误 `partial` 骨架（保留严格模式开关） | 已完成 | `orchestrator.py`、`orchestrator/README.md`、`cangjie-skeleton-translator/README.md`、`test_sa_workflow.py` | 离线单测 **`67/67`** 通过；`02/run-002` 0 Token 离线重放骨架门禁放行且受阻项记入 `blocked` 槽位；后续 `02/run-003` 成功进入翻译/装配/验证全链路 |
| **CHG-17** | 2026-12-22 | **跨项目实跑 `run-003` 验证诊断修复**：消除行内槽位装配对比误报 `offline_reassemble`、防止已修复槽位回滚、离线重装配无效自动降级定点修复 | 已完成 | `feedback_retranslator.py`、`orchestrator.py`、`test_sa_workflow.py` | 离线单测 **`68/68`** 通过；`02/run-003` 只读离线复算准确返回 `targeted_retranslate` 并选中 `C003_T007`/`C006_T020`/`C008_T043` |
| **CHG-18** | 2026-12-22 | **基线实跑 `03/run-002` 验证诊断修复**：收紧 `shared_missing_declaration` 仅在缺失符号指向测试源成员/骨架声明时归因 `07_skeleton`，放行同批次外部 API 拼错进入定点修复 | 已完成并实跑闭环 | `feedback_retranslator.py`、`test_sa_workflow.py` | 离线单测 **`68/68`** 通过；`03/run-002` 复跑 `verify` 经 `09_fix_r1`+`r2` 编译错误 `8 → 3 → 0`，仓颉实跑 **`97/97`** 全过（可迁移 `97/98 = 98.98%`，全范围 `97/126 = 76.98%`） |
| **CHG-19** | 2026-12-23 | **大项目实跑 `01-jsoup/run-001` 材料包超限修复**：`project_packets` 超预算自动按跨语言聚簇分片（≤ 550K 字符），`merge_inputs` 增加跨分片条目 ID/语义定位去重与消歧 | 已完成 | `material_scheduler.py`、`project_workflow.py`、`test_project_pipeline.py` | 离线单测 **`70/70`** 通过；`01-jsoup/run-001` 0 Token 离线重放拆为 **7 个分片**（`273K`～`545K` 字符，180 文件完整覆盖且跨语言成对聚合），`pmtool merge + check` 通过 |
| **CHG-20** | 2026-12-23 | **新增 6 个基准项目接入与通用多包/多模块构建增强**：接入 `09`～`14` 并彻底清理仓颉侧参考测试防盲测泄露；补齐仓颉多子包拓扑编译、`project_workflow` `**/*_test.cj` 排除与 Java 多模块目录支持 | 已完成 | `runtime_verifier.py`、`java_test_build.py`、`test_scope.py`、`project_workflow.py`、`configs/projects/{10,13,14}*.json`、`test_build_scope.py` | 离线单测 **`78/78`** 通过；`sa.py list` 识别全部 14 项目；`10`/`11`/`13`/`14` 预检 8/8 通过且 `09`～`14` 仓颉参考测试残留为 0 |
| **CHG-21** | 2026-12-23 | **跨项目实跑 `10-rebound/run-001` 装配与回调适配器修复**：隔离未完成槽位时同步剥离 `@BeforeEach`/`@AfterEach`/`@BeforeAll`/`@AfterAll` 等生命周期宏；`target_signatures` 保留类型声明头且 `callback_adapters` 兼容 `Hashable & Equatable<Self>` 父接口 | 已完成 | `batch_slicer.py`、`project_workflow.py`、`test_sa_workflow.py` | 离线单测 **`80/80`** 通过；`10-rebound/run-001` 临时副本 0 Token 重放消除 `@BeforeEach` 宏崩溃与 `TestAdapter*` 缺 `Hashable`/`Equatable` 报错 |
| **CHG-22** | 2026-12-23 | **跨项目实跑 `11`/`13`/`14` 通用边界修复**：`project_materials` 跨字段状态规则提醒与保守降级为 `pending`、`run_context_tool` 透传 `java_main_dirs`/`java_test_dirs` 与 PMTool 非空业务目录收窄 | 已完成 | `material_scheduler.py`、`project_workflow.py`、`tool_adapters.py`、`orchestrator.py`、`test_project_pipeline.py`、`test_build_scope.py` | 离线单测 **`82/82`** 通过；`11-dd-plist/run-001` 临时副本 0 Token 重放 `pmtool merge + check + export` 一次通过（`items=631`、`reviewed_files=83`、`callables=320`） |
| **CHG-23** | 2026-12-24 | **前端可视化工作台全面重构与新版 SA 产物深度适配（方案 A）**：接入 `summary.json`/`precheck_report.json`/`diagnosis.json` 与四大审计清单、修复 STEP 0/3/4/8/9 状态错位、统一 6 视图导航、新增实时遥测/根因诊断/关键报告置顶/列表分页/跨项目全景看板与全量 CSP 兼容 SVG 图表 | 已完成 | `ui/{artifacts,workbench,live_jobs}.py`、`ui/static/{index.html,app.js,workbench.js,styles.css}`、`test_ui_workflow.py` | 离线单测 **`83/83`** 通过；浏览器逐页实测（`03/run-002` + `11/run-002`，浅/深色双主题）**0 控制台错误、0 CSP 违规、0 HTTP 错误** |
| **CHG-24** | 2026-12-24 | **工作台交互完善、Windows 并发落盘修复与清零全链路实跑复验**：修复 Windows 原子替换 `state.json` 的 `[WinError 5]` 瞬态锁冲突；新增可通项目优先排序、真分页器、自定义新轮次命名、新建轮次空态隔离、按步墙钟耗时展示、双端编译实跑遥测卡与移入回收站删除轮次 | 已完成并实跑闭环 | `orchestrator/common.py`、`ui/{artifacts,server,live_jobs,workbench}.py`、`ui/static/{index.html,app.js,workbench.js,styles.css}`、`test_sa_workflow.py`、`test_ui_workflow.py` | 离线单测 **`85 passed, 1 skipped (86 total)`** 通过；从零清库实跑 `03/run-001` **`97/97`**（0 错 0 修复）与 `05/run-001` **`13/13`**（0 错 0 修复）双端全过 |

---

## 第一部分：组长指定改动（CHG-02～CHG-14）

### CHG-02 · 优化 02：把共同策略与项目差异分开（纯配置解析 + 八份兼容性回归）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **02** 项（A 组启动链首笔小改动：`02 → 03 → 01 → 04 → 05`）。

#### 1. 现象与影响
- 原 `repo/configs/task_01_*.json` 至 `task_08_*.json` 重复复制了模型、并发、超时、分批、策略等几乎全部公共字段；新增基准项目必须手动复制并修改整份任务书。
- 原 `common.py` 的 `load_task_and_env` 将“配置解析”与“创建运行目录、写 `task_config.snapshot.json`”耦合在一起，导致 `01`/`03`/`04`/`05` 无法无副作用地纯计算最终任务。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/common.py`（`load_task_and_env`）、`repo/configs/task_01_*.json` ～ `task_08_*.json`。
- 8 份旧配置逐字段差异核对：
  - `03-jmustache`、`05-diff-utils`、`07-levenshtein` 与公共默认策略 **0 差异**；
  - `01-jsoup` 仅差异 `java_release=8` 与 2 条额外排除规则；
  - `02-aho-corasick` 仅差异 `policy.coverage_workers=4`；
  - `04-chardet` 仅差异 `java_release=8` 与 `cangjie_extra_deps`（`charset4cj`，保留供优化 04 预检查）；
  - `06-caverphone`、`08-base32` 仅差异 `**/*PerformanceTest.java` 排除项。

#### 3. 判断与改动
- **新增配置文件（保留全部 8 份旧 `task_*.json` 不删除）**：
  - `repo/configs/defaults.json`：统一存放所有项目共用的默认策略与 `env_profile` 引用；
  - `repo/configs/projects/{01-jsoup,02-aho-corasick,04-chardet,06-caverphone,08-base32}.json`：仅保存单项目差异，`03`/`05`/`07` 无需差异文件；
  - `repo/configs/README.md`：同步补充新旧配置职责说明。
- **纯配置解析实现（`repo/orchestrator/common.py`）**：
  - 新增 `discover_benchmark_projects`、`resolve_project_id`、`resolve_env_profile`、`merge_task_layers`、`resolve_task_config`、`resolve_legacy_task_config`；
  - 严格做到**纯函数无副作用**（不建目录、不写文件）；
  - 各来源相对路径先按各自配置文件所在目录解析后再合并（优先级：默认值 → 标准目录 → 项目差异 → 用户显式覆盖）；
  - 嵌套对象按字段合并，列表默认整体替换，`scope.exclude_add` 去重追加且不残留到最终结果；显式保留 `False`、`0`、`[]` 等假值意义；
  - 原 `load_task_and_env` 改为复用 `resolve_legacy_task_config`，旧 `--config` 行为 100% 兼容。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - 新增 `test_eight_legacy_task_configs_match_resolved_configs`（8 份旧配置与新解析逐字段 0 差异对照 + 确认不建运行目录）；
  - 新增 `test_discover_and_resolve_minimal_sample_project`（仅含 `java/` 与 `cangjie/` 的临时样例可自动发现并生成完整任务，含未知/歧义编号校验）；
  - 新增 `test_config_overrides_merge_nested_preserve_falsy_and_resolve_paths_per_source`（单改 `fix_model` 不影响其余模型、`max_fix_rounds=0`/`context_static_only=False`/`exclude=[]` 假值保留、`exclude_add` 去重追加、跨目录相对路径按来源解析）。

#### 4. 验证结果
- 命令：`$env:PM_TEST_ENV = (Resolve-Path env/check-profile.json).Path; .\env\python\python.exe -X utf8 -B -m unittest discover -s repo/tests -v`
- 结果：**`Ran 41 tests in 6.966s — OK`**（原 38 项 + 新增 3 项全通过，0 失败 / 0 跳过）。

---

### CHG-03 · 优化 03：新建与继续运行分开，保护历史记录

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **03** 项（A 组启动链第二步：`02 → 03 → 01 → 04 → 05`）。

#### 1. 现象与影响
- 旧版 `load_task_and_env` 固定写入配置中的 `run-optimized`，先执行 `discover` 再执行 `run` 会直接撞非空目录检查失败；
- 写入型继续阶段（如 `skeleton`/`verify`）会直接覆盖已有 `work/task_config.snapshot.json`，导致全局配置变动后静默替换旧轮次模型，且缺少前置关键产物检查。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/common.py`（`load_task_and_env`）、`repo/orchestrator/orchestrator.py`（`main`）。

#### 3. 判断与改动
- **分离“算配置 / 分配目录 / 保存快照 / 续跑加载”（`repo/orchestrator/common.py`）**：
  - `list_numbered_runs` / `normalize_run_name` / `find_latest_run` / `resolve_existing_run_dir`：按 `run-001` 规则只读扫描并忽略 `run-optimized` 等历史名称，支持 `005`/`run-005` 规范化并拒绝路径穿越；写入续跑强制要求显式指定轮次，仅只读 `status` 允许默认取最新；
  - `allocate_run_dir`：使用 `mkdir(exist_ok=False)` 原子占位，并发冲突自动递增下一号，存在 `run-001` 与 `run-003` 时自动分配 `run-004`；
  - `collect_safe_env_versions` + `save_run_snapshot` + `create_new_run`：新建时写入 `work/task_config.snapshot.json` 与安全环境元信息（`platform`/`python`/`git_commit`/工具目录名），严禁写入任何环境变量或账户凭据，默认禁止覆盖已有快照；
  - `validate_continuation_prerequisites` + `load_existing_run`：继续阶段优先读取原快照，校验 `project_id`、`state.json` 一致性与各阶段前置关键文件，禁止默默切换为新的全局模型；
  - 旧 `load_task_and_env` 同步受保护：续跑已有快照的目录时不再改写快照。
- **总控接入（`repo/orchestrator/orchestrator.py`）**：
  - 新增 `prepare_command_context`，在 100% 保留 `--config` 的同时新增 `--project` + `--run` 入口；
  - 完整 `run` 总是新建编号轮次；独立 `discover` 未传 `--run` 时自动使用临时目录，不占用正式轮次也不污染 `runs/`；只读 `status` 在异常分支也绝不写盘。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_run_allocation_increments_skips_gaps_ignores_legacy_and_handles_concurrency`（跳号 `001/003→004`、忽略 `run-optimized`、8 线程并发占位零碰撞）；
  - `test_two_consecutive_runs_preserve_first_run_hashes_and_exclude_secrets`（连续两轮产出两个目录、快照无凭据泄漏、临时 `discover` 不污染 `runs/`、第二轮结束后首轮目录全文件 SHA-256 哈希 100% 不变）；
  - `test_status_on_missing_run_creates_no_files_and_continuation_keeps_original_snapshot`（查不存在轮次零文件产出、修改全局 `defaults.json` 模型后续跑仍锁定原快照模型、缺前置产物与项目不匹配清晰报错、旧 `--config` 续跑不覆盖快照）。

#### 4. 验证结果
- 全量离线单测：**`Ran 44 tests in 15.941s — OK`**（原 41 项 + 新增 3 项全通过，0 失败 / 0 跳过）。
- CLI 实测：`orchestrator.py discover --project 03` 正常返回 `2` 测试 + `4` 辅助且不在 `runs/03-jmustache/` 新增任何目录；`orchestrator.py status --project 03 --run trial-chg01-20261221-1759` 只读返回状态正常。

---

### CHG-04 · 优化 04：把项目预检查放到首次模型调用之前

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **04** 项（A 组启动链第三步：`02 → 03 → 04 → 01 → 05`）。

#### 1. 现象与影响
- 原 `check_env.py` 只校验共享工具链与部分 03 路径，无法在调模型之前发现具体项目缺失额外依赖（如 `04-chardet` 的 `charset4cj` 目录不存在）、Java 源码语法损坏或缺失 JAR 等阻塞问题，容易进入 `prepare` 后白耗模型额度。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/orchestrator.py`（`Pipeline.prepare`）、`repo/tools/support/java_test_build.py`、`repo/tools/validation/runtime-validation/runtime_verifier.py`。

#### 3. 判断与改动
- **复用仓颉构建逻辑（`repo/tools/validation/runtime-validation/runtime_verifier.py`）**：
  - 强化 `_build_extra_cangjie_deps` 返回码检查，新增 `precompile_cangjie_business`：在独立工作区以 `cjc --output-type=staticlib` 预编译仓颉业务与额外依赖，复用 `_collect_business_cj_files`（自动隔离参考测试）与 `_stdx_flags`，不修改输入工程。
- **新增项目预检查工具（`repo/tools/support/project_precheck.py`）**：
  - 实现 `run_project_precheck`，按顺序执行 8 项结构化检查（`paths`、`writable`、`sources`、`test_scope`、`java_jars`、`cangjie_deps`、`java_precompile`、`cangjie_precompile`）；
  - 每项输出 `name / status / blocking / path / reason / suggestion / log`；阻塞项失败时后续步骤显式标记 `skipped`；
  - 复用 `common.java_classpath` 与 `java_test_build.build_java_tests`，确保检查与编译/分析共用同一依赖清单；使用瞬时探针文件与独立临时区，不占用正式轮次、不修改输入工程。
- **总控接入（`common.py`、`tool_adapters.py`、`orchestrator.py`）**：
  - 在 `Pipeline.prepare()` 提交并行分析任务与首次模型请求之前强制运行 `run_project_precheck` 并保存 `work/00-precheck/precheck_report.json`，未通过则直接阻断且 0 模型调用；
  - 新增 `orchestrator.py check --project <ID>|--config <CFG>` 独立入口（不建正式轮次，返回码 `0`/`1`）。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_precheck_blocks_04_missing_dep_broken_java_and_missing_jar_without_model_calls`：覆盖 `04-chardet` 缺 `charset4cj`、临时损坏 Java 文件、缺 JAR 三种样例，均阻断且确认 `generate_project` 与 `channel.agents` 调用次数为 0；
  - `test_precheck_passes_03_without_creating_formal_run_dir`：覆盖 `03-jmustache` 全部 8 项预检查与双端预编译通过，且不创建任何正式轮次目录。

#### 4. 验证结果
- 全量离线单测：**`Ran 46 tests in 29.817s — OK`**（原 44 项 + 新增 2 项全通过，0 失败 / 0 跳过）。
- CLI 实测：`orchestrator.py check --project 04` 精准报 `cangjie_deps` 缺失 `charset4cj` 且返回码 `1`；`orchestrator.py check --project 03` 全部 8 项通过且返回码 `0`。

---

### CHG-05 · 优化 01：统一入口，避免用户拼接内部命令（`sa.py` + `启动SA.bat`）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **01** 项（至此 A 组 CLI 主干 `02 → 03 → 04 → 01` 全部贯通）。

#### 1. 现象与影响
- 旧版 CLI 必须手动拼接便携 Python 路径、`repo/orchestrator/orchestrator.py`、阶段名与 `--config repo/configs/task_*.json`，容易输错路径或误覆盖历史目录，且运行前缺少模型与额度提示。

#### 2. 证据与定位
- 根目录原有 `初始化环境.bat`、`检查环境.bat`、`启动工作台.bat`，缺少面向命令行的统一入口。

#### 3. 判断与改动
- **新增根目录薄入口 `sa.py`**：
  - 仅做参数解析、项目编号解析、共享环境检查、调用 `02/03/04` 与 `orchestrator.execute` 并原样转发退出码；保留全部旧 CLI 不受影响；
  - 支持 `list`、`check`、`run`、`discover`、`prepare`、`skeleton`、`translate`、`assemble`、`verify`、`mutate`、`status` 命令；
  - `run` / `prepare` 等调模型阶段在启动前展示项目、输入路径、各阶段模型配置及五小时额度安全提示；
  - 不传参数时进入交互菜单，与命令行严格复用同一个 `dispatch_action()`；
  - 对未知编号、重复前缀、缺失环境、缺轮次与缺前置产物均给出直接可执行的中文提示。
- **新增根目录启动脚本 `启动SA.bat`**（纯 ASCII + CRLF + `goto` 结构，规避 Windows `cmd.exe` 的 UTF-8 与括号截断问题）：
  - 基于 `%~dp0` 定位仓库，从任意非仓库工作目录调用均可正常工作；
  - 自动使用便携 `env\python\python.exe -X utf8 -B`；未安装 Python 时支持直接调用 `setup.ps1 -Install` 初始化或给出可执行命令。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_sa_entry_list_check_status_zero_model_calls_and_clear_error_hints`：验证 `list`/`check`/`status` 模型调用为 0 且不创建运行目录、未知编号/重复编号/缺失环境提示、交互菜单复用 `dispatch_action`；
  - `test_sa_bat_runs_from_non_repo_working_directory`：在系统临时目录（非仓库目录）实测调用 `启动SA.bat list` 返回码 `0` 并正确列出 `03-jmustache`。

#### 4. 验证结果
- 全量离线单测：**`Ran 48 tests in 26.980s — OK`**（原 46 项 + 新增 2 项全通过，0 失败 / 0 跳过）。
- 跨目录 BAT 实测：在 `C:\Windows\Temp` 下运行 `D:\cj-new-sa\启动SA.bat list` 与 `D:\cj-new-sa\启动SA.bat status 03 --run trial-chg01-20261221-1759` 均正常输出并退出码 `0`。

---

### CHG-06 · 优化 05：消除 UI 与 CLI 的配置分歧并对齐新版产物（A 组收尾）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **05** 项（至此 A 组启动与任务管理 `02 → 03 → 04 → 01 → 05` 全部闭环）。

#### 1. 现象与影响
- 旧版 `repo/ui/artifacts.py` 仅扫描 `task_*.json`，无法发现仅含 `java/` 与 `cangjie/` 的新项目，也无法识别 `trial-*` / `run-optimized` 等自定义轮次名；
- 旧版 `repo/ui/server.py` 的 `prepare_job()` 手工重解析配置并将历史 `task_config.snapshot.json` 的 `codex`/`batching` 合回新任务、硬编码 `reasoning_effort="medium"`，且提前在 `project.run/work/ui` 写入临时文件，导致 `orchestrator.py run` 的空目录校验失败；同时未兼容 Windows 目录联接形式的 `env/cangjie`；
- 旧版 `repo/ui/workbench.py` 拦截了 `materials/` 预览、只读旧路径 `work/08-runtime-build/fix_packets/` 而漏读新版 `review-*/round_*/fix_packets/`，步骤状态未对齐新版 `prepare` / `verification` 阶段键名；`static/app.js` 总览/流水线页请求路径误写为 `/workbench`。

#### 2. 证据与定位
- 代码位置：`repo/ui/artifacts.py`（`discover`、`Project.run_names`、`overview`、`fix_responses`、`highlights`）、`repo/ui/server.py`（`prepare_job`、`Handler`）、`repo/ui/live_jobs.py`（`Jobs.submit`、`execute`）、`repo/ui/workbench.py`（`STAGE_FILES`、`preview_file`）、`repo/ui/static/{app.js,workbench.js}`、`repo/ui/start_ui.ps1`。

#### 3. 判断与改动
- **复用 02/03/04 统一底座**：
  - `artifacts.py` 直接复用 `common.discover_benchmark_projects` 与 `resolve_task_config`，放开 `RUN_NAME` 对齐 `_SAFE_RUN_NAME_RE`（兼容编号轮次与自定义轮次名）；
  - `live_jobs.py` 改用 03 的 `allocate_run_dir` 原子分配 `run-001`，并支持 `check` 命令不创建任何正式轮次目录；
  - `server.py` 的 `prepare_job` 严格区分“新建/预检（走 02 纯配置合并，绝不合并历史快照，不擅改 `reasoning_effort`）”与“继续旧轮次（走 03 `load_existing_run` 锁定原冻结快照）”；所有临时配置与 scratch 迁出至 `runs/_ui_cache/jobs/<job_id>/`，彻底保持新轮次为空目录；兼容 `env/cangjie` 目录联接并保留 SDK 越界拦截；新增 `GET /api/projects/<id>/precheck` 与 `check`/`assemble` 命令支持。
- **对齐新版产物与阶段键名**：
  - `workbench.py` 放行 `materials/` 预览（保留 `.tool_cache`、`work/ui` 与路径穿越拦截），并在 `STAGE_FILES` 纳入 `work/00-precheck`、`work/project_materials` 与 `work/08-runtime-build/review-*`；
  - `artifacts.py` 的 `_fix_response_records` / `highlights` 同时读取旧版 `fix_packets/` 与新版 `review-*/round_*/fix_packets/`，`overview()` 将 `prepare` / `verification` 对齐到 UI 步骤条；
  - 修复 `static/app.js`（总览资源名 `overview` + 现场实跑新增 `check`）、`static/workbench.js`（新增 `prepare`/`verification`/`00_precheck` 阶段别名、修复空 `runQuery` 拼接 `?path=`、`materials` 徽章）与 `start_ui.ps1`（优先使用当前仓库 `env/`）。
- **独立 UI 回归测试（`repo/tests/test_ui_workflow.py`）**：
  - `test_ui_and_cli_new_run_match_ignoring_stale_snapshot_and_continue_keeps_old_model`：带故意过期快照对照 UI 与 CLI 新任务配置一致、新目录零预写、替换模型后新任务用新值而续跑保留旧值；
  - `test_mock_executor_enters_run_and_check_without_collision_or_extra_run_dir`：用模拟执行器验证 `check` 不建轮次且 UI/CLI 均能无冲突进入 `run`；
  - `test_ui_supports_custom_runs_materials_preview_review_fix_packets_and_new_stage_keys`：验证自定义轮次名、`materials/` 预览、新版 `review-*/round_*/fix_packets/` 与 `prepare`/`verification` 阶段对齐。

#### 4. 验证结果
- 全量离线单测：**`Ran 51 tests in 31.532s — OK`**（原 48 项 + 新增 `test_ui_workflow.py` 3 项全通过，0 失败 / 0 跳过）。
- 实测中还通过新单测即时发现并修复了 Windows 目录联接 `env/cangjie` 下 `prepare_job` 误报 SDK 越界的真实缺陷。

---

### CHG-07 · 优化 06：说明每个候选测试为何入选或落选（候选审计清单 + JUnit 实例发现）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **06** 项（B 组可追溯性第一步：`06 → 07 → 08 → 12`）。

#### 1. 现象与影响
- 原 `test_scope.py` 的 `discover_tests` 仅输出 `selected_test_files` 与 `test_support_files`，未记录测试目录下其他候选文件的去向；
- 以 `03-jmustache` 为例，`CustomSpecTest.java` 与 `OfficialSpecTest.java` 标注 `@RunWith(Parameterized.class)` 并继承抽象父类 `SpecTest.java` 中的 `@Test`，自动模式仅检查本文件测试标记而未选中两子类，但产物中无任何记录说明为何落选或如何核实其真实实例数。

#### 2. 证据与定位
- 代码位置：`repo/tools/translation/java-skeleton-extractor/test_scope.py`（`discover_tests`）、`repo/orchestrator/orchestrator.py`（`do_discover`）、`repo/orchestrator/materials.py`。

#### 3. 判断与改动
- **保留原选择结果并新增候选审计清单（`test_scope.py`）**：
  - 完整保留 `selected_test_files`、`test_support_files` 与 `counts` 的既有计算结果（不擅自改变历史分母）；
  - 对测试目录下全部候选 `.java` 文件（含命中的排除文件）生成 `candidate_audit` 与 `audit_summary`，逐文件记录 `path`、`package`、`role`、`selected`、`is_support`、`is_abstract`、`has_test_marker`、`has_run_with`、`parameterized`、`extends`、`inherits_test_from`（沿父类链解析）、`matched_exclude_rules`、`reason` 与 `review_reason`；
  - 明确区分 `selected_test`、`abstract_test_base`（抽象父类供继承）、`support_only`（仅作支持文件）、`inherited_test_pending`（继承/自定义运行器测试待解析）、`excluded_by_rule`（规则排除）、`not_in_explicit_scope`（显式模式未列入）与 `unreferenced_helper`（未引用辅助）；
  - 新增第二步验证函数 `discover_junit_instances`：复用 `java_test_build.build_java_tests` 与 `junit-platform-console-standalone discover --details=tree --details-theme=ascii`，从已编译字节码实际发现叶测试实例数（兼容 ASCII `'--`/`+--` 与 Unicode 树形输出），避免将参数化测试方法误算作单次执行。
- **产物落盘与登记（`orchestrator.py`、`tool_adapters.py`、`materials.py`）**：
  - `do_discover` 同步写入 `work/01-test-scope/candidate_audit.json` 并登记至 `state.json` 与 `materials.py`（键名 `candidate_audit`）；`tool_adapters.py` 导出 `discover_junit_instances`。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_candidate_audit_covers_explicit_abstract_excluded_plain_and_03_inherited_subclasses`：验证 `03-jmustache` 仍为 `2` 入口 + `4` 支持，同时 `SharedTests.java`/`SpecTest.java` 归类 `abstract_test_base`（`is_support=True`）、`Spec.java`/`SpecAwareTemplateLoader.java` 归类 `support_only`、`CustomSpecTest.java`/`OfficialSpecTest.java` 归类 `inherited_test_pending` 且给出 `inherits_test_from` 与 `review_reason`；并覆盖普通测试、抽象父类+子类、排除规则、显式选择 4 类通用合成测试；
  - `test_junit_discovery_counts_actual_parameterized_instances`：构造继承抽象父类 `@Test` 的 3 组参数化 JUnit4 测试类，验证 `discover_junit_instances` 准确报告 `leaf_count=3` 而非方法声明数 `1`。

#### 4. 验证结果
- 全量离线单测：**`Ran 53 tests in 16.548s — OK`**（原 51 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-08 · 优化 07：逐成员解释从 Java 骨架到仓颉骨架的变化（左连接审计 + 执行入口对账）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **07** 项（B 组可追溯性第二步：`06 → 07 → 08 → 12`）。

#### 1. 现象与影响
- 仅比较源成员数（如 `03` 的 `175`）与槽位数（`134`）无法区分“非范围测试”“骨架直接实现”“未引用支持成员”与“疑似辅助/字段/构造器缺口”；
- 原 `check_skeleton.py` 仅校验直接声明在选中测试文件中的测试成员（`03` 仅 `27` 项），未按 `test_invocations` 的实际 `(source_member_id, execution_class, selector)` 对继承测试做执行入口对账。

#### 2. 证据与定位
- 代码位置：`repo/tools/translation/skeleton-checker/check_skeleton.py`（`source_members`、`verify`）、`repo/orchestrator/materials.py`。

#### 3. 判断与改动
- **全量源成员左连接与继承执行入口对账（`check_skeleton.py`）**：
  - `source_members` 同步收集选中执行类对应的 `test_invocations`；
  - 新增 `_build_member_audit`，以 `source_member_id` 为主键从 `members.json` 向 `member_mapping.json` 及仓颉骨架源码做左连接，输出完整审计报告 `work/05-cangjie-skeleton/member_audit.json`：
    - 逐成员标注 `disposition`（`slot`、`direct_skeleton`、`reused`、`merged_or_inlined`、`blocked`、`excluded_out_of_scope`、`unreferenced_support`、`pending_review`、`missing_required`），记录 `target_files`、`target_members`、`slot_ids`、`evidence`、`referenced_by_mapped`、`calls_helpers` 与 `affected_invocations`；
    - 逐执行入口按 `test_invocations` 的实际 `selector` 与 `execution_class` 对账，支持同一声明对应多个继承执行入口；确实缺少执行映射时阻塞并精确报告源成员与受影响入口；
    - 对未映射但被已映射成员引用的辅助方法/字段/构造器标 `pending_review` 并写入非阻塞 `warnings`（首版不阻塞）；
    - 构建同属类/同文件优先的辅助调用链 `helper_chains`，可离线追踪 `context()`、`test()`、`check()` 等辅助流向；
  - `materials.py` 登记 `member_audit` 路径。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_member_audit_left_join_tracks_inherited_invocations_missing_mapping_and_helper_warnings`：构造抽象父类被 2 个子类继承的通用夹具，验证 1 声明对应 2 执行入口、辅助/字段/构造器未映射仅告警不阻塞、`check → runHelper → context` 链可追踪，删除 1 条继承执行映射后 `verify` 阻塞并精确定位源成员与 `selector`；
  - `test_member_audit_03_snapshot_reconciles_all_members_and_helper_chains`：离线只读拷贝 `03` 实跑现场校验，全部 `175` 源成员左连接完整、`126` 执行入口 `0` 缺失、`3` 构造器与 `15` 字段去向明确，`context`/`test`/`check` 辅助链可追踪。

#### 4. 验证结果
- 全量离线单测：**`Ran 55 tests in 32.380s — OK`**（原 53 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-09 · 优化 08：追踪材料从生成到交付的全过程（组包交付清单 + 四态排障追踪）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **08** 项（B 组可追溯性第三步：`06 → 07 → 08 → 12`）。

#### 1. 现象与影响
- 仅查看 `materials/index.json` 无法证明某个目标接口或项目约定是否真正进入了特定批次和槽位的模型请求包，难以区分“产物从未生成”“已生成未登记”“已登记但被可见性/关键词/上限筛掉”与“已实际交付”；
- 历史上 `03` 曾出现 `Template.execute` 已导出但 45 个槽位未收到完整签名的问题，缺少轻量、防漂移的组包交付台账防止回归。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/material_scheduler.py`（`visible_signatures`、`relevant_c03_signatures`、`project_notes`、`fragment_packets`）、`repo/orchestrator/materials.py`。

#### 3. 判断与改动
- **可见性与签名筛选审计（`material_scheduler.py`）**：
  - 新增 `inspect_signatures` 与 `select_c03_signatures`（保留 `visible_signatures`、`relevant_c03_signatures` 原接口 100% 兼容），记录每条入选签名的 `material_id`、`access_scope`（`public`/`same_package_protected`/`package_visible`，跨包不可访问成员绝不列为公开）、`confidence`、`reason` 与 `content_sha256`；正常模式只输出 `excluded_counts`，传入 `debug_symbols` 时才输出逐条 `debug_excluded`；
  - 新增 `extract_project_notes`，完整保留项目约定的待确认（`needs_confirmation`）、冲突/局限（`has_conflict`、`limitations`）与摘要哈希。
- **组包交付清单与全链路追踪（`material_scheduler.py`、`materials.py`）**：
  - `fragment_packets` 在组包时增量写入 `work/07-fragment-translation/delivery_manifest.json` 并登记至 `materials/index.json`（键名 `delivery_manifest`）；
  - 批次共享材料按 `material_id` 去重存入 `shared_materials`（不重复写入整份源码），`batches[bid]` 与 `slots[sid]` 通过 ID 引用，同时在 `slots[sid].slot_relevant_signatures` 明确区分“该批次可见”与“该槽位直接相关”；
  - 新增 `trace_symbol_delivery(run_dir, symbol, batch_id=..., slot_id=...)`，对照原始产物、`materials/index.json`、`delivery_manifest.json` 与真实 `batches/<bid>_packet.md` 正文，精确区分 `missing_in_artifact`、`generated_unregistered`、`registered_not_selected`、`delivered` 与 `manifest_mismatch`。
- **验收测试（`repo/tests/test_context_delivery.py`）**：
  - `test_delivery_manifest_four_states_visibility_conflicts_and_slot_relevance`：覆盖缺失、已生成未登记、已登记未选中（含跨包 `protected` 与零关键词得分）、已交付及正文被篡改后的 `manifest_mismatch`；验证正常模式不输出逐条排除理由、`debug_symbols` 按需输出、待确认/冲突标记保留；
  - `test_forty_five_slots_execute_regression_distinguishes_batch_visible_and_slot_relevant`：以 45 个调用 `Template.execute` 的槽位 + 5 个无关槽位构造 60+ 签名回归，验证全部 45 个槽位 `delivered` + `batch_visible=True` + `slot_relevant=True`，而同批无关槽位 `batch_visible=True` + `slot_relevant=False`。

#### 4. 验证结果
- 全量离线单测：**`Ran 57 tests in 14.724s — OK`**（原 55 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-10 · 优化 12：补齐现有报告，输出同一份结构化 JSON + Markdown 汇总（B 组收尾）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **12** 项（至此 B 组可追溯性 `06 → 07 → 08 → 12` 全部闭环）。

#### 1. 现象与影响
- 原 `common.py` 的 `write_results_summary` 仅在少数命令正常结束时输出简版 Markdown，缺少配套结构化 JSON，且在失败、中断、交接等待或只执行部分阶段时不会生成截至当时的汇总；
- 原报告未区分“墙钟耗时”与“并发调用累计耗时”，未对复用历史译文的增量消耗（如 `03-callbacks` 的 `64148` Token）做口径警示，也未在日志缺失时保留 `null/未知` 语义或解释 `incomplete`（退出码 `2`）不等于翻译失败。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/common.py`（`RunLayout`、`write_results_summary`）、`repo/orchestrator/orchestrator.py`（`main`）。

#### 3. 判断与改动
- **统一结构化模型驱动双格式报告（`common.py`）**：
  - `RunLayout` 新增 `summary_json`（`results/reports/summary.json`）；
  - 抽出纯只读汇总函数 `build_results_summary(run_dir, state=None, interruption=None)` 与渲染函数 `render_summary_markdown(summary)`，由 `write_results_summary` 同步产出 `slot_status.json`、`summary.json` 与 `summary_report.md`：
    - **实验身份**：项目、轮次、代码提交号、快照路径、模型配置/观测模型、历史材料复用判定（自动结合 `reviewed_project_dir`、`agent_metrics` 阶段完整度与槽位时间戳识别增量复验）与人工干预标识；
    - **时间与消耗**：由 `logs/events.jsonl` 算墙钟总耗时与分阶段耗时，由 `logs/agent_metrics.jsonl` 按 `(stage, attempt)` 聚合调用次数、成功/抢救/失败、累计并发耗时与 Token；缺失日志严格输出 `null` 而不填 `0`；复用历史时标 `cost_scope="incremental_reused"` 并明确警示不可当作从零总成本；
    - **输入到译文规模与 06～10 清单链接**：汇总候选文件、选中文件、支持文件、执行入口、源成员、总槽位、辅助槽位、完成/隔离数及 `candidate_audit`/`member_audit`/`delivery_manifest`/`extra_context`/`slot_status`/`materials_index` 链接；
    - **验证结果与状态语义**：严格区分 `not_run` 与 `failed`，分别展示 Java 基线、仓颉编译、仓颉实际执行（`executed_passed/executed_total`）、原选中范围对账（`scope_passed/total_selected_scope`）、暂缓数、模型判不支持数与修复轮数；保留现有 `assess()` 语义并对 `runtime=passed` 且 `overall=incomplete`（退出码 `2`）给出明确解释。
- **失败 / 中断 / 部分阶段安全落盘（`orchestrator.py`）**：
  - 新增 `_safe_write_summary`，在 `discover`/`prepare`/`skeleton`/`translate`/`assemble`/`verify`/`run`/`mutate` 正常结束、等待 `Handoff` 或抛出异常中断时均生成截至当时的报告；汇总过程自身捕获异常仅告警，绝不覆盖原始主异常。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_structured_summary_replays_historical_experiments_and_flags_reused_cost`：对 `experiments/01-first-run`（编译失败、仓颉未执行、Token `897815`）、`02-optimized-run`（`97/126`、`20` 暂缓、`9` 不支持、Token `687763`）、`03-callbacks`（`100/100` 已执行通过、`100/126` 总范围通过、`17` 暂缓、`9` 不支持、Token `64148` 标 `incremental_reused` 并发出成本警示）做纯只读离线复算验收；
  - `test_structured_summary_handles_static_disabled_missing_logs_and_interruption_without_masking_errors`：覆盖全通过但静态关闭（`incomplete` 口径澄清）、日志缺失（`wall_clock_sec`/`total_tokens`/`agent_calls` 均为 `None`）、阶段中断生成报告以及汇总异常绝不覆盖主异常。

#### 4. 验证结果
- 全量离线单测：**`Ran 59 tests in 13.553s — OK`**（原 57 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-11 · 优化 09：按实际需要提供第三方库知识（`stdx` 最小实现）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **09** 项（C 组翻译与反馈第一步，依赖 08）。

#### 1. 现象与影响
- 原 `material_scheduler.py` 的 `fragment_inputs()` 只要项目任一目标签名出现 `DataModel`，就会把整份 `stdx.serialization.serialization.md` 注入 `target_evidence` 并在所有批次中重复发送，导致不涉及序列化模型的基建包或无关测试包承受多余包体，且未核对库来源归属（同名自定义类型）或 SDK 版本兼容性。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/translation_contexts/stdx.serialization.serialization.md`、`repo/orchestrator/material_scheduler.py`（`MaterialScheduler.fragment_inputs`、`fragment_packets`）、`repo/orchestrator/materials.py`。

#### 3. 判断与改动
- **单份材料内聚元信息与已验证示例（`stdx.serialization.serialization.md`）**：
  - 在同一份材料顶部增加结构化元信息（`library`、`compatible_cangjie_versions`、`compatible_stdx_versions`、`qualified_types`、`short_types`、`verification_basis`），不扩展成通用知识库。
- **按批次按需选择与防误导保护（`material_scheduler.py`）**：
  - 移除 `fragment_inputs()` 的全项目盲目注入；
  - 新增 `_load_library_knowledge`、`_version_matches`、`select_batch_library_knowledge`，在 `fragment_packets()` 组包时仅依据当前批次的**可见签名、骨架导入与补查请求/结果**决定是否投放并批内去重，同步登记到 `delivery_manifest.json`（`category="library_knowledge"`）与 `excluded_counts.library_knowledge_skipped`：
    - 命中 `import stdx.serialization.serialization` 或全限定名 → `provenance="confirmed_import_or_qualified"`，直接投放；
    - 仅命中短类型名且工程中存在同名自定义类型（非 `stdx.*` 包）→ 跳过并记 `custom_type_collision`，防止误导；
    - 仅命中短类型名且无同名自定义类型 → 投放并在头部显式标注 **来源待确认**（`uncertain=True`）；
    - SDK/stdx 版本不匹配 → 跳过并记 `version_mismatch`。
- **验收测试（`repo/tests/test_context_delivery.py`）**：
  - `test_third_party_library_knowledge_is_batch_scoped_and_guards_collision_and_version`：覆盖同项目需要 `DataModelStruct` 批次与无关批次对比（前者命中示例、后者不带且包体更小）、仅短名命中标注来源待确认、自定义 `biz.custom.DataModelStruct` 拦截、版本不匹配（`0.53.18`）拦截。

#### 4. 验证结果
- **本机 SDK 编译实测**：使用 `Cangjie Compiler: 1.2.0 (cjnative)` + `env/stdx/windows_x86_64_cjnative/dynamic/stdx` 编译 `stdx.serialization.serialization.md` 完整示例通过（退出码 `0`）。
- **包体与命中对比**：无关批次单包省去约 `1.0 KB`（`stdx` 知识头 + 示例正文），且在 `delivery_manifest.json` 中清晰区分命中与跳过理由。
- **全量离线单测**：**`Ran 60 tests in 23.719s — OK`**（原 59 项 + 新增 1 项全通过，0 失败 / 0 跳过）。

---

### CHG-12 · 优化 10：区分模型请求、材料缺口与停止原因（补查归因与止损台账）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **10** 项（C 组翻译与反馈第二步，依赖 08）。

#### 1. 现象与影响
- 原 `MaterialScheduler.symbols` 仅缓存查得结果并在无新证据时返回空列表转 `deferred`，未持久化“原始请求、规范化符号、检索范围、已有/新增证据 ID、归因类别与停止原因”，难以区分“漏交补发”“已交签名但缺构造/源码”“索引未命中”“重复无新证据”与“骨架缺失辅助成员”。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/material_scheduler.py`（`MaterialScheduler.symbols`）、`repo/orchestrator/materials.py`、`repo/orchestrator/common.py`。

#### 3. 判断与改动
- **复用 08 交付清单与 07 成员审计输出补查台账（`material_scheduler.py`）**：
  - 保留原有按包缓存、`extra_context.json` 落盘与无新证据返回 `[]` 转 `deferred` 的止损机制；
  - 每次 `symbols(queries=..., slot=...)` 追加写入 `work/07-fragment-translation/symbol_lookup_audit.json`（同步登记到 `materials.py` 与 `summary.json` 的 `manifests`），一个槽位支持多请求独立归类，逐请求保留 `raw_query`、`normalized_symbol`、`target_package`、`search_scope`、`existing_evidence_ids`、`new_evidence_ids`、`category`、`next_action` 与 `stop_reason`：
    - `delivered_omission_recovered`：目标产物存在而本批未交付，补发并保留漏交记录；
    - `signature_delivered_incomplete_evidence`：本批已交付签名，本次补充构造/摘要/适配器等不完整证据；
    - `visibility_restricted`：目标产物存在但受 `private`/跨包 `protected` 限制；
    - `skeleton_or_semantic_gap`：命中 `member_audit.json` 未映射辅助成员，指向 07 或人工复核并附源/目标依据；
    - `duplicate_no_new_evidence`：已交付相同内容无新增信息，停止补查并标待复核；
    - `index_miss_not_proven_absent`：已检索索引均无命中，保留检索范围且不断言业务缺失；
  - 台账顶部显式声明 `need_context_requests` 仅为补查事件数，不可与最终槽位状态直接相加。
- **验收测试（`repo/tests/test_context_delivery.py`）**：
  - `test_symbol_lookup_audit_classifies_gaps_packages_multi_queries_and_preserves_partial_on_interrupt`：覆盖单槽位一次请求 4 类符号独立归类、同符号重复查询转 `duplicate_no_new_evidence` 止损、同包与跨包 `protected` 成员分治，以及 `translate_fragments` 中断保留已完成响应且续跑仅重试有新证据的受影响槽位。

#### 4. 验证结果
- 全量离线单测：**`Ran 61 tests in 13.576s — OK`**（原 60 项 + 新增 1 项全通过，0 失败 / 0 跳过）。

---

### CHG-13 · 优化 11：先定位失败原因，再决定是否发起重翻译（C 组收尾）

- **日期**：2026-12-22
- **对应任务**：《新版SA优化交接》第 **11** 项（至此 C 组翻译与反馈 `09 → 10 → 11` 全部闭环，组长 12 项优化清单全部落地）。

#### 1. 现象与影响
- 原 `Pipeline.verify()` 在 `assess()` 返回 `needs_fix=True` 后直接构造修复包，未区分“环境/基线问题”“槽位外骨架或共享字段共因”“原始模型响应正确但清洗/装配损坏”“单槽位方法体错误”与“数量不一致/已暂缓槽位”，容易对可离线重装配或骨架共因问题盲目发起重翻译。

#### 2. 证据与定位
- 代码位置：`repo/tools/support/feedback-retranslator/feedback_retranslator.py`（`select_slots_for_retranslation`、`build_fix_packets`）、`repo/orchestrator/tool_adapters.py`、`repo/orchestrator/orchestrator.py`（`Pipeline.verify`）。

#### 3. 判断与改动
- **五类结构化失败归因与离线重装配（`feedback_retranslator.py`）**：
  - 新增 `diagnose_verification_failure`，在发起任何修复模型请求前拆分“总体验证失败”与“是否存在可定点重译槽位”两个判断，输出结构化 `diagnosis.json` 并落盘至 `review-*/round_*/diagnosis.json` 与 `verification_history.json`：
    1. `04_precheck`（Java 基线失败、编译器或依赖包缺失、`ENV_OR_CRASH`）→ `stop_env_or_precheck`，不重译；
    2. `assembly_or_clean`（对照 `responses/*_response.json` 原响应、`results/<sid>.json` 清洗结果与 `results/tests/` 装配片段，发现原响应正确但清洗/装配丢代码）→ `offline_reassemble`，调用新增的 `recover_slots_from_raw_responses` 离线重洗并重装配，**0 模型调用**；
    3. `07_skeleton`（存在 `slot_id=None` 的槽位外编译错误，或同一缺失标识符错误跨 ≥2 个槽位 / 命中 `member_audit.json` 待核实声明）→ `stop_skeleton_root_cause`，先定位共因，不盲目逐槽位重译；
    4. `slot_body_error`（可靠定位到具体槽位方法体的 API 或断言错误）→ `targeted_retranslate`，仅对定位槽位发定点修复包（`build_fix_packets` 新增 `allowed_slots` 参数并保留连续相同错误熔断）；
    5. `06_07_10_scope_or_deferred`（仅余数量不一致、已隔离或无有效译文的暂缓/受阻槽位）→ `stop_scope_or_deferred`，不凭计数批量重译。
- **总控接入（`tool_adapters.py`、`orchestrator.py`）**：
  - `Pipeline.verify()` 每轮执行 `diagnose_verification_failure` 并写入 `verification_history.json`；命中 `offline_reassemble` 时离线恢复并重装配一次再复验；`max_fix_rounds=0` 或 `should_retranslate=False` 时安全停止且 0 修复模型调用。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_diagnosis_replays_show_whitespace_offline_reassembly_with_zero_model_calls`：重放 `C001_T117` 局部函数 `showWhitespace` 清洗损坏案例，验证原响应、清洗结果与装配源码三者一致、0 模型调用、`verification_history.json` 完整保留；
  - `test_diagnosis_isolates_single_slot_blocks_shared_root_cause_and_stops_safely`：覆盖单槽位精准进入修复包、重复相同错误熔断、多槽位共用字段归因 `07_skeleton` 拦截、仅 `COUNT_MISMATCH`/暂缓不重译、`max_fix_rounds=0` 安全停止。

#### 4. 验证结果
- 全量离线单测：**`Ran 63 tests in 13.188s — OK`**（原 61 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-14 · 覆盖率模块轻量化与 `02-aho-corasick` 零额度预检

- **日期**：2026-12-22
- **对应任务**：回应《新SA交接》第四节问题 3（动态覆盖率关闭态轻量化）+ 非 `03` 项目泛化零额度预检查。

#### 1. 现象与影响
- 原 `tool_adapters.py` 的 `enrich_context_with_coverage` 在判断 `coverage_mode != "on_demand"` 之前就无条件执行 `from dynamic_coverage import ...`，导致覆盖率关闭态仍加载覆盖率工具及其传递依赖；
- 原 `check_env.py` 在默认关闭覆盖率的情况下仍对 `jacoco_agent_jar` / `jacoco_cli_jar` 强制 `SystemExit` 阻断，而 `project_precheck.py` 未区分 `coverage_mode=off` 与 `on_demand` 的校验口径。

#### 2. 证据与定位
- 代码位置：`repo/orchestrator/tool_adapters.py`（`enrich_context_with_coverage`）、`check_env.py`、`repo/tools/support/project_precheck.py`（`java_jars` 检查项）。

#### 3. 判断与改动
- **延迟导入（`tool_adapters.py`）**：
  - 将 `from dynamic_coverage import collect_on_demand_coverage, find_unresolved_selectors` 移至 `if mode != "on_demand": return ...` 分支之后，关闭态零额外导入、零重复编译与零材料耦合。
- **关闭态放宽 / 开启态严格校验（`check_env.py`、`project_precheck.py`）**：
  - `check_env.py` 将 `jacoco_agent_jar`、`jacoco_cli_jar` 设为可选覆盖率依赖（缺失时输出 `[optional]` 提示而不阻断）；
  - `project_precheck.py` 的 `java_jars` 项在 `policy.coverage_mode == "on_demand"` 时显式强制校验 `jacoco_agent_jar` 与 `jacoco_cli_jar` 存在，关闭态下则不阻断。
- **验收测试（`repo/tests/test_sa_workflow.py`）**：
  - `test_coverage_disabled_is_lazy_imported_and_does_not_require_jacoco_jars`：验证关闭态调用 `enrich_context_with_coverage` 不导入 `dynamic_coverage`；构造缺失 `jacoco_*.jar` 环境，确认 `coverage_mode=off` 预检查通过、切换 `on_demand` 立即在 `java_jars` 拦截。

#### 4. 验证结果
- **全量离线单测**：**`Ran 64 tests in 16.942s — OK`**（原 63 项 + 新增 1 项全通过，0 失败 / 0 跳过）。
- **`02-aho-corasick` 零额度预检实测**：
  - 命令：`.\启动SA.bat check 02`
  - 结果：**`02-aho-corasick -> PASSED`**（8/8 项全通过：`paths`、`writable`、`sources` 40 Java / 32 仓颉业务、`test_scope` 8 测试 + 1 支持、`java_jars` 38 项、`cangjie_deps`、`java_precompile`、`cangjie_precompile` 32 个业务文件隔离参考测试均通过，0 模型调用，0 正式轮次占用）。

---

## 第二部分：自己实跑修改（CHG-01、CHG-15～CHG-22）

### CHG-01 · 修复 `project_materials` 成员哈希 ID 抄错与重载错标导致的 `pmtool merge` 阻断

- **日期**：2026-12-21
- **对应原则**：职责分离（不改 PMTool 原生校验）、守住七模块边界、机械工作交给程序、保留原始响应与可追溯日志、通用无项目特例。

#### 1. 现象与影响
- 在未改动的基线 `feed76c` 上，分别对 `03-jmustache`（`trial-20261221-1721`）与 `02-aho-corasick`（`trial-20261221-1736`）从零执行完整 `run`：
  - `03-jmustache` 耗时 8m26s、消耗 `214,205` CLI Token 后在 `prepare` → `pmtool merge` 失败（退出码 `1`），全部 `126` 个入口被阻断；
  - `02-aho-corasick` 耗时 6m32s、消耗 `194,249` CLI Token 后在完全相同的 `prepare` → `pmtool merge` 失败（退出码 `1`），全部 `8` 个测试文件被阻断。

#### 2. 证据与定位
- **复现命令**：
  - `.\env\python\python.exe -B repo/orchestrator/orchestrator.py run --config repo/configs/local-trial-20261221-1721.json`
  - `.\env\python\python.exe -B repo/orchestrator/orchestrator.py run --config repo/configs/local-trial-02-20261221-1736.json`
- **保留现场**：
  - `D:\cj-new-sa\runs\03-jmustache\trial-20261221-1721\work\project_materials\{merge.log, contribution_global.json, merge_input_1.json}`
  - `D:\cj-new-sa\runs\02-aho-corasick\trial-20261221-1736\work\project_materials\{merge.log, contribution_global.json, merge_input_1.json}`
- **首次偏离位置**：`material_scheduler.py` 的 `project_packets`（L139–L167）与 `project_workflow.py` 的 `_resolve_citation` / `merge_inputs`（L33–L99）。
  - 模型在 374–475 KB 长上下文中准确给出了引文的 `file_id`、`start_line`、`end_line`、`quote`，但手工抄写 26 字符哈希 `M-<24位hex>` 频繁出错（`03` 错 7 处、救回 5 处、漏 2 处；`02` 错 3 处全救回，但 1 处重载错标相邻成员）：
    1. `03` `A1-C04-02` `source[5]`：24 位 hex 漏抄 1 位变 23 位（`M-f4b1b6a35dae8554e34361b`），前 17 位唯一匹配且行号精确重合 `96–98`，被严格 24 位正则拒收；
    2. `03` `A1-C01-06` `source[5]`：尾部漂移，前 10 位唯一匹配且行号精确重合 `412–413`，未满足 14 位硬性前缀门槛；
    3. `02` `A1-012` `source[0]`：引文位于 `PayloadState.java:102-106`（`addEmit` 重载 1，102–107 行），模型填错为同文件隔壁 `addEmit` 重载 2（114–118 行），行范围不相交导致 `pmtool merge` 报 `引用行范围不在所标成员内`。

#### 3. 判断与改动
- **已确认根因**：将“由源码位置对应 26 位哈希 ID”这项机械查表工作交给了模型，而工作流边界的校正范围不完整。
- **具体修改（共 3 个文件，`+146 / -23` 行，未改 PMTool 原生代码）**：
  1. `repo/orchestrator/material_scheduler.py`（`project_packets`，L139–L176）：
     - 参照已有 `file_numbers`，为所有可审阅成员分配确定性短编号（`m0`、`m1`…），同步替换输入包中 `members`、`candidates`、`references` 的长哈希，并在返回任务中附带 `member_aliases` 映射表。
  2. `repo/tools/translation/project-materials/project_workflow.py`（`_resolve_citation`、`merge_inputs`，L33–L115）：
     - `merge_inputs` 先将 `sources[].member_id` 与 `related_members[]` 中的短编号确定性还原为原始 `M-<24hex>`；
     - `_resolve_citation` 仅在无歧义确凿证据下校正（无法唯一确定时仍原样交由 PMTool 拒绝）：
       - 同文件已存在成员若与引文行范围完全不相交，仅当同文件覆盖该行范围的**同名成员存在唯一最窄跨度**时校正（兼容类与同名构造器重载，不同名不猜测）；
       - 未知哈希放宽至 `M-[0-9a-fA-F]{22,26}`，在同文件完整覆盖该行范围的前提下依次检查 `14` 位和 `10` 位唯一前缀；
     - 原始 `contribution_global.json` 保持只读不改，所有校正记入 `merge_input_1.json` 的 `analysis_notes`。
  3. `repo/tests/test_project_pipeline.py`（L69–L145、L214–L215）：
     - 新增通用合成回归单测 `test_citation_resolves_truncated_drifted_and_overloaded_siblings` 与 `test_member_aliases_roundtrip_and_preserve_raw_response`，并在 `test_handoff` 中断言短编号生成与映射完整。

#### 4. 验证结果
- **离线回归单测**：
  - 命令：`$env:PM_TEST_ENV = (Resolve-Path env/check-profile.json).Path; .\env\python\python.exe -X utf8 -B -m unittest discover -s repo/tests -v`
  - 结果：**`Ran 38 tests in 4.620s — OK`**（原 36 项 + 新增 2 项全通过，0 失败 / 0 跳过）。
- **双项目真实失败响应零 Token 离线重放**（临时目录运行，原始试跑现场未改动）：
  - `03-jmustache`（`trial-20261221-1721`）：`pmtool merge` + `pmtool check --live` + `pmtool export --target-signatures` 通过（`items=587`、`issues=20`、`callables=351`、`types=53`）；
  - `02-aho-corasick`（`trial-20261221-1736`）：`pmtool merge` + `pmtool check --live` + `pmtool export --target-signatures` 通过（`items=460`、`issues=14`、`callables=232`、`types=32`）。
- **端到端零干预复跑验证（`03-jmustache` · `trial-chg01-20261221-1759`）**：
  - 命令：`.\env\python\python.exe -B repo/orchestrator/orchestrator.py run --config repo/configs/local-trial-chg01-20261221-1759.json`
  - **全流程一次自主跑通（零人工干预）**，墙钟总耗时 **`18m 37s`**，共 **`20` 次模型调用**，总 CLI Token **`762,925`**（累计调用耗时 `1521.7s`）：
    - `project_materials`（`gpt-6.3-astra`）：1 次，`412 KB`（较改前降 63 KB），`409.0s`，`171,484` Token（较改前省 42,721 Token），**0 处引文编号错误**（`extra analysis_notes=[]`），`pmtool merge/check/export` 一次通过；
    - `05_skeleton`（`gpt-6.2-sol`）：1 次（7 分片单组请求），`129.3s`，`38,589` Token，校验一次通过；
    - `06_batch_translation`（`gpt-6.2-sol`）：17 次（含基建 3 包），`961.9s`，`527,620` Token；
    - `09_fix_r1`（`gpt-6.3-astra`）：1 次定点修复 `C001_T117`（`MustacheParseException.getMessage` → `.message`），`21.4s`，`25,232` Token，编译错误 `2 → 0`。
  - **测试验收指标**：
    - Java 基线：`126 passed / 0 failed / 0 skipped`；
    - 仓颉编译：`ok`；实跑执行：**`96/96` 全通过（0 `COMPILE_FAIL` / 0 `EXEC_MISMATCH` / 0 `PASS_WEAK_WARNING`）**；
    - 全范围通过率 **`96/126`（`76.19%`）**，可迁移通过率 **`96/99`（`96.97%`）**；
    - 剩余 30 项：`27` 项 `BLOCKED_UNSUPPORTED`（主要为反射字段/getter/Lambda 分派/`Iterator` 等真实目标能力缺口），仅 `3` 项 `COUNT_MISMATCH / deferred`（`C001_T015`、`C001_T025`、`C001_T060`，较历史 `02-optimized-run` 的 20 项暂缓大幅下降）。
  - **附带观察**：所有可执行测试已全过且无可修复槽位，但 `assess()` 因存在 `BLOCKED_UNSUPPORTED` 仍将整轮 `status` 标为 `failed`（返回码 `1`），属既有状态语义，后续可在优化项 11/12 中再评估。

---

### CHG-15 · 跨项目实跑 `02-aho-corasick/run-001` 与工作台实测修复

- **日期**：2026-12-22
- **对应背景**：`02-aho-corasick/run-001` 首次端到端试跑（`14m 54s`，`2` 次调用，`234,549` CLI Token）与本地工作台浏览器可视化实测暴露的 3 处真实问题。

#### 1. 现象与影响
- **骨架增量分片合并阻断**：`02-aho-corasick/run-001` 顺利通过 `00_precheck`（8/8）、`01_test_scope`（8 测试 + 1 支持）、`project_materials`（`156,746` Token，`pmtool merge/check/export` 一次通过）和 `05_skeleton` 模型调用（`77,803` Token，11 个分片响应全部生成且类体结构完整），但合并时抛出 `骨架分片缺少 package 声明` 阻断；
- **`sa.py` 中断漏写汇总报告**：通过 `启动SA.bat run 02` 中断后，`results/reports/summary.json` 与 `results/summary_report.md` 未落盘；
- **前端工作台 3 处界面/状态问题**（全程 0 控制台与 HTTP 报错）：`#pipeline` 把 `failed`/`incomplete` 误显示为“暂无记录 / 待运行”；窄视口下 `#run-picker` 多行撑高顶栏、二级导航 5 列网格导致第 6 项折行并轻度遮挡上方卡片；`#runner` 命令卡片 `.kpi-icon` 宽度坍塌导致 SVG 左侧裁切。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\02-aho-corasick\run-001`（完整保留未改动）；
- 源码定位：
  - `repo/tools/translation/cangjie-skeleton-translator/skeleton_parts.py`（`_package`、`merge_class_parts`）：增量分片提示词要求只输出同名 `@Test` 类外壳与本片成员，模型在 `PayloadTrieTest_part02` 与 `TrieTest_part02` 省略了重复 `package ahoCorasick4cj`，合并器仍硬校验增量片必带 `package`；
  - `sa.py`（`dispatch_action`）：`except Handoff` 与 `except Exception` 分支未调用 `orchestrator._safe_write_summary`；
  - `repo/ui/static/app.js`（`showPipeline`、历史日志请求未带 `?run=`）与 `repo/ui/static/styles.css`（`.kpi-icon`、`.topbar .run-control select`、窄屏 `.sidebar` 静态化与 6 列网格）。

#### 3. 判断与改动
- `skeleton_parts.py`：`_package(source, required=True)` 支持可选模式；`merge_class_parts` 仍强制基座分片 `parts[0]` 声明 `package`，增量分片 `parts[1:]` 允许省略 `package`（若显式声明不同 `package` 仍报错）；
- `sa.py`：复用 `orchestrator._safe_write_summary`，在 `Handoff`、异常中断与正常返回（非临时目录）时均落盘汇总报告；
- `repo/ui/static/app.js` & `styles.css`：新增 `stepStatusMeta()` 完整区分各阶段状态；历史日志请求附带 `?run=`；`.kpi-icon` 设为 `inline-flex`；`#run-picker` 单行截断；窄屏下 `.sidebar` 静态定位且 `repeat(6, minmax(0, 1fr))` 防止折行与遮挡；
- 回归单测：`test_sa_workflow.py` 新增 `test_skeleton_incremental_part_allows_omitted_package_and_rejects_mismatch` 与 `test_sa_dispatch_writes_interruption_summary_on_failure`；`test_ui_workflow.py` 新增 `test_ui_pipeline_exposes_failed_status_and_layout_guards`。

#### 4. 验证结果
- **0 Token 离线重放 `02/run-001` 临时副本**：11 份模型分片合并为 8 个仓颉测试文件，`skeleton_check.json` 报告 `errors=[]`、`missing_invocations=[]`，`member_audit.json` 完整对账 127 源成员 / 94 执行入口；
- **全量离线单测**：**`Ran 67 tests in 40.226s — OK`**（原 64 项 + 新增 3 项全通过）；
- **浏览器复验**（`http://127.0.0.1:8765`）：0 控制台报错、0 HTTP 4xx/5xx，`#pipeline` STEP 8/9 正确显示红色 `未全通过`，`#run-picker` 单行不换行，窄屏 6 图标单行不遮挡，`#runner` 图标无裁切，`02/run-001` 的 `precheck_report.json` 与 `candidate_audit.json` 预览正常。

---

### CHG-16 · 跨项目实跑 `02-aho-corasick/run-002` 通用门禁修复（默认放行 0 错误 `partial` 骨架）

- **日期**：2026-12-22
- **对应背景**：`02-aho-corasick/run-002` 通过工作台发起端到端试跑（`816.89s`，`2` 次调用，`231,212` CLI Token），骨架合并与中断汇总报告均已生效，但在 `05_cangjie_skeleton` 门禁处被拦停。

#### 1. 现象与影响
- `02-aho-corasick/run-002` 的 `skeleton_check.json` 为 `errors=[]`、`missing_invocations=[]`、`slots=123`（93/94 测试建槽），仅 1 项 `TrieTest#test_NullInputTextFirstMatch()` 因仓颉 `String` 不可为 `null` 被模型合理标为 `blocked` 并写明原因，返回 `status="partial"`（退出码 `2`）；
- `orchestrator.py` 的 `_allow_partial()` 默认要求显式配置 `policy.diagnose_partial=True`，导致任意项目只要在骨架阶段合理标记哪怕 1 个 `blocked` 测试就会整轮失败。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\02-aho-corasick\run-002\work\05-cangjie-skeleton\skeleton_check.json`；
- 源码定位：`repo/orchestrator/orchestrator.py`（`_allow_partial`，L110–L118）；对照 `cangjie-skeleton-translator/README.md`（退出码 `2`/`partial` 契约为允许继续）与下游 `batch_slicer.py`（L74–L79 已原生将骨架 `blocked` 成员登记为 `blocked` 槽位并保留在原范围分母中）。

#### 3. 判断与改动
- `orchestrator.py`：`_allow_partial()` 按骨架工具契约默认放行 `status == "partial"` 且同时满足 `errors == []`、`not missing_invocations`、`slots > 0` 且受阻成员均写明原因的骨架；需严格阻断时显式配置 `policy.skeleton_partial = "block"`，兼容旧键 `diagnose_partial=True`；
- 同步更新 `repo/orchestrator/README.md`、`repo/tools/translation/cangjie-skeleton-translator/README.md`；
- `test_sa_workflow.py`：更新为 `test_partial_skeleton_allowed_by_default_only_without_structure_errors`，覆盖默认放行、结构错误拦截、0 槽位拦截、缺执行入口拦截与 `skeleton_partial="block"` 严格模式。

#### 4. 验证结果
- **0 Token 离线重放 `02/run-002` 临时副本**：骨架调用 0 次、`05_cangjie_skeleton` 置 `partial`、`translate` 门禁放行且 `test_NullInputTextFirstMatch` 正确记入 `blocked` 槽位；
- **全量离线单测**：**`Ran 67 tests in 18.993s — OK`**；
- **后续跨项目实跑验证**：`02-aho-corasick/run-003` 成功跨过骨架门禁并跑完 17 个片段翻译批次、装配与首轮验证。

---

### CHG-17 · 跨项目实跑 `02-aho-corasick/run-003` 验证诊断修复（消除行内槽位误报 `offline_reassemble`）

- **日期**：2026-12-22
- **对应背景**：`02-aho-corasick/run-003` 首次跑完 `02` 全链路（`19` 次模型调用，`589,985` CLI Token，Java 基线 `94/94` 全通过，仓颉编译仅余 3 个单槽位 API 报错：`C003_T007`、`C006_T020`、`C008_T043`），但验证循环未能进入 `09_fix_r1` 定点修复即以 `compile_failed (3 → 3)` 退出。

#### 1. 现象与影响
- `verification_history.json` 显示 `round_0` 与 `round_1` 均将 `C003_T007`、`C006_T020`、`C008_T043` 误归因为 `action="offline_reassemble"`、`should_retranslate=False`，导致 `09_fix_r1` 修复模型一次未调用；
- 同期核查还发现：若槽位已进入过修复轮次（`fix_rounds > 0`），用旧批次初始响应 `responses/*_response.json` 对比当前 `results/<sid>.json` 存在把已修复译文倒退回旧译文的风险。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\02-aho-corasick\run-003\work\08-runtime-build\verification_history.json` 与 `results\tests\{IntervalTest_test.cj,PayloadTrieTest_test.cj,TrieTest_test.cj}`；
- 源码定位：
  - `repo/tools/support/feedback-retranslator/feedback_retranslator.py`（`diagnose_verification_failure`，L183–L203）：行内骨架槽位（`func ...(): Unit { /* FRAGMENT_BEGIN:... */ ... }`）装配后首尾行包含方法头 `{` 与收尾 `}`，原逻辑用整行严格相等 `asm_slice != exp_slice` 必然误报装配不一致；
  - `repo/orchestrator/orchestrator.py`（`Pipeline.verify`，L192–L230）：`round_0` 离线重装配后，`round_1` 仍未关闭 `offline_reassemble` 检查，无法降级到定点修复。

#### 3. 判断与改动
- `feedback_retranslator.py`：
  - `diagnose_verification_failure` 新增 `allow_offline_reassemble: bool = True`；
  - 跳过 `fix_rounds > 0` 的已修复槽位，杜绝拿旧批次初始响应倒退覆盖；
  - 装配一致性改为检查清洗正文是否完整落在装配切片内（`exp_slice not in asm_slice`），兼容行内方法体与字段初值槽位；
- `orchestrator.py`：
  - `Pipeline.verify()` 传入 `allow_offline_reassemble=not offline_recovered`；若离线重洗未恢复任何槽位（`recovered == 0`），当轮立即以 `allow_offline_reassemble=False` 重新归因并落盘，顺畅进入 `targeted_retranslate`；
- `test_sa_workflow.py`：新增 `test_diagnosis_inline_slot_markers_and_repaired_slots_do_not_false_trigger_offline_reassemble`，覆盖行内方法体/字段槽位不被误判、已修复槽位不被回滚、以及首轮离线重装配无效后次轮自动降级定点修复。

#### 4. 验证结果
- **`02-aho-corasick/run-003` 只读离线复算（0 写入、0 模型调用）**：`diagnose_verification_failure` 准确返回 `action="targeted_retranslate"`、`should_retranslate=True`，精准选中 `C003_T007`、`C006_T020`、`C008_T043`；
- **全量离线单测**：**`Ran 68 tests in 38.600s — OK`**（退出码 `0`，原 67 项 + 新增 1 项全通过，0 失败 / 0 跳过）。

---

### CHG-18 · 基线实跑 `03-jmustache/run-002` 验证诊断修复（收紧 `shared_missing_declaration` 归因条件）

- **日期**：2026-12-22
- **对应背景**：`03-jmustache/run-002` 完整跑通 `precheck` → `prepare` → `05_skeleton` → `06_batch_translation`（16 包，累计 `18` 次调用，`701,920` CLI Token，墙钟 `1652.92s`，Java 基线 `126/126` 全通过），但 `round_0` 编译仅余同批次 8 个槽位（`C001_T063`～`C001_T070`）把 `ByteBuffer` 拼错成 `ByteBufferStream`，却被误判为 `stop_skeleton_root_cause` 未进入 `09_fix_r1`。

#### 1. 现象与影响
- `C001_T063`～`C001_T070` 同批次均报 `undeclared identifier 'ByteBufferStream'`（其余全部已装配槽位 0 编译错误）；
- `diagnose_verification_failure` 仅凭 `len(sids) >= 2` 将 `ByteBufferStream`（`in_member_audit_pending=false`，且在 `members.json` 与骨架映射中均不存在）误归因为 `07_skeleton` 共因并直接终止验证，导致 `09_fix_r1` 修复轮数为 `0`。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\03-jmustache\run-002\work\08-runtime-build\verification_history.json` 与 `results\reports\compile_report.json`；
- 源码定位：`repo/tools/support/feedback-retranslator/feedback_retranslator.py`（`diagnose_verification_failure`，L235–L262）。

#### 3. 判断与改动
- `feedback_retranslator.py`：
  - 从 `member_audit.json`、`members.json`（成员与类简名）与 `member_mapping.json`（`target_member`/`target_class`）汇总测试骨架与源成员真实声明集合 `known_skeleton_names`；
  - 槽位内未声明标识符仅在满足 `sym in pending_skeleton_names` 或 `len(sids) >= 2 and sym in known_skeleton_names` 时才归因 `07_skeleton` 共因（槽位外 `slot_id=None` 错误仍照旧归因 `07_skeleton`）；同批次多个槽位拼错外部/标准库 API 放行进入 `targeted_retranslate`；
- `test_sa_workflow.py`：更新 `test_diagnosis_isolates_single_slot_blocks_shared_root_cause_and_stops_safely`，为 `sharedField` 提供真实源成员条目验证 `07_skeleton` 拦截，同时新增跨槽位外部 API 幻觉（`FakeStdStream`）放行进入 `targeted_retranslate` 断言。

#### 4. 验证结果
- **`03-jmustache/run-002` 只读离线复算（0 写入、0 模型调用）**：`diagnose_verification_failure` 准确返回 `action="targeted_retranslate"`、`should_retranslate=True`，精准选中 `C001_T063`～`C001_T070` 共 8 个槽位；
- **全量离线单测**：**`Ran 68 tests in 38.642s — OK`**（退出码 `0`，0 失败 / 0 跳过）。
- **`03-jmustache/run-002` 真实 `verify` 闭环实测**：依次执行 `09_fix_r1`（`57.88s`，`44,326` Token）与 `09_fix_r2`（`38.19s`，`31,645` Token），编译错误由 `8 → 3 → 0` 收敛；Java 基线 `126/126` 全通过，仓颉执行 **`97/97`（100%）** 全通过，可迁移通过率 **`97/98`（`98.98%`）**，全范围通过率 **`97/126`（`76.98%`）**，仅余 `1` 项 `COUNT_MISMATCH`（`deferred`）与 `28` 项 `BLOCKED_UNSUPPORTED`，随后按 `stop_scope_or_deferred` 安全停止；8 份新版审计产物齐全。

---

### CHG-19 · 大项目实跑 `01-jsoup/run-001` 项目约定材料包超限修复（通用跨语言聚簇自动分片）

- **日期**：2026-12-23
- **对应背景**：`01-jsoup/run-001` 通过工作台发起端到端试跑，顺利通过 `00_precheck`（8/8）、`01_test_scope`（47 测试 + 12 支持，`1,075` 入口）、`02_java_skeleton`（`1,225` 成员）与 `03_context`，但在 `prepare` → `project_materials` 调用模型时被 Codex CLI 直接拒收（耗时 `12.16s`，0 Token）。

#### 1. 现象与影响
- `logs/codex/contribution_global.codex.log` 报错：`Input exceeds the maximum length of 1048576 characters (actual_chars: 3598891)`；
- `01-jsoup` 共 180 个可审阅文件（`5,659` 成员、`12,189` 引用、`501` 已有问题），单份 `analysis_global.md` 达 `3.62 MB`（其中 `overview` 元数据 JSON 约 `1.37 MB`、源码正文约 `2.25 MB`），超出 Codex 单次请求 1 MB 硬上限 3.4 倍，导致所有大型项目在 `project_materials` 阶段必然失败。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\01-jsoup\run-001\logs\codex\contribution_global.codex.log` 与 `logs\agent_metrics.jsonl`；
- 源码定位：`repo/orchestrator/material_scheduler.py`（`project_packets`）无论项目体量大小，始终把全量元数据与源码硬拼为单个 `analysis_global.md`；而下游 `project_workflow.py`（`merge_inputs`/`export_review`）与 PMTool 原生 `merge --analysis *responses` 本身已支持多份分片贡献合并，但 `merge_inputs` 尚未处理跨分片条目 ID 与 `(category, subject, title)` 语义定位冲突。

#### 3. 判断与改动
- `repo/orchestrator/material_scheduler.py`（`PROJECT_PACKET_MAX_CHARS = 550_000`、`_file_cluster_key`、`project_packets`）：
  - **中小项目 100% 兼容**：总字符数 `<= limit` 时仍输出单个 `analysis_global.md` / `contribution_global.json`；
  - **大项目通用自动分片**：总字符数超限时，按跨语言同名聚簇（将同概念的 `X.java` / `x.cj` / `XTest.java` 尽量聚在同一分片），按真实渲染长度贪心装箱为 `analysis_part_01.md`…；每片仅携带本片范围的 `reviewable_file_ids`、`members`（片内短编号）、`candidates`、`references`、精简 `target_contract_review` 与相关 `issues`，提示词明确声明分片范围与 `A{i}-` 编号前缀，单 Agent 串行依次审阅（`codex_runner` 对非翻译阶段保持 `concurrency=1`）；支持 `batching.project_packet_max_chars` 覆盖并设 `950_000` 字符硬护栏；
- `repo/tools/translation/project-materials/project_workflow.py`（`merge_inputs`、`generate_project`）：
  - 保留原始 `contribution_part_*.json` 只读不改；跨分片合并前对完全相同条目去重、对同 ID 异内容条目改名并同步更新 `issue.related_items`、对同 `(category, subject, title)` 语义定位冲突的条目标题追加 `（分片 N）` 并写入 `analysis_notes`；`generate_project` 透传可选 `batching.project_packet_max_chars`；
- `repo/tests/test_project_pipeline.py`：新增 `test_merge_inputs_disambiguates_cross_shard_items_and_remaps_issue_refs` 与 `test_large_project_packets_shard_by_budget_pair_cross_language_and_merge_cleanly`。

#### 4. 验证结果
- **`01-jsoup/run-001` 0 Token 离线重放（临时副本，未改原始现场）**：原 `3.60M` 字符单包拆分为 **7 个分片**（`273,070`～`545,429` 字符，全部 `<= 550K`），180 个可审阅文件互不重叠且 100% 覆盖，`Element.java`/`element.cj`/`ElementTest.java`、`FormElement.*`、`PseudoTextElement.*` 均成对聚在同一分片；模拟贡献经 `merge_inputs` + `pmtool merge --mark-complete` + `pmtool check` 全部通过（`phase=codex_reviewed`，`reviewed_files=180`）；
- **全量离线单测**：**`Ran 70 tests — OK`**（原 68 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-20 · 接入 6 个新基准项目（`09`～`14`）并补齐仓颉多子包 / Java 多模块通用构建与盲测防泄露

- **日期**：2026-12-23
- **对应背景**：旧基准 `04`/`06`/`07`/`08` 存在缺失仓颉依赖、仓颉 0.53 旧包名、Java 注释非 UTF-8 编码或双侧规模失配等问题，从只读源库引入 6 个仓颉 1.x 新项目（`09-thumbnailator`、`10-rebound`、`11-dd-plist`、`12-threeten-extra`、`13-priorityblockingqueue`、`14-concurrentlinkeddeque`）扩展跨项目泛化测试集。

#### 1. 现象与影响
- 原 `runtime_verifier.py` 将所有 `.cj` 拷平至单目录编译，导致 `09`/`11`/`12` 等多子包仓颉项目全部报 `found more than one package declaration for the package`；
- 原 `java_test_build.py` 仅扫描根目录 `src/main/java`，无法构建 Gradle 多模块（`10-rebound` 的 `rebound-core/src/main/java`）或 OpenJDK 标准库测试（`13`/`14`）；
- 原 `project_workflow.py` 仅排除 `**/test/**`、`**/tests/**`，会漏掉写在 `src/` 内的 `*_test.cj`（如 `09`、`13`），存在盲测参考测试泄露风险。

#### 2. 证据与定位
- 源码定位：`repo/tools/validation/runtime-validation/runtime_verifier.py`（`_collect_business_cj_files`、`_package_plan`、`_compile_packages`、`compile_and_run_cangjie`）、`repo/tools/support/java_test_build.py`（`java_source_dirs`、`build_java_tests`）、`repo/tools/translation/java-skeleton-extractor/test_scope.py`、`repo/tools/translation/project-materials/project_workflow.py`（`_config`）。

#### 3. 判断与改动
- **基准副本入库与盲测清理**：将 `09`～`14` 按标准 `benchmarks/<id>/{java,cangjie}` 复制到 `D:\cj-new-sa\benchmarks\`（只读源 `D:\cj-platform` 未改动），彻底清除 `09`～`14` 目标副本中的仓颉测试目录、`*_test.cj` 及演示/基准目录；新增 3 份最小差异配置 `repo/configs/projects/{10-rebound,13-priorityblockingqueue,14-concurrentlinkeddeque}.json`；
- **通用框架能力**：
  - `project_workflow.py`：仓颉源 `exclude` 补齐 `**/*_test.cj`、`**/*Test.cj`；
  - `runtime_verifier.py`：读取 `cjpm.toml` 的 `src-dir`，按包声明与 `import` 依赖做拓扑排序（含环检测）逐包编译静态库与 `.cjo`，单包项目保持原有路径不变；
  - `java_test_build.py` / `test_scope.py`：支持 `scope.java_main_dirs`（允许显式 `[]` 仅走 JDK/classpath）与 `scope.java_test_dirs`；
- **离线回归单测**：新增 `repo/tests/test_build_scope.py`（8 项通用单测）。

#### 4. 验证结果
- **盲测防泄露核验**：`09`～`14` 全部 `cangjie/` 副本均 `0` 个 `*_test.cj`/`*Test.cj`/`@Test`/`@TestCase`/`std.unittest` 残留；
- **预检实测（0 模型额度）**：`sa.py list` 自动发现全部 14 项目；`10-rebound`、`11-dd-plist`、`13-priorityblockingqueue`、`14-concurrentlinkeddeque` 全部 8/8 `PASSED`（`09`/`12` 如实拦截在缺失外部 Java 依赖 JAR），`02`/`03`/`05` 回归全通过；
- **全量离线单测**：**`Ran 78 tests in 48.924s — OK`**（退出码 `0`）。

---

### CHG-21 · 跨项目实跑 `10-rebound/run-001` 装配宏隔离与回调适配器父接口修复

- **日期**：2026-12-23
- **对应背景**：`10-rebound/run-001` 从零跑通 `00_precheck` → `07_fragment_translation`（`9` 次调用、`483,278` Token、`931.5s`，Java 基线通过，36/44 槽位完成，8 份审计产物全齐），但在 STEP 8 编译时因孤立 `@BeforeEach` 宏崩溃阻断。

#### 1. 现象与影响
- `cjc_compile.log` 报错 `@BeforeEach macro can't be used together with @TestCase`（位于 `SpringSystemTest_test.cj:6`）；
- 消除孤立 `@BeforeEach` 后离线重编译进一步暴露：`TestAdapterSpringSystemListener` 与 `TestAdapterSpringListener` 缺少 `Hashable` / `Equatable` 实现导致编译失败（目标接口声明为 `public interface SpringSystemListener <: Hashable & Equatable<SpringSystemListener>`）。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\10-rebound\run-001\{logs/cjc_compile.log, results/tests/SpringSystemTest_test.cj, materials/target_signatures.json}`；
- 源码定位：
  - `repo/tools/translation/fragment-translation/batch_slicer.py`（`assemble_cangjie_tests`）：隔离未完成槽位的方法正则仅移除 `@TestCase`，漏掉了 `@BeforeEach`/`@AfterEach`/`@BeforeAll`/`@AfterAll`/`@Skip`/`@Tag[...]` 等宏，导致 `C002_T001`（`beforeEach`）被隔离后残留 `@BeforeEach` 粘连到下一个 `@TestCase`；
  - `repo/tools/translation/project-materials/project_workflow.py`（`_attach_excerpts`）未把类型声明首行（含 `<: 父接口`）写入 `target_signatures.json` 的 `types[]`，且 `batch_slicer.py` 的 `callback_adapters()` 未检查接口父类型约束。

#### 3. 判断与改动
- `batch_slicer.py`：
  - `assemble_cangjie_tests` 扩充前导宏匹配，隔离未完成方法时连同任意数量的前置测试/生命周期宏及 `static`/`open`/`override`/`internal` 修饰符一并移除，绝不误删类头 `@Test`；
  - `callback_adapters` 解析 `interface.header` / `signature` 中的 `<:` 父接口列表：若仅继承 `Hashable` / `Equatable<Self>`，自动补齐基于递增实例 ID 的 `hashCode(): Int64` 与 `operator func ==(other: <Iface>): Bool`；若存在其他未知父接口则安全跳过，不再生成残缺适配器；
- `project_workflow.py`：`_attach_excerpts` 同步为 `target_signatures.json` 的 `types[]` 补充 `header` 字段（声明首行，不改 PMTool 原生代码）；
- `test_sa_workflow.py`：新增 `test_assemble_isolates_lifecycle_and_stacked_macros_without_leaving_orphans` 与 `test_callback_adapter_handles_hashable_equatable_and_skips_unknown_superinterfaces`。

#### 4. 验证结果
- **`10-rebound/run-001` 临时副本 0 Token 重放**（原现场未改动）：`SpringSystemTest_test.cj` 孤立 `@BeforeEach` 彻底消除，`TestAdapterSpringSystemListener` 与 `TestAdapterSpringListener` 经 `cjc 1.2.0` 编译 **0 错误**；
- **全量离线单测**：**`Ran 80 tests — OK`**（原 78 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-22 · 跨项目实跑 `11`/`13`/`14` 通用边界修复（PMTool 跨字段保守降级 + `context_tool`/PMTool 目录透传）

- **日期**：2026-12-23
- **对应背景**：`11-dd-plist/run-001` 两个 `project_materials` 分片均成功返回（`379,203` Token）但在最后 `pmtool merge` 因 1 条 `ai_analysis + extracted` 组合被拒；`13-priorityblockingqueue/run-001` 与 `14-concurrentlinkeddeque/run-001` 预检通过但在 `03_context` 报 `test_scope 没有匹配到测试源码`（0 Token）。

#### 1. 现象与影响
- **`11-dd-plist/run-001`**：`merge.log` 报 `items.17 (A2-C01-13): Value error, AI 分析不能标记为直接提取`，因 JSON Schema 无法表达跨字段组合禁区，单个状态标签笔误即导致前 12 分钟整轮材料分析报废；
- **`13`/`14`**：`context_build.log` 报 `test_scope 没有匹配到测试源码`，因为 `CHG-20` 新增的 `scope.java_test_dirs` / `scope.java_main_dirs` 已接入 `test_scope.py` 与 `java_test_build.py`，但未透传至 `context_tool.py build`（`--test-root` / `--business-root`）与 `project_workflow._config`。

#### 2. 证据与定位
- 现场路径：`D:\cj-new-sa\runs\11-dd-plist\run-001\work\project_materials\merge.log`、`D:\cj-new-sa\runs\{13-priorityblockingqueue,14-concurrentlinkeddeque}\run-001\logs\context_build.log`；
- 源码定位：`repo/orchestrator/material_scheduler.py`（`project_packets`）、`repo/tools/translation/project-materials/project_workflow.py`（`_config`、`merge_inputs`）、`repo/orchestrator/tool_adapters.py`（`run_context_tool`）、`repo/orchestrator/orchestrator.py`（`Pipeline.prepare`）。

#### 3. 判断与改动
- **PMTool 跨字段状态规则提醒与保守降级（零副作用，不改 PMTool 原生代码）**：
  - `material_scheduler.py`：在 `project_packets` 提示词中显式声明 4 条跨字段禁区（`ai_analysis` 禁标 `extracted`、`heuristic_candidate` 仅标 `pending`、`confirmed` 必填 `confirmation_note`、非 `pending/missing` 必带 `sources`）；
  - `project_workflow.py`（`merge_inputs`）：保留原始 `contribution_*.json` 只读不改；遇到上述跨字段标签笔误时**严格单向保守降级为 `status="pending"`**（绝不自动升级为 `confirmed`，也不篡改引文与正文），并逐条记录至 `analysis_notes`；
- **补齐 `scope.java_main_dirs` / `scope.java_test_dirs` 通用透传（未配置项目零变化）**：
  - `tool_adapters.py`（`run_context_tool`）与 `orchestrator.py`（`Pipeline.prepare`）：新增可选 `scope` 参数，仅当显式配置了非空 `java_main_dirs` / `java_test_dirs` 时向 `context_tool.py build` 透传 `--business-root` / `--test-root`；
  - `project_workflow.py`（`_config`）：仅当显式配置了**非空** `java_main_dirs`（如多模块工程 `rebound-core/src/main/java`）时收窄 PMTool `business.include`；空列表或未配置保持 `["**/*.java"]`，避免隐藏 JDK 业务源码；
- **通用离线回归单测**：
  - `test_project_pipeline.py` 新增 `test_merge_inputs_conservatively_downgrades_invalid_basis_status_combos`；
  - `test_build_scope.py` 新增 `test_context_tool_and_project_workflow_forward_explicit_java_dirs_without_affecting_default`。

#### 4. 验证结果
- **`11-dd-plist/run-001` 临时副本 0 Token 重放**（原现场未改动）：`merge_inputs` 保守降级 `A2-C01-13` 后，`pmtool merge --mark-complete` + `pmtool check` + `pmtool export --target-signatures` 一次全部通过（`phase=codex_reviewed`，`items=631`，`issues=76`，`reviewed_files=83`，导出 9 个仓颉子包、`22` 类型、`320` 可调用签名）；
- **全量离线单测**：**`Ran 82 tests — OK`**（原 80 项 + 新增 2 项全通过，0 失败 / 0 跳过）。

---

### CHG-23 · 前端可视化工作台全面重构与新版 SA 产物深度适配（方案 A：P0+P1+P2）

- **日期**：2026-12-24
- **对应背景**：原 `repo/ui/` 仍沿用 week13 壳子，与新版 SA（优化 01～12）存在多处字段错位、状态误导与导航割裂；在用户确认方案 A 后进行零构建、零外部依赖的全面重整。

#### 1. 现象与影响
- **阶段语义错位**：STEP 3 在 `#pipeline` 中仍读旧版 Java 基线 `passed`/`failed`/`skipped`；STEP 4 不识别 `partial` 状态导致正常放行的骨架被显示成灰色“未开始”；STEP 0 未联动 `00_precheck` 失败状态；STEP 8/9 在编译 0 错且实跑 100% 通过时（如 `03/run-002` `97/97`）仍显示刺眼红色“失败”；
- **新版核心产物不可见**：`summary.json`（双口径通过率、CLI Token、墙钟/累计耗时）、`precheck_report.json`（8 项预检表）、`diagnosis.json`（优化 11 根因归因）及四大审计清单未在界面呈现；
- **交互与性能短板**：顶栏 3 Tab 与侧边栏 6 菜单割裂；工作台缺 0-Token `预检查` 按钮、缺实时 Token/分片进度条、缺关键报告置顶；大项目（如 `01-jsoup` 1,075 用例）全量渲染易卡顿；跨项目对比漏掉未生成对账报告的运行项目；未运行变异时大片留白。

#### 2. 证据与定位
- 源码位置：`repo/ui/artifacts.py`、`repo/ui/workbench.py`、`repo/ui/live_jobs.py`、`repo/ui/static/{index.html,app.js,workbench.js,styles.css}`、`repo/tests/test_ui_workflow.py`。

#### 3. 判断与改动
- **后端数据层（`artifacts.py`、`workbench.py`、`live_jobs.py`）**：
  - `Project` 新增 `summary_data()`、`precheck_report()`、`latest_diagnosis()`、`stage_metrics()`、`audit_summaries()`、`live_progress()`，向 `/overview` 与 `/workspace` 统一暴露 `summary.json`、`precheck`、`diagnosis`、四大审计摘要、分阶段 Token/耗时归集及实时分片进度；
  - `rollup()` 补齐双口径通过率（`pass_rate` / `full_scope_pass_rate`）、`total_tokens`、`wall_clock_sec`、`executed_all_passed` 与 `run_badge`（不改动后端 `assess()` 与 CLI 退出码语义）；
  - `_stage_status()` 补齐 `00_precheck` 失败联动 STEP 0、`05_cangjie_skeleton` `partial` 态保留，以及编译 0 错且实跑全过时的 STEP 8/9 `partial`（青色“实跑全过 / 已收敛”）区分；
  - `workbench.py` 补齐新版审计/报告文件路径并为关键产物标注 `featured=True` 置顶排序；`live_jobs.py` `WATCH` 增加预检报告、指标日志与验证历史监听；
- **前端视图与视觉重整（`index.html`、`workbench.js`、`app.js`、`styles.css`）**：
  - **统一导航**：桌面端顶栏整合全部 6 个核心视图，主内容区统一全宽布局（窄屏切换 6 列底部/顶部图标栏）；切换项目/轮次自动同步 URL 查询参数；
  - **实时工作台（`#workbench`）**：新增 0-Token `预检查` 按钮（不新建正式轮次）、4 卡实时遥测条（结果/槽位交付/CLI Token/耗时与分片进度）、上下文诊断横幅（预检失败 / 优化 11 根因诊断 / 实跑全过说明）、关键报告置顶与可折叠搜索文件树、以及 40 条/页的用例分页加载；
  - **项目总览（`#overview`）**：4 卡 KPI（含可迁移/全范围双进度条、Token 与耗时、编译收敛、质量护栏/槽位交付）、七档对账或槽位分布图、分阶段 Token 与耗时水平占比图（全部采用纯 SVG 实现，100% 遵守严格 CSP `default-src 'self'`，零内联 `style`）、支持状态筛选的 14 项目全景看板，以及可折叠 `summary_report.md` 预览与紧凑型未运行变异提示；
  - **流水线与审计（`#pipeline`）**：修复 STEP 0（8 项预检表 + 候选审计）、STEP 3（真实材料整理分片/条目/Token）、STEP 4（`member_audit` 抽样告警）、STEP 6（SubAgent 表补充模型与 Token 列 + 补查分类）、STEP 7（隔离槽位清单）、STEP 8/9（根因诊断卡与轮次动作）；
- **离线回归测试（`test_ui_workflow.py`）**：新增 `test_ui_exposes_summary_precheck_diagnosis_audits_and_partial_pass_semantics`，覆盖预检失败、实跑全过 `partial_pass`、审计/汇总/诊断数据暴露、关键文件置顶排序及前端严禁内联 `style="` 的 CSP 回归门禁。

#### 4. 验证结果
- **全量离线单测**：**`Ran 83 tests — OK`**（原 82 项 + 新增 1 项全通过，0 失败 / 0 跳过）；
- **浏览器实测验收**（`http://127.0.0.1:8765`，1440×900，覆盖 `03-jmustache/run-002` 与 `11-dd-plist/run-002` 全 6 页面及深浅双主题）：
  - **0 控制台错误（0 CSP 违规）、0 HTTP 错误**；
  - `03/run-002`：STEP 8 正确显示青色`实跑全过`、顶部显示青色 100% 实跑通过横幅、遥测卡显示 `97 / 126` 与 `777.9K`、双口径与分阶段 SVG 柱状图按精确比例渲染；
  - `11/run-002`：STEP 4 显示青色`部分放行`、工作台醒目展示优化 11 `骨架/声明共因止损` (`assertTestXmlContent`)、STEP 3 展示真实材料整理指标（2 分片 / 634 条目 / 379.3K Token）、STEP 6 展示模型/Token 与 62 次补查分类、175 条用例正常分页加载。

---

### CHG-24 · 工作台交互完善、Windows 并发落盘修复与清零全链路实跑复验

- **日期**：2026-12-24
- **对应背景**：在重构后工作台进行清库全链路实跑复验（`03-jmustache`、`05-diff-utils`、`02-aho-corasick`）与高频 UI 操作时，发现 Windows 下前端轮询与后端写盘并发撞锁，以及项目排序、新建轮次状态清空、分页、耗时口径与轮次管理等实用交互缺口。

#### 1. 现象与影响
- **Windows 原子替换撞锁（阻塞级）**：`03-jmustache/run-001` 在第 0 轮验证编译 0 错且实跑 `97/97` 全通过后，后端连续调用 `state.set_slot()` 覆盖 `work/state.json`，恰逢前端 UI 服务器并行读取该文件，触发 `PermissionError: [WinError 5] 拒绝访问` 导致整轮在最后落盘一步中断；
- **工作台交互与口径偏差**：
  - 初始项目列表按编号固定把 `01-jsoup` 排在最前，未按“可通/已过优先”排序；
  - 切换 `＋ 新建轮次` 时界面仍残留上一轮 Token/通过率指标，且不支持自定义轮次名；
  - 用例列表仅为“加载更多”，不方便跳页与切换每页条数；
  - 原第 4 张遥测卡在实时并发（`concurrency=2`）下展示累计 `agent_seconds`，导致视觉上“耗时比右上角总计时还长”；
  - 前端缺少清理误操作或中断轮次的入口。

#### 2. 证据与定位
- 源码位置：`repo/orchestrator/common.py`（`write_text`）、`repo/ui/artifacts.py`（`Project.step_timings`）、`repo/ui/server.py`（`project_sort_key`、`INITIAL_PROJECT_PRIORITY`、`trash_run_dir`、`/delete` 与自定义轮次名创建）、`repo/ui/live_jobs.py`、`repo/ui/workbench.py`、`repo/ui/static/{index.html,app.js,workbench.js,styles.css}`。

#### 3. 判断与改动
- **Windows 瞬态共享锁退避重试（`common.py`）**：
  - `write_text()` 在 `sys.platform == "win32"` 下对 `tmp.replace(path)` 遇到的瞬态 `PermissionError` 增加最多 10 次短退避重试（`20ms`～`100ms`，异常彻底失败时自动清理 `.tmp` 残片），根除 UI 轮询与后台写 `state.json` 并发冲突；
- **项目排序、自定义命名、空态隔离与真分页（`server.py`、`live_jobs.py`、`workbench.js`、`app.js`、`styles.css`）**：
  - 引入 `project_sort_key()` 与 `INITIAL_PROJECT_PRIORITY`：按“通过 > 部分通过 > 已运行 > 运行中 > 失败 > 预检失败 > 未运行”与通过率排序，未运行初始态默认把可通项目（`03`/`05`/`02`/`10`/`11`）排在前面并自动选中首个项目；
  - 新建轮次支持可选自定义名称（合法字符正则校验 + 原子 `mkdir(exist_ok=False)` 防重名覆盖），并引入 `blankNewRunSnapshot()` / `blankNewRunData()`，选中 `＋ 新建轮次` 时立即清空上一轮所有视图指标；
  - `#workbench` 用例列表改为真分页器（`每页 10 / 20 / 50 条` + `上一页 / 页码 / 下一页`）；
- **按步真实墙钟耗时与双端编译实跑遥测卡（`artifacts.py`、`workbench.py`、`workbench.js`、`app.js`）**：
  - 新增 `Project.step_timings(min_sec=5.0)`，从 `summary.json`/`events.jsonl` 提取真实墙钟每步耗时（过滤 `<5s` 的极短步骤），在 STEP 卡与 `#overview` 成本面板清晰展示；
  - 将工作台第 4 张遥测卡升级为 **「双端编译与实跑」**（实时对比 Java 基线与仓颉编译/通过数及修复轮数）；
- **安全移入回收站删除轮次（`server.py`、`index.html`、`app.js`、`styles.css`）**：
  - 新增 `POST /api/projects/<pid>/runs/<run>/delete` 与 `trash_run_dir()`：带二次确认弹窗，把指定轮次移至 `runs/.trash/<pid>/<run>_<timestamp>` 并清理空项目父目录，同时严格拦截运行中轮次（`409`）与非法路径/隐藏目录（`400`）；
- **离线回归单测（`test_sa_workflow.py`、`test_ui_workflow.py`）**：
  - 新增 `test_write_text_retries_transient_permission_error_on_windows`、`test_custom_new_run_name_creates_named_dir_and_rejects_duplicate`、`test_trash_run_dir_moves_run_to_trash_cleans_empty_parent_and_guards_paths`。

#### 4. 验证结果
- **全量离线回归单测**：**`Ran 86 tests in 34.550s — OK (skipped=1)`**（85 项通过、0 失败；仅 1 项依赖旧本地归档目录 `run-trial-01` 的可选快照对比用例自动跳过）；
- **清库从零全链路实跑验证（2026-12-24）**：
  - **`03-jmustache / run-001`**：编译 **0 错误**、修复 **0 轮**，仓颉实跑 **`97/97`（100%）** 全过（可迁移 `97/98 = 98.98%`，全范围 `97/126 = 76.98%`，Java 基线 `126/0/0`，`17` 次调用，`751,243` Token，8 份审计产物齐全）；
  - **`05-diff-utils / run-001`**：编译 **0 错误**、修复 **0 轮**，仓颉实跑 **`13/13`（100%）** 全过（与 Java 基线 `13/5/0` 100% 持平，全范围 `13/18 = 72.22%`，`9` 次调用，`307,260` Token，墙钟 `569.42s`，8 份审计产物齐全）；
  - **UI 删除回收站实测**：前端删除旧 `02-aho-corasick/run-001`、`run-002` 均正确移入 `runs/.trash/02-aho-corasick/` 并实时刷新列表。

---

## 待跟踪后续项（未实施）

1. **大项目骨架分批与装配辅助方法隔离增强（`11-dd-plist/run-002` 实跑暴露，待确认）**：
   - `11-dd-plist/run-002` 已完整跑通 STEP 0～7 并产出 13 个仓颉测试文件，仅因隔离辅助方法 `C014_T017`（`assertTestXmlContent`）直接删除声明导致 2 个调用槽位报 `undeclared identifier`；同时 `05_skeleton` 19 片合并 1 包耗时 944s，可在 `batch_slicer.py` 与 `codex_runner.py` 做通用修复。
2. **版本提交与远程推送（待确认）**：
   - `CHG-01`～`CHG-24` 均已落地并通过全量离线单测（**`85 passed / 1 skipped / 0 failed`**）及 `03`/`05` 清库实跑验证；本改动记录文件已同步至仓库根目录 `D:\cj-new-sa\新版SA改动记录.md`，待确认目标分支与 `benchmarks/09..14` 纳入范围后提交推送。
