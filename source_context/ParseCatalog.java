import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import java.nio.file.*;
import java.nio.charset.*;
import java.util.*;
import java.util.stream.*;

/** Parse only. Never analyze(), resolve symbols, run processors or load project code. */
public class ParseCatalog {
 static Map<String,Object> m(Object... a){var r=new LinkedHashMap<String,Object>();for(int i=0;i<a.length;i+=2)r.put(a[i].toString(),a[i+1]);return r;}
 static String json(Object v){if(v==null)return "null";if(v instanceof Map<?,?> d)return d.entrySet().stream().map(e->json(e.getKey().toString())+":"+json(e.getValue())).collect(Collectors.joining(",","{","}"));if(v instanceof Collection<?> d)return d.stream().map(ParseCatalog::json).collect(Collectors.joining(",","[","]"));if(v instanceof Number||v instanceof Boolean)return v.toString();String s=v.toString();StringBuilder b=new StringBuilder("\"");for(char c:s.toCharArray()){if(c=='"'||c=='\\')b.append('\\').append(c);else if(c<32)b.append(String.format("\\u%04x",(int)c));else b.append(c);}return b.append('"').toString();}
 public static void main(String[] args)throws Exception{
  System.setOut(new java.io.PrintStream(System.out,true,StandardCharsets.UTF_8));
  System.setErr(new java.io.PrintStream(System.err,true,StandardCharsets.UTF_8));
  Path root=Path.of(args[0]);var compiler=ToolProvider.getSystemJavaCompiler();if(compiler==null)throw new IllegalStateException("FULL_JDK_REQUIRED");
  for(String name:Files.readAllLines(Path.of(args[1]),StandardCharsets.UTF_8)){
   if(name.isBlank())continue;
   long begin=System.nanoTime();
   System.err.println(json(m("event","FILE_START","path",name,"wall",java.time.Instant.now().toString())));
   var rows=new ArrayList<Object>();var errors=new ArrayList<String>();var dc=new DiagnosticCollector<JavaFileObject>();
   try(var fm=compiler.getStandardFileManager(dc,Locale.ROOT,StandardCharsets.UTF_8)){
    var task=(JavacTask)compiler.getTask(null,fm,dc,List.of("-proc:none","--release",args[2]),null,fm.getJavaFileObjects(root.resolve(name)));
    for(var unit:task.parse()){
     var trees=Trees.instance(task);var pos=trees.getSourcePositions();String pkg=unit.getPackageName()==null?"":unit.getPackageName().toString();var imports=unit.getImports().stream().map(x->(x.isStatic()?"static ":"")+x.getQualifiedIdentifier()).toList();var owners=new ArrayDeque<String>();var parents=new ArrayDeque<String>();
     new TreePathScanner<Void,Void>(){
      String owner(){return (pkg.isEmpty()?"":pkg+".")+String.join("$",owners);}
      void add(Tree t,String kind,String name,String signature,BlockTree body,List<String> annotations,List<String> modifiers){long a=pos.getStartPosition(unit,t),b=pos.getEndPosition(unit,t);if(a<0||b<=a)return;var calls=new ArrayList<Object>();new TreeScanner<Void,Void>(){public Void visitMethodInvocation(MethodInvocationTree n,Void u){String s=n.getMethodSelect().toString();calls.add(m("name",s.substring(s.lastIndexOf('.')+1),"arity",n.getArguments().size(),"syntax",s));return super.visitMethodInvocation(n,u);}public Void visitNewClass(NewClassTree n,Void u){calls.add(m("name",n.getIdentifier().toString(),"arity",n.getArguments().size(),"syntax","new"));return super.visitNewClass(n,u);}}.scan(t,null);
       rows.add(m("owner",owner(),"parent",parents.peekLast(),"kind",kind,"name",name,"signature",signature,"arity",t instanceof MethodTree mt?mt.getParameters().size():null,"varargs",t instanceof MethodTree mt && mt.getParameters().stream().anyMatch(p->p.toString().contains("...")),"start",a,"end",b,"bodyStart",body==null?null:pos.getStartPosition(unit,body),"bodyEnd",body==null?null:pos.getEndPosition(unit,body),"annotations",annotations,"modifiers",modifiers,"calls",calls));}
      public Void visitClass(ClassTree n,Void u){if(n.getSimpleName().isEmpty())return null;String container=owner();owners.addLast(n.getSimpleName().toString());parents.addLast(n.getExtendsClause()==null?"":n.getExtendsClause().toString());add(n,n.getKind().toString(),n.getSimpleName().toString(),n.getSimpleName().toString(),null,n.getModifiers().getAnnotations().stream().map(Object::toString).toList(),n.getModifiers().getFlags().stream().map(Object::toString).toList());super.visitClass(n,u);owners.removeLast();parents.removeLast();return null;}
      public Void visitMethod(MethodTree n,Void u){String sig=n.getName()+"("+n.getParameters().stream().map(p->p.getType().toString()).collect(Collectors.joining(","))+")";add(n,n.getReturnType()==null?"CONSTRUCTOR":"METHOD",n.getName().toString(),sig,n.getBody(),n.getModifiers().getAnnotations().stream().map(Object::toString).toList(),n.getModifiers().getFlags().stream().map(Object::toString).toList());return null;}
      public Void visitVariable(VariableTree n,Void u){if(getCurrentPath().getParentPath().getLeaf() instanceof ClassTree)add(n,"FIELD",n.getName().toString(),n.getName()+":"+n.getType(),null,List.of(),List.of());return null;}
      public Void visitBlock(BlockTree n,Void u){if(getCurrentPath().getParentPath().getLeaf() instanceof ClassTree)add(n,"INITIALIZER",n.isStatic()?"static":"instance",n.isStatic()?"static{}":"{}",n,List.of(),List.of());return null;}
     }.scan(unit,null);
     for(var d:dc.getDiagnostics())if(d.getKind()==Diagnostic.Kind.ERROR)errors.add(d.getCode()+":"+d.getLineNumber()+":"+d.getMessage(Locale.ROOT));
     System.out.println(json(m("path",name,"package",pkg,"imports",imports,"members",rows,"errors",errors)));
    }
   }catch(Exception e){System.out.println(json(m("path",name,"package","","imports",List.of(),"members",rows,"errors",List.of(e.toString()))));}
   var os=java.lang.management.ManagementFactory.getOperatingSystemMXBean();
   System.err.println(json(m("event","FILE_END","path",name,"seconds",(System.nanoTime()-begin)/1e9,"heapUsed",Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory(),"processCpuNanos",os instanceof com.sun.management.OperatingSystemMXBean x?x.getProcessCpuTime():null,"wall",java.time.Instant.now().toString())));
  }
 }
}
