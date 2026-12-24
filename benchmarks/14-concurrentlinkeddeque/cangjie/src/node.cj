package concurrentlinkeddeque4cj

import std.sync.*

/**
 * 链表指针的公共基类。
 *
 * 存在意义: 仓颉的 AtomicReference 泛型约束要求 T <: Object, 无法承载
 * Option/null, 因此不能用 null 表示"链表端点"。本设计引入该基类,
 * 使 prev/next 指针可以指向两种东西之一:
 *   1. Node<T>    —— 真实节点
 *   2. Terminator —— 边界哨兵(替代 Java 版的 null 与 PREV/NEXT_TERMINATOR)
 *
 * 这与 OpenJDK 中 `Node prevTerminator()` 返回裸 Node 哨兵的思路一致,
 * 但用类型系统显式区分, 更安全。
 */
public open class Link {}

/**
 * 边界哨兵节点(终止节点)。
 *
 * 每个双端队列持有两个实例:
 *   - prevTerm: 左边界, dummy 节点的 prev 指向它
 *   - nextTerm: 右边界, 最后一个节点的 next 指向它
 *
 * 哨兵不承载元素、不参与遍历计数, 仅作为"链表到此为止"的标记。
 * 由于它不含泛型参数且无自引用字段, 可以独立构造,
 * 从而规避了"init 中不能用 this 初始化自身字段"的限制。
 */
public class Terminator <: Link {}

/**
 * 双端队列的真实节点。
 *
 * 关于删除语义(仓颉适配):
 *   Java 原版用 `item = null` 表示节点已被逻辑删除; 但仓颉中若把 item
 *   声明为可变的 ?T, 又无法保证并发可见性(无 volatile 字段)。
 *   因此本实现让 item 构造后不可变, 另用 AtomicBool deleted 作为删除标记,
 *   由 CAS(false→true) 的成功者唯一取走元素, 语义与 Java 的 casItem 等价。
 *
 * @param T 元素类型
 */
public class Node<T> <: Link {
    /** 节点承载的元素; 哑节点(dummy)为 None。构造后不可变, 保证并发读安全。 */
    public let item: ?T

    /** 是否已出队。CAS(false→true) 的成功者是该元素的唯一消费者。 */
    public let deleted: AtomicBool

    /** 前驱指针; 指向 prevTerm 表示该节点是链表首个节点。 */
    public let prev: AtomicReference<Link>

    /** 后继指针; 指向 nextTerm 表示该节点是链表最后一个节点。 */
    public let next: AtomicReference<Link>

    /**
     * 构造节点。prev/next 先以哨兵占位(避免 init 内引用 this),
     * 由调用方在把节点接入链表前通过 store 写入真实指针。
     */
    public init(item: ?T) {
        this.item = item
        this.deleted = AtomicBool(false)
        this.prev = AtomicReference<Link>(Terminator())
        this.next = AtomicReference<Link>(Terminator())
    }
}
