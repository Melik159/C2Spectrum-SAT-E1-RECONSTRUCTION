"""Read-only temporal inspection of retained receiver E1 and decoded records.

Activity is byte variation, not service recognition. Protocols come from the
separate retained dissections. No transmitter file or TLS secret is consulted.
"""
import gzip
import io
import math
import wave

import audioop
import numpy as np
import plotly.graph_objects as go

from e1.g704 import monitor
from .data import arrays, e1_window, experiment, records, receiver_path
from . import plots, theme


def role(ts, T):
    if ts == 0: return T('Sync / CRC-4', 'Sync / CRC-4')
    if 1 <= ts <= 8: return T('Phonie', 'Voice')
    if ts == 16: return 'SS7 / SMS'
    if 17 <= ts <= 24: return 'PPP / IP'
    return T('Réserve', 'Reserved')


def selection(points, duration):
    """Validate browser data before allowing it to select a time or channel."""
    if not points: return None
    try:
        ts, instant = points[-1]['customdata'][:2]
        if isinstance(ts, bool) or float(ts) != int(ts): return None
        ts, instant = int(ts), float(instant)
        if not 0 <= ts < 32 or not math.isfinite(instant): return None
        return ts, min(float(duration), max(0., instant))
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return None


def signal_label(row):
    if 'isup' in row:
        return 'ISUP '+row['isup']['message']+' · CIC '+str(row['isup']['cic'])
    if 'sms' in row:
        return 'MAP / SMS · '+row['sms'].get('encoding', '')
    li = row.get('mtp2', {}).get('li')
    return 'MTP2 · '+('FISU' if li == 0 else 'LSSU' if li in (1, 2) else 'MSU')


def channel_events(identifier, direction, ts, until):
    r = records(identifier)
    if 17 <= ts <= 24:
        rows = r['ip']
    elif ts == 16:
        rows = r['ss7']
    elif 1 <= ts <= 8:
        # Call establishment spans both directions. Do not filter out the answer.
        return [v for v in r['ss7'] if v['time'] <= until and
                v.get('isup', {}).get('timeslot', v.get('isup', {}).get('cic')) == ts]
    else:
        return []
    return [v for v in rows if v['direction'] == direction and v['time'] <= until]


def messages_at(identifier, direction, until):
    """Do not reveal an assembled SMS at the timestamp of its first segment."""
    r = records(identifier)
    units = [v for v in r['ss7'] if 'sms' in v and v['direction'] == direction]
    visible = []
    for msg in r['messages']:
        if msg['direction'] != direction: continue
        ids = set(map(str, msg.get('transactions', [msg.get('transaction')])))
        matched = [v for v in units if str(v.get('tcap', {}).get('transaction_id')) in ids]
        if not matched: continue
        completed = max(v['time'] for v in matched)
        if completed <= until:
            visible.append(dict(msg, available_time=completed))
    return sorted(visible,key=lambda v:v['available_time'])


def activity_view(identifier, direction, width, cursor, max_columns=160):
    duration = float(experiment(identifier)['duration'])
    width = min(duration, max(.01, float(width)))
    begin = min(max(0., cursor - width/2), max(0., duration-width))
    z = arrays(f'gui/data/{identifier}/activity.npz')[direction]
    lo, hi = max(0, int(begin*100)), min(z.shape[1], math.ceil((begin+width)*100))
    stride = max(1, math.ceil((hi-lo)/max_columns))
    starts = list(range(lo, hi, stride))
    values = np.stack([z[:, i:min(i+stride, hi)].mean(axis=1) for i in starts], axis=1)
    ends = np.array([min(i+stride, hi) for i in starts])/100
    times = (np.array(starts)/100+ends)/2
    return times, values, (lo/100, hi/100), stride*.01


def overview_figure(identifier, direction, width, cursor, ts, T, dark):
    times, values, bounds, resolution = activity_view(identifier, direction, width, cursor)
    f = go.Figure(go.Heatmap(x=times, y=list(range(32)), z=values,
        zmin=0, zmax=1, hoverinfo='skip', colorbar=dict(title=T('Variation', 'Variation'))))
    # Plotly heatmaps are not selectable in Streamlit. An explicit grid of
    # transparent points supplies native point selection at every cell.
    xx = np.tile(times, 32); yy = np.repeat(np.arange(32), len(times))
    custom = [[int(y), float(x)] for x, y in zip(xx, yy)]
    f.add_trace(go.Scattergl(x=xx, y=yy, mode='markers', customdata=custom,
        text=[f'TS{y:02d} · {role(y,T)}<br>'+T('Variation : ', 'Variation: ')+f'{v:.3f}'
              for y, v in zip(yy, values.ravel())], showlegend=False,
        hovertemplate='%{text}<br>'+T('Temps : ', 'Time: ')+'%{x:.4f} s<extra></extra>'))
    r = records(identifier)
    events = [(v, 16, signal_label(v)) for v in r['ss7']]
    events += [(v, 20, v['protocol']+' · PPP / TS17–24') for v in r['ip']]
    events = [(v, slot, label) for v, slot, label in events
              if v['direction'] == direction and bounds[0] <= v['time'] <= bounds[1]]
    f.add_trace(go.Scatter(x=[v['time'] for v, _, _ in events], y=[s for _, s, _ in events],
        customdata=[[s, v['time']] for v, s, _ in events], text=[x for _, _, x in events],
        mode='markers', name=T('Événements enregistrés', 'Recorded events'),
        hovertemplate='%{text}<br>'+T('Temps : ', 'Time: ')+'%{x:.6f} s<extra></extra>'))
    plots.finish(f,T,T('Temps enregistré (s)','Recorded time (s)'),T('Voie E1','E1 timeslot'),dark=dark)
    f.update_layout(height=660, margin=dict(l=145,r=65,t=35,b=60),
                    clickmode='event+select', dragmode='pan', showlegend=False,
                    uirevision=f'{identifier}-{direction}-{width}', selectionrevision=f'{identifier}-{direction}')
    f.update_xaxes(range=list(bounds))
    f.update_yaxes(range=[31.5,-.5], tickmode='array',tickvals=list(range(32)),
                  ticktext=[f'TS{i:02d} · {role(i,T)}' for i in range(32)],tickfont_size=11)
    f.add_hrect(y0=ts-.48,y1=ts+.48,line_color=theme.WHITE,line_width=2,fillcolor='rgba(0,0,0,0)')
    f.add_vline(x=cursor,line_color=theme.WHITE,line_width=2)
    if identifier == 'voice_38':
        # 160 bursts * 12000 E1 bytes / 256000 bytes/s per segment.
        for boundary in (7.5,15.,22.5,30.,37.5):
            if bounds[0] <= boundary <= bounds[1]:
                f.add_vline(x=boundary,line_dash='dot',line_color=theme.WHITE)
    theme.plot(f,dark)
    f.data[1].update(marker=dict(size=18,symbol='square',opacity=.015),
                     selected=dict(marker=dict(opacity=.05)),unselected=dict(marker=dict(opacity=.015)))
    f.data[2].update(marker=dict(size=10,symbol='diamond',color=theme.WHITE,
                              line=dict(color=theme.GRAPHITE,width=1)))
    # finish() supplies generic tooltips; restore exact event and channel labels.
    for trace in f.data[1:]:
        trace.hovertemplate='%{text}<br>'+T('Temps : ', 'Time: ')+'%{x:.6f} s<extra></extra>'
    return f, resolution


def e1_frames(identifier, direction, start, count):
    """Read exact frame indices without floating-point seek rounding."""
    if start < 0 or count < 0 or count > 8000:
        raise ValueError('bounded_frame_window_required')
    path = receiver_path(identifier, direction)
    with (gzip.open if path.suffix == '.gz' else open)(path, 'rb') as f:
        f.seek(start*32); raw = f.read(count*32)
    return np.frombuffer(raw[:len(raw)//32*32], np.uint8).reshape(-1,32)


def frame_window(identifier, direction, cursor):
    """Up to 64 received frames ending at cursor, with a 16-frame aligned start."""
    n = int(round(experiment(identifier)['duration']*8000))
    end = min(n, max(1, int(cursor*8000)+1))
    start = max(0, ((end-64+15)//16)*16)
    frames = e1_frames(identifier,direction,start,end-start)
    return start, frames


def raster_figure(identifier,direction,cursor,ts,T,dark):
    start, frames = frame_window(identifier,direction,cursor)
    bits = np.unpackbits(frames,axis=1)
    f = plots.heat(T,bits,T('Bit dans la trame (256 bits)','Bit in frame (256 bits)'),
                   T('Temps enregistré (ms)','Recorded time (ms)'),dark=dark,
                   x=np.arange(256), y=(start+np.arange(len(frames)))/8, zlabel=T('Bit','Bit'))
    f.update_traces(zmin=0,zmax=1,colorbar_tickvals=[0,1])
    f.update_layout(height=360)
    f.update_xaxes(tickvals=np.arange(32)*8+3.5,ticktext=[str(i) for i in range(32)],
                   title=T('TS0…TS31 · 8 bits par voie, MSB en premier','TS0…TS31 · 8 bits per timeslot, MSB first'))
    f.update_yaxes(autorange='reversed')
    f.add_vrect(x0=ts*8-.5,x1=(ts+1)*8-.5,line_color=theme.WHITE,
               line_width=2,fillcolor='rgba(0,0,0,0)')
    return theme.plot(f,dark), start, frames


def sync_window(frames):
    return monitor(frames) if len(frames) else None


def pcm_window(identifier,direction,ts,start,seconds):
    if not 1 <= ts <= 8: raise ValueError('voice_timeslot_required')
    seconds = min(1., max(0., seconds))
    raw=e1_window(identifier,direction,start,seconds)[:,ts].tobytes()
    pcm=audioop.alaw2lin(raw,2)
    out=io.BytesIO()
    with wave.open(out,'wb') as f:
        f.setparams((1,2,8000,0,'NONE','not compressed'));f.writeframes(pcm)
    return np.frombuffer(pcm,'<i2'),out.getvalue()
