package cjmustache
import std.io.*

import std.unittest.*
import std.unittest.testmacro.*
import std.io.InputStream
import std.sync.AtomicInt32

@Test
public class ThreadSafetyTest {
    private static let templateA: String = "Template A content\n{{> templateB}}"
    private static let templateB: String = "Template B content"
}

class CountingLoader <: TemplateLoader {
    private let loadCount: AtomicInt32 = AtomicInt32(0)

    public func getTemplate(name: String): InputStream {
        loadCount.fetchAdd(1)
        if (name != "templateB") {
            throw IllegalArgumentException()
        }
        let buffer = ByteBuffer()
        buffer.write("Template B content".toArray())
        return BufferedInputStream(buffer)
    }

    public func counter(): Int32 {
        return loadCount.load()
    }
}
