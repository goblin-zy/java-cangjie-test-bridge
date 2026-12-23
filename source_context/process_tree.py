"""Bounded enhancement lifecycle. Gate execution until the Windows job owns it."""
import os,sys,subprocess,time,signal,shutil
from pathlib import Path


class WindowsJob:
    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w
        self.c=c;self.k=c.WinDLL('kernel32',use_last_error=True)
        class Basic(c.Structure):
            _fields_=[('processTime',c.c_int64),('jobTime',c.c_int64),('flags',w.DWORD),('minWorkingSet',c.c_size_t),('maxWorkingSet',c.c_size_t),('activeLimit',w.DWORD),('affinity',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
        class IO(c.Structure):_fields_=[(n,c.c_uint64) for n in ('readOps','writeOps','otherOps','readBytes','writeBytes','otherBytes')]
        class Extended(c.Structure):_fields_=[('basic',Basic),('io',IO),('processMemory',c.c_size_t),('jobMemory',c.c_size_t),('peakProcessMemory',c.c_size_t),('peakJobMemory',c.c_size_t)]
        class Accounting(c.Structure):_fields_=[(n,c.c_int64) for n in ('user','kernel','periodUser','periodKernel')]+[(n,w.DWORD) for n in ('faults','total','active','terminated')]
        self.Accounting=Accounting
        specs={'CreateJobObjectW':([c.c_void_p,w.LPCWSTR],w.HANDLE),'SetInformationJobObject':([w.HANDLE,c.c_int,c.c_void_p,w.DWORD],w.BOOL),'AssignProcessToJobObject':([w.HANDLE,w.HANDLE],w.BOOL),'TerminateJobObject':([w.HANDLE,w.UINT],w.BOOL),'QueryInformationJobObject':([w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.c_void_p],w.BOOL),'CloseHandle':([w.HANDLE],w.BOOL)}
        for name,(args,result) in specs.items():f=getattr(self.k,name);f.argtypes=args;f.restype=result
        self.handle=self.k.CreateJobObjectW(None,None)
        if not self.handle:raise c.WinError(c.get_last_error())
        info=Extended();info.basic.flags=0x2000 # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.k.SetInformationJobObject(self.handle,9,c.byref(info),c.sizeof(info)):
            err=c.WinError(c.get_last_error());self.close();raise err

    def assign(self,process):
        if not self.k.AssignProcessToJobObject(self.handle,int(process._handle)):raise self.c.WinError(self.c.get_last_error())

    def active(self):
        info=self.Accounting()
        if not self.k.QueryInformationJobObject(self.handle,1,self.c.byref(info),self.c.sizeof(info),None):raise self.c.WinError(self.c.get_last_error())
        return info.active

    def terminate(self):
        if not self.k.TerminateJobObject(self.handle,124):raise self.c.WinError(self.c.get_last_error())

    def close(self):
        if self.handle:self.k.CloseHandle(self.handle);self.handle=None


def run(argv,cwd,timeout,logs):
    """Wait for the root AND descendants. Never use inherited output pipes as a join."""
    logs=Path(logs);logs.mkdir(parents=True,exist_ok=True);begin=time.monotonic();job=None;proc=None
    record=dict(status='LAUNCH_FAILED',exitCode=None,treeStopped=False,controller='WINDOWS_JOB' if os.name=='nt' else 'PROCESS_GROUP')
    try:
        if os.name=='nt':job=WindowsJob()
        with open(logs/'stdout.log','wb') as out,open(logs/'stderr.log','wb') as err:
            command=[sys.executable,'-m','source_context.process_tree','--gate',*map(str,argv)]
            proc=subprocess.Popen(command,cwd=cwd,stdin=subprocess.PIPE,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,start_new_session=os.name!='nt')
            record['pid']=proc.pid
            if job:job.assign(proc)
            proc.stdin.write(b'G');proc.stdin.close() # only now may the worker start target code
            try:proc.wait(timeout=max(.001,timeout));record['status']='COMPLETED' if proc.returncode==0 else 'FAILED'
            except subprocess.TimeoutExpired:record['status']='TIMED_OUT'
            if job:
                # Job accounting can lag a signalled root briefly; allow normal exits to drain.
                drain=time.monotonic()+.25
                while record['status']!='TIMED_OUT' and job.active() and time.monotonic()<drain:time.sleep(.01)
                count=job.active();record['residualProcesses']=count
                if count and record['status']!='TIMED_OUT':record['status']='FAILED_DESCENDANTS'
                if count:job.terminate()
                deadline=time.monotonic()+5
                while job.active() and time.monotonic()<deadline:time.sleep(.02)
                record['activeProcessesAfter']=job.active();record['treeStopped']=record['activeProcessesAfter']==0
            else:
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                record['treeStopped']=True
            proc.wait(timeout=5);record['exitCode']=proc.returncode
    except (OSError,subprocess.SubprocessError) as exc:record.update(status='CONTROL_FAILED',reason=str(exc))
    finally:
        if job:
            if not record['treeStopped']:
                try:
                    job.terminate();deadline=time.monotonic()+5
                    while job.active() and time.monotonic()<deadline:time.sleep(.02)
                    record['treeStopped']=job.active()==0
                except OSError:pass
            job.close()
        if proc:
            if proc.stdin and not proc.stdin.closed:proc.stdin.close()
            if proc.poll() is None:proc.kill()
            proc.wait(timeout=5)
    record['seconds']=time.monotonic()-begin
    return record


def cleanup(path,workspace,seconds=3):
    """Delete only this run's verified child; transient sharing violations are retried."""
    path=Path(path).resolve();workspace=Path(workspace).resolve()
    if path==workspace or not path.is_relative_to(workspace) or path.is_symlink():raise ValueError('CLEANUP_SCOPE')
    begin=time.monotonic();attempts=0
    while True:
        attempts+=1
        try:
            if path.exists():shutil.rmtree(path)
            return dict(status='REMOVED',attempts=attempts,seconds=time.monotonic()-begin)
        except PermissionError as exc:
            if time.monotonic()-begin>=seconds:return dict(status='RETAINED',attempts=attempts,path=str(path),reason=str(exc))
            time.sleep(.05)


if __name__=='__main__':
    # No engine imports or descendants before the owning parent grants permission.
    if len(sys.argv)<3 or sys.argv[1]!='--gate' or sys.stdin.buffer.read(1)!=b'G':raise SystemExit(125)
    raise SystemExit(subprocess.call(sys.argv[2:]))
