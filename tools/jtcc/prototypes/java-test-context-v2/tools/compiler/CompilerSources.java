import javax.tools.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import com.google.gson.*;

/** Adapter over PR-01's strict original decoded text. Never pass parserText to javac. */
final class CompilerSources {
    /** Delegate filesystem identity checks to the standard manager's own file object.
     * Content still comes exclusively from the verified decoded snapshot above.
     * In particular, JPMS contains() must not receive a SimpleJavaFileObject. */
    JavaFileManager fileManager(StandardJavaFileManager standard) {
        return new ForwardingJavaFileManager<StandardJavaFileManager>(standard) {
            JavaFileObject physical(JavaFileObject file) {
                return file instanceof Source ? standard.getJavaFileObjects(Path.of(file.toUri())).iterator().next() : file;
            }
            FileObject physical(FileObject file) { return file instanceof JavaFileObject ? physical((JavaFileObject)file) : file; }
            @Override public boolean contains(Location location, FileObject file) throws java.io.IOException {
                return super.contains(location,physical(file));
            }
            @Override public String inferBinaryName(Location location, JavaFileObject file) {
                return super.inferBinaryName(location,physical(file));
            }
            @Override public boolean isSameFile(FileObject left,FileObject right) {
                return super.isSameFile(physical(left),physical(right));
            }
            @Override public Location getLocationForModule(Location location,JavaFileObject file) throws java.io.IOException {
                return super.getLocationForModule(location,physical(file));
            }
        };
    }
    final Map<String,Source> sources=new LinkedHashMap<>();
    static final class Source extends SimpleJavaFileObject {
        final String relative,rawHash,text;final int[] boundaries;
        Source(JsonObject row)throws Exception {
            super(Path.of(row.get("file").getAsString()).toAbsolutePath().normalize().toUri(),Kind.SOURCE);
            relative=row.get("relativePath").getAsString();rawHash=row.get("rawHash").getAsString();
            byte[] raw=Files.readAllBytes(Path.of(toUri()));
            if(!JavacBackend.hash(raw).equals(rawHash))throw new IllegalArgumentException("SOURCE_HASH_MISMATCH: "+relative);
            // Consume the frozen PR-01 decoding decision without invoking its
            // JavaParser lexical preprocessor. Invalid Java escapes belong in
            // javac diagnostics and must not abort other compilation units.
            Charset charset=Charset.forName(row.get("encoding").getAsString());int bom=row.get("bomBytes").getAsInt();
            text=charset.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(java.nio.ByteBuffer.wrap(raw,bom,raw.length-bom)).toString();
            if(!JavacBackend.hash(text.getBytes(StandardCharsets.UTF_16LE)).equals(row.get("decodedHash").getAsString()))throw new IllegalArgumentException("CROSS_RUNTIME_DECODE_MISMATCH: "+relative);
            boundaries=new int[text.length()+1];Arrays.fill(boundaries,-1);boundaries[0]=bom;int cursor=bom;
            for(int i=0;i<text.length();){int cp=text.codePointAt(i);byte[] encoded=new String(Character.toChars(cp)).getBytes(charset);if(!Arrays.equals(encoded,Arrays.copyOfRange(raw,cursor,cursor+encoded.length)))throw new IllegalArgumentException("OFFSET_MAPPING_MISMATCH: "+relative);cursor+=encoded.length;i+=Character.charCount(cp);boundaries[i]=cursor;}
            if(cursor!=raw.length)throw new IllegalArgumentException("OFFSET_MAPPING_MISMATCH: "+relative);
        }
        public CharSequence getCharContent(boolean ignoreEncodingErrors){return text;}
    }
    CompilerSources(JsonArray rows)throws Exception {for(JsonElement row:rows){Source s=new Source(row.getAsJsonObject());sources.put(s.toUri().normalize().toString(),s);}}
    Source find(JavaFileObject file){return file==null?null:sources.get(file.toUri().normalize().toString());}
    Map<String,Object> location(JavaFileObject file,long a,long b) {
        Source s=find(file);if(s==null || a<0 || b<=a || b>s.text.length() || s.boundaries[(int)a]<0 || s.boundaries[(int)b]<0)return null;
        return JavacBackend.obj("file",s.relative,"start",a,"end",b,"sourceHash",s.rawHash,"byteStart",s.boundaries[(int)a],"byteEnd",s.boundaries[(int)b]);
    }
}
