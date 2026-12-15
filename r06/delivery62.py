"""Reproducible source packaging and review delivery from actual R06.2 records."""
import argparse,json,shutil,subprocess,sys,zipfile
from pathlib import Path
from r06.context import REPO,load,save,write,hash_bytes

def pack(data):
    archive=data/'JTCC_R062_source.zip'
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=REPO).decode().split('\0')
    selected={p for p in tracked if p.startswith(('tools/jtcc/prototypes/jtcc/','tools/jtcc/prototypes/java-test-context-v2/'))}
    for folder in ['r06','docs/r06','docs/r061','docs/r062']:
        selected.update(p.relative_to(REPO).as_posix() for p in (REPO/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    selected.add('R06_DEVELOPMENT_STATE.md')
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('README.md','# JTCC R06.2 候选\n\n输入 Java 源码及环境，输出两层静态材料。入口 python -m r06。阅读 docs/r062/USAGE.md 和研发状态。jmustache 测试模块环境仍为 PARTIAL，不能宣称三个项目语义全部通过。\n')
        hashes={}
        for rel in sorted(selected):
            raw=(REPO/rel).read_bytes();z.writestr(rel,raw);hashes[rel]=hash_bytes(raw)
        z.writestr('SOURCE_MANIFEST.json',json.dumps(hashes,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for rel,h in hashes.items():assert hash_bytes(z.read(rel))==h
        extracted=data/'source-smoke';z.extractall(extracted)
    save(data/'source-package.json',{'archive':str(archive),'sha256':hash_bytes(archive.read_bytes()),'files':len(hashes),'status':'PASS_INTEGRITY'})
    return extracted

def deliver(data,dest):
    accepted=load(data/'release/acceptance62.json');dest.mkdir(parents=True,exist_ok=False)
    for file in ['USAGE.md','DEVELOPMENT_LOG.md']:
        shutil.copyfile(REPO/'docs/r062'/file,dest/file)
    shutil.copyfile(REPO/'R06_DEVELOPMENT_STATE.md',dest/'R06_DEVELOPMENT_STATE.md')
    shutil.copyfile(data/'JTCC_R062_source.zip',dest/'JTCC_R06.2_源码.zip')
    save(dest/'acceptance.json',accepted)
    save(dest/'costs.json',accepted['costs'])
    ev=dest/'evidence';ev.mkdir()
    for p in data.glob('*.log'):shutil.copyfile(p,ev/p.name)
    for p in data.glob('*.json'):shutil.copyfile(p,ev/p.name)
    shutil.copytree(data/'commands',ev/'commands')
    for case in ['diff-utils','levenshtein','jmustache','jmustache-recovered']:
        out=data/'release'/case
        if not out.is_dir():continue
        example=dest/'examples'/case;example.mkdir(parents=True)
        archive=out.with_suffix('.zip')
        if archive.exists():shutil.copyfile(archive,example/'context.zip')
        idx=load(out/'context-index.json')
        chosen=[t for t in idx['fragments'] if t['kind']=='method'][:2]
        for n,t in enumerate(chosen):
            shutil.copyfile(out/t['primary'],example/('primary.'+str(n)+'.md'))
            detail=load(out/t['analysis']);save(example/('task.'+str(n)+'.json'),detail)
        for n,s in enumerate(idx['skeletonContexts']):shutil.copyfile(out/s['primary'],example/('skeleton.'+str(n)+'.md'))
        original='jmustache' if case=='jmustache-recovered' else case
        config=load(Path('D:/JTCC_experiment_artifacts/jtcc-r06-20261215-final/real')/(original+'.input.json'))
        source=Path(config['source'])
        with zipfile.ZipFile(example/'source.zip','x',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(source.rglob('*')):
                if p.is_file() and not set(p.relative_to(source).parts)&{'.git','target','build','out','.idea'}:z.write(p,'java/'+p.relative_to(source).as_posix())
        write(example/'README.md','context.zip 是真实两层材料，source.zip 是输入源项目。primary 样例从真实输出复制；查询请在 context.zip 解压目录执行。jmustache 为旧索引消费对照，jmustache-recovered 为新索引语义恢复；二者不能当等覆盖压缩比较。\n')
    write(dest/'README.md','# JTCC R06.2 收尾候选\n\n整体 PARTIAL：归因崩溃已修复；jmustache 测试模块可读性仍有真实错误，尚不满足三项目全面就绪。\n\n源码 ZIP 可运行；USAGE 说明生成和查询；examples 提供实际材料；acceptance/costs 保存命令结果与两条比较轨道；evidence 保存原始成功和失败日志。工具仍只输出两层静态材料。真实模型翻译 NOT_RUN。\n')
    save(dest/'DELIVERY_MANIFEST.json',{p.relative_to(dest).as_posix():hash_bytes(p.read_bytes()) for p in sorted(dest.rglob('*')) if p.is_file()})

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--destination');p.add_argument('--pack',action='store_true');a=p.parse_args();data=Path(a.data)
    if a.pack:print(pack(data))
    if a.destination:deliver(data,Path(a.destination))
if __name__=='__main__':main()
