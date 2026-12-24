// SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0
// Heap algorithms adapted from OpenJDK 17 PriorityBlockingQueue.
package priorityblockingqueue4cj

import std.collection.ArrayList

// The queue owns synchronization. This heap never escapes its owning queue.
// Raw storage views are local to an operation, access initialized indices only,
// and are refreshed after any add that may grow the backing array. Callbacks
// cannot resize the list because the queue rejects recursive mutations.
class BinaryHeap<T> {
    private let values: ArrayList<T>
    private let order: (T, T) -> Ordering

    init(order: (T, T) -> Ordering, capacity: Int64) {
        if (capacity < 1) {
            throw IllegalArgumentException("initialCapacity must be positive")
        }
        this.order = order
        values = ArrayList<T>(capacity)
    }

    init(elements: Collection<T>, order: (T, T) -> Ordering) {
        this.order = order
        values = ArrayList<T>(elements)
        var i = values.size / 2
        while (i > 0) {
            i--
            siftDown(i)
        }
    }

    prop size: Int64 {
        get() {
            values.size
        }
    }

    func peek(): ?T {
        values.get(0)
    }

    func toArray(): Array<T> {
        values.toArray()
    }

    func clear(): Unit {
        values.clear()
    }

    func add(value: T): Unit {
        // Compare before changing storage: a throwing comparator leaves it intact.
        let count = values.size
        var data = unsafe { values.getRawArray() }
        var destination = count
        while (destination > 0) {
            let parent = (destination - 1) / 2
            if (order(value, data[parent]) != Ordering.LT) {
                break
            }
            destination = parent
        }
        var hole = count
        values.add(value)
        // add may grow the ArrayList. Refresh only after the new slot is initialized.
        data = unsafe { values.getRawArray() }
        while (hole > destination) {
            let parent = (hole - 1) / 2
            data[hole] = data[parent]
            hole = parent
        }
        data[destination] = value
    }

    func poll(): ?T {
        if (values.isEmpty()) {
            return None
        }
        return removeAt(0)
    }

    func indexOf(predicate: (T) -> Bool): Int64 {
        let count = values.size
        let data = unsafe { values.getRawArray() }
        for (i in 0..count) {
            if (predicate(data[i])) {
                return i
            }
        }
        return -1
    }

    func removeAt(index: Int64): T {
        let end = values.size - 1
        let data = unsafe { values.getRawArray() }
        let result = data[index]
        if (index == end) {
            values.remove(at: end)
            return result
        }
        let moved = data[end]
        // Determine the destination before writing; comparisons may throw.
        // A descendant index encodes its whole path in the bits of index + 1.
        // Replay that path without another comparator call or a path allocation.
        var hole = index
        if (hole > 0 && order(moved, data[(hole - 1) / 2]) == Ordering.LT) {
            while (hole > 0) {
                let parent = (hole - 1) / 2
                if (order(moved, data[parent]) != Ordering.LT) {
                    break
                }
                hole = parent
            }
            let destination = hole
            hole = index
            while (hole > destination) {
                let parent = (hole - 1) / 2
                data[hole] = data[parent]
                hole = parent
            }
        } else {
            var depth = 0
            while (hole < end / 2) {
                var child = hole * 2 + 1
                let right = child + 1
                if (right < end && order(data[right], data[child]) == Ordering.LT) {
                    child = right
                }
                if (order(moved, data[child]) != Ordering.GT) {
                    break
                }
                depth++
                hole = child
            }
            let destination = hole
            hole = index
            // Removing the low bits successively gives the selected ancestors.
            // depth is below 63 for an Int64-indexed heap; shifts stay in range.
            while (depth > 0) {
                depth--
                let next = ((destination + 1) >> depth) - 1
                data[hole] = data[next]
                hole = next
            }
        }
        data[hole] = moved
        values.remove(at: end)
        return result
    }

    private func siftDown(start: Int64): Unit {
        let count = values.size
        let data = unsafe { values.getRawArray() }
        let value = data[start]
        var hole = start
        while (hole < count / 2) {
            var child = hole * 2 + 1
            let right = child + 1
            if (right < count && order(data[right], data[child]) == Ordering.LT) {
                child = right
            }
            if (order(value, data[child]) != Ordering.GT) {
                break
            }
            data[hole] = data[child]
            hole = child
        }
        data[hole] = value
    }
}
