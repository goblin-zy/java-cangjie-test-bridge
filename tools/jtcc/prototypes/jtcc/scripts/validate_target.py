"""Record actual target checks; unavailable tools never produce a PASS."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import hashlib
import jtcc as core
from state_store import StateStore


def validate_target(root,target,level='compile',tool=None):
    root=Path(root);target=Path(target).resolve()
    if not target.is_file():raise ValueError('TARGET_FILE_MISSING')
    executable=tool or shutil.which('cjc')
    if level=='ast':report={'status':'UNAVAILABLE','reason':'No trusted target AST adapter configured','level':level}
    elif executable is None:report={'status':'UNAVAILABLE','reason':'Cangjie compiler not configured or not on PATH','level':level}
    else:
        with tempfile.TemporaryDirectory(prefix='jtcc-target-') as tmp:
            output=Path(tmp)/'test.exe'
            staged=Path(tmp)/'target.cj';shutil.copyfile(target,staged)
            command=[str(executable),*(['--test'] if level=='test' else []),str(staged),'-o',str(output)]
            process=subprocess.run(command,capture_output=True,timeout=120,cwd=tmp)
            report={'level':level,'status':'COMPILE_VALIDATED' if process.returncode==0 else 'COMPILE_FAILED','command':command,'sourceHash':hashlib.sha256(staged.read_bytes()).hexdigest(),'exitCode':process.returncode,'stdout':process.stdout.decode(errors='replace'),'stderr':process.stderr.decode(errors='replace'),'behaviorEquivalent':False,'environmentCompleteness':'TARGET_DEPENDENCIES_NOT_CONFIGURED'}
            if level=='test' and process.returncode==0:
                run=subprocess.run([str(output)],capture_output=True,timeout=120,cwd=tmp)
                report.update(status='TEST_EXECUTED_ASSERTIONS_UNVERIFIED' if run.returncode==0 else 'TEST_FAILED',testExitCode=run.returncode,testStdout=run.stdout.decode(errors='replace'),testStderr=run.stderr.decode(errors='replace'),testCount='UNKNOWN',assertionCompleteness='NOT_ESTABLISHED')
    store=StateStore(root,core.read(root/'project.json')['snapshot'])
    try:store.record_validation(str(target),level,report['status'],report)
    finally:store.close()
    return report
