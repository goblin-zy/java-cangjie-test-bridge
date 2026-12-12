"""Reproduce PR-01 against real Commons Text sources, without project execution."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import jtcc as core
import jtcc_v03 as native
from semantic_index import SemanticIndex
from build_trust import compare_references

JAVAC_PROBE=r'''import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import java.nio.charset.*;
import java.util.*;
public class ParseProbe {
 public static void main(String[] args)throws Exception {
  JavaCompiler compiler=ToolProvider.getSystemJavaCompiler();
  DiagnosticCollector<JavaFileObject> diagnostics=new DiagnosticCollector<>();
  try(StandardJavaFileManager files=compiler.getStandardFileManager(diagnostics,Locale.ROOT,Charset.forName(args[1]))) {
   JavacTask task=(JavacTask)compiler.getTask(null,files,diagnostics,List.of("-proc:none","--release","8"),null,files.getJavaFileObjects(args[0]));
   int[] counts=new int[4];List<String> names=new ArrayList<>();
   for(CompilationUnitTree unit:task.parse())new TreeScanner<Void,Void>() {
    public Void visitClass(ClassTree n,Void p){counts[0]++;names.add("type:"+n.getSimpleName());return super.visitClass(n,p);}
    public Void visitMethod(MethodTree n,Void p){counts[1]++;names.add("method:"+n.getName());return super.visitMethod(n,p);}
    public Void visitVariable(VariableTree n,Void p){if(getCurrentClassField(n)){counts[2]++;names.add("field:"+n.getName());}return super.visitVariable(n,p);}
    boolean getCurrentClassField(VariableTree n){return n.getModifiers().getFlags().contains(javax.lang.model.element.Modifier.STATIC);}
    public Void visitBlock(BlockTree n,Void p){if(n.isStatic())counts[3]++;return super.visitBlock(n,p);}
   }.scan(unit,null);
   System.out.println("{\"types\":"+counts[0]+",\"methods\":"+counts[1]+",\"staticFields\":"+counts[2]+",\"staticInitializers\":"+counts[3]+",\"errors\":"+diagnostics.getDiagnostics().stream().filter(d->d.getKind()==Diagnostic.Kind.ERROR).count()+"}");
  }
 }
}'''


def summarize(path):
    index=SemanticIndex(path)
    try:
        entity=index.db.execute("SELECT * FROM files WHERE path LIKE '%/EntityArrays.java'").fetchone()
        declarations=dict(index.db.execute('SELECT kind,count(*) FROM symbols WHERE file_id=? GROUP BY kind',(entity['id'],)))
        return {'analysis':core.read(path/'analysis-report.json'),'filesByStatus':dict(index.db.execute('SELECT status,count(*) FROM files GROUP BY status')),
                'resolution':dict(index.db.execute('SELECT resolution,count(*) FROM refs GROUP BY resolution')),
                'evidence':dict(index.db.execute('SELECT evidence,count(*) FROM refs GROUP BY evidence')),
                'positionUntrustedFiles':[r[0] for r in index.db.execute("SELECT path FROM files WHERE json_extract(payload,'$.positionTrusted')=0")],
                'entityArrays':{'rawHash':entity['source_hash'],'status':entity['status'],'metadata':json.loads(entity['payload']),'declarations':declarations}}
    finally:index.close()


def run(project,output,maven,online=False):
    project=Path(project).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError('OUTPUT_EXISTS')
    output.mkdir(parents=True);selector=['**/similarity/LevenshteinDistanceTest.java']
    results={}
    for label,ablate in [('without-dependencies',True),('with-dependencies',False)]:
        print('Analyzing '+label,flush=True)
        path=output/label
        native.analyze(project,path,mode='BUILD_MODEL',mvn=maven,model_offline=not online,selectors=selector,ablate_dependencies=ablate)
        results[label]=summarize(path)
    pair=compare_references(output/'without-dependencies',output/'with-dependencies')
    core.write(output/'reference-pair.json',pair)
    transitions=Counter((r['before'][0]['evidence'],r['after'][0]['evidence']) for r in pair['rows'] if len(r['before'])==len(r['after'])==1)
    results['pairedSummary']={k:v for k,v in pair.items() if k!='rows'}
    results['pairedSummary']['evidenceTransitions']={a+' -> '+b:n for (a,b),n in sorted(transitions.items())}
    print('Generating fixed selected test file',flush=True)
    results['generation']=native.generate(output/'with-dependencies')
    results['scope']=core.read(output/'with-dependencies/scope.lock.json')
    relative=next(p for p in results['scope']['analysisFiles'] if p.endswith('/EntityArrays.java'))
    # Independent JDK parser: parse only, no binding claim, processors or project phases.
    probe=output/'independent-parser';probe.mkdir();(probe/'ParseProbe.java').write_text(JAVAC_PROBE,encoding='utf-8')
    compile=subprocess.run(['javac','-encoding','UTF-8','-d',str(probe),str(probe/'ParseProbe.java')],capture_output=True,check=True)
    process=subprocess.run(['java','-cp',str(probe),'ParseProbe',str(project/relative),'ISO-8859-1'],capture_output=True,check=True)
    (probe/'stdout.log').write_bytes(process.stdout);(probe/'stderr.log').write_bytes(process.stderr)
    results['independentEntityArrays']=json.loads(process.stdout)
    # Exact original bytes, deliberately incorrect file encoding override.
    wrong_project=output/'wrong-encoding-project';source=wrong_project/relative;source.parent.mkdir(parents=True);shutil.copyfile(project/relative,source)
    shutil.copyfile(project/'pom.xml',wrong_project/'pom.xml')
    native.analyze(wrong_project,output/'wrong-encoding',encoding_overrides={relative:'UTF-8'})
    index=SemanticIndex(output/'wrong-encoding')
    try:results['wrongEncodingDiagnostics']=[json.loads(r[0]) for r in index.db.execute('SELECT payload FROM diagnostics')]
    finally:index.close()
    original_hash=hashlib.sha256((project/relative).read_bytes()).hexdigest()
    results['sourceUnchanged']=original_hash==results['with-dependencies']['entityArrays']['rawHash']
    results['entityArraysIndependentCountsEqual']=results['with-dependencies']['entityArrays']['declarations']=={
        'type':results['independentEntityArrays']['types'],'field':results['independentEntityArrays']['staticFields'],
        'method':results['independentEntityArrays']['methods'],'initializer':results['independentEntityArrays']['staticInitializers']}
    core.write(output/'acceptance.json',results)
    assert pair['dependencyOnlyPair'], 'Non-dependency configuration changed'
    assert pair['counts'].get('ADDED',0)+pair['counts'].get('REMOVED',0)+pair['counts'].get('AMBIGUOUS',0)==0, 'Unpaired source references'
    assert results['sourceUnchanged'] and results['entityArraysIndependentCountsEqual']
    assert results['independentEntityArrays']['errors']==0
    assert any(d['kind']=='DECODE_FAILED' and d['byteOffset']==4694 for d in results['wrongEncodingDiagnostics'])
    assert results['generation']['files']==1 and results['generation']['roundtrip']=='PASS'
    assert all(e['completeness']=='MODEL_RESOLVED' for e in core.read(output/'with-dependencies/environments.json'))
    print(json.dumps({'status':'PASS','pairedSummary':results['pairedSummary'],'generation':results['generation'],'independentEntityArrays':results['independentEntityArrays']},ensure_ascii=True,indent=2),flush=True)
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',required=True);p.add_argument('--output',required=True);p.add_argument('--maven',required=True);p.add_argument('--online-model',action='store_true');args=p.parse_args()
    run(args.project,args.output,args.maven,args.online_model)
