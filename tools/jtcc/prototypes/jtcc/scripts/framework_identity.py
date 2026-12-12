"""Known JUnit artifact identities. No recognition by package spelling alone."""
import hashlib
import os
from pathlib import Path
from urllib.parse import unquote
from artifact_paths import artifact_path_key

JUNIT_HASHES={
 '90a8e1603eeca48e7e879f3afbc9560715322985f39a274f6f6070b43f9d06fe':'4.11',
 '8e495b634469d64fb8acfa3495a065cbacc8a0fff55ce1e31007be4c16dc57d3':'4.13.2',
 'b58e459509e190bed737f3592bc1950485322846cf10e78ded1d065153012d70':'3.8.1',
}
FRAMEWORK_HASHES={
 'afff77c186cd317275803872fa5133aa801fd6ac40bd91c78a6cf8009b4b17cc':('org.junit.jupiter:junit-jupiter-api','5.10.2'),
 '7fbdffa1996d43cc08e2576e01008b07e57bbad2b4741aa6c3ab73ce8511130e':('org.assertj:assertj-core','3.25.3'),
}


class FrameworkLibraries:
    def __init__(self,environments,artifact_root=None):
        self.environments=environments;self.checked={};self.artifact_root=Path(artifact_root) if artifact_root else None

    def identity(self,target,environment_id):
        origin=(target or {}).get('origin',{})
        if origin.get('kind')!='ARTIFACT':return None
        uri=origin.get('uri','')
        if not uri.startswith('jar:file:') or '!/' not in uri:return None
        file_uri,entry=uri[4:].split('!/',1)
        try:key=artifact_path_key(file_uri)
        except (ValueError,UnicodeError):return None
        env=self.environments[environment_id];verification=env.get('artifactVerification',{})
        if verification.get('status')!='VERIFIED':return None
        records=[]
        for artifact in verification.get('artifacts',[]):
            if artifact.get('status')!='VERIFIED':continue
            try:
                if artifact_path_key(artifact['path'])==key:records.append(artifact)
            except (ValueError,UnicodeError):continue
        if len(records)!=1:return None
        sha=records[0].get('sha256');version=JUNIT_HASHES.get(sha)
        coordinate='junit:junit'
        if version is None:
            registered=FRAMEWORK_HASHES.get(sha)
            if not registered:return None
            coordinate,version=registered
        mirror=self.artifact_root/'dependencies'/(sha+'.jar') if self.artifact_root else None
        if mirror and mirror.is_file():path=mirror
        elif (os.name=='nt')==(key[0].startswith('WINDOWS')):path=Path(records[0]['path'])
        else:raise ValueError('FRAMEWORK_ARTIFACT_UNAVAILABLE_FOR_HOST')
        key=(str(path),sha)
        if key not in self.checked:self.checked[key]=path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==sha
        if not self.checked[key]:raise ValueError('FRAMEWORK_ARTIFACT_HASH_MISMATCH')
        owner=target.get('binaryOwner') or target.get('owner')
        if entry!=owner.replace('.','/')+'.class':return None
        # A URI/classpath record is insufficient unless the frozen JAR has the class.
        import zipfile
        with zipfile.ZipFile(path) as jar:
            if entry not in jar.namelist():return None
        return {'coordinate':coordinate,'version':version,'sha256':sha,'classEntry':entry}
