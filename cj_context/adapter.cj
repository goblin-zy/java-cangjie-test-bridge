// Independent extension of the existing std.ast bridge. Never executes project code.
import std.ast.*
import std.fs.*
import std.io.*

func tokens(label: String, node: Node): Unit {
    for (t in node.toTokens()) {
        print("CJCTX_TOKEN|${label}|${t.pos.line}|${t.pos.column}|${t.kind}|")
        for (b in t.value.toArray()) { print("${b},") }
        println("")
    }
}

func emit(d: Decl, owner: String): Unit {
    println("CJCTX_MEMBER|${owner}")
    tokens("declaration", d)
    if (let Some(c) <- (d as ClassDecl)) { tokens("body", c.body) }
    if (let Some(c) <- (d as StructDecl)) { tokens("body", c.body) }
    if (let Some(c) <- (d as InterfaceDecl)) { tokens("body", c.body) }
    if (let Some(f) <- (d as FuncDecl)) {
        try { tokens("body", f.block) }
        catch (e: ASTException) { println("CJCTX_ISSUE|BODY_UNAVAILABLE") }
        try { tokens("return", f.declType) }
        catch (e: ASTException) { println("CJCTX_ISSUE|RETURN_TYPE_INFERRED_OR_ABSENT") }
        var i: Int64 = 0
        for (p in f.funcParams) {
            tokens("param${i}", p)
            try { tokens("type${i}", p.paramType) }
            catch (e: ASTException) { println("CJCTX_ISSUE|PARAMETER_TYPE_INFERRED_OR_ABSENT") }
            i++
        }
    }
    println("CJCTX_AST")
    println("PMTOOL_CJ_AST_1_2")
    println("Program {")
    d.dump()
    println("}")
    println("CJCTX_END")
    if (let Some(c) <- (d as ClassDecl)) {
        for (m in c.body.decls) { emit(m, owner + "." + c.identifier.value) }
    }
    if (let Some(c) <- (d as StructDecl)) {
        for (m in c.body.decls) { emit(m, owner + "." + c.identifier.value) }
    }
    if (let Some(c) <- (d as InterfaceDecl)) {
        for (m in c.body.decls) { emit(m, owner + "." + c.identifier.value) }
    }
}

main(args: Array<String>): Int64 {
    if (args.size != 1) { return 2 }
    try {
        let file = File(args[0], Read)
        try {
            let p = parseProgram(cangjieLex(StringReader<File>(file).readToEnd()))
            println("CJCTX_PROGRAM")
            println("PMTOOL_CJ_AST_1_2")
            p.dump()
            println("CJCTX_MEMBERS")
            for (d in p.decls) { emit(d, "") }
        } finally { file.close() }
        return 0
    } catch (e: Exception) { eprintln(e.toString()); return 1 }
}
