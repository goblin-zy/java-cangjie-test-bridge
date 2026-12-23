# 参数位置保真修订与消费实验

基线34102e9。候选补丁经git apply --check后合入；未采用诊断环境的--source替代。工程按原release7/8，骨架解析使用完整JDK17，仓颉SDK/cjpm1.2.0。Python3.13.13用于读取与验收；原生Java重建使用兼容的Python3.12隔离依赖，完整配置与命令随样例保存。

## P0修订

Java断言的role不变，position现在取原生规则parameterRoles；跨调用链按角色表达式起点排序，冲突阻断。不是一律expected在前。旧34102e9的Java DiffTest15条双参和helper1条需要重新导出，不能手动改JSON再重算摘要。仓颉位置与POSITIONAL角色不改变。

导出先核对原生清单、源码集合、契约与来源摘要；读取检查任务路由、名字、跨任务位置、未路由文件、选择器和连续参数编号。共同Schema和原CLI保留。

```powershell
python -m jtcc_detail export --language JAVA --input NATIVE --output NEW_DETAIL
python -m jtcc_detail validate --bundle NEW_DETAIL
python -m jtcc_detail list --bundle NEW_DETAIL
python -m jtcc_detail read --bundle NEW_DETAIL --task TASK --view assertions
python -m jtcc_detail read --bundle NEW_DETAIL --task TASK --view observation --id ASSERTION --max-bytes 5000
```

observation提供单断言表达式、精度、方向和有序参数。参数位置仅为STATEMENT或定义在当前断言外时，expression为null并给expressionStatus；合法Java null可由字面量和源码区分，未知ID则BLOCKED。summary/contract不接受id，observation必须给task+断言id。校验仍遍历整个包，响应更小不等于更快。

## P1外部消费

同一读取器独立读取两端新导出各5任务20断言。consumer.py先列任务和断言，再精确读取observation；consumer-map.json是作者显式给出的样例任务清单，不按文件序号建立配对，也不输出等价结论。

新小工程真实javac --release8编译通过，含JUnit4消息在前、Jupiter消息在后、重复变量、AssertJ链、跨文件重载helper。4个测试中3条支持断言有明确位置；链式isEqualTo被现有原生分析标为UNSUPPORTED_FLUENT_TERMINAL，显式缺口，不虚构实参位置。因此P1为PARTIAL。

Levenshtein完整源码已实际尝试重建，环境中断后得到负数超时记录，原日志保留，标BLOCKED。已有9测56断言仅供冻结回放，不冒称新重建。没有扩D0—D7或新增链式解释规则。

## P2成本实验

相同五测固定输入：关闭、有效、过期、跨测各冷启动一次和进程内三次重复，共80次。按sourceVerification、evidenceVerification、hitMapping、selection、assembly拆分，外部记录elapsed与launchAndExitApprox；该近似值不是纯启动时间。

有效证据确实改变片段，127命中/107定位/7提升保持；静态共同详细包全部文件摘要相同。归档LIVE回放，不是新采集。此次五测首读关闭35830字节、开启40499字节，约增加13%；有效组重复中位数的跨测中位数约3.48秒，关闭约0.068秒；映射约3.30秒、验真约0.079秒。原始值与查询字节/耗时见cost/results.json。

重复定位占主要成本，本轮没有足够证据证明增加共享缓存收益，按测量阶段停止，不引入路径/mtime缓存。进程内既有源复核记忆和冷CLI差异已注明，不能外推性能收益。覆盖默认关闭，不按未命中删除必要源码。
