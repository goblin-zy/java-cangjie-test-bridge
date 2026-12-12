"""Explicit, trusted fixture discovery comparison; never executes test methods."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import jtcc as core


def discover(classes,classpath,output):
    cp=os.pathsep.join([str(Path(classes).resolve()),*(str(Path(p).resolve()) for p in classpath),str(core.BASE/'vendor/java-libs/*')])
    with tempfile.TemporaryDirectory(prefix='jtcc-discovery-') as temporary:
        command=['javac','-encoding','UTF-8','--release','17','-cp',cp,'-d',temporary,str(core.HOME/'java/JUnitDiscovery.java')]
        build=subprocess.run(command,capture_output=True,timeout=120)
        if build.returncode:raise ValueError('DISCOVERY_HELPER_BUILD_FAILED: '+build.stderr.decode(errors='replace'))
        run=subprocess.run(['java','-cp',temporary+os.pathsep+cp,'JUnitDiscovery',str(Path(classes).resolve())],capture_output=True,timeout=120)
        core.md(Path(output).with_suffix('.stderr.log'),run.stderr.decode(errors='replace'))
        if run.returncode:raise ValueError('DISCOVERY_FAILED: '+run.stderr.decode(errors='replace'))
        result=json.loads(run.stdout)
        core.write(output,result)
        return result
