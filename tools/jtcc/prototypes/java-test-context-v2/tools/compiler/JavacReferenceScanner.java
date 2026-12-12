import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.tools.*;
import java.util.*;

final class JavacReferenceScanner extends TreePathScanner<Void,Void> {
    final CompilerSymbols symbols;final CompilationUnitTree unit;final CompilerSources sources;final JavacBackend.Sink sink;
    final List<Map<String,Object>> diagnostics;final Set<String> emittedImplicit=new HashSet<>();
    JavacReferenceScanner(CompilerSymbols symbols,CompilationUnitTree unit,List<Map<String,Object>> diagnostics,JavacBackend.Sink sink){this.symbols=symbols;this.unit=unit;this.sources=symbols.sources;this.diagnostics=diagnostics;this.sink=sink;}
    Map<String,Object> location(Tree tree){var pos=symbols.trees.getSourcePositions();return sources.location(unit.getSourceFile(),pos.getStartPosition(unit,tree),pos.getEndPosition(unit,tree));}
    String role(Element e,TreePath path,String family) {
        if(family.equals("method"))return e!=null && e.getKind()==ElementKind.CONSTRUCTOR?"CONSTRUCTOR_CALL":"METHOD_CALL";
        if(family.equals("constructor"))return "CONSTRUCTOR_CALL";
        if(family.equals("method_reference"))return "METHOD_REFERENCE";
        if(family.equals("annotation"))return "ANNOTATION_REFERENCE";
        if(e==null)return "UNKNOWN";
        if(e.getKind()==ElementKind.PACKAGE)return "PACKAGE_QUALIFIER";
        if(e instanceof TypeElement || e.getKind()==ElementKind.TYPE_PARAMETER) {
            Tree parent=path.getParentPath()==null?null:path.getParentPath().getLeaf();
            if(parent instanceof MemberSelectTree select && select.getExpression()==path.getLeaf())return "TYPE_QUALIFIER";
            return "TYPE_REFERENCE";
        }
        if(e.getKind().isField())return "FIELD_ACCESS";
        if(e instanceof ExecutableElement)return "METHOD_SELECTOR";
        return "VALUE_REFERENCE";
    }
    String edgeKind(TreePath path) {
        Tree child=path.getLeaf();
        for(TreePath parent=path.getParentPath();parent!=null;child=parent.getLeaf(),parent=parent.getParentPath()) {
            Tree node=parent.getLeaf();
            if(node instanceof AnnotationTree)return "ANNOTATION";
            if(node instanceof ParameterizedTypeTree p && p.getTypeArguments().contains(child))return "GENERIC_ARG";
            if(node instanceof TypeParameterTree)return "BOUND";
            if(node instanceof ClassTree c){if(c.getExtendsClause()==child)return "EXTENDS";if(c.getImplementsClause().contains(child))return "IMPLEMENTS";return "TYPE_USE";}
            if(node instanceof MethodTree m){if(m.getReturnType()==child)return "RETURN_TYPE";if(m.getThrows().contains(child))return "THROWS";return "TYPE_USE";}
            if(node instanceof VariableTree v){Element e=symbols.trees.getElement(parent);return e!=null && e.getKind()==ElementKind.PARAMETER?"PARAM_TYPE":e!=null && e.getKind().isField()?"FIELD_TYPE":"LOCAL_TYPE";}
        }
        return "TYPE_USE";
    }
    void emit(Tree tree,String family,TreePath lookup) {
        var loc=location(tree);if(loc==null)return;
        try {
            Element element=symbols.trees.getElement(lookup);TypeMirror type=symbols.trees.getTypeMirror(family.equals("constructor")?getCurrentPath():lookup);
            String semanticRole=role(element,getCurrentPath(),family);
            boolean errorType=hasError(type,new HashSet<>()) || element!=null && hasError(element.asType(),new HashSet<>());
            List<Object> related=new ArrayList<>();long a=((Number)loc.get("start")).longValue(),b=((Number)loc.get("end")).longValue();
            for(var diagnostic:diagnostics)if("ERROR".equals(diagnostic.get("severity")) && loc.get("file").equals(diagnostic.get("file"))) {
                long start=((Number)diagnostic.get("start")).longValue(),end=((Number)diagnostic.get("end")).longValue();
                if(start>=0 && start<b && (end>start?end:start+1)>a)related.add(diagnostic.get("id"));
            }
            String status=element==null?"NO_ELEMENT":errorType?"ERROR_TYPE":!related.isEmpty()?"ERROR_DIAGNOSTIC":"COMPILER_BOUND";
            Map<String,Object> target=symbols.describe(element);
            if(target!=null && tree instanceof MemberSelectTree select && "length".contentEquals(select.getIdentifier())) {
                var receiver=symbols.trees.getTypeMirror(new TreePath(getCurrentPath(),select.getExpression()));
                if(receiver!=null && receiver.getKind()==TypeKind.ARRAY) {
                    target=new LinkedHashMap<>(target);target.putAll(JavacBackend.obj("compilerDeclarationKey",target.get("elementKey"),"elementKey","array:"+symbols.descriptor(receiver)+"#length:I","owner","<array>","implicit",true,
                        "origin",JavacBackend.obj("kind","IMPLICIT_MEMBER","rule","JLS_10.7","compilerMember",true,"receiverType",receiver.toString())));
                }
            }
            if(target!=null && tree instanceof MethodInvocationTree call && call.getMethodSelect() instanceof MemberSelectTree select) {
                var receiver=symbols.trees.getTypeMirror(new TreePath(new TreePath(getCurrentPath(),call.getMethodSelect()),select.getExpression()));
                if(receiver!=null && receiver.getKind()==TypeKind.ARRAY && "clone".contentEquals(select.getIdentifier())) {
                    target=new LinkedHashMap<>(target);target.putAll(JavacBackend.obj("compilerDeclarationKey",target.get("elementKey"),"elementKey","array:"+symbols.descriptor(receiver)+"#clone()"+symbols.descriptor(receiver),"owner","<array>","implicit",true,
                        "origin",JavacBackend.obj("kind","IMPLICIT_MEMBER","rule","JLS_10.7","compilerMember",true,"receiverType",receiver.toString())));
                }
            }
            var row=JavacBackend.obj("location",loc,"family",family,"role",semanticRole,"status",status,"target",target,
                "inferredType",type==null?null:type.toString(),"typeKind",type==null?null:type.getKind().name(),"diagnosticIds",related,
                "treeKind",tree.getKind().name(),"sourceText",sources.find(unit.getSourceFile()).text.substring((int)a,(int)b));
            if(tree instanceof NewClassTree created && created.getClassBody()!=null)row.putAll(JavacBackend.obj("constructorTargetDerivation",lookup==getCurrentPath()?"ANONYMOUS_TARGET_UNCONFIRMED":"ATTRIBUTED_ANONYMOUS_SUPER_INVOCATION","constructedConstructor",symbols.describe(symbols.trees.getElement(getCurrentPath()))));
            sink.emit("reference",row);
            if(Set.of("TYPE_REFERENCE","TYPE_QUALIFIER","ANNOTATION_REFERENCE").contains(semanticRole))sink.emit("type_edge",JavacBackend.obj("location",loc,"edgeKind",edgeKind(getCurrentPath()),"role",semanticRole,"status",status,"typeRepresentation",type==null?tree.toString():type.toString(),"target",target,"path",structuralPath(getCurrentPath()),"semanticPath",semanticPath(getCurrentPath())));
        }catch(Exception|LinkageError ex){sink.emit("reference",JavacBackend.obj("location",loc,"family",family,"role","UNKNOWN","status","EXTRACTION_FAILED","reason",ex.toString()));}
    }
    List<String> structuralPath(TreePath path){List<String> names=new ArrayList<>();for(;path!=null;path=path.getParentPath())names.add(path.getLeaf().getKind().name());Collections.reverse(names);return names;}
    List<String> semanticPath(TreePath path) {
        List<String> parts=new ArrayList<>();Tree child=path.getLeaf();
        for(TreePath parent=path.getParentPath();parent!=null;child=parent.getLeaf(),parent=parent.getParentPath()) {
            Tree tree=parent.getLeaf();
            if(tree instanceof ParameterizedTypeTree p && p.getTypeArguments().contains(child))parts.add("arg["+p.getTypeArguments().indexOf(child)+"]");
            else if(tree instanceof MethodTree m){if(m.getParameters().contains(child))parts.add("parameter["+m.getParameters().indexOf(child)+"]");else if(m.getReturnType()==child)parts.add("return");else if(m.getThrows().contains(child))parts.add("throws["+m.getThrows().indexOf(child)+"]");}
            else if(tree instanceof TypeParameterTree t && t.getBounds().contains(child))parts.add("bound["+t.getBounds().indexOf(child)+"]");
            else if(tree instanceof ClassTree c){if(c.getExtendsClause()==child)parts.add("extends");else if(c.getImplementsClause().contains(child))parts.add("implements["+c.getImplementsClause().indexOf(child)+"]");}
            else if(tree instanceof VariableTree v && v.getType()==child)parts.add("type");
            else if(tree instanceof ArrayTypeTree)parts.add("component");
            else if(tree instanceof WildcardTree)parts.add("wildcardBound");
        }
        Collections.reverse(parts);return parts;
    }
    boolean hasError(TypeMirror type,Set<String> seen) {
        if(type==null)return false;if(type.getKind()==TypeKind.ERROR)return true;
        String key=type.getKind()+":"+type;if(!seen.add(key))return false;
        if(type instanceof ArrayType a)return hasError(a.getComponentType(),seen);
        if(type instanceof DeclaredType d)return d.getTypeArguments().stream().anyMatch(t->hasError(t,seen));
        if(type instanceof TypeVariable v)return hasError(v.getUpperBound(),seen) || hasError(v.getLowerBound(),seen);
        if(type instanceof WildcardType w)return hasError(w.getExtendsBound(),seen) || hasError(w.getSuperBound(),seen);
        if(type instanceof ExecutableType e)return hasError(e.getReturnType(),seen) || e.getParameterTypes().stream().anyMatch(t->hasError(t,seen)) || e.getThrownTypes().stream().anyMatch(t->hasError(t,seen));
        if(type instanceof IntersectionType i)return i.getBounds().stream().anyMatch(t->hasError(t,seen));
        return false;
    }
    @Override public Void visitMethodInvocation(MethodInvocationTree tree,Void p){emit(tree,"method",getCurrentPath());return super.visitMethodInvocation(tree,p);}
    @Override public Void visitNewClass(NewClassTree tree,Void p){
        TreePath target=getCurrentPath();
        if(tree.getClassBody()!=null) {
            TreePath body=new TreePath(getCurrentPath(),tree.getClassBody());
            for(Tree member:tree.getClassBody().getMembers())if(member instanceof MethodTree method && method.getReturnType()==null && method.getBody()!=null) {
                TreePath methodPath=new TreePath(body,method),block=new TreePath(methodPath,method.getBody());
                if(!method.getBody().getStatements().isEmpty() && method.getBody().getStatements().get(0) instanceof ExpressionStatementTree statement && statement.getExpression() instanceof MethodInvocationTree call && call.getMethodSelect().toString().equals("super")) {
                    target=new TreePath(new TreePath(block,statement),call);break;
                }
            }
        }
        emit(tree,"constructor",target);return super.visitNewClass(tree,p);
    }
    @Override public Void visitMemberReference(MemberReferenceTree tree,Void p){emit(tree,"method_reference",getCurrentPath());return super.visitMemberReference(tree,p);}
    @Override public Void visitIdentifier(IdentifierTree tree,Void p){emit(tree,"identifier",getCurrentPath());return super.visitIdentifier(tree,p);}
    @Override public Void visitMemberSelect(MemberSelectTree tree,Void p){emit(tree,"member_select",getCurrentPath());return super.visitMemberSelect(tree,p);}
    @Override public Void visitAnnotation(AnnotationTree tree,Void p){emit(tree,"annotation",new TreePath(getCurrentPath(),tree.getAnnotationType()));return super.visitAnnotation(tree,p);}
    @Override public Void visitClass(ClassTree tree,Void p){
        Element element=symbols.trees.getElement(getCurrentPath());
        if(element instanceof TypeElement type && type.getKind()==ElementKind.ENUM)for(Element member:type.getEnclosedElements()) {
            var target=symbols.describe(member);
            if(Boolean.TRUE.equals(target.get("implicit")) && emittedImplicit.add((String)target.get("elementKey")))sink.emit("implicit_member",target);
        }
        return super.visitClass(tree,p);
    }
}
