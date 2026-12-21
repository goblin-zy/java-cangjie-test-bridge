package cjmustache

import std.unittest.*
import std.unittest.testmacro.*
import std.io.*
import std.sync.*
import std.collection.*
import stdx.serialization.serialization.*

private let templateA: String = "Template A content\n{{> templateB}}"
private let templateB: String = "Template B content"

private class CountingLoader <: TemplateLoader {
    private let loadCounter: AtomicInt32 = AtomicInt32(0)

    public func getTemplate(name: String): InputStream {
        loadCounter.fetchAdd(1)
        if (name != "templateB") {
            throw IllegalArgumentException()
        }
        let stream = ByteBuffer()
        stream.write(templateB.toArray())
        return stream
    }

    public func counter(): Int32 {
        return loadCounter.load()
    }
}

@Test
class ThreadSafetyTest {
    @TestCase
    public func testTemplateLoading(): Unit {
        // 4096 可正常运行，但耗时较长，暂不启用。
        let threadCounts: Array<Int32> = [1, 2, 4, 8, 16, 32, 256, 1024]
        for (ii in threadCounts) {
            templateLoadingIsThreadSafe(ii)
        }
    }

    func templateLoadingIsThreadSafe(nThreads: Int32): Unit {
        let arrived = AtomicInt32(0)
        let loader = CountingLoader()
        let compiler = Mustache.compiler().withLoader(loader)
        let source = ByteBuffer()
        source.write(templateA.toArray())
        let template = compiler.compile(source)
        let threads = ArrayList<Future<Unit>>()
        for (_ in 0..Int64(nThreads)) {
            let worker = spawn {
                try {
                    arrived.fetchAdd(1)
                    while (arrived.load() < nThreads) {
                        sleep(Duration.millisecond)
                    }
                    let value = template.execute(HashMap<String, String>().serialize())
                    if (!value.contains("Template A content\nTemplate B content")) {
                        @Fail("Invalid template result " + value)
                    }
                } catch (e: Exception) {
                    throw RuntimeException(e)
                }
            }
            threads.add(worker)
        }
        for (worker in threads) {
            worker.get()
        }
        @Assert(loader.counter(), 1)
    }

    // [ISOLATED C002_T008]: blocked or deferred
}
