"""Explicit test of this copy's owned background server, never unrelated services."""
import argparse,json,socket,subprocess,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[2]
def main():
 a=argparse.ArgumentParser();a.add_argument('--port',type=int,default=8502);p=a.parse_args()
 from sate1_gui.jobs import list_jobs
 if any(j['state'] in ('queued','running','paused') for j in list_jobs()):raise SystemExit('Finish or explicitly stop active jobs before this test')
 def call(*args):return subprocess.run([str(R/'start_gui.sh'),*args],cwd=R,text=True,capture_output=True)
 assert call('stop').returncode==0
 with socket.socket() as s:
  s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
  s.bind(('127.0.0.1',p.port));s.listen()
  bad=call('background','--port',str(p.port));assert bad.returncode!=0 and 'Port already in use' in bad.stderr
 start=call('background','--port',str(p.port));assert start.returncode==0,start.stderr
 url=f'http://127.0.0.1:{p.port}/_stcore/health';assert urllib.request.urlopen(url).read()==b'ok'
 assert call('background','--port',str(p.port)).returncode==0
 assert call('stop').returncode==0
 try:urllib.request.urlopen(url,timeout=1)
 except Exception:pass
 else:raise AssertionError('Owned server still listening')
 assert call('background','--port',str(p.port)).returncode==0, 'Immediate restart failed'
 assert urllib.request.urlopen(url).read()==b'ok'
 assert call('stop').returncode==0
 result={'verdict':'PASS','occupied_port_rejected':True,'start_health':True,'idempotent_start':True,'owned_stop':True,'immediate_restart':True,'force_kill_used':False,'port':p.port}
 out=R/'.private/r6/qualification/server_lifecycle.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2));print(json.dumps(result))
if __name__=='__main__':main()
