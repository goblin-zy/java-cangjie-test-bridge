import com.github.javaparser.*;
import com.github.javaparser.ast.*;
import com.github.javaparser.ast.body.*;
import com.github.javaparser.ast.expr.*;
import com.github.javaparser.ast.stmt.*;
import com.github.javaparser.ast.nodeTypes.NodeWithAnnotations;
import com.github.javaparser.ast.nodeTypes.NodeWithModifiers;
import com.github.javaparser.resolution.declarations.*;
import com.github.javaparser.symbolsolver.JavaSymbolSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.*;
import com.google.gson.*;
import java.nio.file.*;
import java.nio.charset.*;
import java.nio.*;
import java.security.MessageDigest;
import java.util.*;

/**
 * 本地源码解析程序。Python 调用 main；这里调用 JavaParser.parse / findAll / resolve。
 * 不运行输入工程。语法结构与静态引用来自同一份 CompilationUnit。
 */
public final class SymbolFacts {
    static final Gson JSON = new GsonBuilder().disableHtmlEscaping().serializeNulls().create();
    static final Map<Path,String> TEXT = new HashMap<>();
    static final Map<Path,SourceText> SOURCE = new HashMap<>();
    static final Map<Path,String> FILE_ENCODINGS = new HashMap<>();
    static final Set<Path> BLOCKED_SOURCES=new HashSet<>();
    static String DEFAULT_ENCODING="UTF-8";
    static final List<Object> POSITION_ISSUES=new ArrayList<>();
    static class SourceFailure extends RuntimeException {
        final String code; final Integer byteOffset;
        SourceFailure(String code,String message,Integer offset){super(message);this.code=code;this.byteOffset=offset;}
    }
    /** One strict decoded view; offsets exclude BOM, raw bytes never change. */
    public static final class SourceText {
        final byte[] raw; final String text,parserText; final Charset charset; final int bom; final int[] boundaries,lexicalBoundaries,rawLines,parserLines;
        SourceText(byte[] raw,String encoding) throws Exception {
            this.raw=raw;this.charset=Charset.forName(encoding);
            int prefix=0;
            if(raw.length>=4 && raw[0]==(byte)0xff && raw[1]==(byte)0xfe && raw[2]==0 && raw[3]==0){
                if(!charset.name().equals("UTF-32LE"))throw new SourceFailure("BOM_ENCODING_CONFLICT",encoding,0);prefix=4;
            } else if(raw.length>=4 && raw[0]==0 && raw[1]==0 && raw[2]==(byte)0xfe && raw[3]==(byte)0xff){
                if(!charset.name().equals("UTF-32BE"))throw new SourceFailure("BOM_ENCODING_CONFLICT",encoding,0);prefix=4;
            } else if(raw.length>=3 && raw[0]==(byte)0xef && raw[1]==(byte)0xbb && raw[2]==(byte)0xbf){
                if(!charset.equals(StandardCharsets.UTF_8))throw new SourceFailure("BOM_ENCODING_CONFLICT",encoding,0);prefix=3;
            } else if(raw.length>=2 && raw[0]==(byte)0xff && raw[1]==(byte)0xfe){
                if(!charset.name().equals("UTF-16LE"))throw new SourceFailure("BOM_ENCODING_CONFLICT",encoding,0);prefix=2;
            } else if(raw.length>=2 && raw[0]==(byte)0xfe && raw[1]==(byte)0xff){
                if(!charset.name().equals("UTF-16BE"))throw new SourceFailure("BOM_ENCODING_CONFLICT",encoding,0);prefix=2;
            }
            bom=prefix;
            CharsetDecoder decoder=charset.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT);
            ByteBuffer input=ByteBuffer.wrap(raw);input.position(bom);
            CharBuffer output=CharBuffer.allocate((int)Math.ceil(raw.length*decoder.maxCharsPerByte())+2);
            CoderResult result=decoder.decode(input,output,true);
            if(result.isError())throw new SourceFailure("DECODE_FAILED",charset.name()+": "+result,input.position());
            result=decoder.flush(output);
            if(result.isError())throw new SourceFailure("DECODE_FAILED",charset.name()+": "+result,input.position());
            output.flip();text=output.toString();
            boundaries=new int[text.length()+1];Arrays.fill(boundaries,-1);boundaries[0]=bom;
            int cursor=bom;
            for(int i=0;i<text.length();) {
                int cp=text.codePointAt(i),units=Character.charCount(cp);
                ByteBuffer encoded=charset.newEncoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).encode(CharBuffer.wrap(Character.toChars(cp)));
                byte[] chunk=new byte[encoded.remaining()];encoded.get(chunk);
                if(cursor+chunk.length>raw.length || !Arrays.equals(chunk,Arrays.copyOfRange(raw,cursor,cursor+chunk.length)))throw new SourceFailure("UNSUPPORTED_OFFSET_MAPPING",charset.name(),cursor);
                cursor+=chunk.length;i+=units;boundaries[i]=cursor;
            }
            if(cursor!=raw.length)throw new SourceFailure("UNSUPPORTED_OFFSET_MAPPING",charset.name(),cursor);
            // Translate once, retaining every raw UTF-16 boundary. JavaParser's
            // UnicodeEscapeProcessor range remapping drifts on real escape cases.
            StringBuilder lexical=new StringBuilder();int[] mapping=new int[text.length()+1];mapping[0]=0;
            int slashes=0;boolean lastEscape=false;
            for(int i=0;i<text.length();) {
                char c=text.charAt(i);int next=i+1;boolean escaped=false;
                if(c=='\\' && (lastEscape || slashes%2==0) && next<text.length() && text.charAt(next)=='u') {
                    while(next<text.length() && text.charAt(next)=='u')next++;
                    if(next+4>text.length())throw new SourceFailure("INVALID_UNICODE_ESCAPE","Incomplete escape",boundaries[i]);
                    int code=0;
                    for(int j=0;j<4;j++){char digit=text.charAt(next+j);int value=digit<128?Character.digit(digit,16):-1;if(value<0)throw new SourceFailure("INVALID_UNICODE_ESCAPE","Non-hexadecimal escape",boundaries[i]);code=(code<<4)|value;}
                    c=(char)code;next+=4;escaped=true;
                }
                lexical.append(c);mapping[lexical.length()]=next;slashes=c=='\\'?slashes+1:0;lastEscape=escaped;i=next;
            }
            parserText=lexical.toString();lexicalBoundaries=Arrays.copyOf(mapping,parserText.length()+1);
            rawLines=lineStarts(text);parserLines=lineStarts(parserText);
        }
        static int[] lineStarts(String value) {
            int[] starts=new int[value.length()+1];int count=1;starts[0]=0;
            for(int i=0;i<value.length();i++)if(value.charAt(i)=='\r' || value.charAt(i)=='\n'){
                if(value.charAt(i)=='\r' && i+1<value.length() && value.charAt(i+1)=='\n')i++;
                starts[count++]=i+1;
            }
            return Arrays.copyOf(starts,count);
        }
        int parserOffset(Position position) {
            if(position.line<1 || position.line>parserLines.length || position.column<1)throw new SourceFailure("POSITION_OUT_OF_RANGE",position.toString(),null);
            return parserLines[position.line-1]+position.column-1;
        }
        int rawBoundary(int parsedOffset) {
            if(parsedOffset<0 || parsedOffset>=lexicalBoundaries.length)throw new SourceFailure("POSITION_OUT_OF_RANGE",String.valueOf(parsedOffset),null);
            return lexicalBoundaries[parsedOffset];
        }
        int rawLine(int offset) {int found=Arrays.binarySearch(rawLines,offset);return found>=0?found+1:-found-1;}
        public byte[] sliceBytes(int start,int end) {
            if(start<0 || end<start || end>=boundaries.length)throw new SourceFailure("POSITION_OUT_OF_RANGE",start+":"+end,null);
            if(boundaries[start]<0 || boundaries[end]<0)throw new SourceFailure("SURROGATE_BOUNDARY",start+":"+end,null);
            return Arrays.copyOfRange(raw,boundaries[start],boundaries[end]);
        }
        Map<String,Object> rangeOf(Node node) {
            if(node.getRange().isEmpty())return obj("ok",false,"reasonCode",node instanceof com.github.javaparser.ast.type.UnknownType?"IMPLICIT_NODE_NO_SOURCE_RANGE":"RANGE_MISSING");
            Range r=node.getRange().get();
            try {
                int pa=parserOffset(r.begin),pb=parserOffset(r.end)+1;
                int a=rawBoundary(pa),b=rawBoundary(pb);
                sliceBytes(a,b);
                if(node.getTokenRange().isPresent()) {
                    var tokens=node.getTokenRange().get();String first=tokens.getBegin().getText(),last=tokens.getEnd().getText();
                    String decodedRange=parserText.substring(pa,pb);
                    if(!decodedRange.startsWith(first) || !last.isEmpty() && !decodedRange.endsWith(last))return obj("ok",false,"reasonCode","TOKEN_RANGE_MISMATCH");
                }
                return obj("ok",true,"start",a,"end",b,"byteStart",boundaries[a],"byteEnd",boundaries[b]);
            }catch(SourceFailure|IndexOutOfBoundsException ex){return obj("ok",false,"reasonCode",ex instanceof SourceFailure f?f.code:"POSITION_OUT_OF_RANGE");}
        }
    }
    static SourceText sourceFor(Path file) {
        file=file.toAbsolutePath().normalize();if(BLOCKED_SOURCES.contains(file))throw new SourceFailure("SOURCE_DECODE_BLOCKED",file.toString(),null);
        SourceText view=SOURCE.get(file);
        if(view==null)try {
            view=new SourceText(Files.readAllBytes(file),FILE_ENCODINGS.getOrDefault(file,DEFAULT_ENCODING));SOURCE.put(file,view);TEXT.put(file,view.text);
        }catch(SourceFailure ex){throw ex;}catch(Exception ex){throw new SourceFailure("SOURCE_READ_FAILED",error(ex),null);}
        return view;
    }
    /** Supply strict decoded strings to the solver too. A decode failure is a
     * cached absence; JavaParserTypeSolver must never retry with replacement. */
    static final class StrictFileCache implements com.github.javaparser.resolution.cache.Cache<Path,Optional<CompilationUnit>> {
        final JavaParser parser;
        final com.github.javaparser.symbolsolver.cache.InMemoryCache<Path,Optional<CompilationUnit>> cache=com.github.javaparser.symbolsolver.cache.InMemoryCache.create();
        StrictFileCache(JavaParser parser){this.parser=parser;}
        public Optional<Optional<CompilationUnit>> get(Path key){
            key=key.toAbsolutePath().normalize();var existing=cache.get(key);if(existing.isPresent())return existing;
            Optional<CompilationUnit> unit=Optional.empty();
            if(Files.isRegularFile(key))try {SourceText view=sourceFor(key);unit=parser.parse(view.parserText).getResult();if(unit.isPresent())unit.get().setStorage(key,view.charset);}catch(SourceFailure ignored){}
            cache.put(key,unit);return Optional.of(unit);
        }
        public void put(Path key,Optional<CompilationUnit> value){cache.put(key.toAbsolutePath().normalize(),value);}
        public void remove(Path key){cache.remove(key.toAbsolutePath().normalize());}
        public void removeAll(){cache.removeAll();}
        public boolean contains(Path key){return cache.contains(key.toAbsolutePath().normalize());}
        public long size(){return cache.size();}
        public boolean isEmpty(){return cache.isEmpty();}
        public com.github.javaparser.resolution.cache.CacheStats stats(){return cache.stats();}
    }
    static boolean SYNTAX_ONLY = false;
    static final IdentityHashMap<Node,String> NODE_IDS = new IdentityHashMap<>();
    static String nodeId(Node node) { return node==null?null:NODE_IDS.get(node); }
    static Map<String,Object> obj(Object... items) {
        Map<String,Object> result=new LinkedHashMap<>();
        for(int i=0;i<items.length;i+=2) result.put((String)items[i],items[i+1]);
        return result;
    }
    static int offset(String text, int line, int column) {
        int pos=0;
        for(int i=1;i<line;i++) {
            while(pos<text.length() && text.charAt(pos)!='\n' && text.charAt(pos)!='\r')pos++;
            if(pos>=text.length())return -1;
            char c=text.charAt(pos++);if(c=='\r' && pos<text.length() && text.charAt(pos)=='\n')pos++;
        }
        return pos+column-1;
    }
    static Map<String,Object> location(Node node) {
        try {
            CompilationUnit unit=node.findCompilationUnit().orElseThrow();
            Path file=unit.getStorage().orElseThrow().getPath().toAbsolutePath().normalize();
            Map<String,Object> range=sourceFor(file).rangeOf(node);
            if(!Boolean.TRUE.equals(range.get("ok")))throw new SourceFailure((String)range.get("reasonCode"),node.getClass().getSimpleName(),null);
            range.put("file",file.toString());return range;
        } catch(SourceFailure ex) { throw ex; }
        catch(Exception ex) { throw new SourceFailure("LOCATION_MISSING",error(ex),null); }
    }
    static boolean usable(Node node) {
        try {location(node);return true;}catch(SourceFailure ex){POSITION_ISSUES.add(obj("reasonCode",ex.code,"message",ex.getMessage(),"nodeId",nodeId(node)));return false;}
    }
    static String error(Throwable ex) { return ex.getClass().getSimpleName()+": "+String.valueOf(ex.getMessage()); }
    static String jsonText(Object value) {
        String raw=JSON.toJson(value);
        StringBuilder result=new StringBuilder();
        for(int i=0;i<raw.length();i++) {
            char c=raw.charAt(i);
            if(Character.isHighSurrogate(c) && i+1<raw.length() && Character.isLowSurrogate(raw.charAt(i+1))) {
                result.append(c).append(raw.charAt(++i));
            } else if(Character.isSurrogate(c))result.append(String.format("\\u%04x",(int)c));
            else result.append(c);
        }
        return result.toString();
    }
    static String owner(Node node) {
        Node current=node.getParentNode().orElse(null);
        while(current!=null) {
            if(current instanceof TypeDeclaration<?> type)return type.getFullyQualifiedName().orElse(type.getNameAsString());
            current=current.getParentNode().orElse(null);
        }
        return "";
    }
    static Map<String,Object> base(Node node,String name,String kind) {
        return obj("location",location(node),"nodeId",nodeId(node),"name",name,"kind",kind,"resolution","unresolved");
    }

    /** 用 token 找声明体的左花括号，避开注解参数和构造参数中的花括号。 */
    static int headerEnd(Node node) {
        int parens=0, brackets=0;
        for(JavaToken token:node.getTokenRange().orElseThrow()) {
            String value=token.getText();
            if(value.equals("("))parens++;
            else if(value.equals(")"))parens--;
            else if(value.equals("["))brackets++;
            else if(value.equals("]"))brackets--;
            else if(value.equals("{") && parens==0 && brackets==0) {
                Range range=token.getRange().orElseThrow();
                Path file=node.findCompilationUnit().orElseThrow().getStorage().orElseThrow().getPath().toAbsolutePath().normalize();
                SourceText view=sourceFor(file);return view.rawBoundary(view.parserOffset(range.end)+1);
            }
        }
        return ((Number)location(node).get("end")).intValue();
    }

    /** 匿名类也有独立 owner，防止其同名字段被错误归到外层类。 */
    static boolean isType(Node node) {
        return node instanceof TypeDeclaration<?> ||
            node instanceof ObjectCreationExpr e && e.getAnonymousClassBody().isPresent() ||
            node instanceof EnumConstantDeclaration e && !e.getClassBody().isEmpty();
    }
    static Node enclosingType(Node node) {
        Node current=node.getParentNode().orElse(null);
        while(current!=null && !isType(current))current=current.getParentNode().orElse(null);
        return current;
    }
    static String typeId(Node node) {
        if(node instanceof TypeDeclaration<?> t && t.getFullyQualifiedName().isPresent())return t.getFullyQualifiedName().get();
        Node parent=enclosingType(node);
        String prefix=parent==null?"":typeId(parent);
        String name=node instanceof TypeDeclaration<?> t?t.getNameAsString():"<anonymous@"+location(node).get("start")+">";
        return (prefix.isEmpty()?"":prefix+".")+name;
    }
    static List<String> modifiers(Node node) {
        if(node instanceof NodeWithModifiers<?> n)return n.getModifiers().stream().map(m->m.getKeyword().asString()).toList();
        return List.of();
    }
    static void annotations(Map<String,Object> row,Node node) {
        List<Object> details=new ArrayList<>();
        List<String> names=new ArrayList<>();
        if(node instanceof NodeWithAnnotations<?> n)for(AnnotationExpr a:n.getAnnotations()) {
            names.add(a.getNameAsString());
            Map<String,Object> detail=new LinkedHashMap<>(location(a));
            detail.remove("file"); detail.put("source",a.toString()); detail.put("name",a.getNameAsString());
            details.add(detail);
        }
        row.putAll(obj("annotations",names,"annotation_details",details,"modifiers",modifiers(node)));
    }
    static Map<String,Object> syntaxNode(Node node,String id,String kind,String name) {
        Map<String,Object> row=new LinkedHashMap<>(location(node)); row.remove("file");
        row.putAll(obj("nodeId",nodeId(node),"parentId",nodeId(node.getParentNode().orElse(null))));
        SourceText view=sourceFor(node.findCompilationUnit().orElseThrow().getStorage().orElseThrow().getPath());
        row.putAll(obj("id",id,"kind",kind,"name",name,"start_line",view.rawLine(((Number)row.get("start")).intValue()),"end_line",view.rawLine(((Number)row.get("end")).intValue()-1)));
        annotations(row,node);
        return row;
    }

    /** 找真正拥有该节点的成员；不能把匿名/局部类内部代码算进外层测试。 */
    static Node analysisOwner(Node node) {
        Node current=node.getParentNode().orElse(null);
        while(current!=null) {
            if(current instanceof CallableDeclaration<?> || current instanceof InitializerDeclaration)return current;
            if(current instanceof VariableDeclarator v && v.getParentNode().orElse(null) instanceof FieldDeclaration)return current;
            if(isType(current))return null;
            current=current.getParentNode().orElse(null);
        }
        return null;
    }

    /** 保留语句树以及不能安全剪开的控制/延迟执行容器；不是控制流图。 */
    static boolean analysisNode(Node node) {
        return node instanceof Statement || node instanceof LambdaExpr || node instanceof CatchClause ||
            node instanceof SwitchEntry || node instanceof SwitchExpr || node instanceof ConditionalExpr;
    }

    /** 同一个 if/try 下的不同区域要保留身份，不能把 then/else、try/finally 混在一起。 */
    static String analysisRole(Node node,Node parent) {
        if(parent instanceof IfStmt p) {
            if(p.getThenStmt()==node)return "THEN";
            if(p.getElseStmt().orElse(null)==node)return "ELSE";
        }
        if(parent instanceof TryStmt p) {
            if(p.getTryBlock()==node)return "TRY_BODY";
            if(p.getFinallyBlock().orElse(null)==node)return "FINALLY_BODY";
            if(node instanceof CatchClause)return "CATCH";
        }
        if(parent instanceof CatchClause p && p.getBody()==node)return "CATCH_BODY";
        if(parent instanceof LambdaExpr p && p.getBody()==node)return "LAMBDA_BODY";
        if(parent instanceof ForStmt p && p.getBody()==node || parent instanceof ForEachStmt p2 && p2.getBody()==node ||
            parent instanceof WhileStmt p3 && p3.getBody()==node || parent instanceof DoStmt p4 && p4.getBody()==node)return "LOOP_BODY";
        if(parent instanceof SwitchEntry)return "CASE_BODY";
        return "NESTED_SYNTAX";
    }

    static List<Object> bodyNodes(CompilationUnit cu) {
        List<Object> rows=new ArrayList<>();
        for(Node node:cu.findAll(Node.class)) {
            if(!analysisNode(node))continue;
            if(!usable(node))continue;
            Node member=analysisOwner(node);
            if(member==null || !usable(member))continue;
            Node parent=node.getParentNode().orElse(null);
            while(parent!=null && parent!=member && !analysisNode(parent))parent=parent.getParentNode().orElse(null);
            if(parent!=null && parent!=member && !usable(parent))continue;
            String kind=member instanceof ConstructorDeclaration?"constructor":member instanceof MethodDeclaration?"method":
                member instanceof InitializerDeclaration?"initializer":"field";
            boolean control=node instanceof IfStmt || node instanceof ForStmt || node instanceof ForEachStmt ||
                node instanceof WhileStmt || node instanceof DoStmt || node instanceof SwitchStmt || node instanceof TryStmt ||
                node instanceof SynchronizedStmt || node instanceof LabeledStmt || node instanceof LocalClassDeclarationStmt;
            SourceText view=sourceFor(cu.getStorage().orElseThrow().getPath());Map<String,Object> nodeLocation=location(node);
            Map<String,Object> row=obj("location",location(node),"member_start",location(member).get("start"),"member_kind",kind,
                "nodeId",nodeId(node),"analysisParentId",parent==member?null:nodeId(parent),
                "ast_kind",node.getClass().getSimpleName(),"node_kind",node instanceof BlockStmt?"block":control?"control":
                node instanceof Statement?"statement":"container", "start_line",view.rawLine(((Number)nodeLocation.get("start")).intValue()),"end_line",view.rawLine(((Number)nodeLocation.get("end")).intValue()-1),
                "parent_location",parent==null || parent==member?null:location(parent),
                "role_in_parent",parent==member?"MEMBER_BODY":analysisRole(node,parent),
                "deferred",node instanceof LambdaExpr,"try_with_resources",node instanceof TryStmt t && !t.getResources().isEmpty());
            if(node instanceof IfStmt n)row.put("condition_as_written",n.getCondition().toString());
            else if(node instanceof WhileStmt n)row.put("condition_as_written",n.getCondition().toString());
            else if(node instanceof DoStmt n)row.put("condition_as_written",n.getCondition().toString());
            else if(node instanceof ForStmt n)row.put("condition_as_written",n.getCompare().map(Object::toString).orElse(null));
            else if(node instanceof ForEachStmt n)row.put("iterable_as_written",n.getIterable().toString());
            else if(node instanceof SwitchEntry n)row.put("case_labels",n.getLabels().stream().map(Object::toString).toList());
            if(node instanceof AssertStmt a)row.put("native_assert",obj("check",a.getCheck().toString(),
                "message",a.getMessage().map(Object::toString).orElse(null)));
            rows.add(row);
        }
        return rows;
    }

    /** 提取结构，不依赖 resolve 成功；缺少 JUnit 等外部 JAR 时仍有完整方法原文。 */
    static Map<String,Object> syntaxFacts(CompilationUnit cu) {
        List<Object> types=new ArrayList<>(),members=new ArrayList<>(),imports=new ArrayList<>();
        for(ImportDeclaration i:cu.getImports()) {
            if(!usable(i))continue;
            Map<String,Object> row=new LinkedHashMap<>(location(i)); row.remove("file");
            row.putAll(obj("name",i.getNameAsString()+(i.isAsterisk()?".*":""),"static",i.isStatic())); imports.add(row);
        }
        for(Node node:cu.findAll(Node.class)) {
            if(!usable(node))continue;
            try {
            if(isType(node)) {
                String id=typeId(node);
                Map<String,Object> row=syntaxNode(node,id,"type",node instanceof TypeDeclaration<?> t?t.getNameAsString():"<anonymous>");
                List<String> extended=new ArrayList<>(),implemented=new ArrayList<>(),parameters=new ArrayList<>();
                if(node instanceof ClassOrInterfaceDeclaration t) {
                    extended.addAll(t.getExtendedTypes().stream().map(Object::toString).toList());
                    implemented.addAll(t.getImplementedTypes().stream().map(Object::toString).toList());
                    parameters.addAll(t.getTypeParameters().stream().map(Object::toString).toList());
                } else if(node instanceof EnumDeclaration t)implemented.addAll(t.getImplementedTypes().stream().map(Object::toString).toList());
                else if(node instanceof RecordDeclaration t) {
                    implemented.addAll(t.getImplementedTypes().stream().map(Object::toString).toList());
                    parameters.addAll(t.getTypeParameters().stream().map(Object::toString).toList());
                }
                row.putAll(obj("owner",id,"header_end",headerEnd(node),"extends",extended.isEmpty()?null:extended.get(0),
                    "extends_types",extended,"implements",implemented,"type_kind",node.getClass().getSimpleName(),"type_parameters",parameters,
                    "structure_boundary",node instanceof RecordDeclaration?"RECORD_IMPLICIT_MEMBERS_NOT_EXTRACTED":node instanceof TypeDeclaration<?>?null:"ANONYMOUS_RUNTIME_DISPATCH_REQUIRES_REVIEW"));
                types.add(row);
            }
            Node type=enclosingType(node);
            if(type==null)continue;
            String owner=typeId(type);
            Map<String,Object> row=null;
            if(node instanceof CallableDeclaration<?> c) {
                String kind=node instanceof ConstructorDeclaration?"constructor":"method";
                List<Object> params=new ArrayList<>(); List<String> paramTypes=new ArrayList<>();
                for(Parameter p:c.getParameters()) {
                    String spelling=p.getType().toString()+(p.isVarArgs()?"...":""); paramTypes.add(spelling);
                    params.add(obj("name",p.getNameAsString(),"type",spelling,"varargs",p.isVarArgs()));
                }
                String name=node instanceof ConstructorDeclaration?"<init>":c.getNameAsString();
                row=syntaxNode(node,owner+"#"+name+"("+String.join(",",paramTypes)+")",kind,name);
                Node body=node instanceof MethodDeclaration m?m.getBody().orElse(null):((ConstructorDeclaration)node).getBody();
                row.putAll(obj("parameters",params,"return_type",node instanceof MethodDeclaration m?m.getType().toString():null,
                    "type_parameters",c.getTypeParameters().stream().map(Object::toString).toList(),
                    "throws",c.getThrownExceptions().stream().map(Object::toString).toList(),
                    "signature_end",body==null?location(node).get("end"):location(body).get("start"),
                    "body_start",body==null?null:location(body).get("start"),"body_end",body==null?null:location(body).get("end")));
            } else if(node instanceof VariableDeclarator v && v.getParentNode().orElse(null) instanceof FieldDeclaration field) {
                row=syntaxNode(node,owner+"#field:"+v.getNameAsString(),"field",v.getNameAsString());
                annotations(row,field);
                row.putAll(obj("field_type",v.getType().toString(),"parameters",List.of(),
                    "read_start",location(field).get("start"),"read_end",location(field).get("end"),
                    "initializer",v.getInitializer().map(Object::toString).orElse(null)));
                if(v.getInitializer().isPresent())row.putAll(obj("initializer_start",location(v.getInitializer().get()).get("start"),
                    "initializer_end",location(v.getInitializer().get()).get("end")));
            } else if(node instanceof InitializerDeclaration init) {
                row=syntaxNode(node,owner+"#initializer@"+location(node).get("start"),"initializer","<initializer>");
                row.putAll(obj("parameters",List.of(),"static",init.isStatic(),"modifiers",init.isStatic()?List.of("static"):List.of(),
                    "body_start",location(init.getBody()).get("start"),
                    "body_end",location(init.getBody()).get("end")));
            } else if(node instanceof EnumConstantDeclaration e) {
                row=syntaxNode(node,owner+"#field:"+e.getNameAsString(),"field",e.getNameAsString());
                row.putAll(obj("parameters",List.of(),"modifiers",List.of("public","static","final"),"initializer",null));
            }
            if(row!=null) {
                row.putAll(obj("owner",owner,"owner_start",location(type).get("start")));
                members.add(row);
            }
            }catch(SourceFailure ex){POSITION_ISSUES.add(obj("reasonCode",ex.code,"message",ex.getMessage(),"nodeId",nodeId(node)));}
        }
        return obj("package",cu.getPackageDeclaration().map(p->p.getNameAsString()).orElse(""),
            "imports",imports,"types",types,"members",members,"body_nodes",bodyNodes(cu));
    }
    static void method(Map<String,Object> row,ResolvedMethodDeclaration value) {
        row.putAll(obj("resolution","resolved_static","target_signature",value.getQualifiedSignature(),
            "target_owner",value.declaringType().getQualifiedName(),"static",value.isStatic(),
            "dispatch",value.isStatic()?"STATIC":"DECLARED_TARGET_ONLY",
            "target_location",value.toAst().map(SymbolFacts::location).orElse(null)));
    }
    static void field(Map<String,Object> row,ResolvedValueDeclaration value) {
        if(value.isEnumConstant()) {
            String type=value.getType().asReferenceType().getQualifiedName();
            row.putAll(obj("resolution","resolved_static","target_owner",type,"target_signature",type+"."+value.getName(),"dispatch","ENUM_CONSTANT",
                "target_location",value.toAst().map(SymbolFacts::location).orElse(null)));
            return;
        }
        if(!value.isField()) { row.put("resolution","local_or_parameter"); return; }
        ResolvedFieldDeclaration f=value.asField();
        // JavaParser 的字段 toAst() 可能返回整个 FieldDeclaration。
        // int a=1,b=2 必须按变量名定位到 VariableDeclarator，否则两字段会混淆。
        Node declaration=f.toAst().orElse(null);
        if(declaration instanceof FieldDeclaration d)declaration=d.getVariables().stream()
            .filter(v->v.getNameAsString().equals(f.getName())).findFirst().orElse(null);
        row.putAll(obj("resolution","resolved_static","target_owner",f.declaringType().getQualifiedName(),
            "target_signature",f.declaringType().getQualifiedName()+"."+f.getName(),
            "target_location",declaration==null?null:location(declaration)));
    }
    /** Additive syntax ABI. No value propagation, framework rules or trust promotion. */
    static Map<String,Object> expressionRoles(Node node) {
        if(!(node instanceof Expression || node instanceof VariableDeclarator || node instanceof ExplicitConstructorInvocationStmt))return null;
        Map<String,Object> r=obj("schemaVersion","expression-facts-v1","status","STRUCTURED","typeStatus","NOT_INFERRED");
        if(node instanceof MethodCallExpr n)r.putAll(obj("receiverId",nodeId(n.getScope().orElse(null)),"receiverSyntax",n.getScope().isPresent()?"EXPLICIT":"NO_EXPLICIT_SCOPE","argumentIds",n.getArguments().stream().map(SymbolFacts::nodeId).toList(),"typeArgumentIds",n.getTypeArguments().map(a->a.stream().map(SymbolFacts::nodeId).toList()).orElse(List.of())));
        else if(node instanceof ObjectCreationExpr n)r.putAll(obj("receiverId",nodeId(n.getScope().orElse(null)),"argumentIds",n.getArguments().stream().map(SymbolFacts::nodeId).toList(),"typeId",nodeId(n.getType()),"anonymousBody",n.getAnonymousClassBody().isPresent(),"allocationOrdering","NOT_MODELED"));
        else if(node instanceof ExplicitConstructorInvocationStmt n)r.putAll(obj("constructorKind",n.isThis()?"THIS":"SUPER","receiverId",nodeId(n.getExpression().orElse(null)),"argumentIds",n.getArguments().stream().map(SymbolFacts::nodeId).toList()));
        else if(node instanceof VariableDeclarator n)r.putAll(obj("declarationId",nodeId(n),"initializerId",nodeId(n.getInitializer().orElse(null)),"typeId",nodeId(n.getType())));
        else if(node instanceof AssignExpr n)r.putAll(obj("assignmentTargetId",nodeId(n.getTarget()),"valueId",nodeId(n.getValue()),"operator",n.getOperator().asString(),"compoundRead",n.getOperator()!=AssignExpr.Operator.ASSIGN));
        else if(node instanceof NameExpr n)r.put("name",n.getNameAsString());
        else if(node instanceof FieldAccessExpr n)r.putAll(obj("receiverId",nodeId(n.getScope()),"name",n.getNameAsString()));
        else if(node instanceof ArrayAccessExpr n)r.putAll(obj("arrayId",nodeId(n.getName()),"indexId",nodeId(n.getIndex())));
        else if(node instanceof ArrayInitializerExpr n)r.put("valueIds",n.getValues().stream().map(SymbolFacts::nodeId).toList());
        else if(node instanceof ArrayCreationExpr n)r.putAll(obj("typeId",nodeId(n.getElementType()),"dimensionIds",n.getLevels().stream().map(a->nodeId(a.getDimension().orElse(null))).toList(),"initializerId",nodeId(n.getInitializer().orElse(null))));
        else if(node instanceof BinaryExpr n)r.putAll(obj("leftId",nodeId(n.getLeft()),"rightId",nodeId(n.getRight()),"operator",n.getOperator().asString()));
        else if(node instanceof UnaryExpr n)r.putAll(obj("operandId",nodeId(n.getExpression()),"operator",n.getOperator().asString()));
        else if(node instanceof EnclosedExpr n)r.put("innerId",nodeId(n.getInner()));
        else if(node instanceof CastExpr n)r.putAll(obj("innerId",nodeId(n.getExpression()),"typeId",nodeId(n.getType())));
        else if(node instanceof ConditionalExpr n)r.putAll(obj("conditionId",nodeId(n.getCondition()),"thenId",nodeId(n.getThenExpr()),"elseId",nodeId(n.getElseExpr())));
        else if(node instanceof LambdaExpr n)r.putAll(obj("parameterIds",n.getParameters().stream().map(SymbolFacts::nodeId).toList(),"bodyId",nodeId(n.getBody()),"targetExecution","DEFERRED"));
        else if(node instanceof MethodReferenceExpr n)r.putAll(obj("receiverId",nodeId(n.getScope()),"name",n.getIdentifier(),"targetExecution","DEFERRED"));
        else if(node instanceof ClassExpr n)r.put("typeId",nodeId(n.getType()));
        else if(node instanceof StringLiteralExpr n)r.putAll(obj("literalKind","STRING","literalValue",n.asString(),"literalRepresentation","DECODED_VALUE","literalTypeHint","java.lang.String"));
        else if(node instanceof CharLiteralExpr n)r.putAll(obj("literalKind","CHAR","literalValue",String.valueOf(n.asChar()),"literalRepresentation","DECODED_VALUE","literalTypeHint","char"));
        else if(node instanceof BooleanLiteralExpr n)r.putAll(obj("literalKind","BOOLEAN","literalValue",n.getValue(),"literalRepresentation","DECODED_VALUE","literalTypeHint","boolean"));
        else if(node instanceof NullLiteralExpr)r.putAll(obj("literalKind","NULL","literalValue",null,"literalRepresentation","DECODED_VALUE"));
        else if(node instanceof IntegerLiteralExpr n)r.putAll(obj("literalKind","INTEGER","literalValue",n.getValue(),"literalRepresentation","JAVA_TOKEN","literalTypeHint","int"));
        else if(node instanceof LongLiteralExpr n)r.putAll(obj("literalKind","LONG","literalValue",n.getValue(),"literalRepresentation","JAVA_TOKEN","literalTypeHint","long"));
        else if(node instanceof DoubleLiteralExpr n)r.putAll(obj("literalKind","FLOATING","literalValue",n.getValue(),"literalRepresentation","JAVA_TOKEN","literalTypeHint",n.getValue().toLowerCase(Locale.ROOT).endsWith("f")?"float":"double"));
        else if(node instanceof VariableDeclarationExpr n)r.put("declarationIds",n.getVariables().stream().map(SymbolFacts::nodeId).toList());
        else if(node instanceof ThisExpr || node instanceof SuperExpr || node instanceof TypeExpr)r.put("valueSyntax",node.getClass().getSimpleName());
        else r.putAll(obj("status","UNSUPPORTED","fallback","SOURCE_ANCHOR"));
        return r;
    }
    /** Region-local potential evaluation order, conditional on normal completion.
     * Complex control flow disables ordering for that entire region. Lambda
     * bodies and anonymous members never enter the enclosing creation sequence. */
    static final class ExpressionExecution {
        final IdentityHashMap<Node,Map<String,Object>> metadata=new IdentityHashMap<>();
        final IdentityHashMap<Node,Map<String,Object>> regions=new IdentityHashMap<>();
        ExpressionExecution(CompilationUnit cu) {
            for(Node n:cu.findAll(Node.class)) {
                if(n instanceof MethodDeclaration m && m.getBody().isPresent())region(n,m.getBody().get(),null,"DIRECT");
                else if(n instanceof ConstructorDeclaration c)region(n,c.getBody(),null,"DIRECT");
                else if(n instanceof InitializerDeclaration i)region(n,i.getBody(),null,"DIRECT");
                else if(n instanceof VariableDeclarator v && v.getParentNode().orElse(null) instanceof FieldDeclaration)region(n,n,null,"DIRECT");
            }
        }
        boolean linear(Node n) {
            if(n instanceof LambdaExpr || n instanceof TypeDeclaration || n instanceof CallableDeclaration || n instanceof InitializerDeclaration)return true;
            if(n instanceof ObjectCreationExpr c)return c.getScope().map(this::linear).orElse(true) && c.getArguments().stream().allMatch(this::linear);
            if(n instanceof IfStmt || n instanceof WhileStmt || n instanceof ForStmt || n instanceof ForEachStmt || n instanceof DoStmt || n instanceof SwitchStmt || n instanceof SwitchExpr || n instanceof TryStmt || n instanceof SynchronizedStmt || n instanceof ConditionalExpr || n instanceof AssertStmt || n instanceof LocalClassDeclarationStmt || n instanceof LocalRecordDeclarationStmt)return false;
            if(n instanceof BinaryExpr b && (b.getOperator()==BinaryExpr.Operator.AND || b.getOperator()==BinaryExpr.Operator.OR))return false;
            if(n instanceof AssignExpr a && a.getOperator()!=AssignExpr.Operator.ASSIGN)return false;
            if(n instanceof Expression && "UNSUPPORTED".equals(expressionRoles(n).get("status")))return false;
            return n.getChildNodes().stream().allMatch(this::linear);
        }
        void region(Node owner,Node body,String parent,String kind) {
            String id="G"+nodeId(owner);boolean ordered=linear(body);
            Map<String,Object> r=obj("regionId",id,"ownerNodeId",nodeId(owner),"parentRegionId",parent,"kind",kind,"status",ordered?"STRUCTURED":"PARTIAL","orderPolicy",ordered?"NORMAL_COMPLETION_ONLY":"UNSUPPORTED_CONTROL_OR_EXPRESSION","limitations",List.of("NO_EXCEPTION_FLOW","NO_HEAP_EFFECT_ANALYSIS"));
            regions.put(owner,r);List<Node> sequence=new ArrayList<>();visit(body,r,sequence,false);
            for(int i=0;i<sequence.size();i++) {
                Node n=sequence.get(i);String event="E"+nodeId(n);
                String effect=n instanceof MethodCallExpr || n instanceof ObjectCreationExpr || n instanceof ExplicitConstructorInvocationStmt?"UNKNOWN":n instanceof AssignExpr || n instanceof VariableDeclarator || n instanceof UnaryExpr?"POTENTIAL_WRITE":"SYNTAX_ONLY";
                metadata.put(n,obj("eventId",event,"resultId",n instanceof Expression && !(n instanceof VariableDeclarationExpr)?"V"+nodeId(n):null,"regionId",id,"memberNodeId",nodeId(owner),"orderWithinRegion",ordered?i:null,"predecessors",ordered && i>0?List.of("E"+nodeId(sequence.get(i-1))):List.of(),"executionMode",kind.equals("DEFERRED")?"DEFERRED":"REGION_LOCAL","effectStatus",effect,"eventKind",n instanceof MethodReferenceExpr?"METHOD_REFERENCE_CREATION":n instanceof LambdaExpr?"LAMBDA_CREATION":n instanceof ObjectCreationExpr?"CONSTRUCTOR_INVOCATION":n.getClass().getSimpleName()));
            }
        }
        void visit(Node n,Map<String,Object> r,List<Node> sequence,boolean lvalue) {
            if(n instanceof TypeDeclaration || n instanceof CallableDeclaration || n instanceof InitializerDeclaration)return;
            if(n instanceof LambdaExpr e) {
                region(e,e.getBody(),(String)r.get("regionId"),"DEFERRED");sequence.add(n);return;
            }
            if(n instanceof MethodCallExpr e) {e.getScope().ifPresent(a->visit(a,r,sequence,false));for(Expression a:e.getArguments())visit(a,r,sequence,false);}
            else if(n instanceof ObjectCreationExpr e) {e.getScope().ifPresent(a->visit(a,r,sequence,false));for(Expression a:e.getArguments())visit(a,r,sequence,false);}
            else if(n instanceof ExplicitConstructorInvocationStmt e) {e.getExpression().ifPresent(a->visit(a,r,sequence,false));for(Expression a:e.getArguments())visit(a,r,sequence,false);}
            else if(n instanceof AssignExpr e) {visit(e.getTarget(),r,sequence,true);visit(e.getValue(),r,sequence,false);}
            else if(n instanceof MethodReferenceExpr e)visit(e.getScope(),r,sequence,false);
            else if(n instanceof VariableDeclarator e)e.getInitializer().ifPresent(a->visit(a,r,sequence,false));
            else if(n instanceof VariableDeclarationExpr e) {for(VariableDeclarator v:e.getVariables())visit(v,r,sequence,false);}
            else if(n instanceof com.github.javaparser.ast.type.Type || n instanceof AnnotationExpr || n instanceof Parameter)return;
            else for(Node c:n.getChildNodes())visit(c,r,sequence,false);
            if(n instanceof Expression && !(n instanceof VariableDeclarationExpr) && !(n instanceof TypeExpr) && !lvalue || n instanceof VariableDeclarator || n instanceof ExplicitConstructorInvocationStmt)sequence.add(n);
        }
    }
    static Map<String,Object> extract(Path file,JavaParser parser) throws Exception {
        POSITION_ISSUES.clear();file=file.toAbsolutePath().normalize();
        SourceText source=sourceFor(file);
        ParseResult<CompilationUnit> parsed=parser.parse(source.parserText);
        Map<String,Object> result=obj("file",file.toString(),"status",parsed.isSuccessful()?"parsed":"partial",
            "issues",parsed.getProblems().stream().map(Object::toString).toList());
        List<Object> declarations=new ArrayList<>(),references=new ArrayList<>(),types=new ArrayList<>();
        result.putAll(obj("declarations",declarations,"references",references,"types",types));
        if(parsed.getResult().isEmpty())return result;
        CompilationUnit cu=parsed.getResult().get();
        cu.setStorage(file,source.charset);
        result.put("sourceEncoding",source.charset.name());
        result.put("decodedHash",HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(source.text.getBytes(StandardCharsets.UTF_16LE))));
        result.put("offsetMappingVersion","utf16-bomless-byte-map-v1");
        result.put("lexicalMappingVersion","jls-3.3-raw-utf16-v1");
        NODE_IDS.clear();
        int ordinal=0;
        for(Node node:cu.findAll(Node.class))NODE_IDS.put(node,"N"+(ordinal++));
        if(STREAMING) {
            result.put("expressionFactsVersion","expression-facts-v1");
            ExpressionExecution execution=new ExpressionExecution(cu);
            List<Object> ast=new ArrayList<>();
            for(Node node:cu.findAll(Node.class)) {
                Map<String,Object> loc;
                try {loc=location(node);}catch(SourceFailure ex){POSITION_ISSUES.add(obj("reasonCode",ex.code,"message",ex.getMessage(),"nodeId",nodeId(node)));loc=obj("file",file.toString(),"start",null,"end",null,"ok",false);}
                Map<String,Object> row=obj("nodeId",nodeId(node),"parentId",nodeId(node.getParentNode().orElse(null)),
                    "kind",node.getClass().getSimpleName(),"location",loc,
                    "children",node.getChildNodes().stream().map(SymbolFacts::nodeId).filter(Objects::nonNull).toList());
                if(node instanceof NameExpr n) {
                    row.put("name",n.getNameAsString());
                    try {
                        ResolvedValueDeclaration resolved=n.resolve();Node declaration=resolved.toAst().orElse(null);
                        row.put("localDeclarationId",nodeId(declaration)); // retain the legacy container link
                        if(declaration instanceof VariableDeclarationExpr d)declaration=d.getVariables().stream().filter(v->v.getNameAsString().equals(resolved.getName())).findFirst().orElse(null);
                        if(declaration instanceof FieldDeclaration d)declaration=d.getVariables().stream().filter(v->v.getNameAsString().equals(resolved.getName())).findFirst().orElse(null);
                        row.put("expressionDeclarationId",nodeId(declaration));
                    }
                    catch(Exception|StackOverflowError ex){}
                }
                if(node instanceof VariableDeclarator n)row.put("defines",n.getNameAsString());
                if(node instanceof AssignExpr n)row.putAll(obj("assignmentTarget",n.getTarget().toString(),"assignmentOperator",n.getOperator().asString(),"heapWrite",!(n.getTarget() instanceof NameExpr)));
                if(node instanceof UnaryExpr n && Set.of(UnaryExpr.Operator.POSTFIX_INCREMENT,UnaryExpr.Operator.POSTFIX_DECREMENT,UnaryExpr.Operator.PREFIX_INCREMENT,UnaryExpr.Operator.PREFIX_DECREMENT).contains(n.getOperator()))row.put("updateTarget",n.getExpression().toString());
                if(node instanceof IfStmt n)row.putAll(obj("conditionId",nodeId(n.getCondition()),"thenId",nodeId(n.getThenStmt()),"elseId",nodeId(n.getElseStmt().orElse(null))));
                if(node instanceof WhileStmt n)row.putAll(obj("conditionId",nodeId(n.getCondition()),"bodyId",nodeId(n.getBody())));
                if(node instanceof BlockStmt n)row.put("statements",n.getStatements().stream().map(SymbolFacts::nodeId).toList());
                if(node instanceof MethodCallExpr || node instanceof ObjectCreationExpr)row.put("unknownSideEffects",true);
                if(node instanceof AnnotationExpr n)row.put("annotationName",n.getNameAsString());
                if(node instanceof MethodCallExpr n)row.put("callName",n.getNameAsString());
                Map<String,Object> roles=expressionRoles(node);
                if(roles!=null) {
                    if(node instanceof NameExpr)roles.putAll(obj("declarationId",row.get("expressionDeclarationId"),"bindingStatus",row.get("expressionDeclarationId")==null?"NOT_LINKED_IN_THIS_AST":"AST_DECLARATION_LINK"));
                    row.put("expression",roles);
                }
                if(execution.metadata.containsKey(node))row.put("evaluation",execution.metadata.get(node));
                if(execution.regions.containsKey(node))row.put("executionRegion",execution.regions.get(node));
                ast.add(row);
            }
            result.put("ast_nodes",ast);
        }
        result.put("facts",syntaxFacts(cu));
        // syntax-only 不安装 SymbolResolver；下面的 resolve 异常会保留为未解析，
        // 语法调用位置仍登记，不能把“未做绑定”误解释为“没有依赖”。
        for(TypeDeclaration<?> type:cu.findAll(TypeDeclaration.class)) {
            if(!usable(type))continue;
            Map<String,Object> row=obj("location",location(type),"owner",type.getFullyQualifiedName().orElse(type.getNameAsString()));
            try {row.put("ancestors",type.resolve().getAncestors().stream().map(t->t.getQualifiedName()).toList());}
            catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            types.add(row);
        }
        for(CallableDeclaration<?> node:cu.findAll(CallableDeclaration.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.getNameAsString(),node instanceof ConstructorDeclaration?"constructor":"method");
            row.put("owner",owner(node));
            try {
                String signature=node instanceof MethodDeclaration m?m.resolve().getQualifiedSignature():((ConstructorDeclaration)node).resolve().getQualifiedSignature();
                row.putAll(obj("resolution","resolved_static","signature",signature));
            } catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            declarations.add(row);
        }
        for(MethodCallExpr node:cu.findAll(MethodCallExpr.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.getNameAsString(),"method");
            row.put("arguments",node.getArguments().stream().map(Object::toString).toList());
            row.put("scope_as_written",node.getScope().map(Object::toString).orElse(null));
            try {method(row,node.resolve());}catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            if(node.getScope().isPresent()) {
                Expression scope=node.getScope().get();
                try {row.put("receiver_type",scope.calculateResolvedType().describe());}catch(Exception|StackOverflowError ex){}
                if(scope instanceof ClassExpr cls) {
                    try {
                        var resolved=cls.getType().resolve();
                        row.put("class_resource_anchor",resolved.describe());
                        row.put("class_resource_package",resolved.asReferenceType().getTypeDeclaration().orElseThrow().getPackageName());
                    }catch(Exception|StackOverflowError ex){}
                }
                if(scope instanceof MethodCallExpr call && call.getNameAsString().equals("getClass") && call.getArguments().isEmpty()
                    && (call.getScope().isEmpty() || call.getScope().get() instanceof ThisExpr))row.put("self_get_class",true);
            }
            if(!node.getArguments().isEmpty() && node.getArgument(0) instanceof StringLiteralExpr str) row.put("literal_path",str.asString());
            references.add(row);
        }
        for(ObjectCreationExpr node:cu.findAll(ObjectCreationExpr.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,"<init>","constructor");
            try {
                ResolvedConstructorDeclaration value=node.resolve();
                row.putAll(obj("resolution","resolved_static","target_signature",value.getQualifiedSignature(),
                    "target_owner",value.declaringType().getQualifiedName(),"dispatch","CONSTRUCTOR",
                    "target_location",value.toAst().map(SymbolFacts::location).orElse(null)));
            }catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            if(!node.getArguments().isEmpty() && node.getArgument(0) instanceof StringLiteralExpr str) row.put("literal_path",str.asString());
            references.add(row);
        }
        // 方法引用登记声明依赖，不宣称它已经在当前位置执行。
        for(MethodReferenceExpr node:cu.findAll(MethodReferenceExpr.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.getIdentifier(),"method_reference");
            try {method(row,node.resolve());}catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            row.put("dispatch","METHOD_REFERENCE_DEFERRED_EXECUTION");
            references.add(row);
        }
        for(ExplicitConstructorInvocationStmt node:cu.findAll(ExplicitConstructorInvocationStmt.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.isThis()?"this":"super","method");
            try {
                ResolvedConstructorDeclaration value=node.resolve();
                row.putAll(obj("resolution","resolved_static","target_signature",value.getQualifiedSignature(),
                    "target_owner",value.declaringType().getQualifiedName(),"dispatch","CONSTRUCTOR",
                    "target_location",value.toAst().map(SymbolFacts::location).orElse(null)));
            }catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            references.add(row);
        }
        for(FieldAccessExpr node:cu.findAll(FieldAccessExpr.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.getNameAsString(),"member_select");
            try {field(row,node.resolve());}catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            references.add(row);
        }
        for(NameExpr node:cu.findAll(NameExpr.class)) {
            if(!usable(node))continue;
            Map<String,Object> row=base(node,node.getNameAsString(),"identifier");
            try {field(row,node.resolve());}catch(Exception|StackOverflowError ex){row.put("reason",error(ex));}
            references.add(row);
        }
        result.put("positionIssues",new ArrayList<>(POSITION_ISSUES));
        result.put("positionTrusted",POSITION_ISSUES.stream().allMatch(issue->issue instanceof Map<?,?> m && "IMPLICIT_NODE_NO_SOURCE_RANGE".equals(m.get("reasonCode"))));
        return result;
    }
    static boolean STREAMING=false;
    public static void main(String[] args) throws Exception {
        JsonObject job=JsonParser.parseString(Files.readString(Path.of(args[0]),StandardCharsets.UTF_8)).getAsJsonObject();
        SYNTAX_ONLY=job.has("syntax_only") && job.get("syntax_only").getAsBoolean();
        DEFAULT_ENCODING=job.has("source_encoding")?job.get("source_encoding").getAsString():"UTF-8";
        FILE_ENCODINGS.clear();
        if(job.has("blocked_source_files"))for(var name:job.getAsJsonArray("blocked_source_files"))BLOCKED_SOURCES.add(Path.of(name.getAsString()).toAbsolutePath().normalize());
        if(job.has("file_encodings"))for(var entry:job.getAsJsonObject("file_encodings").entrySet())FILE_ENCODINGS.put(Path.of(entry.getKey()).toAbsolutePath().normalize(),entry.getValue().getAsString());
        int release=job.has("java_release")?job.get("java_release").getAsInt():17;
        ParserConfiguration settings=new ParserConfiguration().setLanguageLevel(ParserConfiguration.LanguageLevel.valueOf("JAVA_"+release)).setCharacterEncoding(Charset.forName(DEFAULT_ENCODING)).setPreprocessUnicodeEscapes(false).setTabSize(1);
        STREAMING=job.has("jsonl") && job.get("jsonl").getAsBoolean();
        CombinedTypeSolver solver=new CombinedTypeSolver(new ReflectionTypeSolver());
        JavaParser parser=new JavaParser(settings);
        for(JsonElement root:job.getAsJsonArray("source_roots"))solver.add(new JavaParserTypeSolver(Path.of(root.getAsString()),parser,new StrictFileCache(parser),com.github.javaparser.symbolsolver.cache.InMemoryCache.create(),com.github.javaparser.symbolsolver.cache.InMemoryCache.create()));
        for(JsonElement jar:job.getAsJsonArray("classpath"))solver.add(new JarTypeSolver(jar.getAsString()));
        if(!SYNTAX_ONLY)settings.setSymbolResolver(new JavaSymbolSolver(solver));
        List<Object> results=new ArrayList<>();
        if(STREAMING) {
            try(var writer=Files.newBufferedWriter(Path.of(args[1]),StandardCharsets.UTF_8)) {
                for(JsonElement name:job.getAsJsonArray("files")) {
                    Path file=Path.of(name.getAsString());
                    Map<String,Object> row;
                    try {row=extract(file,parser);}catch(SourceFailure ex){row=obj("file",file.toString(),"status",ex.code.equals("DECODE_FAILED")?"decode_failed":"failed","reasonCode",ex.code,"byteOffset",ex.byteOffset,"issues",List.of(error(ex)));}
                    catch(Exception|StackOverflowError ex){row=obj("file",file.toString(),"status","failed","issues",List.of(error(ex)));}
                    Map<String,Object> header=new LinkedHashMap<>(row);
                    for(String key:List.of("facts","ast_nodes","declarations","references","types"))header.remove(key);
                    writer.write(jsonText(obj("entity","file","file",file.toString(),"payload",header)));writer.newLine();
                    if(row.get("facts") instanceof Map<?,?> facts) {
                        Map<String,Object> syntax=new LinkedHashMap<>();
                        for(String key:List.of("package","imports"))syntax.put(key,facts.get(key));
                        writer.write(jsonText(obj("entity","syntax","file",file.toString(),"payload",syntax)));writer.newLine();
                        for(String key:List.of("types","members","body_nodes"))if(facts.get(key) instanceof List<?> entries)for(Object entry:entries) {
                            writer.write(jsonText(obj("entity","syntax_"+key,"file",file.toString(),"payload",entry)));writer.newLine();
                        }
                    }
                    for(String key:List.of("ast_nodes","declarations","references","types"))if(row.get(key) instanceof List<?> entries)for(Object entry:entries) {
                        writer.write(jsonText(obj("entity",key,"file",file.toString(),"payload",entry)));writer.newLine();
                    }
                    writer.flush();TEXT.clear();SOURCE.clear();
                }
            }
            return;
        }
        for(JsonElement name:job.getAsJsonArray("files")) {
            Path file=Path.of(name.getAsString());
            try {results.add(extract(file,parser));}
            catch(Exception|StackOverflowError ex){results.add(obj("file",file.toString(),"status","failed","issues",List.of(error(ex)),"declarations",List.of(),"references",List.of(),"types",List.of()));}
        }
        Files.writeString(Path.of(args[1]),jsonText(obj("backend","JavaParser-SymbolSolver-3.26.3","files",results)),StandardCharsets.UTF_8);
    }
}
