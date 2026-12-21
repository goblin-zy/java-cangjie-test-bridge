# 03-jmustache 实验记录

同一选择范围共 126 个 Java 测试，两次 Java 基线均全通过。工具链见[环境说明](../env/README.md)。点击目录查看译文、报告与调用统计。

| 记录 | 结果 | CLI Token |
|---|---|---:|
| [优化前](01-first-run/) | 额度耗尽，装配 30 个测试和 8 个辅助成员。仓颉编译失败，未运行 | 897815 |
| [优化后](02-optimized-run/) | 从源码重新生成，分阶段调试，修复后 97/126 通过。20 项暂缓、9 项判为不支持 | 687763 |
| [回调专项](03-callbacks/) | 复用上一轮，补译 3 项后 100/126 通过。17 项暂缓、9 项判为不支持 | 64148 |
| [项目约定复验](04-review/) | 21 文件单次审阅。原始响应 4 处引用编号错误，校正后重放合并得到 586 条材料 | 202306 |

后两行是独立专项。100 项结果没有使用复验的新项目约定。两轮均未通过全项目验收，CLI Token 不等于账户扣费。历史中的手工干预见[限制](../repo/docs/已知问题.md)。

## 复查路线

1. 先看各目录 results/reports 下的 Java 基线、编译和对账报告，再看 results/tests 及 logs/agent_metrics.jsonl。首轮没有仓颉运行结果。
2. [下载对应目录同名 ZIP](https://github.com/goblin-zy/java-cangjie-test-bridge/releases/tag/hzy-week15-new_SA-v1)。用 archive.json 核对压缩包哈希，内部 SHA256.json 列出文件清单。
3. 按 work 下的成员表、项目约定、上下文、骨架映射、片段 batches、responses、results 追踪槽位。归档保留阶段材料和模型响应，排除终端会话、重复输入及构建二进制。本地绝对路径已替换为 WORKSPACE 或 USER_HOME。历史配置仅用于审计，新运行请使用 repo/configs。
