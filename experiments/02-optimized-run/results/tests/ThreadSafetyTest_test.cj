package cjmustache
import std.collection.ArrayList
import std.time.MonoTime
import stdx.serialization.serialization.*

import std.io.*
import std.sync.*
import std.unittest.*
import std.unittest.testmacro.*

class CountingLoader <: TemplateLoader {
    private let counterValue: AtomicInt32 = AtomicInt32(0)

    public func getTemplate(name: String): InputStream { counterValue.fetchAdd(1)
    if (name != "templateB") {
        throw IllegalArgumentException()
    }
    let source = ByteBuffer()
    source.write("Template B content".toArray())
    return source }

    public func counter(): Int32 { return counterValue.load() }
}

@Test
class ThreadSafetyTest {
    private static let templateA: String = "Template A content\n{{> templateB}}"
    private static let templateB: String = "Template B content"

    @TestCase
    func testTemplateLoading(): Unit { // 4096 也可运行，因耗时较长而禁用。
    let threadCounts: Array<Int32> = [1, 2, 4, 8, 16, 32, 256, 1024]
    for (threadCount in threadCounts) {
        templateLoadingIsThreadSafe(threadCount)
    } }

    func templateLoadingIsThreadSafe(nThreads: Int32): Unit { if (nThreads <= 0) {
        throw IllegalArgumentException()
    }
    let arrived = AtomicInt32(0)
    let loader = CountingLoader()
    let compiler = Mustache.compiler().withLoader(loader)
    let source = ByteBuffer()
    source.write(templateA.toArray())
    let template = compiler.compile(source)

    let threads = ArrayList<Future<Unit>>()
    var index: Int32 = 0
    while (index < nThreads) {
        let thread = spawn {
            =>
            let value = try {
                arrived.fetchAdd(1)
                while (arrived.load() < nThreads) {
                    sleep(Duration.millisecond)
                }
                template.execute(DataModelStruct())
            } catch (e: Exception) {
                throw RuntimeException(e)
            }
            if (!value.contains("Template A content\nTemplate B content")) {
                @Fail("Invalid template result " + value)
            }
        }
        threads.add(thread)
        index += 1
    }

    var workerFailure: ?Exception = None
    for (thread in threads) {
        try {
            thread.get()
        } catch (e: Exception) {
            if (workerFailure.isNone()) {
                workerFailure = Some(e)
            }
        }
    }
    @Assert(loader.counter(), 1)
    match (workerFailure) {
        case Some(e) => throw e
        case None => ()
    } }

    @TestCase
    func testPartialThreadSafe(): Unit { let loadCount = AtomicInt32(0)
    let loader = TestAdapterTemplateLoader({ name: String =>
        if (name != "partial") {
            throw IOException(name)
        }
        loadCount.fetchAdd(1)
        sleep(Duration.millisecond * 20)
        let source = ByteBuffer()
        source.write("Hello".toArray())
        source
    })

    let template = Mustache.compiler().withLoader(loader).compile("{{stuff}}\n\t{{> partial }}")
    let failures = ArrayList<Exception>()
    let failureLock = Mutex()
    let context = DataModelStruct().add(field<String>("stuff", "Foo"))
    let nextTask = AtomicInt32(36)
    let finishedWorkers = AtomicInt32(0)

    var firstTask: Int32 = 100
    while (firstTask > 36) {
        let assignedTask = firstTask
        spawn {
            =>
            var task = assignedTask
            try {
                while (task > 0) {
                    try {
                        sleep(Duration.millisecond * Int64(task % 10))
                        template.execute(context)
                    } catch (e: Exception) {
                        synchronized(failureLock) {
                            failures.add(e)
                        }
                    }
                    task = nextTask.fetchAdd(-1)
                }
            } finally {
                finishedWorkers.fetchAdd(1)
            }
            ()
        }
        firstTask -= 1
    }

    let waitStarted = MonoTime.now()
    while (finishedWorkers.load() < 64 && MonoTime.now() - waitStarted < Duration.millisecond * 10_000) {
        sleep(Duration.millisecond)
    }
    synchronized(failureLock) {
        if (failures.size > 0) {
            var diagnostic = "["
            var separator = ""
            for (failure in failures) {
                diagnostic += separator + failure.toString()
                separator = ", "
            }
            println(diagnostic + "]")
        }
    }
    let failuresEmpty = synchronized(failureLock) {
        failures.size == 0
    }
    @Assert(failuresEmpty)
    @Assert(loadCount.load(), 1) }
}
