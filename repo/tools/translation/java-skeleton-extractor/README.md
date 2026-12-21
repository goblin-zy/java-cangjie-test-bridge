# Java 测试骨架提取器

本副本使用蔡俊杰 week12 源码，固定于蒋逸舟集成分支的 `da30d4fcc086b90214e10ddb7c1b9542afcc4fa8`。该版保留声明、原逻辑和成员 ID，另外保存所识别的测试框架、注解参数及继承执行入口 `test_invocations`。成员身份和 JUnit 实际执行实例应分别核对。[固定版本源码](https://github.com/goblin-zy/java-cangjie-test-bridge/blob/da30d4fcc086b90214e10ddb7c1b9542afcc4fa8/%E4%B8%BB%E4%BD%93/Java%E9%AA%A8%E6%9E%B6%E6%8F%90%E5%8F%96%E5%99%A8/JavaTestSkeletonExtractor.java)

- `src/JavaTestSkeletonExtractor.java` 是提取器实现。
- `提取骨架.ps1` 编译并执行提取器。
- `docs/骨架提取-使用说明与输出格式.md` 保留了上游位置和偏移格式说明。

从盲测包根目录加载 `env/activate.ps1` 后，调用：

```powershell
.\主体\java-skeleton-extractor\提取骨架.ps1 -InputPath '<Java 文件或目录>' -OutputDirectory '<新的输出目录>' -JavaHome $env:JAVA_HOME
```

输出为 `original/`、`skeleton/`、`members.json` 和 `extraction-report.md`。包含继承测试时，把所需的基类和辅助源文件一同纳入来源范围。
