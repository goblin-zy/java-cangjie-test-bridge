import com.google.gson.*;
import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import java.io.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;

/** Attribution-only second backend. No Maven, processors, bytecode generation or execution. */
public final class JavacBackend {
    static final Gson JSON=new GsonBuilder().serializeNulls().disableHtmlEscaping().create();
    static Map<String,Object> obj(Object... pairs){Map<String,Object> result=new LinkedHashMap<>();for(int i=0;i<pairs.length;i+=2)result.put((String)pairs[i],pairs[i+1]);return result;}
    static String hash(byte[] raw)throws Exception{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(raw));}
    interface Sink {void emit(String entity,Map<String,Object> row);}
    public static void main(String[] args)throws Exception {
        var job=JsonParser.parseString(Files.readString(Path.of(args[0]),StandardCharsets.UTF_8)).getAsJsonObject();
        CompilerSources sources=new CompilerSources(job.getAsJsonArray("sources"));Set<String> emitFiles=new HashSet<>();for(var e:job.getAsJsonArray("emitFiles"))emitFiles.add(e.getAsString());
        JavaCompiler compiler=ToolProvider.getSystemJavaCompiler();if(compiler==null)throw new IllegalStateException("JDK_COMPILER_UNAVAILABLE");
        DiagnosticCollector<JavaFileObject> collector=new DiagnosticCollector<>();List<Map<String,Object>> diagnostics=new ArrayList<>();
        try(var writer=Files.newBufferedWriter(Path.of(args[1]),StandardCharsets.UTF_8);var manager=compiler.getStandardFileManager(collector,Locale.ROOT,StandardCharsets.UTF_8)) {
            Sink sink=(entity,row)->{try {writer.write(SymbolFacts.jsonText(obj("entity",entity,"payload",row)));writer.newLine();}catch(IOException ex){throw new UncheckedIOException(ex);}};
            List<File> classpath=new ArrayList<>();for(var e:job.getAsJsonArray("classpath"))classpath.add(new File(e.getAsString()));
            List<File> sourceRoots=new ArrayList<>();
            if(job.has("sourceRoots"))for(var e:job.getAsJsonArray("sourceRoots"))sourceRoots.add(new File(e.getAsString()));
            manager.setLocation(StandardLocation.CLASS_PATH,classpath);manager.setLocation(StandardLocation.SOURCE_PATH,sourceRoots);
            List<String> options=List.of("--release",job.get("release").getAsString(),"-proc:none","-implicit:none","-Xmaxerrs","10000");
            StringWriter compilerOutput=new StringWriter();JavacTask task=(JavacTask)compiler.getTask(compilerOutput,sources.fileManager(manager),collector,options,null,sources.sources.values());
            List<CompilationUnitTree> units=new ArrayList<>();String failure=null;
            try {for(var unit:task.parse())units.add(unit);task.analyze();}catch(Exception|LinkageError ex){failure=ex.toString();}
            int ordinal=0;
            for(var d:collector.getDiagnostics()) {
                var source=sources.find(d.getSource());var row=obj("id","D"+(ordinal++),"code",d.getCode(),"severity",d.getKind().name(),"file",source==null?null:source.relative,
                    "start",d.getStartPosition(),"end",d.getEndPosition(),"position",d.getPosition(),"line",d.getLineNumber(),"column",d.getColumnNumber(),"message",d.getMessage(Locale.ROOT));
                diagnostics.add(row);sink.emit("diagnostic",row);
            }
            CompilerSymbols symbols=new CompilerSymbols(task,sources,manager);
            for(var unit:units){var source=sources.find(unit.getSourceFile());if(source!=null && emitFiles.contains(source.relative))new JavacReferenceScanner(symbols,unit,diagnostics,sink).scan(unit,null);}
            long errors=diagnostics.stream().filter(d->"ERROR".equals(d.get("severity"))).count();
            sink.emit("summary",obj("status",failure!=null?"ATTRIBUTION_FAILED":errors>0?"ATTRIBUTED_WITH_ERRORS":"ATTRIBUTED","release",job.get("release").getAsInt(),
                "sources",sources.sources.size(),"emittedFiles",emitFiles.size(),"errors",errors,"failure",failure,"compilerOutput",compilerOutput.toString(),"options",options,"processors","DISABLED","generate","NOT_INVOKED","sourceView","ORIGINAL_DECODED_BOMLESS"));
        }
    }
}
