"""Temporal views must remain anchored to received bytes and causal records."""
import gzip
import io
import wave
import numpy as np
import pytest
from streamlit.testing.v1 import AppTest
from sate1_gui.common import ROOT, Translator
from sate1_gui.data import arrays, receiver_path, records
from sate1_gui import temporal


@pytest.mark.parametrize('identifier,cursor',[('historical_1',.22),('r3_10',3.333),('r3_60',59.999),('r3_300',299.999),('voice_38',37.501)])
@pytest.mark.parametrize('direction',['ab','ba'])
def test_raster_is_exact_receiver_bytes_at_absolute_frame_indices(identifier,cursor,direction):
    start,frames=temporal.frame_window(identifier,direction,cursor)
    with gzip.open(receiver_path(identifier,direction),'rb') as f:
        f.seek(start*32);raw=f.read(len(frames)*32)
    assert frames.tobytes()==raw and 1<=len(frames)<=64 and start%16==0
    assert start+len(frames)-1<=int(cursor*8000)
    fig,other,actual=temporal.raster_figure(identifier,direction,cursor,16,Translator('FR'),False)
    assert other==start and np.array_equal(actual,frames)
    assert np.array_equal(np.packbits(fig.data[0].z,axis=1),frames)


def test_activity_aggregation_and_event_markers_are_recorded():
    times,values,bounds,resolution=temporal.activity_view('r3_300','ba',300,150)
    original=arrays('gui/data/r3_300/activity.npz')['ba']
    assert len(times)<=160 and bounds==(0,300) and resolution==pytest.approx(1.88)
    assert np.allclose(values[:,0],original[:,:188].mean(axis=1))
    fig,_=temporal.overview_figure('r3_10','ab',10,.25,16,Translator('EN'),True)
    source=[v for k in ('ss7','ip') for v in records('r3_10')[k] if v['direction']=='ab']
    assert sorted(fig.data[2].x)==sorted(v['time'] for v in source)


def test_sms_assembly_is_not_shown_before_last_segment(monkeypatch):
    saved={'ss7':[{'time':1.,'direction':'ab','sms':{},'tcap':{'transaction_id':1}},
                  {'time':2.,'direction':'ab','sms':{},'tcap':{'transaction_id':2}}],
           'messages':[{'time':1.,'direction':'ab','transactions':[1,2],'text':'joined','complete':True}]}
    monkeypatch.setattr(temporal,'records',lambda _:saved)
    assert temporal.messages_at('x','ab',1.999)==[]
    assert temporal.messages_at('x','ba',3)==[]
    assert temporal.messages_at('x','ab',2)[0]['available_time']==2


def test_circuit_events_include_both_directions_but_not_future():
    rows=temporal.channel_events('r3_10','ab',1,.1)
    assert [v['isup']['message'] for v in rows]==['IAM','ACM']
    assert {v['direction'] for v in rows}=={'ab','ba'}
    assert not temporal.channel_events('voice_38','ab',17,38)
    assert not temporal.messages_at('voice_38','ab',38)
    assert all(v['direction']=='ab' and v['time']<=.4 for v in temporal.channel_events('r3_10','ab',16,.4))


@pytest.mark.parametrize('points',[[],[{}],[{'customdata':[32,1]}],[{'customdata':[1,float('nan')]}],[{'customdata':['bad',1]}]])
def test_invalid_clicks_cannot_change_selection(points):
    assert temporal.selection(points,10) is None


def test_click_selection_and_audio_boundaries():
    assert temporal.selection([{'customdata':[16,4.25]}],10)==(16,4.25)
    assert temporal.selection([{'customdata':[1,11]}],10)==(1,10)
    pcm,wav=temporal.pcm_window('voice_38','ab',1,1.,1.)
    with wave.open(io.BytesIO(wav),'rb') as f:
        assert f.getframerate()==8000 and f.getnchannels()==1 and f.getnframes()==8000
        assert f.readframes(8000)==pcm.tobytes()
    assert np.any(pcm!=0)
    with pytest.raises(ValueError):temporal.e1_frames('r3_10','ab',0,8001)
    with pytest.raises(ValueError):temporal.pcm_window('r3_10','ab',16,0,1)


def test_reemitted_plot_selection_does_not_rewind_or_pause_playback(monkeypatch):
    from sate1_gui import temporal_view
    store={'map':{'selection':{'points':[{'customdata':[16,.5]}]}}}
    monkeypatch.setattr(temporal_view.st,'session_state',store)
    e={'id':'r3_10','duration':10}
    temporal_view.choose_point(e,'map')
    p=temporal_view.clock(e);assert p.position==.5 and p.state=='paused'
    p.state='playing';p.position=2.
    temporal_view.choose_point(e,'map')
    assert p.position==2. and p.state=='playing'


@pytest.mark.parametrize('lang',['FR','EN'])
@pytest.mark.parametrize('light',[False,True])
def test_explorer_navigation_is_bilingual_and_never_starts_modem(lang,light,monkeypatch):
    from sate1_gui import jobs
    monkeypatch.setattr(jobs,'start',lambda *_:pytest.fail('Explorer started a simulation'))
    app=AppTest.from_file(str(ROOT/'gui/app.py'),default_timeout=30).run()
    app.selectbox(key='language').set_value(lang).run();T=Translator(lang)
    if light:app.radio(key='theme').set_value(T('Clair','Light')).run()
    app.toggle(key='expert_mode').set_value(True).run()
    app.selectbox(key='experiment').set_value('r3_10').run()
    app.radio(key='navigation').set_value(5).run()
    app.slider(key='temporal_seek_r3_10').set_value(.5).run()
    assert app.session_state['playback_r3_10'].position==0.
    app.button(key='temporal_apply_seek').click().run()
    for ts in (0,1,16,17,31):
        app.selectbox(key='temporal_ts_r3_10').set_value(ts).run()
        assert not app.exception
        assert len(app.get('plotly_chart'))>=2
        assert app.session_state['playback_r3_10'].position==.5
        if ts==1:assert len(app.get('audio'))==1
    app.radio(key='navigation').set_value(4).run()
    assert not app.exception and len(app.get('plotly_chart'))==2
    app.selectbox(key='experiment').set_value('voice_38').run()
    assert any('six segments' in v.value for v in app.info)
    app.selectbox(key='experiment').set_value('monte_carlo').run()
    assert not app.exception and not app.get('plotly_chart')


@pytest.mark.parametrize('dark',[False,True])
def test_heatmap_selection_contrasts_with_actual_data_colours(dark):
    from sate1_gui import theme
    for fig in (temporal.overview_figure('r3_10','ab',10,.5,16,Translator('EN'),dark)[0],
                temporal.raster_figure('r3_10','ab',.5,16,Translator('EN'),dark)[0]):
        for shape in fig.layout.shapes:
            assert theme.contrast(shape.line.color,theme.GRAPHITE)>=3
            assert theme.contrast(shape.line.color,theme.RED)>=3
            assert theme.contrast(shape.line.color,theme.GRAY)>=3


def test_long_corpus_messages_are_ordered_by_completed_reassembly():
    rows=temporal.messages_at('r3_60','ab',60.)
    assert len(rows)==len([v for v in records('r3_60')['messages'] if v['direction']=='ab'])
    assert [v['available_time'] for v in rows]==sorted(v['available_time'] for v in rows)
    assert rows[0]['available_time']==.320125
