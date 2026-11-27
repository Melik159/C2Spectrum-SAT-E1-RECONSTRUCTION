"""Portable launcher for the unchanged receiver, including managed Python."""
import sys,subprocess
from pathlib import Path
from .common import ROOT

def command(inbox,out,probe=False):
    args=['bwrap','--unshare-all','--die-with-parent','--new-session','--clearenv']
    bound=set()
    for p in ['/usr','/lib','/lib64',sys.base_prefix,sys.prefix]:
        path=Path(p)
        if path.exists() and not any(path==b or b in path.parents for b in bound):
            args+=['--ro-bind',str(path),str(path)];bound.add(path)
    args+=['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(Path(inbox).resolve()),'/inbox','--bind',str(Path(out).resolve()),'/output','--setenv','PATH','/usr/bin','--setenv','HOME','/tmp','--setenv','NUMBA_CACHE_DIR','/tmp/numba','--setenv','PYTHONPATH','/app/src','--chdir','/app']
    for part in ('receiver','e1','fec','framing','modulation','protocols'):
        args+=['--ro-bind',str(ROOT/'src'/part),f'/app/src/{part}']
    for name in ('__init__.py','voice.py'):
        args+=['--ro-bind',str(ROOT/'src/services'/name),f'/app/src/services/{name}']
    args += [sys.executable]
    if probe:
        code="from pathlib import Path;import importlib.util;assert importlib.util.find_spec('transmitter') is None;assert importlib.util.find_spec('sate1_gui') is None;assert importlib.util.find_spec('evaluator') is None;assert not Path('/etc/shadow').exists();print('ISOLATION_PASS')"
        args+=['-c',code]
    else:args+=['-m','receiver.streaming_iq']
    return args

def check(inbox,out):
    Path(inbox).mkdir(parents=True,exist_ok=True);Path(out).mkdir(parents=True,exist_ok=True)
    r=subprocess.run(command(inbox,out,True),capture_output=True,text=True,timeout=15)
    if r.returncode:raise RuntimeError('isolation_unavailable: '+r.stderr)
    return r.stdout.strip()
