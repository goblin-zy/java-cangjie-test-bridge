"""Project scanning and explicit build-model resolution in a disposable copy."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from build_trust import ordered_unique,verify_artifacts


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pom_model(path):
    root = ET.parse(path).getroot()
    def value(name, default=''):
        return root.findtext('{*}'+name, default=default)
    props = {e.tag.rsplit('}',1)[-1]:e.text or '' for e in root.findall('{*}properties/*')}
    deps=[]
    for d in root.findall('{*}dependencies/{*}dependency'):
        dependency={k:d.findtext('{*}'+k, default='compile' if k=='scope' else '') for k in ['groupId','artifactId','version','scope','optional']}
        dependency['exclusions']=[e.findtext('{*}groupId',default='')+':'+e.findtext('{*}artifactId',default='') for e in d.findall('{*}exclusions/{*}exclusion')]
        deps.append(dependency)
    compiler=next((p for p in root.findall('{*}build/{*}plugins/{*}plugin') if p.findtext('{*}artifactId')=='maven-compiler-plugin'),None)
    def compiler_value(key):return compiler.findtext('{*}configuration/{*}'+key) if compiler is not None else None
    release = compiler_value('release') or props.get('maven.compiler.release') or compiler_value('source') or props.get('maven.compiler.source','17')
    try: release = int(release.replace('1.', ''))
    except ValueError: release = None
    return {'artifact':value('artifactId'), 'group':value('groupId',root.findtext('{*}parent/{*}groupId',default='')),
            'modules':[m.text for m in root.findall('{*}modules/{*}module')], 'dependencies':deps, 'release':release,
            'properties':props, 'sourceEncoding':compiler_value('encoding') or props.get('project.build.sourceEncoding'),
            'sourceDirectory':value('build/{*}sourceDirectory','src/main/java'),
            'testSourceDirectory':value('build/{*}testSourceDirectory','src/test/java')}


def scan(project, classpath=(), release=None, mode='STATIC_ONLY', evidence=None):
    root=Path(project).resolve()
    poms=sorted(root.rglob('pom.xml'))
    poms=[p for p in poms if not any(x in {'target','build','.git'} for x in p.relative_to(root).parts)]
    models={p.parent.relative_to(root).as_posix():pom_model(p) for p in poms}
    if not models: models={'.':{'artifact':'root','group':'','modules':[],'dependencies':[],'release':17,'sourceDirectory':'src/main/java','testSourceDirectory':'src/test/java'}}
    if evidence:
        for module,record in evidence.items():
            if record.get('effectivePom'):
                effective=pom_model(record['effectivePom'])
                # Maven writes absolute source directories of the isolated copy.
                for key,default in [('sourceDirectory','src/main/java'),('testSourceDirectory','src/test/java')]:
                    path=Path(effective[key])
                    if path.is_absolute():
                        try:effective[key]=path.relative_to(Path(record['isolatedModule'])).as_posix()
                        except ValueError:effective[key]=default;record['incomplete']=True
                if effective['artifact']:models[module]=effective
    coordinates={m['group']+':'+m['artifact']:key for key,m in models.items()}
    diagnostics=[]; envs=[]
    for module,m in sorted(models.items()):
        directory=root/module
        visible=[]; unknown=[]
        for d in m['dependencies']:
            coordinate=d['groupId']+':'+d['artifactId']
            if coordinate in coordinates:
                visible.append((coordinates[coordinate],d['scope']))
            else:
                unknown.append(coordinate)
        if any('${' in str(x) for x in [m['group'],m['release'],m['sourceDirectory'],m['testSourceDirectory']]):
            diagnostics.append({'kind':'UNRESOLVED_BUILD_PROPERTY','file':module,'severity':'ERROR'})
        for source_set,source_dir in [('main',m['sourceDirectory']),('test',m['testSourceDirectory'])]:
            source=(directory/source_dir).resolve()
            if not source.is_relative_to(root):
                diagnostics.append({'kind':'SOURCE_ROOT_OUTSIDE_PROJECT','file':module,'severity':'ERROR'}); continue
            files=sorted(p.relative_to(root).as_posix() for p in source.rglob('*.java')) if source.exists() else []
            if not files: continue
            roots=[source.relative_to(root).as_posix()]
            if source_set=='test' and (directory/m['sourceDirectory']).exists(): roots.append((directory/m['sourceDirectory']).relative_to(root).as_posix())
            seen=set();visited=set();pending=[(module,frozenset())]
            while pending:
                current, exclusions=pending.pop()
                if (current,exclusions) in visited:continue
                visited.add((current,exclusions))
                seen.add(current)
                for dep in models[current]['dependencies']:
                    coordinate=dep['groupId']+':'+dep['artifactId'];target=coordinates.get(coordinate)
                    allowed={'compile','provided','system','runtime','test'} if source_set=='test' and current==module else {'compile','provided','system'} if current==module else {'compile','runtime'} if source_set=='test' else {'compile'}
                    excluded=coordinate in exclusions or '*:*' in exclusions or dep['groupId']+':*' in exclusions or '*:'+dep['artifactId'] in exclusions
                    if target is None or dep['scope'] not in allowed or excluded or current!=module and dep['optional']=='true':continue
                    if target!=module:
                        dep_root=root/target/models[target]['sourceDirectory']
                        if dep_root.exists(): roots.append(dep_root.relative_to(root).as_posix())
                    pending.append((target,exclusions|frozenset(dep['exclusions'])))
            selected_release=release or m['release']
            if selected_release is None:
                diagnostics.append({'kind':'JAVA_RELEASE_UNKNOWN','file':module,'severity':'ERROR'});selected_release=17
            cp=[str(Path(p).resolve()) for p in classpath]
            if evidence:
                cp += evidence.get(module,{}).get(source_set+'_classpath',[])
            cp=ordered_unique(cp);verification=verify_artifacts(cp)
            record=(evidence or {}).get(module,{})
            applicable={'compile','provided','system','runtime','test'} if source_set=='test' else {'compile','provided','system'}
            missing=[d['groupId']+':'+d['artifactId'] for d in m['dependencies'] if d['groupId']+':'+d['artifactId'] in unknown and d['scope'] in applicable]
            configuration_known=m['release'] is not None and not any('${' in str(m.get(k,'')) for k in ['sourceDirectory','testSourceDirectory','sourceEncoding'])
            resolved=bool(record.get('effectivePom')) and not record.get('incomplete') and configuration_known and verification['status']=='VERIFIED' and not (missing and not cp)
            env={'moduleId':module,'sourceSet':source_set,'sourceRoots':ordered_unique(roots),'files':files,'classpath':cp,
                 'visibleModules':sorted(seen-{module}), 'javaRelease':selected_release,'javaSource':selected_release,'javaTarget':selected_release,
                 'sourceEncoding':m.get('sourceEncoding'),'sourceEncodingProvenance':'EFFECTIVE_MODEL' if record.get('effectivePom') else 'LITERAL_POM' if m.get('sourceEncoding') else 'POLICY_DEFAULT',
                 'activeProfiles':record.get('activeProfiles',[]),'artifactVerification':verification,
                 'platformApiStatus':'UNVALIDATED','completeness':'MODEL_RESOLVED' if resolved else 'BUILD_MODEL_PARTIAL' if record.get('effectivePom') else 'STATIC_PARTIAL',
                 'missingDependencies':[] if resolved else missing,'buildMode':mode}
            for issue in verification['issues']:diagnostics.append({**issue,'file':module,'sourceSet':source_set,'severity':'ERROR'})
            env['buildConfigurationHash']=hashlib.sha256(json.dumps(env,sort_keys=True).encode()).hexdigest()
            env['environmentId']='E'+env['buildConfigurationHash'][:24]
            envs.append(env)
        if mode=='STATIC_ONLY' and (directory/'pom.xml').exists():diagnostics.append({'kind':'STATIC_BUILD_MODEL','file':module,'severity':'WARNING','reason':'Literal POM only; profiles, inherited properties, generated sources and resolved dependencies are not assumed complete.'})
    return {'schemaVersion':'0.3','mode':mode,'project':str(root),'environments':envs,'diagnostics':diagnostics,
            'buildModelLimitations':['generated source phases and annotation processors are not executed','module-path/JPMS is not modeled','non-literal inherited/profile data requires successful BUILD_MODEL','Gradle model resolution is not implemented']}


def resolve(project, output, mvn, offline=True, profiles=()):
    """Explicit BUILD_MODEL only. Does not run lifecycle phases or processors."""
    root=Path(project).resolve(); output=Path(output).resolve();mvn=Path(mvn).resolve()
    # Maven loads these before any goal, including effective-pom. Do not execute
    # arbitrary project extensions/config while claiming model-only resolution.
    if any((root/'.mvn'/name).exists() for name in ['extensions.xml','maven.config','jvm.config']):
        raise ValueError('MAVEN_PROJECT_BOOTSTRAP_REQUIRES_REVIEW')
    for pom in root.rglob('pom.xml'):
        model=ET.parse(pom).getroot()
        if model.findall('.//{*}build/{*}extensions/{*}extension') or any(p.findtext('{*}extensions','false').strip().lower()=='true' for p in model.findall('.//{*}build/{*}plugins/{*}plugin')):
            raise ValueError('MAVEN_BUILD_EXTENSION_REQUIRES_REVIEW: '+str(pom))
    copy=output/'project-copy'
    shutil.copytree(root,copy,ignore=shutil.ignore_patterns('target','build','.git','.gradle'))
    results={}; log=[]
    for pom in sorted(copy.rglob('pom.xml')):
        module=pom.parent.relative_to(copy).as_posix()
        folder=output/('model-'+hashlib.sha256(module.encode()).hexdigest()[:12]);folder.mkdir(parents=True)
        commands=[['org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom','-Doutput='+str(folder/'effective-pom.xml')],['org.apache.maven.plugins:maven-help-plugin:3.5.1:active-profiles']]
        commands += [['org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath','-DincludeScope='+scope,'-Dmdep.outputFile='+str(folder/(scope+'-classpath.txt'))] for scope in ['compile','test']]
        record={'isolatedModule':str(pom.parent),'activeProfiles':list(profiles)}
        for i,args in enumerate(commands):
            command=[str(mvn),'-B',*(['-o'] if offline else []),*(['-P'+','.join(profiles)] if profiles else []),'-f',str(pom),*args]
            try:process=subprocess.run(command,cwd=copy,capture_output=True,timeout=120)
            except subprocess.TimeoutExpired as exc:
                process=subprocess.CompletedProcess(command,124,exc.stdout or b'',exc.stderr or b'');record['incomplete']=True
            (folder/(str(i)+'.stdout.log')).write_bytes(process.stdout);(folder/(str(i)+'.stderr.log')).write_bytes(process.stderr)
            log.append({'module':module,'command':command,'offline':offline,'exitCode':process.returncode})
            if process.returncode:record['incomplete']=True
        if (folder/'effective-pom.xml').exists():
            record['effectivePom']=str(folder/'effective-pom.xml')
        profile_log=(folder/'1.stdout.log').read_text(encoding='utf-8',errors='replace')
        record['activeProfiles']=ordered_unique(list(profiles)+[line.strip().split(' (source:',1)[0][2:] for line in profile_log.splitlines() if line.strip().startswith('- ') and '(source:' in line])
        for source_set,scope in [('main','compile'),('test','test')]:
            p=folder/(scope+'-classpath.txt')
            record[source_set+'_classpath']=p.read_text(encoding='utf-8').strip().split(os.pathsep) if p.exists() and p.stat().st_size else []
        results[module]=record
    return results,log
