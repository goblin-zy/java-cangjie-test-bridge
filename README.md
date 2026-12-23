# JTCC 双端静态上下文工具

输入Java或仓颉工程，各自独立交付两层材料：默认阅读的当前源码、必要支撑和语义补充；按需查询的完整源码、事实与证据。工具不调用模型，不负责翻译和执行测试。

- [通用 Java 源码入口](docs/general_java.md)：无测试业务查询、缺依赖时的源码与轻量策略，以及骨架/片段 Agent 交接。保留原完整分析入口。

- [参数位置修订与外部消费](docs/parameter_fidelity.md)
- [可靠装配与共同详细协议（当前入口）](docs/reliability_detail.md)
- [架构MVP历史兼容说明](docs/architecture_mvp.md)：源码准备、骨架与槽位、片段装配、仓颉独立分析、双端核查、统一查询。
- [Java独立静态工具](r06/README.md)：保留原Java MVP接口。
- [仓颉独立静态工具](cj_native/README.md)：不依赖Java或覆盖率。
- [Java首次翻译材料](docs/java_before.md)：目标业务不存在时仍可使用。
- [覆盖率证据适配器](coverage_adapter/README.md)：默认关闭，损坏时降级。
- [开发状态](R06_DEVELOPMENT_STATE.md)：实际检查点、验证和暂缓项。

Python3.11+，Java分析使用完整JDK17；仓颉分析/外部编译使用SDK1.2.0。Java分析依赖见tools/jtcc/prototypes/jtcc/requirements.txt；冻结材料的普通读取无需重建工程。

主要入口：`python -m orchestrator.prepare_java`、`python -m orchestrator.review_task`、`python -m orchestrator.lookup`。原`python -m r06`与`python -m cj_native`继续独立使用。所有输出目录必须新建。

支持范围内的模块流程已接通，语义仍为PARTIAL。单任务核查目前先验证完整审核目录，再返回所选任务；稀疏审核目录暂缓。静态结构保留、测试通过和覆盖率相同均不等于翻译语义等价。
