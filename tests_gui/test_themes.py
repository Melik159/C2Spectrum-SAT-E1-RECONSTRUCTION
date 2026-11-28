"""Presentation regressions: contrast, recorded values and readable figure text."""
import hashlib
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import pytest

from sate1_gui import theme, plots
from sate1_gui.common import Translator, ROOT


def test_wcag_reference_pairs_without_threshold_rounding():
    assert theme.contrast('#000000','#FFFFFF') == 21
    assert theme.contrast('#777777','#FFFFFF') == pytest.approx(4.478089453577214)
    assert theme.contrast('#777777','#FFFFFF') < 4.5
    assert theme.contrast(theme.RED,theme.ANTHRACITE) < 4.5
    assert theme.contrast(theme.RED,theme.OFF_WHITE) < 4.5


@pytest.mark.parametrize('dark',[True,False])
def test_semantic_text_and_control_contrast(dark):
    t=theme.tokens(dark)
    assert t.accent == '#D01F26'
    for surface in (t.background,t.surface):
        assert theme.contrast(t.foreground,surface) >= 4.5
        assert theme.contrast(t.muted,surface) >= 4.5
        assert theme.contrast(t.border,surface) >= 3
        assert theme.contrast(t.accent,surface) >= 3
    assert theme.tokens(True).background=='#080C0D'
    assert theme.tokens(True).surface=='#1E2124'
    assert theme.tokens(False).surface=='#E8E8E5'


@pytest.mark.parametrize('dark',[True,False])
@pytest.mark.parametrize('kind',['line','scatter','heatmap','geometry','waterfall'])
def test_plot_styles_preserve_all_measurements_and_csv(dark,kind):
    T=Translator('FR');t=theme.tokens(dark)
    if kind=='line':f=plots.line(T,[('A',[0,1,2],[2.,3.,4.]),('B',[0,1,2],[3.,2.,1.])],'X','Y',dark=dark)
    elif kind=='scatter':f=plots.scatter(T,np.array([1+1j,-1-1j]),'IQ',dark)
    elif kind=='heatmap':f=plots.heat(T,np.array([[0,1],[2,3]]),'X','Y',dark=dark)
    elif kind=='geometry':f=go.Figure(go.Scatter3d(x=[1,2],y=[2,3],z=[3,4]))
    else:f=go.Figure(go.Waterfall(x=['A','B'],y=[12,-4],measure=['relative','total']))
    f.add_annotation(x=1,y=1,text='Recorded label')
    before=[{a:np.asarray(getattr(trace,a)).copy() for a in ('x','y','z') if hasattr(trace,a) and getattr(trace,a) is not None} for trace in f.data]
    csv=plots.figure_csv(f)
    theme.plot(f,dark)
    for trace,values in zip(f.data,before):
        for key,v in values.items():np.testing.assert_array_equal(getattr(trace,key),v)
    assert plots.figure_csv(f)==csv
    assert f.layout.annotations[0].text=='Recorded label'
    assert theme.contrast(f.layout.font.color,f.layout.paper_bgcolor)>=4.5
    assert theme.contrast(f.layout.hoverlabel.font.color,f.layout.hoverlabel.bgcolor)>=4.5
    assert f.layout.annotations[0].font.color==t.foreground
    assert f.layout.annotations[0].bgcolor==t.surface
    templates=[tr.hovertemplate for tr in f.data]
    theme.plot(f,dark)
    assert templates==[tr.hovertemplate for tr in f.data]
    if kind in ('line','scatter'):
        assert all(theme.contrast(tr.marker.color,t.background)>=3 and tr.marker.opacity==1 for tr in f.data)


def test_theme_css_uses_tokens_and_no_external_assets():
    css=Path(theme.__file__).with_name('theme.css').read_text()
    assert '#' not in css
    assert 'http' not in css and '@import' not in css
    for name in ('background','surface','foreground','muted','border','accent'):
        assert '--c2-'+name in theme.stylesheet(True)
    for selector in ('summary:hover','button:disabled','input::placeholder','[role="option"]',
                     '[role="tooltip"]',':focus-visible','::selection'):
        assert selector in css


def test_scientific_plot_factory_and_sources_remain_frozen():
    rows=(ROOT/'evidence/SCIENCE_SHA256.txt').read_text().splitlines()
    checked=0
    for line in rows:
        digest,name=line.split(maxsplit=1)
        if name.startswith('src/'):
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
            checked+=1
    assert checked>20


@pytest.mark.parametrize('dark',[True,False])
def test_language_switch_preserves_theme(dark):
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(ROOT/'gui/app.py'),default_timeout=30).run()
    if not dark:app.radio(key='theme').set_value('Clair').run()
    app.selectbox(key='language').set_value('EN').run()
    assert not app.exception
    assert app.radio(key='theme').value == ('Dark' if dark else 'Light')
    app.selectbox(key='language').set_value('FR').run()
    assert not app.exception
    assert app.radio(key='theme').value == ('Sombre' if dark else 'Clair')
