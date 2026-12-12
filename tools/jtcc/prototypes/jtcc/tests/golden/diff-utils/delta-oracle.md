# D7 人工语义增量预期

本文件由原测试与 B01–B06 人工源读整理，不进入生产输出。源码先读，Delta 补充绑定、隐式比较、实现和边界，不重复五组行为程序。

文件整体和 Insert/Delete/Change 应覆盖：Chunk 直接保存 position/list 参数；expected-side equals 的身份、null、精确类、lines null 安全比较与 position 检查；getOriginal/getRevised 返回字段；getDeltas sort 后返回同一内部列表；比较器 > 返回1、<返回-1、相等返回0；两参 diff 构造 MyersDiff 后委托；三参依次对 original/revised/algorithm null 抛 IllegalArgumentException，再 algorithm.diff；MyersDiff 无参构造给 equalizer 赋 DEFAULT_EQUALIZER。

EmptyList 和 EmptyListWithNonEmpty 的闭包包含七份相关声明：diff 两重载、MyersDiff 构造、getDeltas、比较器、getOriginal、getPosition。不能强迫加载 Chunk 构造/equals/getRevised。后者虽需精确类观测说明，仍无 Chunk 对象断言。

同一方法名不等于同一求值；全部原调用、字面量、20断言及直接顺序由必读原源码和逐项锚点联合覆盖。SOURCE_VISIBLE 仅证明语法，不能取代 equals、排序、别名、比较方向或未知效果。不同调用 token 不证明运行时对象不同。

所有声明事实带覆盖/分派条件，回调和全局效果未闭合。集合图例只在父事实确认可信 JDK 构造时出现，项目同名 asList 不触发图例。原152事件/值、75操作、45屏障、32应用、10摘要及相关缺口不删除。

重赋值、PARTIAL/DEFERRED、fixture/helper 或不能安全编码的方法体应引入任务相关的必读 detail/原文回退并计量。回退不强迫读取别的测试片段或无关方法摘要。不能为达到1000软目标隐藏这些材料。
