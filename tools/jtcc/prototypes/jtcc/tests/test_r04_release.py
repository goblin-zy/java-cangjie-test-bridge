"""R04 failure and independent scope gate regressions."""
import copy
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_stable_frameworks as frameworks
import jtcc as core
import publish_agent_context as release


class ReleaseReliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frameworks.StableFrameworks.setUpClass()
        cls.root = frameworks.StableFrameworks.root
        cls.index = frameworks.StableFrameworks.index
        cls.paths = sorted(core.read(cls.index / 'project.json')['sourceHashes'])
        cls.expected = {'schemaVersion': 'jtcc-expected-scope-v1', 'sourceSnapshotId': None,
            'files': [{'path': p, 'role': 'support' if p.endswith('Fake.java') else 'test',
                       'sourceHash': core.read(cls.index / 'project.json')['sourceHashes'][p]} for p in cls.paths]}
        core.write(cls.root / 'expected.json', cls.expected)
        cls.good = cls.root / 'r04-release'
        assert release.publish(cls.args(cls.good)) == 0

    @classmethod
    def tearDownClass(cls):
        frameworks.StableFrameworks.tearDownClass()

    @classmethod
    def args(cls, out):
        return SimpleNamespace(output=str(out), index=str(cls.index), project=None, source_links=None,
            select_test=cls.paths, expected_scope=str(cls.root / 'expected.json'), export_evidence=False)

    def altered(self):
        out = self.root / self._testMethodName
        shutil.copytree(self.good, out)
        return out, core.read(out / 'delivery-index.json')

    def test_independent_scope_and_support_positive(self):
        r = release.verify_release(self.good, expected_scope=self.root / 'expected.json')
        self.assertTrue(r['scope']['dispatchEligible'])
        self.assertEqual(r['scope']['files'], 5)
        self.assertEqual(next(f for f in core.read(self.good / 'delivery-index.json')['files'] if f['sourcePath'].endswith('Fake.java'))['scopeRole'], 'support')

    def test_self_lock_without_external_expectation_is_not_dispatch_authority(self):
        self.assertFalse(release.verify_release(self.good)['scope']['dispatchEligible'])

    def test_root_delete_rejected(self):
        out, d = self.altered()
        d['files'].pop()
        core.write(out / 'delivery-index.json', d)
        with self.assertRaises(ValueError):
            release.verify_release(out)

    def test_rehashed_root_lock_counts_and_selector_deletion_still_rejected(self):
        out, d = self.altered()
        removed = d['files'].pop()['sourcePath']
        d['requestedSelectors'].remove(removed)
        lock = core.read(out / 'scope-lock.json')
        lock['files'] = [f for f in lock['files'] if f['path'] != removed]
        lock['requestedSelectors'] = d['requestedSelectors']
        lock['contentId'] = core.digest({k: v for k, v in lock.items() if k != 'contentId'})
        d['scopeContentId'] = lock['contentId']
        core.write(out / 'scope-lock.json', lock)
        core.write(out / 'delivery-index.json', d)
        acceptance = core.read(out / 'acceptance.json')
        acceptance['files'] -= 1
        core.write(out / 'acceptance.json', acceptance)
        with self.assertRaises(ValueError):
            release.verify_release(out, expected_scope=self.root / 'expected.json')

    def test_duplicate_path_fileid_and_bundle_rejected(self):
        out, original = self.altered()
        for key in ('sourcePath', 'fileId', 'bundlePath', 'contentId'):
            d = copy.deepcopy(original)
            d['files'][1][key] = d['files'][0][key]
            core.write(out / 'delivery-index.json', d)
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.verify_release(out)

    def test_replaced_snapshot_rejected(self):
        out, d = self.altered()
        d['sourceSnapshotId'] = '0' * 64
        core.write(out / 'delivery-index.json', d)
        with self.assertRaises(ValueError):
            release.verify_release(out, expected_scope=self.root / 'expected.json')

    def test_extra_expected_file_or_wrong_role_rejected(self):
        for mutation in ('role', 'extra', 'hash'):
            expected = copy.deepcopy(self.expected)
            if mutation == 'role':
                expected['files'][-1]['role'] = 'test'
            elif mutation == 'hash':
                expected['files'][0]['sourceHash'] = '0' * 64
            else:
                expected['files'].append({'path': 'src/test/java/Other.java', 'role': 'support', 'sourceHash': '0' * 64})
            path = self.root / ('expected-bad-' + mutation + '.json')
            core.write(path, expected)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                release.verify_release(self.good, expected_scope=path)

    def failed_export(self, timeout):
        out = self.root / self._testMethodName
        path = 'src/test/java/Basic3.java'
        args = self.args(out)
        args.select_test = [path]
        args.expected_scope = None
        args.export_evidence = True
        original_run = subprocess.run
        def inject(argv, **kwargs):
            if 'export-delta-evidence' in argv:
                if timeout:
                    raise subprocess.TimeoutExpired(argv, 1800)
                return subprocess.CompletedProcess(argv, 41)
            return original_run(argv, **kwargs)
        with patch.object(release.subprocess, 'run', side_effect=inject):
            self.assertEqual(release.publish(args), 2)
        doc = core.read(out / 'delivery-index.json')
        self.assertEqual(doc['status'], 'FAILED')
        self.assertEqual(doc['files'][0]['status'], 'FAILED')
        self.assertEqual(doc['files'][0]['verificationStatus'], 'FAIL')
        self.assertEqual(core.read(out / 'acceptance.json')['failed'], 1)
        with self.assertRaises(ValueError):
            release.verify_release(out)
        if timeout:
            self.assertEqual(core.read(out / 'diagnostics/steps.json')[-1]['status'], 'TIMEOUT')

    def test_requested_export_nonzero_revokes_ready(self):
        self.failed_export(False)

    def test_requested_export_timeout_revokes_ready(self):
        self.failed_export(True)

    def test_acceptance_status_and_path_escape_rejected(self):
        out, d = self.altered()
        d['files'][0]['bundlePath'] = '../escape'
        core.write(out / 'delivery-index.json', d)
        with self.assertRaises(ValueError):
            release.verify_release(out)


if __name__ == '__main__':
    unittest.main()
