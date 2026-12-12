# D6 人工阅读预期（人工根据原测试及 B01–B06 编写）

这份文件是验收材料，不进入生产渲染。p、d1、d2、d 是人工别名，允许生成器使用其他短 ID；调用出现不能合并。

- 骨架：diffutils.DiffTest extends junit.framework.TestCase，五个 public void 无参测试方法；泛型/继承/注解按原声明保留。
- 共享：JUnit3 风格、JUnit4.11；静态兼容 release7，未恢复 Java5 Maven。定长数组视图、不可变空表、独立可变列表构造不得混淆。
- 输入只描述历史构造；未知效果后的对象内容仍未知。调用 token 不证明运行时对象必不同。PARTIAL 无全序，DEFERRED 不代表已执行。
- Chunk 保存原列表引用；equals 先身份、null、精确类，再 lines null 安全比较，最后 position；List.equals 回调不假设纯。
- getDeltas 尝试排序并返回内部字段；比较器条件依据 original.position，但分派和副作用仍带条件。九次调用不得合并，不增加排序断言。
- 默认 diff 构造 MyersDiff 后转发；三参 original/revised/algorithm 的 null 守卫后调用 algorithm.diff，接口正文仍有缺口。

```text
Insert:
 p=diff(Arrays.asList("hhh"),Arrays.asList("hhh","jjj","kkk")); NOT_NULL(p)
 d1=p.getDeltas(); equals(1,d1.size())
 d2=p.getDeltas(); d=d2.get(0); exactClass(InsertDelta,d)
 objectEquals(new Chunk(1,emptyList()),d.getOriginal())
 objectEquals(new Chunk(1,asList("jjj","kkk")),d.getRevised())
Delete:
 p=diff(asList("ddd","fff","ggg"),asList("ggg")); NOT_NULL(p)
 d1=p.getDeltas(); equals(1,d1.size())
 d2=p.getDeltas(); d=d2.get(0); exactClass(DeleteDelta,d)
 objectEquals(new Chunk(0,asList("ddd","fff")),d.getOriginal())
 objectEquals(new Chunk(0,emptyList()),d.getRevised())
Change:
 from=asList("aaa","bbb","ccc"); to=asList("aaa","zzz","ccc")
 p=diff(from,to); NOT_NULL(p)
 d1=p.getDeltas(); equals(1,d1.size())
 d2=p.getDeltas(); d=d2.get(0); exactClass(ChangeDelta,d)
 objectEquals(new Chunk(1,asList("bbb")),d.getOriginal())
 objectEquals(new Chunk(1,asList("zzz")),d.getRevised())
EmptyList:
 p=diff(new ArrayList(),new ArrayList()); NOT_NULL(p)
 d1=p.getDeltas(); equals(0,d1.size())
EmptyListWithNonEmpty:
 p=diff(new ArrayList(),asList("aaa")); NOT_NULL(p)
 d1=p.getDeltas(); equals(1,d1.size())
 d2=p.getDeltas(); d=d2.get(0); exactClass(InsertDelta,d)
```

所有 objectEquals 均为 expected→actual；最后两个测试不得添加 Chunk 断言。精确类检查仍链接原 Class expected 和 getClass actual。原全部屏障/缺口必须显示或按影响出现点归并映射，不能改成“无副作用”。

骨架只需骨架 Markdown 与源骨架；单片段只需共享 Markdown、该片段 Markdown、该片段源代码；文件整体只需共享 Markdown、文件行为 Markdown、完整源码。JSON/详细投影及其他片段均是按需材料。预算必须包含真实必读集合，不得隐去共享文件或源码。
