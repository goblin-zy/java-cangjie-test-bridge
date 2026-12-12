import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import javax.tools.*;
import java.util.*;

/** Public compiler APIs only; declaration identity is distinct from inferred call type. */
final class CompilerSymbols {
    final Trees trees;final Types types;final Elements elements;final CompilerSources sources;final StandardJavaFileManager manager;
    final Map<Element,Map<String,Object>> cache=new IdentityHashMap<>();
    CompilerSymbols(JavacTask task,CompilerSources sources,StandardJavaFileManager manager){trees=Trees.instance(task);types=task.getTypes();elements=task.getElements();this.sources=sources;this.manager=manager;}
    TypeElement owner(Element e){for(Element p=e;p!=null;p=p.getEnclosingElement())if(p instanceof TypeElement t)return t;return null;}
    String descriptor(TypeMirror original) {
        TypeMirror t=types.erasure(original);
        return switch(t.getKind()) {
            case BOOLEAN->"Z";case BYTE->"B";case SHORT->"S";case INT->"I";case LONG->"J";case CHAR->"C";case FLOAT->"F";case DOUBLE->"D";case VOID->"V";
            case ARRAY->"["+descriptor(((ArrayType)t).getComponentType());
            case DECLARED->"L"+elements.getBinaryName((TypeElement)((DeclaredType)t).asElement()).toString().replace('.','/')+";";
            default->"?"+t;
        };
    }
    Map<String,Object> declaration(Element e) {
        TreePath path=trees.getPath(e);if(path==null)return null;
        var positions=trees.getSourcePositions();var unit=path.getCompilationUnit();
        return sources.location(unit.getSourceFile(),positions.getStartPosition(unit,path.getLeaf()),positions.getEndPosition(unit,path.getLeaf()));
    }
    Map<String,Object> describe(Element e) {
        if(e==null)return null;if(cache.containsKey(e))return cache.get(e);
        TypeElement owner=owner(e);String ownerName=owner==null?"":owner.getQualifiedName().toString();
        String binary=owner==null?"":elements.getBinaryName(owner).toString();String name=e.getSimpleName().toString();
        var location=declaration(e);String key,signature;List<String> parameters=new ArrayList<>(),erased=new ArrayList<>();
        if(e instanceof ExecutableElement method) {
            if(e.getKind()==ElementKind.CONSTRUCTOR)name="<init>";
            for(var p:method.getParameters()){parameters.add(p.asType().toString());erased.add(types.erasure(p.asType()).toString());}
            String desc="("+method.getParameters().stream().map(p->descriptor(p.asType())).reduce("",String::concat)+")"+(e.getKind()==ElementKind.CONSTRUCTOR?"V":descriptor(method.getReturnType()));
            key=binary+"#"+name+desc;signature=ownerName+"."+name+"("+String.join(",",parameters)+")";
        } else if(e instanceof TypeElement type){key=elements.getBinaryName(type).toString();signature=type.getQualifiedName().toString();}
        else if(e instanceof PackageElement pack){key="package:"+pack.getQualifiedName();signature=pack.getQualifiedName().toString();}
        else if(e.getKind().isField()){key=binary+"#"+name+":"+descriptor(e.asType());signature=ownerName+"."+name;}
        else {key="local:"+(location==null?"NO_DECLARATION":JavacBackend.JSON.toJson(location))+":"+name;signature=name;}
        Map<String,Object> origin;
        if(location!=null)origin=JavacBackend.obj("kind","SOURCE","declaration",location);
        else {
            String uri=null;String originKind="UNKNOWN";
            if(!binary.isEmpty())try {
                var file=manager.getJavaFileForInput(StandardLocation.CLASS_PATH,binary,JavaFileObject.Kind.CLASS);
                if(file!=null){uri=file.toUri().toString();originKind="ARTIFACT";}
                else {file=manager.getJavaFileForInput(StandardLocation.PLATFORM_CLASS_PATH,binary,JavaFileObject.Kind.CLASS);if(file!=null){uri=file.toUri().toString();originKind="PLATFORM";}}
            }catch(Exception ignored){}
            origin=JavacBackend.obj("kind",originKind,"uri",uri);
        }
        boolean implicit=owner!=null && owner.getKind()==ElementKind.ENUM && e instanceof ExecutableElement && Set.of("values","valueOf").contains(name) && location==null;
        if(implicit)origin=JavacBackend.obj("kind","IMPLICIT_MEMBER","ownerDeclaration",declaration(owner),"rule","JLS_8.9.3","compilerMember",true);
        var row=JavacBackend.obj("elementKey",key,"kind",e.getKind().name(),"owner",ownerName,"binaryOwner",binary,"name",name,
            "declaredSignature",signature,"parameters",parameters,"erasedParameters",erased,"type",e.asType().toString(),"origin",origin,
            "implicit",implicit,"modifiers",e.getModifiers().stream().map(Object::toString).sorted().toList());
        if(e instanceof ExecutableElement method)row.putAll(JavacBackend.obj("returnType",method.getReturnType().toString(),"varargs",method.isVarArgs(),"thrownTypes",method.getThrownTypes().stream().map(Object::toString).toList()));
        cache.put(e,row);return row;
    }
}
