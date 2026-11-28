"""Guided-tour transitions and real Streamlit rendering of retained evidence."""
import numpy as np
import wave
import pytest
from streamlit.testing.v1 import AppTest

from sate1_gui.common import ROOT, Translator, read_json
from sate1_gui.data import arrays, classifier_matrix
from sate1_gui.discovery import Tour, TITLES, modulation_scope


def test_tour_boundaries_manual_pause_and_end():
    tour = Tour(interval=8)
    tour.move(-1, 0)
    assert tour.step == 0 and not tour.playing
    tour.toggle(10)
    assert not tour.tick(17.9)
    assert tour.tick(18) and tour.step == 1
    # A background tab advances one page, never skips all the explanations.
    assert tour.tick(90) and tour.step == 2
    tour.move(-1, 91)
    assert tour.step == 1 and not tour.playing
    assert not tour.tick(100)
    tour.step = len(TITLES)-2
    tour.toggle(110)
    assert tour.tick(118) and tour.step == len(TITLES)-1 and not tour.playing
    tour.move(1, 119)
    assert tour.step == len(TITLES)-1
    tour.toggle(120)
    assert tour.step == 0 and tour.playing
    tour.toggle(121)
    assert not tour.playing


@pytest.mark.parametrize('language', ['FR','EN'])
@pytest.mark.parametrize('light', [False,True])
def test_entire_tour_then_expert_without_a_new_job(language, light, monkeypatch):
    from sate1_gui import jobs
    def forbidden(*args, **kwargs):
        pytest.fail('Discovery must never start a scientific job')
    monkeypatch.setattr(jobs, 'start', forbidden)
    app = AppTest.from_file(str(ROOT/'gui/app.py'), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == 'Découverte'
    app.selectbox(key='language').set_value(language).run()
    T=Translator(language)
    if light:
        app.radio(key='theme').set_value(T('Clair','Light')).run()
    assert app.button(key='discovery_previous').disabled
    for i,title in enumerate(TITLES):
        assert not app.exception
        assert app.subheader[0].value == T(*title)
        assert not app.session_state['discovery_tour'].playing
        assert 'simulation' not in [x.key for x in app.button]
        if i == 7:
            assert len(app.get('audio')) == 3
            assert any('six segments' in x.value for x in app.info)
        if i < len(TITLES)-1:
            app.button(key='discovery_next').click().run()
    assert app.button(key='discovery_next').disabled
    app.button(key='discovery_expert').click().run()
    assert not app.exception
    assert app.toggle(key='expert_mode').value
    assert app.title[0].value == '01 · '+T('Vue générale','Overview')
    assert len(app.radio(key='navigation').options) == 12
    app.toggle(key='expert_mode').set_value(False).run()
    assert app.subheader[0].value == T(*TITLES[-1])


def test_language_change_keeps_tour_progress_and_expert_stops_autoplay():
    app=AppTest.from_file(str(ROOT/'gui/app.py'),default_timeout=30).run()
    app.button(key='discovery_next').click().run()
    app.selectbox(key='language').set_value('EN').run()
    assert app.subheader[0].value == TITLES[1][1]
    app.button(key='discovery_play').click().run()
    assert app.session_state['discovery_tour'].playing
    app.toggle(key='expert_mode').set_value(True).run()
    assert not app.session_state['discovery_tour'].playing


def test_pedagogical_claims_match_frozen_evidence():
    z=arrays('results/r4/diagnostic_arrays.npz')
    assert len(np.unique(np.round(z['clean_symbols'],3))) == 4
    labels, matrix=classifier_matrix()
    row=matrix[labels.index('8PSK')]
    assert int(row.sum()) == 8
    assert row[labels.index('8PSK')] == 1
    assert row[labels.index('UNKNOWN')] == 7
    assert matrix.trace() == 33 and matrix.sum() == 40
    rs=arrays('figures/r4/rs_corrections.npz')
    assert np.count_nonzero(rs['full_iq']) == 0
    assert np.count_nonzero(rs['symbol_replay']) == 2
    for lang in ('FR','EN'):
        note=modulation_scope(Translator(lang))
        assert 'QPSK' in note and '8PSK' in note and '4 phases' in note
    root=ROOT/'artifacts/r3_voice_extension'
    for item in read_json(root/'dialogues_timing.json'):
        for direction in ('ab','ba'):
            with wave.open(str(root/f"reconstructed_wav/{item['id']}_{direction}.wav")) as wav:
                assert wav.getnframes()/wav.getframerate() == pytest.approx(item['dialogue_duration_seconds'],abs=1/8000)
