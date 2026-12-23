import os,sys,tempfile,unittest,time,threading
from pathlib import Path
from source_context.process_tree import run,cleanup


class ProcessTests(unittest.TestCase):
    def test_success_and_failure_preserve_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for code in (0,7):
                logs=root/str(code);r=run([sys.executable,'-c',f'import sys;print("output");print("diagnostic",file=sys.stderr);sys.exit({code})'],Path(__file__).resolve().parents[1],10,logs)
                self.assertEqual(r['exitCode'],code);self.assertEqual(r['status'],'COMPLETED' if code==0 else 'FAILED');self.assertTrue(r['treeStopped'])
                self.assertIn(b'output',(logs/'stdout.log').read_bytes());self.assertIn(b'diagnostic',(logs/'stderr.log').read_bytes())

    @unittest.skipUnless(os.name=='nt','Windows sharing handles')
    def test_parent_exit_does_not_abandon_file_holding_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);work=root/'work';work.mkdir();marker=root/'ready';locked=work/'semantic.db'
            child='import ctypes,time;from pathlib import Path;k=ctypes.WinDLL("kernel32",use_last_error=True);k.CreateFileW.restype=ctypes.c_void_p;h=k.CreateFileW('+repr(str(locked))+',0xC0000000,0,None,4,128,None);assert h!=ctypes.c_void_p(-1).value;Path('+repr(str(marker))+').write_text("locked");time.sleep(60)'
            parent='import subprocess,sys,time;from pathlib import Path;p=subprocess.Popen([sys.executable,"-c",'+repr(child)+']);deadline=time.monotonic()+5\nwhile not Path('+repr(str(marker))+').exists() and time.monotonic()<deadline:time.sleep(.01)\nassert Path('+repr(str(marker))+').exists()'
            r=run([sys.executable,'-c',parent],Path(__file__).resolve().parents[1],10,root/'logs')
            self.assertTrue(marker.exists());self.assertEqual(r['status'],'FAILED_DESCENDANTS');self.assertEqual(r['activeProcessesAfter'],0)
            self.assertEqual(cleanup(work,root)['status'],'REMOVED');self.assertFalse(work.exists())

    def test_repeated_actual_timeouts_are_reaped(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for i in range(8):
                r=run([sys.executable,'-c','import time;time.sleep(60)'],Path(__file__).resolve().parents[1],.05,root/str(i))
                self.assertEqual(r['status'],'TIMED_OUT');self.assertTrue(r['treeStopped']);self.assertIsNotNone(r['exitCode'])
                if os.name=='nt':self.assertEqual(r['activeProcessesAfter'],0)

    def test_cleanup_scope_is_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaisesRegex(ValueError,'CLEANUP_SCOPE'):cleanup(root,root)
            with self.assertRaisesRegex(ValueError,'CLEANUP_SCOPE'):cleanup(root.parent,root)

    @unittest.skipUnless(os.name=='nt','Windows file sharing')
    def test_transient_and_persistent_real_sharing_violations(self):
        import ctypes as c
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);k=c.WinDLL('kernel32',use_last_error=True);k.CreateFileW.restype=c.c_void_p;k.CloseHandle.argtypes=[c.c_void_p]
            for transient in (True,False):
                work=root/str(transient);work.mkdir();h=k.CreateFileW(str(work/'locked.db'),0xC0000000,0,None,4,128,None);self.assertNotEqual(h,c.c_void_p(-1).value)
                if transient:
                    t=threading.Thread(target=lambda:(time.sleep(.15),k.CloseHandle(h)));t.start();r=cleanup(work,root,1);t.join();self.assertEqual(r['status'],'REMOVED');self.assertGreater(r['attempts'],1)
                else:
                    try:r=cleanup(work,root,.1);self.assertEqual(r['status'],'RETAINED');self.assertTrue(work.exists())
                    finally:k.CloseHandle(h)
                    self.assertEqual(cleanup(work,root)['status'],'REMOVED')


if __name__=='__main__':unittest.main()
