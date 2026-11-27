import io,json,hashlib,wave
from pathlib import Path
import numpy as np
import pytest
from sate1_gui.common import ROOT,Translator,version,sha256
from sate1_gui import data,plots,jobs
from sate1_gui.replay import Playback

@pytest.mark.parametrize('language',['FR','EN'])
def test_plot_labels_and_exports(language):
 t=Translator(language);f=plots.line(t,[(t('Mesure','Measurement'),[0,1],[2,3])],t('Temps (s)','Time (s)'),t('Amplitude','Amplitude'))
 assert f.layout.xaxis.title.text==('Temps (s)' if language=='FR' else 'Time (s)')
 assert f.layout.xaxis.title.text in f.data[0].hovertemplate
 assert b'2' in plots.figure_csv(f)
 assert 'plotly.js' in f.to_html(include_plotlyjs=True)

def test_replay_clock():
 p=Playback(10);p.action('play',100);assert p.tick(102)==2
 p.action('pause',102);assert p.tick(109)==2
 p.action('resume',110);p.action('speed',111,2.);assert p.tick(113)==7
 p.action('seek',113,9);assert p.tick(114)==10 and p.state=='ended'
 p.action('reset',115);assert p.position==0 and p.state=='stopped'
 p.action('play',116);p.action('stop',118);assert p.position==0

@pytest.mark.parametrize('identifier',['historical_1','r3_10','r3_60','r3_300','voice_38'])
def test_receiver_artifacts(identifier):
 r=data.records(identifier);assert r['receiver_only']
 for path,digest in r['source_hashes'].items():assert sha256(ROOT/path)==digest
 for d in ('ab','ba'):
  w=data.e1_window(identifier,d,.04,.01);assert w.shape==(80,32)
 for kind in ('ss7','ip','ppp'):
  p=data.allowed_capture(identifier,kind);assert p.read_bytes()[:4]==b'\x0a\x0d\x0d\x0a'
  c=json.loads((p.parent/'capture_checks.json').read_text())[kind];assert c['returncode']==0 and sha256(p)==c['sha256']

@pytest.mark.parametrize('identifier,kind',[('../TRANSMITTER','ip'),('voice_38','tls_keys'),('missing','ip')])
def test_capture_allowlist(identifier,kind):
 with pytest.raises(ValueError):data.allowed_capture(identifier,kind)

def test_voice_corpus_stereo_and_integrity():
 root=ROOT/'artifacts/r3_voice_extension'
 for i in range(1,9):
  a=root/f'reconstructed_wav/conversation_{i:02d}_ab.wav';b=root/f'reconstructed_wav/conversation_{i:02d}_ba.wav';rate,x=data.wav_data(a);_,y=data.wav_data(b)
  with wave.open(io.BytesIO(data.stereo_wav(a,b)),'rb') as f:
   assert f.getframerate()==8000 and f.getnchannels()==2
   z=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
  assert np.array_equal(z[:len(x),0],x[:,0]) and np.array_equal(z[:len(y),1],y[:,0])
  for d in ('ab','ba'):assert (root/f'reference_alaw/conversation_{i:02d}_{d}.alaw').read_bytes()==(root/f'reconstructed_alaw/conversation_{i:02d}_{d}.alaw').read_bytes()

def test_known_scope_and_version_without_git():
 assert version()['scientific_checkpoint']=='9b68a9e'
 assert data.experiment('voice_38')['segments']==6
 assert data.experiment('monte_carlo')['domain']=='symbol_domain'
 assert data.experiment('r3_300')['duration']==300

@pytest.mark.parametrize('changes',[{'seconds':0},{'seconds':float('nan')},{'cfo_hz':100000},{'seed':True},{'scenario':'voice','seconds':1},{'awgn':1}])
def test_invalid_simulation_config(changes):
 with pytest.raises(ValueError):jobs.validate(dict(jobs.DEFAULT,**changes))

def test_original_engine_unchanged():
 for p,digest in version()['engine_sha256'].items():assert sha256(ROOT/p)==digest

def test_no_tls_secret_data_export():
 for p in (ROOT/'gui/data').rglob('*'):
  if p.is_file():assert not any(s in p.name.lower() for s in ('keylog','private_key','plaintext','secret'))

@pytest.mark.parametrize('language',['FR','EN'])
def test_localized_report_preserves_partial_and_erasure(language):
 from sate1_gui.reports import execution_report
 result={'config':dict(jobs.DEFAULT,seconds=38),'verdict':'PARTIAL','segments':6,'acquisition_restarts_between_segments':True,'wall_seconds':4.,'runs':[{'direction':'ab','reference_bits':100,'bit_errors':0,'erased_bits':100,'crc_errors':0,'rss_kib':1000,'receiver_sha256':'abc'}]}
 text=execution_report('R5-test',result,language)
 assert text.count('PARTIAL')==2 and '100' in text
 assert ('six segments' in text) and ('TLS' in text)

def test_job_order_is_stable_during_progress(tmp_path,monkeypatch):
 from sate1_gui.common import write_json
 monkeypatch.setattr(jobs,'STATE',tmp_path)
 for name,created in [('R5-old','2026-01-01'),('R5-new','2026-01-02')]:
  p=jobs.path(name);p.mkdir(parents=True);write_json(p/'status.json',{'id':name,'created':created,'state':'completed'})
 write_json(jobs.path('R5-old')/'updated.json',{'progress':1})
 assert [s['id'] for s in jobs.list_jobs()]==['R5-new','R5-old']

def test_replay_uses_actual_receiver_window():
 first=data.e1_window('voice_38','ab',0.,.04)
 active=data.e1_window('voice_38','ab',1.,.04)
 assert not np.array_equal(first[:,1],active[:,1])
 assert first.shape==active.shape==(320,32)

def test_portable_receiver_isolation(tmp_path):
 from sate1_gui.isolation import check
 assert check(tmp_path/'inbox',tmp_path/'output')=='ISOLATION_PASS'

def test_confusion_labels_against_original_failures():
 labels,matrix=data.classifier_matrix()
 original=json.loads((ROOT/'results/r3/8psk_analysis.json').read_text())
 assert labels==('BPSK','QPSK','8PSK','UNKNOWN')
 assert matrix.sum()==original['frozen_cases']==40
 assert matrix[labels.index('8PSK'),labels.index('UNKNOWN')]==len(original['original_failures'])==7
 assert all(row['original']=='UNKNOWN' and row['truth']=='8PSK' for row in original['original_failures'])
 assert int(np.trace(matrix))==33
