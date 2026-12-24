package concurrentlinkeddeque4cj

import std.sync.*

/**
 * 无锁并发双端队列 (ConcurrentLinkedDeque)
 *
 * 移植自 OpenJDK java.util.concurrent.ConcurrentLinkedDeque, 基于 Michael-Scott
 * 无锁算法的双向链表版本。入队/出队均通过 CAS 完成, 不阻塞线程。
 *
 * 仓颉语言适配要点(与 Java 原版的差异):
 *   1. Java 用 `prev/next == null` 表示链表两端。仓颉 AtomicReference 的泛型
 *      约束要求 T <: Object, 无法承载 Option/null, 故引入 Terminator 哨兵
 *      与 Link 基类来表示端点。
 *   2. Java 用 `item = null` 表示逻辑删除; 本实现改用 AtomicBool deleted,
 *      由 CAS(false→true) 的成功者唯一取走元素。
 *   3. 引入永久哑节点 dummy 作为链表左锚点, 使 head/tail 永不为空,
 *      规避了"init 中不能引用 this"导致的自链接初始化难题。
 *
 * 不变量:
 *   - dummy.prev == prevTerm 恒成立, dummy 是链表最左端;
 *   - dummy.next 指向首节点, 空队列时为 nextTerm;
 *   - 最后一个真实节点的 next == nextTerm;
 *   - 所有未删除节点可从 dummy 沿 next 依次到达。
 *
 * @param T 元素类型
 */
public class ConcurrentLinkedDeque<T> {

    private let prevTerm: Terminator
    private let nextTerm: Terminator
    private let dummy: Node<T>
    private let head: AtomicReference<Node<T>>
    private let tail: AtomicReference<Node<T>>

    public init() {
        let pt = Terminator()
        let nt = Terminator()
        let d = Node<T>(None)
        d.prev.store(pt)
        d.next.store(nt)
        d.deleted.store(true)
        this.prevTerm = pt
        this.nextTerm = nt
        this.dummy = d
        this.head = AtomicReference<Node<T>>(d)
        this.tail = AtomicReference<Node<T>>(d)
    }

    // ------------------------------------------------------------------
    // 内部: 定位
    // ------------------------------------------------------------------

    /** 沿 next 链从 tail 提示出发找到尾节点(其 next == nextTerm)。空队列时返回 dummy。 */
    private func lastNode(): Node<T> {
        var p = this.tail.load()
        while (true) {
            let q = p.next.load()
            if (refEq(q, this.nextTerm)) {
                return p
            }
            let nopt = q as Node<T>
            if (nopt.isNone()) {
                return p
            }
            p = nopt.getOrThrow()
        }
        return p
    }

    // ------------------------------------------------------------------
    // 内部: 链接 / 摘除
    // ------------------------------------------------------------------

    /** 将元素链接到队尾(无锁)。 */
    private func linkLast(e: T): Unit {
        let newNode = Node<T>(Some(e))
        newNode.next.store(this.nextTerm)
        while (true) {
            let t = this.tail.load()
            let p = this.lastNode()
            newNode.prev.store(p)
            if (p.next.compareAndSwap(this.nextTerm, newNode)) {
                this.tail.compareAndSwap(t, newNode)
                return
            }
        }
    }

    /** 将元素链接到队首(即 dummy 之后, 无锁)。 */
    private func linkFirst(e: T): Unit {
        let newNode = Node<T>(Some(e))
        newNode.prev.store(this.dummy)
        while (true) {
            let f = this.dummy.next.load()
            newNode.next.store(f)
            if (this.dummy.next.compareAndSwap(f, newNode)) {
                let fopt = f as Node<T>
                if (fopt.isSome()) {
                    fopt.getOrThrow().prev.compareAndSwap(this.dummy, newNode)
                }
                return
            }
        }
    }

    /** 摘除首节点并返回其元素; 队列为空时返回 None。 */
    private func unlinkFirst(): ?T {
        while (true) {
            let f = this.dummy.next.load()
            if (refEq(f, this.nextTerm)) {
                return None
            }
            let fopt = f as Node<T>
            if (fopt.isNone()) {
                return None
            }
            let n = fopt.getOrThrow()
            if (n.deleted.load()) {
                let nx = n.next.load()
                this.dummy.next.compareAndSwap(n, nx)
            } else if (n.deleted.compareAndSwap(false, true)) {
                let nx = n.next.load()
                this.dummy.next.compareAndSwap(n, nx)
                let nxopt = nx as Node<T>
                if (nxopt.isSome()) {
                    nxopt.getOrThrow().prev.compareAndSwap(n, this.dummy)
                }
                // 注: 此处刻意不做 Java 版的 gc-unlink(next 自链接)。
                // 自链接会让正在遍历的迭代器在删除点提前终止、丢失后续元素;
                // 保留有效 next 指针后, 迭代器可安全跳过已删除节点并走完全链。
                return n.item
            }
        }
        return None
    }

    /** 摘除尾节点并返回其元素; 队列为空时返回 None。 */
    private func unlinkLast(): ?T {
        while (true) {
            let t = this.tail.load()
            let p = this.lastNode()
            if (refEq(p, this.dummy)) {
                return None
            }
            if (p.deleted.load()) {
                // p 已被其他线程取走, 协助摘除; 关键: tail 必须前移到前驱 m,
                // 否则 lastNode() 每次都从同一个已删除节点出发, 会陷入死循环。
                let pvopt = p.prev.load() as Node<T>
                if (pvopt.isSome()) {
                    let m = pvopt.getOrThrow()
                    m.next.compareAndSwap(p, this.nextTerm)
                    this.tail.compareAndSwap(t, m)
                } else {
                    this.tail.compareAndSwap(t, p)
                }
            } else if (p.deleted.compareAndSwap(false, true)) {
                let pvopt = p.prev.load() as Node<T>
                if (pvopt.isSome()) {
                    let m = pvopt.getOrThrow()
                    m.next.compareAndSwap(p, this.nextTerm)
                    this.tail.compareAndSwap(t, m)
                }
                // 同上: 不做 gc-unlink(prev 自链接), 保证迭代器可完整遍历
                return p.item
            }
        }
        return None
    }

    // ------------------------------------------------------------------
    // 插入操作
    // ------------------------------------------------------------------

    /** 将元素插入队尾。 */
    public func addLast(e: T): Unit {
        this.linkLast(e)
    }

    /** 将元素插入队首。 */
    public func addFirst(e: T): Unit {
        this.linkFirst(e)
    }

    /** 将元素插入队尾, 恒返回 true(无界队列)。 */
    public func offerLast(e: T): Bool {
        this.linkLast(e)
        return true
    }

    /** 将元素插入队首, 恒返回 true(无界队列)。 */
    public func offerFirst(e: T): Bool {
        this.linkFirst(e)
        return true
    }

    /** 等价于 addLast。 */
    public func add(e: T): Bool {
        this.linkLast(e)
        return true
    }

    /** 等价于 offerLast。 */
    public func offer(e: T): Bool {
        this.linkLast(e)
        return true
    }

    /** 等价于 addFirst(栈语义)。 */
    public func push(e: T): Unit {
        this.linkFirst(e)
    }

    // ------------------------------------------------------------------
    // 移除操作
    // ------------------------------------------------------------------

    /** 移除并返回队首元素; 队列为空时返回 None。 */
    public func pollFirst(): ?T {
        return this.unlinkFirst()
    }

    /** 移除并返回队尾元素; 队列为空时返回 None。 */
    public func pollLast(): ?T {
        return this.unlinkLast()
    }

    /** 等价于 pollFirst。 */
    public func poll(): ?T {
        return this.unlinkFirst()
    }

    /** 等价于 pollFirst(栈语义)。 */
    public func pop(): ?T {
        return this.unlinkFirst()
    }

    /** 移除并返回队首元素; 队列为空时返回 None。 */
    public func removeFirst(): ?T {
        return this.unlinkFirst()
    }

    /** 移除并返回队尾元素; 队列为空时返回 None。 */
    public func removeLast(): ?T {
        return this.unlinkLast()
    }

    // ------------------------------------------------------------------
    // 查看操作
    // ------------------------------------------------------------------

    /** 查看队首元素但不移除; 队列为空时返回 None。 */
    public func peekFirst(): ?T {
        let f = this.dummy.next.load()
        if (refEq(f, this.nextTerm)) {
            return None
        }
        let fopt = f as Node<T>
        if (fopt.isNone()) {
            return None
        }
        let n = fopt.getOrThrow()
        if (n.deleted.load()) {
            return None
        }
        return n.item
    }

    /** 查看队尾元素但不移除; 队列为空时返回 None。 */
    public func peekLast(): ?T {
        let p = this.lastNode()
        if (refEq(p, this.dummy)) {
            return None
        }
        if (p.deleted.load()) {
            return None
        }
        return p.item
    }

    /** 等价于 peekFirst。 */
    public func peek(): ?T {
        return this.peekFirst()
    }

    // ------------------------------------------------------------------
    // 容量与其他
    // ------------------------------------------------------------------

    /**
     * 返回队列中的元素个数。
     * 注意: 与 Java 一致, 该操作为 O(n) 遍历, 且并发场景下结果可能不准确,
     * 仅可用于监控/调试, 不可用于并发控制。
     */
    public func size(): Int64 {
        var count: Int64 = 0
        var cur = this.dummy.next.load()
        while (!refEq(cur, this.nextTerm)) {
            let copt = cur as Node<T>
            if (copt.isNone()) {
                break
            }
            let n = copt.getOrThrow()
            if (!n.deleted.load()) {
                count += 1
            }
            cur = n.next.load()
        }
        return count
    }

    /** 判断队列是否为空。 */
    public func isEmpty(): Bool {
        return refEq(this.dummy.next.load(), this.nextTerm)
    }

    /** 清空队列(逐个摘除首节点)。 */
    public func clear(): Unit {
        while (true) {
            let r = this.unlinkFirst()
            if (r.isNone()) {
                return
            }
        }
    }

    // ------------------------------------------------------------------
    // 迭代器
    // ------------------------------------------------------------------

    /** 返回从队首到队尾的**弱一致性**迭代器(迭代期间允许并发修改, 不抛异常)。 */
    public func iterator(): DequeIterator<T> {
        return DequeIterator<T>(this.dummy.next.load(), this.nextTerm)
    }

    /** 返回从队尾到队首的**弱一致性**迭代器。 */
    public func descendingIterator(): DescendingIterator<T> {
        return DescendingIterator<T>(this.lastNode(), this.dummy)
    }
}
