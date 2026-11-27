"""Own-server lifecycle for WSL and local use; never stops unrelated processes."""
import argparse,json,os,subprocess,sys,time,urllib.request,socket
from pathlib import Path
import psutil
R=Path(__file__).resolve().parents[2];state=R/'.private/r6/server';state.mkdir(parents=True,exist_ok=True);record=state/'process.json'
def owned():
 if not record.exists():return None
 try:
  saved=json.loads(record.read_text());p=psutil.Process(saved['pid'])
  if abs(p.create_time()-saved['created'])>.01:return None
  if str(R/'gui/app.py') not in p.cmdline():return None
  return p
 except (psutil.Error,ValueError):return None

def main():
 parser=argparse.ArgumentParser();parser.add_argument('action',choices=['background','stop']);parser.add_argument('--port',type=int,default=8501);args=parser.parse_args()
 if not 1024<=args.port<=65535:parser.error('port 1024..65535')
 p=owned()
 if args.action=='stop':
  if p:
   from sate1_gui.jobs import list_jobs,control
   for job in list_jobs():
    if job['state'] in ('queued','running','paused'):control(job['id'],'stop')
   p.terminate()
   try:p.wait(timeout=15)
   except psutil.TimeoutExpired:raise SystemExit('Server did not stop; no forced kill performed')
  record.unlink(missing_ok=True);print('FR: Serveur arrêté. EN: Server stopped.');return
 if p:print('http://localhost:'+str(json.loads(record.read_text())['port']));return
 with socket.socket() as probe:
  probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
  try:probe.bind(('127.0.0.1',args.port))
  except OSError:raise SystemExit('Port already in use / Port déjà utilisé; choose another local port')
 with (state/'server.log').open('ab') as log:
  child=subprocess.Popen([sys.executable,'-m','sate1_gui.cli','start','--no-browser','--port',str(args.port)],cwd=R,stdout=log,stderr=log,start_new_session=True)
  proc=psutil.Process(child.pid);record.write_text(json.dumps({'pid':child.pid,'created':proc.create_time(),'port':args.port}))
 url=f'http://127.0.0.1:{args.port}'
 for _ in range(40):
  if child.poll() is not None:raise SystemExit('Server failed; see local server.log')
  try:
   if urllib.request.urlopen(url+'/_stcore/health',timeout=1).read()==b'ok':print(url);return
  except Exception:pass
  time.sleep(.25)
 raise SystemExit('Server startup timed out; inspect local log')
if __name__=='__main__':main()
