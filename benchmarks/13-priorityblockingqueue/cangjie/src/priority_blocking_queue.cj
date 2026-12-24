// SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
// Behavioral port of OpenJDK 17 PriorityBlockingQueue; see NOTICE.md.
package priorityblockingqueue4cj

import std.collection.{ArrayList, List}
import std.sync.{Mutex, Condition, AtomicInt64}
import std.time.MonoTime

private let nextQueueIdentity = AtomicInt64(0)

private func allocateQueueIdentity(): Int64 {
    while (true) {
        let current = nextQueueIdentity.load()
        if (current == Int64.Max) {
            throw IllegalStateException("queue identity space exhausted")
        }
        if (nextQueueIdentity.compareAndSwap(current, current + 1)) {
            return current
        }
    }
    throw IllegalStateException("unreachable")
}

/**
 * Logically unbounded, thread-safe minimum-priority queue.
 * Equality is independent of the ordering comparator. Equal priorities are not FIFO.
 * Callbacks may inspect the queue; recursive mutations throw IllegalStateException.
 */
public class PriorityBlockingQueue<T> <: Collection<T> where T <: Equatable<T> {
    private let mutex = Mutex()
    private let identity = allocateQueueIdentity()
    private var notEmpty: Condition
    private var heap: BinaryHeap<T>
    private let order: (T, T) -> Ordering
    private let naturalOrder: Bool
    private var changing = false
    private var waitingConsumers: Int64 = 0

    public init(compare: (T, T) -> Ordering, initialCapacity!: Int64 = 11) {
        this(compare, initialCapacity, false)
    }

    init(compare: (T, T) -> Ordering, capacity: Int64, natural: Bool) {
        order = compare
        naturalOrder = natural
        heap = BinaryHeap<T>(order, capacity)
        synchronized(mutex) {
            notEmpty = mutex.condition()
        }
    }

    public init(elements: Collection<T>, compare: (T, T) -> Ordering) {
        this(elements, compare, false)
    }

    init(elements: Collection<T>, compare: (T, T) -> Ordering, natural: Bool) {
        order = compare
        naturalOrder = natural
        heap = BinaryHeap<T>(elements, order)
        synchronized(mutex) {
            notEmpty = mutex.condition()
        }
    }

    public init(source: PriorityBlockingQueue<T>) {
        this(source.toArray(), source.order, source.naturalOrder)
    }

    public prop size: Int64 {
        get() {
            synchronized(mutex) {
                heap.size
            }
        }
    }

    public func isEmpty(): Bool {
        size == 0
    }

    public func remainingCapacity(): Int64 {
        2147483647
    }

    public func comparator(): ?((T, T) -> Ordering) {
        if (naturalOrder) {
            return None
        }
        return Some(order)
    }

    public func offer(value: T): Bool {
        synchronized(mutex) {
            checkMutation()
            changing = true
            try {
                heap.add(value)
                if (waitingConsumers > 0) {
                    notEmpty.notify()
                }
                return true
            } finally {
                changing = false
            }
        }
    }

    public func offer(value: T, timeout: Duration): Bool {
        // Unbounded producers ignore the time budget, as in java.util.concurrent.
        let _ = timeout
        offer(value)
    }

    public func add(value: T): Bool {
        offer(value)
    }

    public func put(value: T): Unit {
        offer(value)
    }

    public func peek(): ?T {
        synchronized(mutex) {
            heap.peek()
        }
    }

    public func element(): T {
        synchronized(mutex) {
            if (let Some(value) <- heap.peek()) {
                return value
            }
            throw IllegalStateException("queue is empty")
        }
    }

    public func poll(): ?T {
        synchronized(mutex) {
            pollLocked()
        }
    }

    public func remove(): T {
        synchronized(mutex) {
            if (let Some(value) <- pollLocked()) {
                return value
            }
            throw IllegalStateException("queue is empty")
        }
    }

    public func take(): T {
        synchronized(mutex) {
            checkMutation()
            while (heap.size == 0) {
                waitingConsumers++
                try {
                    notEmpty.wait()
                } finally {
                    waitingConsumers--
                }
            }
            return pollLocked().getOrThrow()
        }
    }

    public func poll(timeout: Duration): ?T {
        synchronized(mutex) {
            checkMutation()
            let start = MonoTime.now()
            while (heap.size == 0) {
                let elapsed = MonoTime.now() - start
                if (timeout <= Duration.Zero || elapsed >= timeout) {
                    return None
                }
                // Bound each native wait, without overflowing a MonoTime deadline.
                let remaining = timeout - elapsed
                let chunk = min(remaining, Duration.day)
                waitingConsumers++
                try {
                    notEmpty.wait(timeout: chunk)
                } finally {
                    waitingConsumers--
                }
            }
            return pollLocked()
        }
    }

    public func contains(value: T): Bool {
        synchronized(mutex) {
            heap.indexOf({item => same(item, value)}) >= 0
        }
    }

    public func containsAll(elements: Collection<T>): Bool {
        let snapshot = elements.toArray()
        synchronized(mutex) {
            for (value in snapshot) {
                if (heap.indexOf({item => same(item, value)}) < 0) {
                    return false
                }
            }
            true
        }
    }

    public func remove(value: T): Bool {
        change(
            {
                =>
                    let index = heap.indexOf({item => same(item, value)})
                    if (index < 0) {
                        return false
                    }
                    heap.removeAt(index)
                    true
            }
        )
    }

    public func clear(): Unit {
        change({=> heap.clear()})
    }

    public func addAll(elements: Collection<T>): Bool {
        rejectSelf(elements)
        let snapshot = elements.toArray()
        // Match Collection.addAll: earlier successful insertions remain on failure.
        for (value in snapshot) {
            offer(value)
        }
        return !snapshot.isEmpty()
    }

    public func drainTo(target: List<T>, maxElements!: Int64 = 2147483647): Int64 {
        drainWith({value => target.add(value)}, maxElements: maxElements)
    }

    public func drainTo(target: PriorityBlockingQueue<T>, maxElements!: Int64 = 2147483647): Int64 {
        if (refEq(this, target)) {
            throw IllegalArgumentException("cannot drain to self")
        }
        // A callback may already hold one endpoint out of order. Detect that
        // without waiting for the other endpoint, before taking ordered locks.
        rejectReentrantTransfer()
        target.rejectReentrantTransfer()
        let first = if (identity < target.identity) {
            this
        } else {
            target
        }
        let second = if (identity < target.identity) {
            target
        } else {
            this
        }
        synchronized(first.mutex) {
            synchronized(second.mutex) {
                drainWith({value => target.add(value)}, maxElements: maxElements)
            }
        }
    }

    private func rejectReentrantTransfer(): Unit {
        // tryLock succeeds reentrantly for this thread, but not while another
        // thread owns the lock. A true changing flag therefore identifies a
        // callback on this thread; never inspect it without the lock.
        if (mutex.tryLock()) {
            try {
                checkMutation()
            } finally {
                mutex.unlock()
            }
        }
    }

    // Package-internal observation used to synchronize blocking tests. Reading
    // under mutex proves a consumer registered and released the lock in wait.
    func waitingConsumerCount(): Int64 {
        synchronized(mutex) {
            waitingConsumers
        }
    }

    // A Cangjie adapter for other sinks, including sets and output channels.
    // The sink must accept the item or throw; a failing item's head is retained.
    public func drainWith(accept: (T) -> Unit, maxElements!: Int64 = 2147483647): Int64 {
        change(
            {
                =>
                    let count = min(max(0, maxElements), heap.size)
                    for (_ in 0..count) {
                        let value = heap.peek().getOrThrow()
                        accept(value)
                        heap.poll()
                    }
                    count
            }
        )
    }

    public func removeIf(predicate: (T) -> Bool): Bool {
        change(
            {
                =>
                    let survivors = ArrayList<T>()
                    let oldSize = heap.size
                    for (value in heap.toArray()) {
                        if (!predicate(value)) {
                            survivors.add(value)
                        }
                    }
                    if (survivors.size == oldSize) {
                        return false
                    }
                    // Build first, then commit: predicate/comparator exceptions preserve contents.
                    let replacement = BinaryHeap<T>(survivors, order)
                    heap = replacement
                    true
            }
        )
    }

    public func removeAll(elements: Collection<T>): Bool {
        let snapshot = elements.toArray()
        removeIf({value => snapshot.contains(value)})
    }

    public func retainAll(elements: Collection<T>): Bool {
        let snapshot = elements.toArray()
        removeIf({value => !snapshot.contains(value)})
    }

    public func toArray(): Array<T> {
        synchronized(mutex) {
            heap.toArray()
        }
    }

    public func iterator(): Iterator<T> {
        toArray().iterator()
    }

    public func forEach(action: (T) -> Unit): Unit {
        for (value in toArray()) {
            action(value)
        }
    }

    private func rejectSelf(elements: Collection<T>): Unit {
        if (let Some(queue) <- (elements as PriorityBlockingQueue<T>)) {
            if (refEq(this, queue)) {
                throw IllegalArgumentException("cannot add self")
            }
        }
    }

    private func checkMutation(): Unit {
        if (changing) {
            throw IllegalStateException("recursive mutation in a queue callback")
        }
    }

    // Caller holds mutex. Keep comparison exceptions and recursive callbacks guarded.
    private func pollLocked(): ?T {
        checkMutation()
        changing = true
        try {
            return heap.poll()
        } finally {
            changing = false
        }
    }

    private func same(a: T, b: T): Bool {
        let previous = changing
        changing = true
        try {
            return a == b
        } finally {
            changing = previous
        }
    }

    private func change<R>(action: () -> R): R {
        synchronized(mutex) {
            checkMutation()
            changing = true
            try {
                return action()
            } finally {
                changing = false
            }
        }
    }
}

// Constrain only natural-order construction; custom-comparator elements need no Comparable.
extend<T> PriorityBlockingQueue<T> where T <: Comparable<T> {
    public static func natural(initialCapacity!: Int64 = 11): PriorityBlockingQueue<T> {
        PriorityBlockingQueue<T>({a, b => a.compare(b)}, initialCapacity, true)
    }

    public static func natural(elements: Collection<T>): PriorityBlockingQueue<T> {
        PriorityBlockingQueue<T>(elements, {a, b => a.compare(b)}, true)
    }
}

extend<T> PriorityBlockingQueue<T> <: ToString where T <: Equatable<T> & ToString {
    public func toString(): String {
        toArray().toString()
    }
}
