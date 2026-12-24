# priorityblockingqueue4cj

仓颉语言的线程安全优先阻塞队列，以 OpenJDK 17 `PriorityBlockingQueue` 的核心行为为基准。

- 版本：0.1.0；状态：Cangjie-TPC 孵化项目，尚未获社区质量验收。
- 领域：通用集合、Cloud；覆盖率：未测量，未提供覆盖率百分比。
- 已验证 SDK：Windows x86_64 Cangjie 1.3.0-alpha.20261025001053；Linux x86_64 1.0.5 容器可运行同一套完整验证，结果见测试说明。
- 无第三方运行依赖；不依赖 Java 运行时。JDK 17 仅用于开发阶段的行为对照。

## 特性与计划

支持默认最小值优先、自定义比较器、重复元素、阻塞取值 `take`、限时 `poll`、集合操作及快照遍历。二叉堆单项入队/出队 O(log n)，批量建堆 O(n)。使用 Mutex（可重入互斥锁）和 Condition（条件变量），空队列消费者等待时释放锁，入队后唤醒。

0.1.0 已完成核心接口、异常恢复和有限并发验证。本轮补充有序双锁转移、大队列差分与 AtomGit 工作流配置。持续集成是否已在服务器触发以平台运行记录为准；长期压力与性能剖析仍是后续计划。

## 项目结构

```text
priorityblockingqueue4cj/
├── src/
│   ├── priority_blocking_queue.cj  # 公开类和同步逻辑
│   ├── binary_heap.cj              # 内部堆
│   ├── queue_test.cj               # 基础、阻塞与异常测试
│   └── transfer_test.cj            # 跨队列转移回归测试
├── examples/demo/                 # 独立消费者示例
├── tests/queue_cli/                # 仓颉行为驱动与并发历史记录
├── tests/java/                     # 调用真实 JDK 队列的对照驱动
├── benchmarks/                    # 仓颉与 Java 基准驱动
├── tools/                         # 可选的 Python 开发验证工具
├── docs/                          # 验证、性能说明和公开证据
├── references/openjdk17/          # 固定版本的上游来源和许可
├── API_MATRIX.md                  # 完整接口和已知差异
├── DESIGN.md                      # 实现、复杂度和锁边界
├── README.OpenSource              # 上游开源信息
└── LICENSE                        # GPLv2 与 Classpath exception
```

## 编译和运行

先从[仓颉官网](https://cangjie-lang.cn/download)安装匹配平台的 SDK，并加载该 SDK 的环境。Windows PowerShell 示例（将路径替换成自己的安装目录）：

```powershell
. 'C:\SDK\cangjie\envsetup.ps1'
Set-Location C:\work\priorityblockingqueue4cj
cjc -v
cjpm build
cjpm test
Set-Location examples\demo
cjpm run
```

Linux 在 SDK 环境中，于仓库根运行 `cjpm build`、`cjpm test`，再运行 `cd examples/demo && cjpm run`。Linux 的验证范围见[测试说明](docs/TEST_REPORT.md)。

Windows 建议将项目及本地依赖放在纯英文路径。若 SDK 自带程序也在进入 main 前崩溃，应先检查 SDK/运行环境；本库已验证的 Windows nightly 版本和下载来源记录于 [environment.lock.json](environment.lock.json)。nightly 链接可能过期，更换版本需重跑测试。`cjpm.toml` 的版本字段为 1.3.0；历史 Linux 1.0.5 的 cjpm 接受了该配置，不代表支持全部 1.0.5 平台。

### 引入依赖

先克隆本库，再在消费者的 `cjpm.toml` 中加入（路径相对消费者目录）：

```shell
git clone https://gitcode.com/Cangjie-TPC/priorityblockingqueue4cj.git
```

```toml
[dependencies]
priorityblockingqueue4cj = { path = "../priorityblockingqueue4cj" }
```

```cangjie
import priorityblockingqueue4cj.PriorityBlockingQueue

main(): Int64 {
    let q = PriorityBlockingQueue<Int64>.natural([5, 1, 3, 1])
    println(q.take())              // 1，取出最优先的元素
    println(q.poll())              // Some(1)，空队列时返回 None
    println(q.peek())              // Some(3)，只查看，不删除
    let highFirst = PriorityBlockingQueue<Int64>({a, b => b.compare(a)})
    highFirst.put(9)
    highFirst.put(2)
    println(highFirst.take())      // 9
    return 0
}
```

完整可编译示例见 [main.cj](examples/demo/src/main.cj)，另包含业务类型比较器、阻塞唤醒和限时返回。`T` 需要 Equatable，只有 `natural` 工厂额外需要 Comparable。[API 矩阵](API_MATRIX.md)列出全部公开入口。

### 可复现的完整验证

Windows 安装 Python 3.10+（只用标准库）与 JDK 17 后，在仓库根运行：

```powershell
python tools/verify.py --sdk C:\SDK\cangjie --java-home C:\SDK\jdk17 --stage-root C:\cjbuild
```

脚本复制源码到真实 ASCII 临时目录，构建库、26 项测试、示例、Java/CJ 对照驱动，并检查 53,124 条基础顺序命令、16,212 条大队列命令和 240 组短并发历史。原始本机日志写入被 Git 忽略的 `artifacts/validation`。此入口支持 Windows 与 Linux x86_64 SDK 布局。Linux 可在已加载 SDK 的环境中运行 `python3 tools/verify.py --sdk "$CANGJIE_HOME"`，需要 Python 3.10+ 和 JDK 17。

Linux 本地或 CI 使用相同入口：`bash tools/ci/run.sh`（需要 Docker）。工作流配置和启用条件见 [CI 说明](docs/CI.md)。

性能复测入口：

```powershell
python tools/benchmark.py --sdk C:\SDK\cangjie --java-home C:\SDK\jdk17 --stage-root C:\cjbuild
```

方法及既有结果见[性能说明](docs/PERFORMANCE_REPORT.md)，功能通过不代表性能达到 Java 水平。

## 约束与限制

逻辑无界，容量参数仅作提示，`put` 不等待空位，但会等待互斥锁；物理内存仍有限。同优先级不保证 FIFO。空 `poll` / `peek` 返回 None；非正超时仍先尝试取出现有元素。快照仅复制容器，不克隆元素，在队对象的优先级字段不应修改。

Mutex 与 Java ReentrantLock 都可重入。锁内回调可以进行本队列的非阻塞只读操作，递归写入由本库主动拒绝。回调不得等待依赖本队列变更的线程。队列之间的 `drainTo` 按固定身份顺序获取两个队列的锁，普通相向转移不会因两把锁顺序相反而死锁；从源或目标的锁内回调发起该转移会被拒绝。任意 `drainWith` 回调、第三个队列或外部锁仍须调用方协调，不提供跨容器事务。Java 中断、序列化和 Stream 等兼容边界见 [API_MATRIX.md](API_MATRIX.md)。

## 许可与参与贡献

维护者：徐文博（个人项目，无维护单位）；AtomGit ID：[2503_94118878](https://gitcode.com/2503_94118878)。欢迎通过项目 Issue / PR 报告问题或贡献测试，参见 [CONTRIBUTING.md](CONTRIBUTING.md)。

本库使用 **GPL-2.0-only WITH Classpath-exception-2.0**；上游测试为 GPL-2.0-only，不自动获得 Classpath exception。见 [LICENSE](LICENSE)、[NOTICE.md](NOTICE.md) 与 [README.OpenSource](README.OpenSource)。本项目托管于 [Cangjie-TPC](https://gitcode.com/Cangjie-TPC/priorityblockingqueue4cj)，由社区贡献者维护，尚未通过社区毕业验收。
