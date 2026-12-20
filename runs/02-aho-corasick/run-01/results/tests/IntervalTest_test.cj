package ahoCorasick4cj

import std.unittest.*
import std.unittest.testmacro.*

@Test
class IntervalTest {
    @TestCase
    func test_construct() {
        let interval = Interval(1, 3)
        @Assert(interval.getStart(), Int32(1))
        @Assert(interval.getEnd(), Int32(3))
    }

    @TestCase
    func test_size() {
        @Assert(Interval(0, 2).size(), Int32(3))
    }

    @TestCase
    func test_intervaloverlaps() {
        @Assert(Interval(1, 3).overlapsWith(Interval(2, 4)))
    }

    @TestCase
    func test_intervalDoesNotOverlap() {
        @Assert(!Interval(1, 13).overlapsWith(Interval(27, 42)))
    }

    @TestCase
    func test_pointOverlaps() {
        @Assert(Interval(1, 3).overlapsWith(Int32(2)))
    }

    @TestCase
    func test_pointDoesNotOverlap() {
        @Assert(!Interval(1, 13).overlapsWith(Int32(42)))
    }

    @TestCase
    func test_comparable() {
        var intervals: Array<Interval> = [Interval(4, 6), Interval(2, 7), Interval(3, 4)]
        for (index in 1..intervals.size) {
            let value = intervals[index]
            var position = index
            while (position > 0 && intervals[position - 1].compareTo(value) > 0) {
                intervals[position] = intervals[position - 1]
                position -= 1
            }
            intervals[position] = value
        }
        @Assert(intervals[0].getStart(), Int32(2))
        @Assert(intervals[1].getStart(), Int32(3))
        @Assert(intervals[2].getStart(), Int32(4))
    }

    @TestCase
    func test_checkToString() {
        @Assert(Interval(4, 6).toString(), "4:6")
    }

    @TestCase
    func test_compareToNegativeTest() {
        let unrelated: Object = this
        @Assert(Interval(4, 6).compareTo(unrelated), Int32(-1))
    }

}
