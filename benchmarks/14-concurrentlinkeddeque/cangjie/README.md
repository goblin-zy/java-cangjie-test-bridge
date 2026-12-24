# concurrentlinkeddeque4cj

![version](https://img.shields.io/badge/version-0.1.0-blue)
![cjc](https://img.shields.io/badge/cjc-1.1.3-orange)
![license](https://img.shields.io/badge/license-Apache--2.0-green)
![platform](https://img.shields.io/badge/platform-windows%20x64-lightgrey)

基于仓颉语言实现的**无锁并发双端队列**,移植自 OpenJDK
[`java.util.concurrent.ConcurrentLinkedDeque`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentLinkedDeque.html)。

## 一、介绍

`ConcurrentLinkedDeque` 是一个**无界、线程安全、无锁(lock-free)**的双端队列。
它基于 Michael-Scott 无锁算法的双向链表版本:所有入队/出队操作都通过 CAS
(Compare-And-Swap)完成,**不会阻塞任何线程**,因此不存在死锁风险,
在高并发"多生产者 / 多消费者"场景下显著优于基于锁的实现。

本库在保持与 Java 原版语义一致的前提下,针对仓颉语言的特性做了等价改造
(详见 [设计文档](doc/design.md))。

**典型适用场景**

- 多生产者、多消费者的任务队列
- 需要同时从两端存取的工作窃取(work-stealing)算法
- 不希望因锁竞争导致线程挂起的低延迟场景

## 二、特性

- ⚡ **完全无锁**:入队、出队均为 CAS 循环,不使用任何互斥锁
- ↔️ **双端操作**:支持从队首 / 队尾双向插入与弹出
- 🧵 **线性化保证**:单次元素操作(add / offer / poll / peek)是可线性化的
- 🔍 **弱一致性迭代器**:迭代期间允许并发修改,不抛异常
- 📦 **无界队列**:`offer` 系列方法恒返回 `true`,不会因容量失败
- 🧪 **完整测试覆盖**:17 个单元测试 + 并发压力测试全部通过

## 三、架构

```
concurrentlinkeddeque4cj
├── src
│   ├── Node.cj                     # Link 基类 / Terminator 哨兵 / Node 节点
│   ├── DequeIterator.cj            # 正向迭代器 / 反向迭代器
│   └── ConcurrentLinkedDeque.cj    # 队列主体(链接、摘除、公开 API)
└── test
    ├── LLT                         # 单元测试:基本功能、迭代器
    ├── HLT                         # 集成测试:并发入队/出队/混合
    └── smoke                       # 冒烟测试:端到端验证
```

**核心设计**

| 机制 | Java 原版 | 本实现(仓颉适配) |
|---|---|---|
| 链表两端 | `prev/next == null` | `Terminator` 哨兵节点 |
| 逻辑删除 | `item = null` | `AtomicBool deleted` |
| 指针类型 | `Node<E>` | `Link` 基类(容纳节点与哨兵) |
| 链表锚点 | 无 | 永久哑节点 `dummy` |
| 元素比较 | `equals()` | — |

> 为什么需要这些改造?因为仓颉的 `AtomicReference` 泛型约束要求 `T <: Object`,
> **无法承载 `Option` / `null`**,且 `init` 中不能引用 `this`。
> 详细推导见 [doc/design.md](doc/design.md)。

## 四、使用示例

### 基本用法

```cj
import concurrentlinkeddeque4cj.*

main(): Int64 {
    let deque = ConcurrentLinkedDeque<Int64>()

    // 队尾入队
    deque.addLast(2)
    deque.addLast(3)
    // 队首入队
    deque.addFirst(1)
    // 现在队列: [1, 2, 3]

    // 查看(不移除)
    println(deque.peekFirst())  // Some(1)
    println(deque.peekLast())   // Some(3)

    // 从两端弹出
    println(deque.pollFirst())  // Some(1)
    println(deque.pollLast())   // Some(3)
    println(deque.pollFirst())  // Some(2)
    println(deque.isEmpty())    // true

    return 0
}
```

### 栈语义

```cj
let stack = ConcurrentLinkedDeque<String>()
stack.push("a")
stack.push("b")
println(stack.pop())   // Some(b)  —— 后进先出
```

### 并发场景

```cj
import std.sync.*
import std.collection.*

let deque = ConcurrentLinkedDeque<Int64>()
let futures = ArrayList<Future<Unit>>()

// 8 个生产者线程并发入队
for (_ in 0..8) {
    let f = spawn {
        for (i in 0..1000) {
            deque.addLast(i)
        }
    }
    futures.add(f)
}
for (f in futures) {
    f.get()
}
println(deque.size())   // 8000
```

### 迭代

```cj
let deque = ConcurrentLinkedDeque<Int64>()
deque.addLast(1)
deque.addLast(2)
deque.addLast(3)

let it = deque.iterator()
while (true) {
    let e = it.next()
    if (e.isNone()) {
        break
    }
    println(e.getOrThrow())
}

// 反向迭代
let rit = deque.descendingIterator()
```

## 五、API 一览

| 分类 | 方法 |
|---|---|
| 插入 | `addFirst` `addLast` `offerFirst` `offerLast` `add` `offer` `push` |
| 移除 | `pollFirst` `pollLast` `poll` `pop` `removeFirst` `removeLast` |
| 查看 | `peekFirst` `peekLast` `peek` |
| 容量 | `size` `isEmpty` `clear` |
| 迭代 | `iterator` `descendingIterator` |

> 完整签名与语义见 [doc/feature_api.md](doc/feature_api.md)。

## 六、依赖

- 仓颉编译器 **cjc 1.1.3** 及以上
- 仅依赖仓颉标准库 `std.sync`(原子类型),无第三方依赖

## 七、限制与注意事项

1. **不支持 `None` 元素** —— 与 Java 的 `checkNotNull` 一致。
2. **`size()` 是 O(n) 遍历**,且并发场景下结果可能不准确,
   只能用于监控 / 调试,**不可用于并发控制**(这与 Java 原版行为一致)。
   判断空请用 `isEmpty()`。
3. **迭代器是弱一致性的**:可能反映也可能不反映迭代期间的并发修改,
   但保证不会读到已出队的元素,也不会抛异常。
4. **部分组合操作非线性化**:Java 原版文档已说明,例如
   `addFirst(A)` 与 `pollFirst()` 并发时,观察者可能先看到 `A B C`
   再看到 `A C`。这是无锁数据结构的固有特性。
5. 本实现**不做 gc-unlink**(节点出队后不把指针自链接),
   以换取迭代器能完整走完链表;代价是已删除节点的内存会保留到整个队列不可达为止。

## 八、开源协议

本项目基于 [Apache License 2.0](LICENSE) 开源,
其中运行时库部分适用 "Runtime Library Exception"。
原始算法与设计参考 OpenJDK(同样为 Apache-2.0 协议)。
