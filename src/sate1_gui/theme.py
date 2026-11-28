"""C2Spectrum presentation tokens; never changes retained measurements.

Text uses foreground/muted, not the brand accent: Signal Red has only 3.01:1
on Anthracite and 4.38:1 on Off White. Native canvas tables cannot inherit CSS;
the results view therefore uses accessible HTML tables with sorting/filtering.
"""
from dataclasses import dataclass, asdict
import hashlib
import html
import json
from pathlib import Path

import streamlit as st

GRAPHITE = '#080C0D'
ANTHRACITE = '#1E2124'
TECHNICAL = '#3A3F44'
OFF_WHITE = '#E8E8E5'
RED = '#D01F26'
WHITE = '#FFFFFF'
GRAY = '#858B8F'


@dataclass(frozen=True)
class Theme:
    background: str
    surface: str
    foreground: str
    muted: str
    border: str
    accent: str = RED


THEMES = {
    'dark': Theme(GRAPHITE, ANTHRACITE, OFF_WHITE, GRAY, GRAY),
    'light': Theme(WHITE, OFF_WHITE, GRAPHITE, TECHNICAL, TECHNICAL),
}


def current_dark():
    return st.session_state.get('theme', 'Sombre') in ('Sombre', 'Dark')


def language_changed():
    """Keep the user's appearance when the radio labels change language."""
    dark=current_dark();fr=st.session_state.get('language','FR')=='FR'
    st.session_state.theme=('Sombre' if fr else 'Dark') if dark else ('Clair' if fr else 'Light')


def tokens(dark=True):
    return THEMES['dark' if dark else 'light']


def contrast(a, b):
    def luminance(color):
        rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
        return sum(w * (c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4)
                   for w, c in zip((.2126, .7152, .0722), rgb))
    x, y = luminance(a), luminance(b)
    return (max(x, y)+.05)/(min(x, y)+.05)


def stylesheet(dark):
    values = ';'.join('--c2-'+k+':'+v for k,v in asdict(tokens(dark)).items())
    return ':root {'+values+';color-scheme:'+('dark' if dark else 'light')+';}\n'+Path(__file__).with_name('theme.css').read_text()


def apply(dark):
    st.html('<style>'+stylesheet(dark)+'</style>')


def plot(fig, dark=None):
    """Style only; preserve all coordinates, scalar arrays and recorded labels."""
    t = tokens(current_dark() if dark is None else dark)
    series = [t.accent, t.muted, t.foreground]
    axis = dict(color=t.foreground, tickfont=dict(color=t.foreground),
                title_font=dict(color=t.foreground), gridcolor=t.border,
                linecolor=t.border, zerolinecolor=t.border)
    fig.update_layout(paper_bgcolor=t.background, plot_bgcolor=t.background,
                      font=dict(color=t.foreground), title_font_color=t.foreground,
                      colorway=series, legend=dict(font_color=t.foreground,
                      bgcolor=t.background, bordercolor=t.border),
                      hoverlabel=dict(bgcolor=t.surface, bordercolor=t.border,
                                      font=dict(color=t.foreground, size=13)),
                      modebar=dict(bgcolor=t.surface, color=t.foreground, activecolor=t.foreground))
    fig.update_xaxes(**axis);fig.update_yaxes(**axis)
    for annotation in fig.layout.annotations:
        annotation.update(font_color=t.foreground, bgcolor=t.surface, bordercolor=t.accent)
    for i, trace in enumerate(fig.data):
        if trace.type in ('scatter', 'scattergl'):
            trace.update(line_color=series[i % 3], marker_color=series[i % 3], marker_opacity=1,
                         hoverlabel=dict(bgcolor=t.surface, bordercolor=t.border,
                                         font_color=t.foreground))
            # Plotly paints <extra> names in the series color, bypassing the
            # hover font. Keep the name in the readable main label instead.
            if trace.hovertemplate and '<extra>%{fullData.name}</extra>' in trace.hovertemplate:
                trace.hovertemplate='%{fullData.name}<br>'+trace.hovertemplate.split('<extra>')[0]+'<extra></extra>'
        elif trace.type == 'scatter3d':
            trace.update(line_color=t.accent, marker_color=t.accent,
                         hovertemplate='%{fullData.name}<br>X: %{x}<br>Y: %{y}<br>Z: %{z}<extra></extra>')
            fig.update_layout(scene=dict(bgcolor=t.background,
                **{a:dict(backgroundcolor=t.surface, color=t.foreground,
                          gridcolor=t.border, showbackground=True,
                          title_font_color=t.foreground, tickfont_color=t.foreground)
                   for a in ('xaxis','yaxis','zaxis')}))
        elif trace.type == 'heatmap':
            # Continuous measurement scale, unchanged endpoints and data values.
            trace.update(colorscale=[[0,GRAPHITE],[.5,GRAY],[1,RED]],
                         colorbar=dict(tickfont_color=t.foreground,
                                       title_font_color=t.foreground, outlinecolor=t.border))
        elif trace.type == 'waterfall':
            trace.update(increasing_marker_color=t.muted, decreasing_marker_color=t.accent,
                         totals_marker_color=t.foreground, connector_line_color=t.border,
                         hovertemplate='%{x}<br>%{y}<extra></extra>')
    return fig


def table(frame, T):
    """Read-only data, browser-local sort/filter, full CSV and fullscreen export.

    All cell content is escaped. Sorting changes display order only, never the
    underlying dataframe, CSV, evaluator records or scientific artifacts.
    """
    csv = frame.to_csv(index=False).encode('utf-8')
    ident = 'c2-table-'+hashlib.sha256(csv).hexdigest()[:16]
    headers = ''.join('<th scope="col" aria-sort="none"><button type="button" '
                      'title="'+html.escape(T('Trier cette colonne','Sort this column'))+'">'
                      +html.escape(str(c))+'</button></th>' for c in frame.columns)
    rows = ''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>'
                   for row in frame.itertuples(index=False, name=None))
    st.html('<section class="c2-table-panel" id="'+ident+'">'
            '<div class="c2-table-controls"><label>'+T('Filtrer le tableau','Filter table')+
            '<input type="search" placeholder="'+T('Rechercher…','Search…')+'"></label>'
            '<button type="button" data-c2-fullscreen data-exit="'+T('Quitter le plein écran','Exit fullscreen')+'">'+T('Plein écran','Fullscreen')+'</button></div>'
            '<div class="c2-table-scroll" tabindex="0" role="region" aria-label="'+
            T('Tableau de résultats, défilement possible','Results table, scrollable')+'">'
            '<table class="c2-table"><thead><tr>'+headers+'</tr></thead><tbody>'+rows+
            '</tbody></table></div><output aria-live="polite"></output></section>'+
            '<script>'+Path(__file__).with_name('table.js').read_text().replace('__TABLE_ID__',json.dumps(ident))+'</script>',
            unsafe_allow_javascript=True)
    st.download_button(T('Exporter le tableau CSV','Export table CSV'),csv,ident+'.csv','text/csv',key=ident+'-csv')
