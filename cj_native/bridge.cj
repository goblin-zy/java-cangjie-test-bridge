import std.ast.*
import std.fs.*
import std.io.*

func emit(d: Decl, owner: String, marks: String, original: Tokens): Unit {
    if (let Some(v) <- (d as VarDecl)) {
        println("CJN_FIELD|${owner}")
        for (tk in original) {
            print("CJN_FTOKEN|${tk.pos.line}|${tk.pos.column}|${tk.kind}|")
            for (b in tk.value.toArray()) { print("${b},") }
            println("")
        }
        println("CJN_FIELD_AST")
        println("PMTOOL_CJ_AST_1_2")
        println("Program {")
        v.dump()
        println("}")
        println("CJN_FIELD_END")
        return
    }
    if (let Some(m) <- (d as MacroExpandDecl)) {
        println("CJA_DECL_MACRO|${m.identifier.value}")
        emit(parseDecl(m.macroInputs), owner, marks + "," + m.identifier.value, original)
        return
    }
    if (let Some(c) <- (d as ClassDecl)) {
        for (n in c.body.decls) { emit(n, owner + "." + c.identifier.value, marks, n.toTokens()) }
        return
    }
    if (let Some(f) <- (d as FuncDecl)) {
        println("CJA_FUNCTION|${owner}|${f.identifier.value}")
        println("CJN_META|${marks}|${f.funcParams.size}")
        for (tk in original) {
            print("CJN_TOKEN|${tk.pos.line}|${tk.pos.column}|${tk.kind}|")
            for (b in tk.value.toArray()) { print("${b},") }
            println("")
        }
        var i: Int64 = 0
        for (n in f.block.nodes) {
            var label = "STATEMENT"
            var ast: Node = n
            if (let Some(m) <- (n as MacroExpandExpr)) {
                label = "MACRO:" + m.identifier.value
                ast = parseExpr(cangjieLex("__assert_args(") + m.macroInputs + cangjieLex(")"))
            }
            println("CJA_NODE|${i}|${label}")
            for (tk in n.toTokens()) {
                print("CJA_TOKEN|${tk.pos.line}|${tk.pos.column}|${tk.kind}|")
                for (b in tk.value.toArray()) { print("${b},") }
                println("")
            }
            println("CJA_AST")
            println("PMTOOL_CJ_AST_1_2")
            println("Program {")
            ast.dump()
            println("}")
            println("CJA_END_NODE")
            i++
        }
        println("CJA_END_FUNCTION")
    }
}

main(args: Array<String>): Int64 {
    if (args.size != 1) { return 2 }
    try {
        let f = File(args[0], Read)
        let code = StringReader<File>(f).readToEnd()
        f.close()
        let program = parseProgram(cangjieLex(code))
        println("CJA_PROGRAM")
        println("PMTOOL_CJ_AST_1_2")
        program.dump()
        println("CJA_FUNCTIONS")
        for (d in program.decls) { emit(d, "", "", d.toTokens()) }
        return 0
    } catch (e: Exception) { eprintln(e.toString()); return 1 }
}
