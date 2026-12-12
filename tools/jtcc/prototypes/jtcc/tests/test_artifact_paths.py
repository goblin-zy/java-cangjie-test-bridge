import copy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from artifact_paths import artifact_path_key
from framework_identity import FrameworkLibraries
import jtcc as core


class ArtifactPaths(unittest.TestCase):
    def test_windows_uri_and_record_use_windows_semantics(self):
        self.assertEqual(artifact_path_key('file:///C:/Some%20Dir/A/../junit.jar'),artifact_path_key('c:\\some dir\\junit.jar'))

    def test_unc_and_localhost_uri(self):
        self.assertEqual(artifact_path_key('file://SERVER/Share/A.jar'),artifact_path_key('\\\\server\\share\\a.jar'))
        self.assertEqual(artifact_path_key('file://localhost/C:/a.jar'),artifact_path_key('C:/A.jar'))

    def test_posix_is_case_sensitive_and_does_not_use_host_resolve(self):
        self.assertEqual(artifact_path_key('file:///opt/A%20B/./x.jar'),artifact_path_key('/opt/A B/x.jar'))
        self.assertNotEqual(artifact_path_key('/opt/A.jar'),artifact_path_key('/opt/a.jar'))
        self.assertNotEqual(artifact_path_key('/C:/a.jar'),artifact_path_key('C:/a.jar'))

    def test_relative_drive_relative_and_ambiguous_uri_fail(self):
        for path in ['lib/a.jar','C:a.jar','file:///C:/a%2fb.jar','file:///x.jar?other=1','file:///a%00.jar','\\\\server']:
            with self.subTest(path=path),self.assertRaises(ValueError):artifact_path_key(path)

    def catalog(self,root,path='C:\\Frozen Dir\\junit-4.11.jar'):
        home=Path(__file__).resolve().parents[1];item=next(r for r in core.read(home/'vendor/test-libs/manifest.json') if r['file']=='junit-4.11.jar')
        destination=root/'dependencies'/(item['sha256']+'.jar');destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(home/'vendor/test-libs'/item['file'],destination)
        env={'e':{'artifactVerification':{'status':'VERIFIED','artifacts':[{'path':path,'status':'VERIFIED','sha256':item['sha256']}]}}}
        target={'owner':'junit.framework.TestCase','origin':{'kind':'ARTIFACT','uri':'jar:file:///c:/Frozen%20Dir/junit-4.11.jar!/junit/framework/TestCase.class'}}
        return env,target,destination

    def test_mirror_requires_original_origin_association(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);env,t,jar=self.catalog(root)
            self.assertEqual('4.11',FrameworkLibraries(env,root).identity(t,'e')['version'])
            bad=copy.deepcopy(t);bad['origin']['uri']=bad['origin']['uri'].replace('Frozen%20Dir','Other')
            self.assertIsNone(FrameworkLibraries(env,root).identity(bad,'e'))

    def test_ambiguous_records_fail_instead_of_using_matching_sha(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);env,t,jar=self.catalog(root);row=copy.deepcopy(env['e']['artifactVerification']['artifacts'][0]);row['path']='c:/frozen dir/JUNIT-4.11.JAR'
            env['e']['artifactVerification']['artifacts'].append(row)
            self.assertIsNone(FrameworkLibraries(env,root).identity(t,'e'))

    def test_wrong_class_entry_and_hash_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);env,t,jar=self.catalog(root);bad=copy.deepcopy(t);bad['origin']['uri']=bad['origin']['uri'].replace('TestCase.class','Assert.class')
            self.assertIsNone(FrameworkLibraries(env,root).identity(bad,'e'))
            jar.write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError,'FRAMEWORK_ARTIFACT_HASH_MISMATCH'):FrameworkLibraries(env,root).identity(t,'e')

    def test_unicode_percent_and_unc_posix_mirrors(self):
        from urllib.parse import quote
        for record,uri in [('\\\\Server\\Share\\junit.jar','file://server/Share/junit.jar'),('/opt/Case/junit.jar','file:///opt/Case/junit.jar'),('C:\\实验 100%\\junit.jar','file:///'+quote('C:/实验 100%/junit.jar',safe='/:'))]:
            with self.subTest(record=record),tempfile.TemporaryDirectory() as temp:
                root=Path(temp);env,t,jar=self.catalog(root,record);t['origin']['uri']='jar:'+uri+'!/junit/framework/TestCase.class'
                self.assertEqual('4.11',FrameworkLibraries(env,root).identity(t,'e')['version'])

    def test_malformed_percent_and_declared_wrong_sha(self):
        with self.assertRaises(ValueError):artifact_path_key('file:///C:/bad%ZZ.jar')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);env,t,jar=self.catalog(root);env['e']['artifactVerification']['artifacts'][0]['sha256']='0'*64
            self.assertIsNone(FrameworkLibraries(env,root).identity(t,'e'))


if __name__=='__main__':unittest.main()
