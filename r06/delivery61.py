"""Reviewable R06.1 source, examples, command evidence and fixed-scope costs."""
import argparse,csv,json,shutil,subprocess,zipfile
from pathlib import Path
from r06.context import REPO,load,save,write,hash_bytes
from r06.consumer61 import revision
from r06.evaluation61 import DATA,R06,CASES
from r06.delivery import test_result

def source_package(name='JTCC_R061_source.zip'):
    target=DATA/name
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=REPO).decode().split('\0')
    files={p for p in tracked if p.startswith(('tools/jtcc/prototypes/jtcc/','tools/jtcc/prototypes/java-test-context-v2/'))}
    for folder in ['r06','docs/r061','docs/r06']:
        files.update(p.relative_to(REPO).as_posix() for p in (REPO/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    files.add('R06_DEVELOPMENT_STATE.md')
    readme='# JTCC R06.1 独立静态上下文工具\n\nJava工程/冻结索引及源片段目录 → 当前源码、必要源码、额外静态语义 → 按任务查询的完整材料。无模型、目标语言骨架、C03或Batch依赖。\n\n入口python -m r06；准备完整JDK17和Python依赖，使用generate/query/verify/package。配置、查询、输入输出和支持边界见docs/r061/USAGE.md。\n\nr06/保存消费算法与控制；tools/jtcc/prototypes/保留不改动的静态底座及相对路径；docs/为使用和设计说明；R06_DEVELOPMENT_STATE.md为恢复记录。实验脚本有明确本机数据路径，常规使用CLI和配置。复用底座含历史兼容代码，整体翻译总控和目标工程不在本包。\n'
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('README.md',readme);manifest={}
        for rel in sorted(files):raw=(REPO/rel).read_bytes();z.writestr(rel,raw);manifest[rel]=hash_bytes(raw)
        z.writestr('SOURCE_MANIFEST.json',json.dumps({'files':manifest,'consumerCodeHash':revision(),'gitCheckpoint':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO).decode().strip()},ensure_ascii=False,indent=2))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        for rel,h in manifest.items():assert hash_bytes(z.read(rel))==h
    save(DATA/(name+'.json'),{'archive':str(target),'sha256':hash_bytes(target.read_bytes()),'files':len(manifest)+2,'consumerCodeHash':revision()})
    print(str(target))

def build(destination,version='final'):
    dest=Path(destination).resolve();dest.mkdir(parents=True,exist_ok=True);run=DATA/version
    accepted=[load(run/(case+'.acceptance.json')) for case in CASES]
    if any(r['status']!='PASS' or r['consumerCodeHash']!=revision() for r in accepted):raise ValueError('FINAL_REAL_ACCEPTANCE_REQUIRED')
    cost=load(run/'cost-summary.json');tests=test_result(DATA/'tests-delivery.log');regression=test_result(DATA/'regression.log');smoke=test_result(DATA/'source-smoke.log')
    assert all(t['status']=='PASS' for t in [tests,regression,smoke])
    diag=load(DATA/'jmustache-diagnostics.json');source=load(DATA/'JTCC_R061_source.zip.json')
    stages={'A':'PASS','B':'PASS','C':'PASS_BOUNDED_LEADING_GUARD_AND_CONSTRUCTOR_RULES','D':'PASS','E':'PASS_FIXED_SCOPE'}
    acceptance={'status':'PASS','scope':'R06.1 bounded consumer convergence; not complete Java behavior or recovered jmustache attribution',
        'stages':stages,'materialKnowledgeStatus':{'diff-utils':'PARTIAL_STATIC_EFFECTS','jmustache':'BLOCKED_ORIGINAL_ATTRIBUTION; partial source materials retained','levenshtein':'PARTIAL_STATIC_EFFECTS'},
        'tests':tests,'regression':regression,'sourceArchiveSmoke':smoke,'sourcePackage':source,'projects':accepted,
        'costs':cost,'jmustacheDiagnostics':diag,'codeRevision':revision(),'gitCheckpoint':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO).decode().strip(),
        'modelExperiment':'NOT_RUN_NOT_REQUIRED','businessTestExecution':'NOT_RUN_NOT_REQUIRED','push':'NOT_RUN'}
    save(dest/'05_验收结果.json',acceptance)
    shutil.copyfile(DATA/'JTCC_R061_source.zip',dest/'JTCC_R06.1_源码.zip')
    shutil.copyfile(run/'cost.csv',dest/'07_成本与覆盖对照.csv')
    shutil.copyfile(DATA/'jmustache-diagnostics.json',dest/'jmustache_归因失败诊断.json')
    shutil.copyfile(REPO/'docs/r061/USAGE.md',dest/'03_工具使用说明.md')
    shutil.copyfile(REPO/'R06_DEVELOPMENT_STATE.md',dest/'R06_DEVELOPMENT_STATE.md')
    evidence=dest/'evidence';evidence.mkdir(exist_ok=True)
    for path in DATA.glob('*.log'):shutil.copyfile(path,evidence/path.name)
    for name in ['source-smoke-command.json','JTCC_R061_source.zip.json','jmustache-diagnostics.json']:
        if (DATA/name).is_file():shutil.copyfile(DATA/name,evidence/name)
    shutil.copytree(DATA/'commands',evidence/'commands',dirs_exist_ok=True)
    save(evidence/'frozen-inputs.json',{r['case']:{'index':r['index'],'snapshot':r['snapshot'],'files':r['scope'],'proof':r['proof']} for r in accepted})
    for case,result in zip(CASES,accepted):
        example=dest/'examples'/case;example.mkdir(parents=True,exist_ok=True);out=run/case
        shutil.copyfile(out.with_suffix('.zip'),example/'context.zip');shutil.copyfile(run/(case+'.acceptance.json'),example/'acceptance.json')
        previous=Path('C:/Users/jiangyizhou/Documents/ChatGPT/Java—仓颉测试代码翻译方法探索/deliverables/JTCC_R06_交付成果_20261215/examples')/case
        shutil.copyfile(previous/'source.zip',example/'source.zip');shutil.copyfile(previous/'config.actual.json',example/'config.original-project.json')
        index=load(out/'context-index.json');task=next((t for t in index['fragments'] if index['resources'][t['lookup']['contract']]['testIds']),index['fragments'][0])
        shutil.copyfile(out/task['primary'],example/'primary.sample.md');shutil.copyfile(out/task['analysis'],example/'task.sample.json')
        shutil.copyfile(out/index['skeletonContexts'][0]['primary'],example/'skeleton.sample.md')
        for kind in ['contract','evidence','event','value','origin','business']:
            path=DATA/'commands'/(version+'-'+case+'-'+kind+'-query.stdout.log')
            if path.is_file():shutil.copyfile(path,example/(kind+'.sample.json'))
        save(example/'config.frozen.json',{'index':result['index'],'output':str(DATA/'user-rerun'/case),'files':result['scope']})
        save(example/'scope-and-reading.json',{'snapshot':index['snapshot'],'fragments':index['fragments']})
        write(example/'README.md','# '+case+' 实际R06.1输出\n\ncontext.zip为最终完整公共输出；source.zip保留原源项目；sample来自实际材料和真实CLI查询，不是目标格式手写示例。'+str(result['fragments'])+'个片段、'+str(result['withGaps'])+'个WITH_GAPS，范围与R06一致。\n\n材料生成、独立验证和打包通过不表示所有知识已证明。'+('此冻结索引的javac归因为ATTRIBUTION_FAILED，不能据这些材料宣称helper或断言语义完整；详见根目录诊断。' if case=='jmustache' else '保留静态效果、初始化和框架执行未知，查询不能把未知变为已知。')+'\n')
    records=[]
    changes=subprocess.check_output(['git','-c','core.quotePath=false','diff','--name-status','ed70c4f'],cwd=REPO).decode()
    for line in changes.splitlines():
        parts=line.split('\t',1)
        if len(parts)==2:records.append({'status':parts[0],'path':parts[1]})
    with (dest/'06_源码修改清单.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['status','path']);writer.writeheader();writer.writerows(records)
    table='\n'.join('| '+r['case']+' | '+r['version']+' | '+str(r['firstLayerTokens'])+' | '+str(r['requiredQueryTokens'])+' | '+str(r['cumulativeTokens'])+' |' for r in cost['totals'])
    lines=['# R06.1 开发评估','',
        '支持范围内收敛验收PASS；材料知识状态仍有PARTIAL，jmustache原归因数据为BLOCKED。两者分别报告，不能把生成过程通过写成完整翻译上下文证明。没有重建P0–P4，没有改D0–D7底座或旧R05工作区，没有模型和输入业务测试。','',
        '实际完成：统一缺口及初始化角色；可达契约和细粒度查询；在原保守候选上增加可核验入口guard节选与未调用构造声明延后；四段阅读材料、比较说明去重及骨架类型/角色；验证后原子发布。','',
        '| 项目 | 版本 | 第一层Token | 必须补查Token | 累计Token |','|---|---|---:|---:|---:|',table,'',
        '使用同一冻结索引、文件、片段集合、无source-links proof和固定cl100k_base。逐片段检查当前源码、候选成员集合、规范D2–D5完整事实一致；没有删除测试或改预算来达标。新旧第一层说明口径变化，单项分词和全文分词不完全可加。模拟场景固定为每片段再取一次完整当前测试文件，不跨任务缓存；完整API响应成本也单列。','',
        'R05参考值为DiffTest4838、jmustache48210、Levenshtein33586，保留此前覆盖差异说明。若新材料仍高于R05，额外成本主要来自旧默认未直接提供的支撑实现、字段/初始化及更明确未知，不把必要信息为达数字目标删掉。','',
        '针对性与兼容测试'+str(tests['tests'])+'项通过（含旧29项），相关原回归'+str(regression['tests'])+'项通过；与旧330基线有重叠，不叠加。独立源码包解压测试'+str(smoke['tests'])+'项通过。所有真实命令、失败日志及最终哈希均交付。','',
        'Levenshtein保留完整当前测试和必要构造/初始化/分派，对已证明入口即抛异常的两个方法展示原文节选；普通返回值测试仍保留完整算法。没有按项目名、方法名、正则或深度截断伪造节选。','',
        'jmustache底层summary确认ATTRIBUTION_FAILED，异常栈进入JavacFileManager.asPath、Modules.checkSourceLocation；当前后端将自定义SimpleJavaFileObject交给标准文件管理器进行模块源检查。3,872个合并绑定为NO_ELEMENT；零diagnostic不等于归因成功。固定索引内不能恢复已缺失绑定，本轮诊断后保留缺口，不猜helper。修复后必须建立新索引，不能混入本轮成本对照。','',
        '独立验证另行遍历候选、闭合规范事实、重建D2–D5父事实并复核入口规则；共享低层语法、字面量和调用上下文适配器，辅以人工黄金及重哈希负例。不是形式证明或完整Java解释器。源码缓存重放只跳过重复生产，发布前仍重新构建父事实；日志明确标注入口。']
    write(dest/'01_开发评估报告.md','\n'.join(lines)+'\n')
    write(dest/'02_开发日志.md','# R06.1 实际开发日志\n\n从ed70c4f继续codex/jtcc-r06，读取恢复记录、复核、路线和冻结输出。A归一化5项先过，B查询13项通过，再接入C/D。新消费集成逐步12→15项，加位置/嵌套/作用域/字节完整性等负例，最终结果见验收JSON。\n\n实际失败及修复：Empty整文件无placeholder；JSON元组/数组的证明身份；未知位置合成AST保守回退；骨架不应要求被正文包含的匿名类声明；入口guard之后的参数交换不影响入口证明；加强gap分类、查询路由/作用域、D1补充及完整原始源码的验证。所有中间失败保留，未修改旧测试期望。\n\n三项目先走正常generate完整链，再在新版本目录使用规范事实重放以减少重复生成；每次最终发布都重新构建父事实核对，另跑verify/query/package。candidate/frozen/release旧中间目录只供诊断，final为此次交付。没有手改hash复用旧消费者产物。\n\njmustache在原compiler/evidence.jsonl末尾summary定位归因异常；将异常与0条diagnostic分开，不再仅从聚合标签猜根因。后端源文件未修改、固定索引未重建。\n\n测试、命令、时长与真假状态以evidence原日志和05验收JSON为准，模型/业务测试未执行。\n')
    write(dest/'04_架构与源码索引.md','# R06.1 源码职责\n\n| 文件 | 职责 |\n|---|---|\n| r06/context.py | 既有Project/catalog/候选闭包、D2–D5组合；新CLI分派、原子发布与旧格式兼容 |\n| r06/gaps.py | 统一缺口、发现/unsupported、初始化角色 |\n| r06/lookup.py | 规范事实闭包、资源指针、作用域/快照/大小检查 |\n| r06/selection.py | 精确源身份、参数字面量传播、可证明入口节选、构造声明选择 |\n| r06/render61.py | 四段第一层、有限自然语言投影、骨架声明 |\n| r06/verify61.py | 独立候选/事实遍历及证明规则核验；原文、gap、路由和任务范围检查 |\n| r06/export61.py | 规范事实重放，重新验证后发布，非信任缓存 |\n| r06/diagnostics61.py | 只读编译摘要及绑定诊断，不恢复绑定 |\n| r06/evaluation61.py、cost61.py、delivery61.py | 实验、成本、打包交付；不是模型运行流程 |\n\nD0–D7、orchestrator、旧configs及R05工作树保持原样。公共包为primary＋lookup，索引/manifest为机器控制，不是第三种Agent阅读材料。lookup/source原文保存一次，task仅保存引用/选择证明，规范事实单份保存、按资源指针查询。\n')
    write(dest/'08_已知边界与后续路线.md','# 支持边界与后续路线\n\nPASS：本轮支持的缺口一致性、独立查询、简单入口guard及构造选择、四段呈现、固定范围复核和交付。\n\nPARTIAL：对普通返回值/复杂分支没有安全节选证明时仍提供全文；一般业务解释、跨过程堆状态和完整fixture效果未实现，按本轮约定不作为完成门槛。详细契约可能较大，显式提高查询上限取全文，不静默截断。\n\nBLOCKED：jmustache原javac模块源归因失败，不能恢复冻结索引里不存在的可信helper/断言绑定。下一轮单独修复文件对象/模块源适配并建立新索引，保留此次基线对照。\n\nNOT_RUN：真实模型翻译、输入业务测试、push；均非此次收敛硬门槛。\n\n下一步依次：修复受控编译归因并重新评估jmustache；扩大有证据的入口/条件分派规则；按相同任务进行查询成本与人工相关性复核；最后开展真实双Agent效果实验。不能把当前有界规则扩称为任意路径分析。\n')
    write(dest/'README.md','# JTCC R06.1 交付\n\n先看01开发评估和05验收结果；源码ZIP为独立工具，examples为三个真实项目的context/source及查询样例，evidence保留命令、测试、失败和哈希。07为逐片段成本与覆盖；03为配置、查询和边界。支持范围内收敛PASS，jmustache原归因数据BLOCKED、材料知识仍保留未知。工具到静态材料/查询/验证/ZIP结束。\n')
    save(dest/'DELIVERY_MANIFEST.json',{'artifacts':{p.relative_to(dest).as_posix():hash_bytes(p.read_bytes()) for p in dest.rglob('*') if p.is_file() and p.name!='DELIVERY_MANIFEST.json'}})
    print(json.dumps({'status':'PASS_BOUNDED_CONVERGENCE','delivery':str(dest)},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',action='store_true');p.add_argument('--source-name',default='JTCC_R061_source.zip');p.add_argument('--destination');p.add_argument('--version',default='final');a=p.parse_args()
    if a.source:source_package(a.source_name)
    if a.destination:build(a.destination,a.version)
