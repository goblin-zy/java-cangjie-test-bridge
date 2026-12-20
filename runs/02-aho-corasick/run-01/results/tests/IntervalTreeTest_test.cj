package ahoCorasick4cj
import std.collection.ArrayList

import std.unittest.*
import std.unittest.testmacro.*

@Test
class IntervalTreeTest {
    @TestCase
    func findOverlaps() {
        let intervals = ArrayList<Intervalable>()
        intervals.add(Interval(0, 2))
        intervals.add(Interval(1, 3))
        intervals.add(Interval(2, 4))
        intervals.add(Interval(3, 5))
        intervals.add(Interval(4, 6))
        intervals.add(Interval(5, 7))
        let intervalTree = IntervalTree(intervals)
        let overlaps = intervalTree.findOverlaps(Interval(1, 3))
        @Assert(overlaps.size, Int64(3))
        assertOverlap(overlaps[0], Int32(2), Int32(4))
        assertOverlap(overlaps[1], Int32(3), Int32(5))
        assertOverlap(overlaps[2], Int32(0), Int32(2))
    }

    @TestCase
    func removeOverlaps() {
        var intervals = ArrayList<Intervalable>()
        intervals.add(Interval(0, 2))
        intervals.add(Interval(4, 5))
        intervals.add(Interval(2, 10))
        intervals.add(Interval(6, 13))
        intervals.add(Interval(9, 15))
        intervals.add(Interval(12, 16))
        let intervalTree = IntervalTree(intervals)
        intervals = intervalTree.removeOverlaps(intervals)
        @Assert(intervals.size, Int64(2))
    }

    func assertOverlap(interval: Intervalable, expectedStart: Int32, expectedEnd: Int32) {
        @Assert(interval.getStart(), expectedStart)
        @Assert(interval.getEnd(), expectedEnd)
    }
}
