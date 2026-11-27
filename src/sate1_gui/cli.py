"""Single entry point, portable without a Git checkout."""
import argparse,sys,os,subprocess,platform,shutil,json,threading,time,webbrowser
from pathlib import Path
from .common import ROOT,STATE,sha256,read_json,write_json,version

def verify():
    failures=[];checked=0;omitted=0
    inventory=read_json(ROOT/'vendor/INVENTORY.json')
    payload=[r['path'] for r in inventory if r['path'].endswith('.tar.gz') or r['path'].startswith('vendor/wheels/')]
    source_only=not any((ROOT/name).exists() for name in payload)
    for manifest in ('MANIFEST_SHA256.txt','evidence/SCIENCE_SHA256.txt'):
        p=ROOT/manifest
        if not p.exists():failures.append(manifest+':missing');continue
        for line in p.read_text().splitlines():
            if not line:continue
            digest,name=line.split(maxsplit=1);name=name.lstrip('*')
            if source_only and name in payload:omitted+=1;continue
            q=(ROOT/name).resolve()
            if not q.is_relative_to(ROOT.resolve()) or not q.is_file() or sha256(q)!=digest:failures.append(manifest+':'+name)
            checked+=1
    report={'verdict':'PASS' if not failures else 'FAIL','checked':checked,'failures':failures,'git_required':False,'payload_mode':'SOURCE_ONLY' if source_only else 'OFFLINE_BUNDLE','omitted_upstream_payload_files':omitted};print(json.dumps(report,indent=2));return bool(failures)

def doctor():
    imports={}
    for module in ('streamlit','plotly','numpy','scipy','numba','reedsolo','scapy','cryptography','audioop','playwright'):
        try:__import__(module);imports[module]='OK'
        except Exception as e:imports[module]=str(e)
    isolation='NOT_AVAILABLE'
    try:
        from .isolation import check
        isolation=check(STATE/'doctor/inbox',STATE/'doctor/output')
    except Exception as e:isolation=str(e)
    report={'platform':platform.platform(),'python':platform.python_version(),'python_executable':sys.executable,'scientific_checkpoint':version()['scientific_checkpoint'],'imports':imports,'tools':{n:shutil.which(n) for n in ('bwrap','tshark','wireshark','ffmpeg')},'receiver_isolation':isolation,'git_required':False,'listen':'127.0.0.1:8501','offline_after_setup':True}
    print(json.dumps(report,indent=2));return 0 if all(x=='OK' for x in imports.values()) and isolation=='ISOLATION_PASS' else 1

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['doctor','start','test','verify','voice','simulate']);p.add_argument('--port',type=int,default=8501);p.add_argument('--no-browser',action='store_true');p.add_argument('--seconds',type=float,default=1.);a=p.parse_args()
    if a.command=='doctor':raise SystemExit(doctor())
    if a.command=='verify':raise SystemExit(verify())
    if a.command=='test':
        command=[sys.executable,'-m','pytest','tests','tests_gui','-q','--junitxml='+str(STATE/'test-results.xml')]
        raise SystemExit(subprocess.call(command,cwd=ROOT))
    if a.command in ('voice','simulate'):
        from .jobs import start,DEFAULT
        print(start(dict(DEFAULT,scenario='voice' if a.command=='voice' else 'multiservice',seconds=38. if a.command=='voice' else a.seconds)));return
    if not 1024<=a.port<=65535:p.error('port 1024..65535')
    url=f'http://127.0.0.1:{a.port}';print('FR: Laboratoire local / EN: Local laboratory → '+url,flush=True)
    if not a.no_browser and (os.getenv('DISPLAY') or sys.platform=='darwin'):
        threading.Timer(3,lambda:webbrowser.open(url)).start()
    os.execv(sys.executable,[sys.executable,'-m','streamlit','run',str(ROOT/'gui/app.py'),'--server.address','127.0.0.1','--server.port',str(a.port),'--server.headless','true','--browser.gatherUsageStats','false','--server.fileWatcherType','none','--client.toolbarMode','minimal','--theme.base','dark','--theme.primaryColor','#D01F26','--theme.backgroundColor','#080C0D','--theme.secondaryBackgroundColor','#1E2124','--theme.textColor','#E8E8E5'])
if __name__=='__main__':main()
