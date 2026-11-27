"""Real full-chain short runs and cooperative worker lifecycle, not mocked DSP."""
import time,os,subprocess,json,sys
from pathlib import Path
import pytest
from sate1_gui.common import ROOT,read_json

@pytest.fixture
def isolated_jobs(tmp_path,monkeypatch):
 from sate1_gui import jobs
 monkeypatch.setattr(jobs,'STATE',tmp_path/'state')
 return jobs

def wait_for(jobs,identifier,states,timeout=120):
 deadline=time.monotonic()+timeout
 while time.monotonic()<deadline:
  status=jobs.status(identifier)
  if status['state'] in states:return status
  time.sleep(.15)
 pytest.fail('Timed out: '+str(status))

def test_actual_short_chain_and_service_export(isolated_jobs):
 j=isolated_jobs;i=j.start(dict(j.DEFAULT,seconds=1.))
 s=wait_for(j,i,('completed','failed'));assert s['state']=='completed',s
 r=read_json(j.path(i)/'result.json');assert r['verdict']=='PASS'
 assert len(r['runs'])==2 and all(x['reference_bits']==2048000 and x['e1_exact'] and x['erased_bits']==0 for x in r['runs'])
 assert sum(x['services']['ip_packets'] for x in r['runs'])>20
 assert any(x['services']['http_bytes'] for x in r['runs'])
 assert len(list((j.path(i)/'RECEIVER').glob('*.wav')))==16
 assert 'TRANSMITTER' not in (j.path(i)/'MANIFEST_SHA256.txt').read_text()

def test_pause_resume_stop_real_worker(isolated_jobs):
 j=isolated_jobs;i=j.start(dict(j.DEFAULT,seconds=2.));j.control(i,'pause')
 s=wait_for(j,i,('paused','failed'));assert s['state']=='paused'
 initial=s['completed_bursts'];time.sleep(.4);assert j.status(i)['completed_bursts']==initial
 j.control(i,'resume');s=wait_for(j,i,('running','failed'));assert s['state']=='running'
 deadline=time.monotonic()+30
 while j.status(i)['completed_bursts']==initial and time.monotonic()<deadline:time.sleep(.2)
 assert j.status(i)['completed_bursts']>initial
 j.control(i,'stop');s=wait_for(j,i,('stopped','failed'));assert s['state']=='stopped' and s['verdict']=='NOT_COMPLETED'
 assert not (j.path(i)/'result.json').exists()

def test_failed_acquisition_preserves_erasures(isolated_jobs):
 j=isolated_jobs;i=j.start(dict(j.DEFAULT,seconds=.05,esn0_db=-5.))
 s=wait_for(j,i,('completed','failed'));assert s['state']=='completed',s
 r=read_json(j.path(i)/'result.json');assert r['verdict']=='PARTIAL'
 assert sum(x['erased_bits'] for x in r['runs'])>0
 for x in r['runs']:
  if x['erased_bits']:assert not x['continuous_crc_interpretation'] and not x['e1_exact']
