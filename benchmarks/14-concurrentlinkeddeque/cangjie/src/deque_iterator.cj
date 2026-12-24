package concurrentlinkeddeque4cj

/**
 * 正向迭代器(从队首到队尾)。
 *
 * 与 Java 版一致, 提供**弱一致性**保证:
 *   - 迭代过程中其他线程可以并发修改队列, 不会抛出异常;
 *   - 迭代器可能反映也可能不反映迭代期间发生的修改;
 *   - 已出队的节点会被自动跳过, 因此不会产生"读到已删除元素"的问题。
 *
 * 实现上依赖这样一个约定: 节点出队后仍保留有效的 next 指针(不做自链接),
 * 这样迭代器才能跨过已删除节点继续向后走完整个链表。
 */
public class DequeIterator<T> <: Iterator<T> {
    private var cur: Link
    private let term: Terminator

    /** @param start 起始指针(应为首节点或 nextTerm) @param term 右边界哨兵 */
    public init(start: Link, term: Terminator) {
        this.cur = start
        this.term = term
    }

    /** 返回下一个未删除的元素; 遍历结束时返回 None。 */
    public func next(): ?T {
        while (!refEq(this.cur, this.term)) {
            let copt = this.cur as Node<T>
            if (copt.isNone()) {
                return None
            }
            let n = copt.getOrThrow()
            this.cur = n.next.load()
            if (!n.deleted.load()) {
                return n.item
            }
        }
        return None
    }
}

/**
 * 反向迭代器(从队尾到队首), 语义与 {@link DequeIterator} 相同, 只是方向相反。
 */
public class DescendingIterator<T> <: Iterator<T> {
    private var cur: Link
    private let stop: Link

    /** @param start 起始指针(应为尾节点) @param stop 终止指针(哑节点 dummy) */
    public init(start: Link, stop: Link) {
        this.cur = start
        this.stop = stop
    }

    /** 返回前一个未删除的元素; 遍历结束时返回 None。 */
    public func next(): ?T {
        while (!refEq(this.cur, this.stop)) {
            let copt = this.cur as Node<T>
            if (copt.isNone()) {
                return None
            }
            let n = copt.getOrThrow()
            this.cur = n.prev.load()
            if (!n.deleted.load()) {
                return n.item
            }
        }
        return None
    }
}
