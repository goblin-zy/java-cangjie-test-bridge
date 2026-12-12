# 原材料和优化后材料怎么看

这里都是实际总控生成并保存的完整输入包，不是手写示意。源工程、scope、冻结索引、目标 fixture 和规则保持相同；没有调用模型或运行 Java/仓颉业务测试。

先看带业务 proof 的异常成员，可以同时看到五份必读材料及两份业务源码回退：

| 格式 | 完整片段包 | bytes / Token |
|---|---|---:|
| R04 原格式 | [B002](commons-proof/r04/B002_packet.md) | 24,420 / 7,275 |
| exact 无损阅读视图 | [B002](commons-proof/exact/B002_packet.md) | 23,484 / 6,668 |
| task 任务策略筛选 | [B002](commons-proof/task/B002_packet.md) | 23,448 / 6,670 |

exact/task 包中的 JSON 保存槽位和 required 映射，正文在同包 T 段。`content` 数组按顺序引用这些段。task 只省略经父契约证明无关的 Integer/isNull 通用说明；异常类型、延迟触发、未知效果及必要业务正文保留。旁边的 `reading-coverage.json` 给出逐槽原路径、哈希和字节覆盖。

骨架 Agent 的实际完整输入：

- [R04 骨架包](commons-proof/r04/LevenshteinDistanceTest_216d9338a4_skeleton_packet.md)
- [exact 骨架包](commons-proof/exact/LevenshteinDistanceTest_216d9338a4_skeleton_packet.md)
- [对应覆盖](commons-proof/exact/LevenshteinDistanceTest_216d9338a4_skeleton_coverage.json)

骨架包保留原提取器的单份完整 Java 骨架；只对 JTCC 辅助材料内的重复事实做共享。源成员、锚点、类型边和未知项仍有独立覆盖。

`real-07` 是未附 R03 source-link proof 的真实工程冻结交付，`commons-proof` 是带匹配 proof 的冻结交付，分别统计，不把两种支持程度混在一起。`shared-two-slot` 是显式放宽字节预算后的两槽同包实验，用于确认共享适用性，不能代替默认 10 KB 验收。

样例 JSON 中的绝对运行路径仅用于原始证据追溯，不是可直接拿来运行的配置。操作命令和文件用途见 [使用说明](../../R05_工具使用与交付文件说明.md)。
