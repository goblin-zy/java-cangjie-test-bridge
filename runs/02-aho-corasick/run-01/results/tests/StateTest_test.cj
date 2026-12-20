package ahoCorasick4cj
import std.collection.ArrayList

import std.unittest.*
import std.unittest.testmacro.*

@Test
class StateTest {
    @TestCase
    func test_constructSequenceOfCharacters() {
        let rootState = State()
        rootState.addState(r'a').addState(r'b').addState(r'c')
        let a = rootState.nextState(r'a').getOrThrow()
        @Assert(a.getDepth(), Int32(1))
        let b = a.nextState(r'b').getOrThrow()
        @Assert(b.getDepth(), Int32(2))
        let c = b.nextState(r'c').getOrThrow()
        @Assert(c.getDepth(), Int32(3))
        @Assert(c.nextState(r'F').isNone())
    }

    @TestCase
    func test_getStates() {
        let rootState = State()
        rootState.addState("foo")
        let currentState = rootState.nextState(r'f').getOrThrow()
        let states = rootState.getStates()
        @Assert(states.size, 1)
        @Assert(refEq(currentState, states.iterator().next().getOrThrow()))
    }

    @TestCase
    func test_getTransitions() {
        let rootState = State()
        rootState.addState("foo")
        let currentState = rootState.nextState(r'f')
        let transitions = rootState.getTransitions()
        @Assert(transitions.size, 1)
        @Assert(transitions.iterator().next().getOrThrow(), r'f')
    }

    @TestCase
    func test_failure() {
        let failureState = State()
        let rootState = State()
        rootState.setFailure(failureState)
        @Assert(refEq(failureState, rootState.failures().getOrThrow()))
    }

    @TestCase
    func test_checkEmits() {
        let rootState = State()
        let state = rootState.addState(r'a')
        let tags = ArrayList<String>()
        tags.add("tag")
        state.addEmit(tags)
        let actual = rootState.nextState(r'a').getOrThrow().emit()
        @Assert(actual.size, 1)
        @Assert(actual.iterator().next().getOrThrow(), "tag")
    }

}
