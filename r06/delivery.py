"""Build review artifacts from recorded results, without running input project tests."""
import argparse,ast,csv,json,os,re,shutil,subprocess,zipfile
from collections import Counter
from pathlib import Path
from r06.context import REPO,load,save,write,hash_bytes
from r06.evaluation import DATA,INPUT,CASES

def source_package():
    archive=DATA/'JTCC_R06_source.zip'
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=REPO).decode('utf-8').split('\0')
    selected={p for p in tracked if p.startswith(('tools/jtcc/prototypes/jtcc/','tools/jtcc/prototypes/java-test-context-v2/'))}
    for folder in ['r06','docs/r06']:
        selected.update(p.relative_to(REPO).as_posix() for p in (REPO/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    selected.add('R06_DEVELOPMENT_STATE.md')
    readme='# JTCC R06 独立静态上下文工具\n\n输入Java项目源码及环境，生成片段源码、必要源码上下文与语义补充，以及可查询的完整源码和静态分析。\n\n入口：python -m r06 --help。先按docs/r06/01_控制流程与命令行.md准备完整JDK17和Python依赖；用generate生成，query查询，verify重核，package打包。\n\nr06/为新增控制、选择和消费逻辑，tools/jtcc/prototypes/保留只读复用底座，docs/r06/为控制、算法、配置三份说明。R06_DEVELOPMENT_STATE.md为恢复记录。兼容底座含旧实现，本包没有orchestrator、提示词、目标语言工程、C03或slot配置。\n\n支持范围以验收报告为准；WITH_GAPS不表示第一层自足；没有调用模型或执行输入业务测试。r06/evaluation.py等为本机实验复现脚本，常规用户使用CLI和JSON配置。\n'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('README.md',readme)
        hashes={}
        for rel in sorted(selected):
            raw=(REPO/rel).read_bytes();z.writestr(rel,raw);hashes[rel]=hash_bytes(raw)
        z.writestr('SOURCE_MANIFEST.json',json.dumps({'files':hashes,'readmeSha256':hash_bytes(readme.encode())},ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for rel,h in hashes.items():assert hash_bytes(z.read(rel))==h
    save(DATA/'source-package.json',{'status':'PASS_INTEGRITY','archive':str(archive),'files':len(selected)+2,'sha256':hash_bytes(archive.read_bytes()),'coreConsumerHash':hash_bytes((REPO/'r06/context.py').read_bytes())})
    print(str(archive))

def test_result(path):
    raw=Path(path).read_bytes().decode('utf-8-sig',errors='replace');m=re.search(r'Ran (\d+) tests in ([\d.]+)s',raw)
    return {'status':'PASS' if m and re.search(r'^OK\s*$',raw,re.M) else 'FAIL_OR_UNPARSED','tests':int(m[1]) if m else None,'seconds':float(m[2]) if m else None,'log':str(path)}

def build(destination):
    dest=Path(destination).resolve();dest.mkdir(parents=True,exist_ok=True)
    release=DATA/'release-frozen';results=[load(release/f'{case}.acceptance.json') for case in CASES]
    assert all(r['status']=='PASS' and r['codeSha256']==hash_bytes((REPO/'r06/context.py').read_bytes()) for r in results)
    cost=load(DATA/'material-cost-summary.json')
    tests={'r06':test_result(DATA/'r06-tests-frozen.log'),'regression':test_result(DATA/'regression-final.log'),'sourceArchiveSmoke':test_result(DATA/'source-smoke.log')}
    assert all(t['status']=='PASS' for t in tests.values())
    baseline={'native':test_result(DATA/'baseline-native.stderr.log'),'backend':test_result(DATA/'baseline-backend.stderr.log')}
    changes=subprocess.check_output(['git','-c','core.quotePath=false','diff','--name-status','e2b14c9'],cwd=REPO).decode('utf-8')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO).decode().strip()
    acceptance={'status':'PARTIAL','reason':'Supported static pipeline passes; advanced effects, complete Java semantic support and material-cost optimization remain partial.',
        'date':'2026-12-15','branch':'codex/jtcc-r06','checkpoint':head,'workspace':str(REPO),'baseline':baseline,'tests':tests,'realProjects':results,
        'stages':{'P0':'PASS','P1_NATIVE':'PASS','P1_EXTERNAL_MATCHED_BOUNDARIES':'PASS','P1_ARBITRARY_EXTERNAL_SPLITS':'UNSUPPORTED','P2A_BOUNDED_SOURCE_CLOSURE':'PASS','P2B_DECLARATION_CONTEXT':'PASS','P2B_RUNTIME_FIXTURE_EFFECTS':'PARTIAL','P2C_RESOURCES':'PARTIAL','P3_TWO_LAYER_QUERY_VERIFY':'PASS_BOUNDED_SCOPE','P4_STANDALONE':'PASS'},
        'translationAccuracy':'NOT_RUN','modelActualTokens':'NOT_RUN','businessTestExecution':'NOT_RUN','githubPush':'NOT_RUN','materialCosts':cost,'sourcePackage':load(DATA/'source-package.json')}
    save(dest/'05_验收结果.json',acceptance)
    shutil.copyfile(DATA/'material-cost.csv',dest/'07_性能与材料成本对照.csv')
    shutil.copyfile(DATA/'JTCC_R06_source.zip',dest/'JTCC_R06_源码.zip')
    for group in ['baseline','unit-tests','regression','real-projects','negative-tests']:(dest/'evidence'/group).mkdir(parents=True,exist_ok=True)
    for p in DATA.glob('baseline*'):
        if p.is_file():shutil.copyfile(p,dest/'evidence/baseline'/p.name)
    for p in DATA.glob('r06-tests*.log'):shutil.copyfile(p,dest/'evidence/unit-tests'/p.name)
    for name in ['regression-r02.log','regression-final.log','source-smoke.log','source-package.json','material-cost-summary.json']:
        shutil.copyfile(DATA/name,dest/'evidence/regression'/name)
    for name in ['initializer-negative.log','r06-tests-acceptance.log','r06-tests-acceptance2.log']:
        if (DATA/name).is_file():shutil.copyfile(DATA/name,dest/'evidence/negative-tests'/name)
    shutil.copyfile(DATA/'real/levenshtein-generate.stdout.log',dest/'evidence/negative-tests/levenshtein-initial-encoding-blocked.log')
    for case,result in zip(CASES,results):
        example=dest/'examples'/case;example.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(release/(case+'.zip'),example/'context.zip')
        for suffix in ['acceptance.json','catalog.json','query.json']:shutil.copyfile(release/f'{case}.{suffix}',example/suffix)
        source=Path(result['input']['source'])
        with zipfile.ZipFile(example/'source.zip','w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(source.rglob('*')):
                if p.is_file() and not set(p.relative_to(source).parts)&{'.git','target','.idea','build','out'}:z.write(p,'java/'+p.relative_to(source).as_posix())
        config={'project':str(source),'output':str(DATA/'user-rerun'/case),'files':result['input']['files'],'environment':{'javaHome':'C:/Program Files/Java/jdk-17'},'analysis':{'mode':'STATIC_ONLY','release':result['input']['release'],'source_encoding':result['input']['source_encoding'],'classpath':[r['path'] for r in result['input']['dependencies']]}}
        save(example/'config.actual.json',config)
        if case=='levenshtein':shutil.copyfile(result['adapter']['input'],example/'external-members.input.json')
        context=load(release/case/'context-index.json');sample=next((t for t in context['fragments'] if load(release/case/t['analysis'])['semantics']['tests']),context['fragments'][0])
        shutil.copyfile(release/case/sample['primary'],example/'primary.sample.md')
        shutil.copyfile(release/case/sample['analysis'],example/'analysis.sample.json')
        shutil.copyfile(release/case/context['skeletonContexts'][0]['primary'],example/'skeleton.sample.md')
        gaps=Counter(g['code'] for t in context['fragments'] for g in load(release/case/t['analysis'])['gaps'])
        write(example/'README.md',f'# {case} 实际静态输出\n\n{len(context["fragments"])}个源片段，{result["withGaps"]}个WITH_GAPS。完整双层材料在context.zip，完整源项目在source.zip；三个sample为真实输出复制。catalog保留片段身份，query为实际查询响应。\n\nAgent评估：有界静态覆盖通过，仍有{dict(gaps)}；未解析引用不能通过名字猜测补齐，不能据此宣称翻译上下文完备。source-only材料的实际翻译收益待实验。\n\nconfig.actual.json记录本机复现路径，迁移机器需修改路径及固定依赖。通过独立verify需要acceptance.json记录的冻结index，本ZIP不包含大型证明数据库。\n')
        for folder in [INPUT/'real',DATA/'real']:
            for p in folder.glob(case+'*'):
                if p.is_file():shutil.copyfile(p,dest/'evidence/real-projects'/(folder.parent.name+'-'+p.name))
    save(dest/'evidence/real-projects/frozen-indexes.json',{r['case']:{'index':r['index'],'snapshot':r['sourceSnapshotId'],'consumerHash':r['codeSha256']} for r in results})
    for name in ['release-frozen.log','legacy-comparison.log']:shutil.copyfile(DATA/name,dest/'evidence/real-projects'/name)
    changed=[]
    for line in changes.splitlines():
        fields=line.split('\t',1)
        if len(fields)==2:changed.append({'change':fields[0],'path':fields[1],'role':'New R06 implementation, tests, docs or recovery state; existing core unchanged'})
    with (dest/'06_源码修改清单.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['change','path','role']);w.writeheader();w.writerows(changed)
    table='\n'.join(f'| {r["case"]} | {r["fragmentCount"]} | {r["withGaps"]} | {r["generateSeconds"]} | {r["verifySeconds"]} |' for r in results)
    costs='\n'.join(f'| {r["case"]} | {r["version"]} | {r["default_tokens"]} | {r["required_query_tokens"]} | {r["default_plus_required_tokens"]} |' for r in cost['totals'])
    write(dest/'01_开发评估报告.md',f'''# JTCC R06 开发评估（2026-12-15）

总体状态：PARTIAL。原型已能独立接入Java源码、原生/匹配边界的外部片段，生成必要源码及双层查询材料；静态闭环通过。运行时效果、完整框架覆盖、任意外部切分以及可靠的上下文降成本尚未完成。没有调用模型，没有执行输入业务测试，没有push。

实际执行：基线330项原生测试、40项后端测试；最终新增29项通过；相关原有回归56项通过；从独立源码包解压后的29项测试通过。这些是不同轮次，56与330有重叠，不能相加宣称独立测试总数。源码包不包含整体翻译总控，仍能完成新测试中的真实Java分析。

| 项目 | 片段 | WITH_GAPS | 生成秒（复用冻结索引） | 独立验证秒 |
|---|---:|---:|---:|---:|
{table}

原始Java源码到冻结索引的完整实跑命令和计时另见evidence/real-projects；上表为新消费层固定代码重导出。Levenshtein额外使用真实旧members.json适配，10个成员身份一致，无目标骨架/slot依赖。

| 项目 | 版本 | 默认Token合计 | 必须补查Token | 累计Token |
|---|---|---:|---:|---:|
{costs}

统计使用相同冻结index、选中文件、片段范围、无source-links proof、固定cl100k_base。每个片段独立阅读，不跨任务缓存。R06增加helper和业务方法源码，双方信息量不同，不能把差异全归因于压缩算法；若R06更大，应视为当前过近似选择代价。完整逐片段CSV含原始字节、当前源码、支撑源码、语义、默认及补查成本、查询计时与缺口。R05未单列的支撑源码字节不臆测为0。生成时间是项目级，CSV重复引用该值，不可按片段求和。

源码复核结论：D0–D7底座及orchestrator/configs未改；新增r06模块组合已有规范事实，不解析旧Markdown。验证另行遍历源引用并重建父契约，保留未知；部分身份解析和初始化规则共享，人工黄金依赖及重哈希负例用于弥补，并非完全独立形式证明。

失败与修复：UTF-8解码Commons源注释失败后明确使用原有ISO-8859-1，不改源。独立负例揭露未读字段初始化可能有副作用，已补保守选择与回归。直接Jupiter assertThrows没有被旧解释器识别，未把它伪装为支持；异常语义验收采用真实已支持的AssertJ链。中间材料遇到新版覆盖规则被拒绝，最终统一固定consumerCodeHash重新生成。

设计推断：必要源上下文比只有当前方法体更适合无全项目视野的片段消费者，但真实收益、翻译准确率和模型实际Token均NOT_RUN。建议下一轮先减少不相关构造/初始化的保守展开、处理未绑定引用，再做盲测。不能据静态通过宣称翻译一定正确。
''')
    write(dest/'02_开发日志.md','''# 实际开发日志

P0：阅读附件任务、模块基线及现有源码，建立独立worktree和codex/jtcc-r06；复跑330+40基线，安装隔离固定依赖。无用户旧修改被覆盖。

P1：引入完整body/initializer原生片段、严格源身份与范围校验、外部目录适配、消费者ID保持。提交d130575。拒绝错哈希、重复、缺失、越界、同名错owner；BOM/CRLF/非BMP用实际字节测试。

P2A/B/C：沿可信源引用递归收集helper/字段/构造及初始化；去重、循环终止、预算缺口。补fixture/继承声明、字面量类资源，状态仍UNKNOWN。不闭合动态分派与框架效果。负例发现字段初始化副作用遗漏后修复；把Base挪到独立源文件验证跨文件。

P3/P4：接入原D2–D5事实、双层输出、稳定资源查询、覆盖重核、JSON配置和ZIP。提交8ae974f。引入provided/requiredQueries/optionalQueries/unavailable区分，以及重哈希语义破坏负例。提交4034503。最后补当前声明原文和继承类型索引缓存，固定消费代码生成最终样例。

实际失败记录：initializer-negative.log、r06-tests-acceptance.log（未解释Jupiter直接断言）、acceptance2.log（破坏材料在更早文本检查即拒绝），之后强化负例为同步改文本/重哈希，再由父事实检查拒绝。没有关闭验证、修改既有测试期望或删除原测试。

真实运行：DiffTest和jmustache生成/查询/验证/打包；Levenshtein初次UTF-8失败，核对输入与历史编码后新目录重跑ISO-8859-1。最终固定代码重导出通过；旧中间目录不作为最终验收。R05三项目相同index另跑供成本对照。

完整命令、退出码、计时、失败原文见evidence。没有运行模型或输入业务测试。源码包独立解压测试见source-smoke.log。
''')
    shutil.copyfile(REPO/'docs/r06/01_控制流程与命令行.md',dest/'03_工具使用说明.md')
    functions=[]
    for node in ast.walk(ast.parse((REPO/'r06/context.py').read_text(encoding='utf-8'))):
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)):functions.append(f'- r06/context.py:{node.lineno} `{node.name}`')
    write(dest/'04_总体架构与源码索引.md','''# 总体架构与源码取舍

Java工程/环境 → D0/D1冻结事实 → 原生或外部源片段校验 → 必要源码选择 → D2–D5语义投影 → 第一层片段/声明材料 + 第二层源码/分析 → 查询/独立覆盖验证/ZIP，到此结束。

| 模块 | 本轮处理 | 原因 |
|---|---|---|
| 环境、JavaParser/solver、javac、索引 | 保留 | 继续使用原可信身份和原始范围 |
| D2断言、D3来源、D4契约、D5业务/证明 | 保留 | 不为新消费层降低旧验证要求 |
| D6源码划分/重建 | 复用 | 与源成员翻译边界对接 |
| 旧D6/D7阅读层 | 保留兼容，新工具改用双层出口 | 不再默认交付大量阶段文件 |
| Python控制、上下文选择、资源/阅读计划 | 新增r06 | 无目标协议依赖，支持独立调用 |
| Prompt、C03、仓颉骨架、slot、Batch、模型、业务执行 | 移出独立工具调用/打包范围 | 原总控仍保留，未删除用户旧系统 |
| 工程配置 | 增加JSON请求和环境入口 | 不搬迁旧配置，命令行显式值优先 |

源码包保留两个prototypes目录的相对结构以保持底座导入路径，不表示所有兼容命令属于R06产品接口。后续可单独拆包与许可证审计，避免与当前语义算法修改混合。无orchestrator和目标工程仍可运行源码包新增测试。

文件交流：context-index是消费目录，不是原有语义分析全集；primary是派生阅读视图；lookup/source保存一次原始完整文件，成员按字节区间取出；lookup/analysis保存每片段选择结果和每文件D2–D5完整事实；manifest做完整性校验；verify另从冻结index核对覆盖和语义；package验证后ZIP，不替代分析或源码选择。

算法与配置详细说明在源码包docs/r06/02及03。主要源码位置：

'''+ '\n'.join(sorted(functions,key=lambda x:int(x.split(':')[1].split()[0])))+'\n')
    write(dest/'08_已知问题与长期路线.md','''# 已知问题与后续路线

1. 外部片段必须匹配完整原生成员边界；任意行切分、独立嵌套任务暂不支持。BOM不一致的旧提取器目录严格拒绝。
2. 源引用能定位不等于执行效果已知。fixture跨环境、动态Runner/Extension、反射、别名、动态派发、第三方JAR无源码均可能留下缺口。资源仅支持明确类资源字面量。
3. 保守添加类内构造/初始化可能过多。不是最小业务切片，成本可能增加；真实项目无关性未全面人工标注，CSV标NOT_MANUALLY_SCORED。
4. Jupiter直接assertThrows尚未解释；第一层源代码完整保留不代表所有额外语义已覆盖。新语义主要投影已有契约，尚未将所有来源/业务摘要做成低冗余叙述。
5. 查询提供真实原文/事实；不能补出本来未知的运行时信息。源码ZIP可阅读/查询，完整verify仍需要稳定索引。索引未复制以免重复大型证据，路径及快照已登记。
6. 输出失败可能留下工作或材料目录。以返回码和verify通过为准；改规则/输入后使用新目录，不能手改hash强行复用。当前没有事务化发布和跨版本材料迁移。
7. 消费层部分低层规则共享，覆盖验证不是行为完备证明。完整分析有些ID仍需配合冻结事实审计；专用证据按ID查询粒度和通用版本迁移可继续改进。

下一阶段优先：针对jmustache未绑定引用定位环境/编译诊断；为helper、重载与继承增加声明级绑定覆盖；缩小构造/初始化保守展开；把unsupported断言变成明确终端补充；在固定黄金任务上评估必须补查后的累计成本。

再下一阶段：控制流/数据依赖及异常路径切片、跨过程状态、fixture效果、查询推荐。最后做真实双Agent盲测，对照当前源码、源码+上下文、源码+上下文+语义三组，记录准确率和实际模型消耗。未做实验前收益仅为设计推断。
''')
    shutil.copyfile(REPO/'R06_DEVELOPMENT_STATE.md',dest/'R06_DEVELOPMENT_STATE.md')
    write(dest/'README.md','# JTCC R06 交付成果\n\n先看01开发评估、05验收结果；状态PARTIAL，支持范围静态闭环已跑通，完整语义与材料成本优化仍待推进。JTCC_R06_源码.zip为可独立运行的源码包；examples下含三个源项目ZIP、实际context.zip和直接可读样例。evidence保留测试/失败/运行证据。03为实际CLI用法，04为保留/修改/移出范围，07为同输入成本，08为限制和后续路线。研发恢复见R06_DEVELOPMENT_STATE.md。\n')
    save(dest/'DELIVERY_MANIFEST.json',{'files':{p.relative_to(dest).as_posix():hash_bytes(p.read_bytes()) for p in dest.rglob('*') if p.is_file() and p.name!='DELIVERY_MANIFEST.json'}})
    print(json.dumps({'status':'PARTIAL','delivery':str(dest),'files':sum(1 for p in dest.rglob('*') if p.is_file())},ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-package',action='store_true');parser.add_argument('--destination');args=parser.parse_args()
    if args.source_package:source_package()
    if args.destination:build(args.destination)
if __name__=='__main__':main()
