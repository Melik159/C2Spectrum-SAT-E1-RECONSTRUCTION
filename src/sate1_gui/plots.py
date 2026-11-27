"""Interactive views of recorded arrays; no invented measurements."""
import io
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import signal
RED='#D01F26';MUTED='#858B8F';WHITE='#E8E8E5';DARK='#080C0D'

def finish(fig,T,x='',y='',title='',dark=True):
    fg=WHITE if dark else DARK;bg=DARK if dark else '#FFFFFF'
    fig.update_layout(template='none',title=title,paper_bgcolor=bg,plot_bgcolor=bg,font=dict(family='Inter, Noto Sans, Arial',color=fg,size=13),colorway=[RED,MUTED,WHITE if dark else '#3A3F44',RED,MUTED],margin=dict(l=55,r=30,t=50,b=55),height=420,legend=dict(orientation='h',y=1.1),xaxis=dict(title=x,automargin=True,title_standoff=15,gridcolor='#3A3F44' if dark else '#E8E8E5',zeroline=False),yaxis=dict(title=y,automargin=True,title_standoff=15,gridcolor='#3A3F44' if dark else '#E8E8E5',zeroline=False),hoverlabel=dict(font_size=13))
    for trace in fig.data:
        if trace.type in ('scatter','scattergl'):
            trace.hovertemplate=x+': %{x:.5g}<br>'+y+': %{y:.5g}<extra>%{fullData.name}</extra>'
        elif trace.type=='heatmap':trace.hovertemplate=x+': %{x}<br>'+y+': %{y}<br>%{z:.5g}<extra></extra>'
    return fig

def line(T,series,xlabel,ylabel,title='',dark=True,log=False):
    f=go.Figure()
    for i,(name,x,y) in enumerate(series):
        f.add_trace(go.Scattergl(x=np.asarray(x),y=np.asarray(y),name=name,mode='lines' if len(x)>40 else 'lines+markers',line=dict(dash='dash' if i==3 else 'dot' if i==4 else 'solid')))
    finish(f,T,xlabel,ylabel,title,dark)
    if log:f.update_yaxes(type='log')
    return f

def heat(T,z,xlabel,ylabel,title='',dark=True,x=None,y=None,zlabel=''):
    f=go.Figure(go.Heatmap(z=z,x=x,y=y,colorscale=[[0,'#080C0D'],[.5,'#858B8F'],[1,'#D01F26']],colorbar=dict(title=zlabel)))
    return finish(f,T,xlabel,ylabel,title,dark)

def scatter(T,values,title,dark=True):
    values=np.asarray(values).ravel()[:12000]
    f=go.Figure(go.Scattergl(x=values.real,y=values.imag,mode='markers',marker=dict(size=3,opacity=.4,color=RED),name=title))
    finish(f,T,T('En phase I','In-phase I'),T('Quadrature Q','Quadrature Q'),title,dark);f.update_yaxes(scaleanchor='x',scaleratio=1);return f

def iq_series(T,z,fs,dark=True):
    step=max(1,len(z)//5000);z=z[::step];t=np.arange(len(z))*step/fs*1e3
    return line(T,[('I',t,z.real),('Q',t,z.imag),(T('Enveloppe','Envelope'),t,np.abs(z))],T('Temps (ms)','Time (ms)'),T('Amplitude normalisée','Normalized amplitude'),dark=dark)

def spectrum(T,z,fs,kind,dark=True):
    if kind=='FFT':f=np.fft.fftshift(np.fft.fftfreq(len(z),1/fs));p=np.abs(np.fft.fftshift(np.fft.fft(z)))**2/(fs*len(z))
    else:f,p=signal.welch(z,fs=fs,nperseg=min(2048,len(z)),return_onesided=False);f=np.fft.fftshift(f);p=np.fft.fftshift(p)
    return line(T,[(kind,f/1e6,10*np.log10(np.maximum(p,1e-20)))],T('Fréquence (MHz)','Frequency (MHz)'),T('DSP (dB/Hz, normalisée)','PSD (dB/Hz, normalized)'),dark=dark)

def waveform(T,rate,x,y,dark=True):
    step=max(1,len(x)//5000);n=min(len(x),len(y));t=np.arange(0,n,step)/rate
    return line(T,[(T('Référence A-law décodée','Decoded A-law reference'),t,x[:n:step,0]),(T('Reconstruction','Reconstruction'),t,y[:n:step,0])],T('Temps (s)','Time (s)'),T('Amplitude PCM16','PCM16 amplitude'),dark=dark)

def spectrogram(T,rate,x,dark=True,title=''):
    f,t,z=signal.spectrogram(x[:,0].astype(float),fs=rate,nperseg=256,noverlap=128)
    return heat(T,10*np.log10(z+1e-12),T('Temps (s)','Time (s)'),T('Fréquence (Hz)','Frequency (Hz)'),title,dark,x=t,y=f,zlabel='dB')

def figure_csv(fig):
    rows=[]
    for i,tr in enumerate(fig.data):
        if tr.type=='heatmap':
            z=np.asarray(tr.z);xx=np.arange(z.shape[1]) if tr.x is None else tr.x;yy=np.arange(z.shape[0]) if tr.y is None else tr.y
            rows.extend({'series':i,'x':xx[c],'y':yy[r],'z':float(z[r,c])} for r in range(z.shape[0]) for c in range(z.shape[1]))
        elif tr.x is not None and tr.y is not None:
            rows.extend({'series':str(tr.name or i),'x':a,'y':b} for a,b in zip(tr.x,tr.y))
    return pd.DataFrame(rows).to_csv(index=False).encode('utf8')
