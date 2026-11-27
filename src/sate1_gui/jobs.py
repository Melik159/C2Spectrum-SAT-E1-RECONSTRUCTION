"""Persisted local workers; the web process never runs the modem."""
from __future__ import annotations
import os,sys,subprocess,uuid,math
from pathlib import Path
from .common import ROOT,STATE,read_json,write_json,now,version
STATES=('queued','running','paused','stopping','stopped','completed','failed')
DEFAULT={'scenario':'multiservice','seconds':1.,'esn0_db':12.,'awgn':True,'cfo_hz':5000.,'delay':3.25,'iq_gain':.02,'dc':.002,'seed':4710000}

def validate(config):
    if set(config)!=set(DEFAULT):raise ValueError('invalid_config_keys')
    c=dict(config)
    if c['scenario'] not in ('multiservice','voice'):raise ValueError('invalid_scenario')
    for key,lo,hi in [('seconds',.05,300),('esn0_db',-5,40),('cfo_hz',-90000,90000),('delay',0,100),('iq_gain',-.3,.3),('dc',-.3,.3)]:
        value=float(c[key])
        if not math.isfinite(value) or not lo<=value<=hi:raise ValueError('invalid_'+key)
        c[key]=value
    if type(c['awgn']) is not bool:raise ValueError('invalid_awgn')
    if type(c['seed']) is not int or not 0<=c['seed']<2**31:raise ValueError('invalid_seed')
    if c['scenario']=='voice' and c['seconds']!=38:raise ValueError('voice_duration_fixed')
    return c

def path(identifier):
    if not identifier.startswith('R5-') or '/' in identifier or '..' in identifier:raise ValueError('invalid_job_id')
    return STATE/'jobs'/identifier

def status(identifier):
    p=path(identifier);d=read_json(p/'status.json')
    if d['state'] in ('queued','running','paused','stopping') and (p/'pid.json').exists():
        pid=read_json(p/'pid.json')['pid']
        try:os.kill(pid,0)
        except ProcessLookupError:
            d.update(state='failed',error='worker_exited',updated=now());write_json(p/'status.json',d)
    return d

def list_jobs():
    base=STATE/'jobs'
    items=[status(p.name) for p in base.glob('R5-*') if (p/'status.json').exists()]
    # Directory mtime changes whenever an atomic progress receipt is replaced.
    # Stable creation order prevents the selectbox from resetting to another job.
    return sorted(items,key=lambda s:s['created'],reverse=True)

def start(config):
    c=validate(config)
    if sum(r['state'] in ('queued','running','paused','stopping') for r in list_jobs())>=2:raise ValueError('two_jobs_maximum')
    identifier='R5-'+str(uuid.uuid4());p=path(identifier);p.mkdir(parents=True)
    write_json(p/'config.json',c);write_json(p/'engine.json',version())
    write_json(p/'control.json',{'action':'run'})
    write_json(p/'status.json',{'id':identifier,'state':'queued','progress':0.,'created':now(),'updated':now(),'completed_bursts':0,'verdict':'NOT_RUN','config':c})
    env=os.environ.copy();env['PYTHONPATH']=str(ROOT/'src');env['SATE1_GUI_STATE']=str(STATE);env['NUMBA_CACHE_DIR']=str(STATE/'numba')
    with (p/'worker.log').open('wb') as log:
        child=subprocess.Popen([sys.executable,'-m','sate1_gui.worker',identifier],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write_json(p/'pid.json',{'pid':child.pid});return identifier

def control(identifier,action):
    if action not in ('pause','resume','stop'):raise ValueError('invalid_action')
    current=status(identifier)
    if current['state'] in ('completed','failed','stopped'):return current
    write_json(path(identifier)/'control.json',{'action':{'pause':'pause','resume':'run','stop':'stop'}[action],'updated':now()})
    return current
