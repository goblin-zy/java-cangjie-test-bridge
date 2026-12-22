import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import javax.tools.*;
import java.nio.file.*;
import java.nio.charset.*;
import java.util.*;

/** Explicit declarations only. Offsets are javac UTF-16 half-open positions. */
public class DeclarationIndex {
    static String descriptor(TypeMirror type, Types types, Elements elements) {
        TypeMirror t=types.erasure(type);
        return switch(t.getKind()) {
            case BOOLEAN -> "Z"; case BYTE -> "B"; case SHORT -> "S"; case INT -> "I";
            case LONG -> "J"; case CHAR -> "C"; case FLOAT -> "F"; case DOUBLE -> "D"; case VOID -> "V";
            case ARRAY -> "["+descriptor(((ArrayType)t).getComponentType(),types,elements);
            case DECLARED -> "L"+elements.getBinaryName((TypeElement)((DeclaredType)t).asElement()).toString().replace('.','/')+";";
            default -> throw new IllegalArgumentException("UNRESOLVED_DESCRIPTOR:"+t);
        };
    }
    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]).toRealPath();
        var compiler=ToolProvider.getSystemJavaCompiler();
        if(compiler==null)throw new IllegalStateException("JDK_REQUIRED");
        var diagnostics=new DiagnosticCollector<JavaFileObject>();
        try(var fm=compiler.getStandardFileManager(diagnostics,Locale.ROOT,Charset.forName(args[2]))) {
            var files=Files.readAllLines(Path.of(args[1]),StandardCharsets.UTF_8).stream().map(root::resolve).toList();
            var options=new ArrayList<String>(List.of("-proc:none","-implicit:none","-encoding",args[2]));
            options.addAll(Arrays.asList(args).subList(3,args.length));
            var task=(JavacTask)compiler.getTask(null,fm,diagnostics,options,null,fm.getJavaFileObjectsFromPaths(files));
            var units=task.parse();task.analyze();
            for(var d:diagnostics.getDiagnostics())if(d.getKind()==Diagnostic.Kind.ERROR)throw new IllegalStateException(d.toString());
            var trees=Trees.instance(task);var pos=trees.getSourcePositions();var types=task.getTypes();var elements=task.getElements();
            var object=elements.getTypeElement("java.lang.Object");
            var objectEquals=object.getEnclosedElements().stream().filter(e->e.getSimpleName().contentEquals("equals")).map(e->(ExecutableElement)e).findFirst().orElseThrow();
            for(var unit:units) new TreePathScanner<Void,Void>() {
                public Void visitMethod(MethodTree tree,Void unused) {
                    long start=pos.getStartPosition(unit,tree),end=pos.getEndPosition(unit,tree);
                    if(start>=0 && end>start && trees.getElement(getCurrentPath()) instanceof ExecutableElement method) {
                        var owner=(TypeElement)method.getEnclosingElement();
                        boolean hidden=method.getKind()==ElementKind.CONSTRUCTOR && (owner.getNestingKind()!=NestingKind.TOP_LEVEL || owner.getKind()==ElementKind.ENUM);
                        if(!hidden) {
                            String key=elements.getBinaryName(owner)+"#"+method.getSimpleName()+"(";
                            for(var p:method.getParameters())key+=descriptor(p.asType(),types,elements);
                            key+=")"+descriptor(method.getReturnType(),types,elements);
                            String file=root.relativize(Path.of(unit.getSourceFile().toUri())).toString().replace('\\','/');
                            System.out.println(key+"\t"+file+"\t"+start+"\t"+end+"\t"+elements.overrides(method,objectEquals,owner));
                        }
                    }
                    return super.visitMethod(tree,unused);
                }
            }.scan(unit,null);
        }
    }
}
