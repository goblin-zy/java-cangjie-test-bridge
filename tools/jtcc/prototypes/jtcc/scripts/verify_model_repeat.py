from pathlib import Path
import sys
import jtcc as core
import jtcc_v03 as v3


if __name__=='__main__':
    project=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
    mvn=core.HOME.parents[1]/'.tools/apache-maven-3.9.16/bin/mvn.cmd'
    first=v3.analyze(project,out/'first',mode='BUILD_MODEL',mvn=mvn,compiler_check=True)
    second=v3.analyze(project,out/'second',mode='BUILD_MODEL',mvn=mvn,compiler_check=True)
    result={'schemaVersion':'0.3','first':first,'second':second,'sameSnapshot':first['sourceSnapshotId']==second['sourceSnapshotId']}
    core.write(out/'verification.json',result)
    print(__import__('json').dumps(result,indent=2))
    if not result['sameSnapshot']:raise SystemExit(1)
