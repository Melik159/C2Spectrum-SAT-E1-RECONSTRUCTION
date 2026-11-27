"""R6 portable compatibility adapter for the historical isolation test and receiver."""
from sate1_gui.isolation import command as portable_command

def command(inbox,out,module='receiver.reconstruct',probe=False):
    args=portable_command(inbox,out,probe)
    if not probe:
        args[-1]=module
        if module!='receiver.streaming_iq':args+=['/inbox','/output']
    return args

def receive(inbox,out):
    import subprocess
    out.mkdir(parents=True,exist_ok=True)
    probe=subprocess.run(command(inbox,out,probe=True),capture_output=True,text=True,check=True)
    result=subprocess.run(command(inbox,out),capture_output=True,text=True)
    (out/'sandbox.log').write_text(probe.stdout+result.stdout+result.stderr)
    result.check_returncode()
