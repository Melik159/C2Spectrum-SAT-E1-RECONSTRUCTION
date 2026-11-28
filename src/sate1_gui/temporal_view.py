"""Clickable E1 activity, bit raster and service inspection on one replay clock."""
import time
import numpy as np
import pandas as pd
import streamlit as st

from .common import Translator
from .data import records
from .replay import Playback
from . import temporal, theme, plots


def clock(e):
    return st.session_state.setdefault('playback_'+e['id'],Playback(float(e['duration'])))


def action(e, name, value=None):
    clock(e).action(name,time.monotonic(),value)
    if name in ('seek','stop','reset'):
        st.session_state['temporal_seek_'+e['id']]=round(clock(e).position*8000)/8000


def choose_point(e,key):
    selected=temporal.selection(st.session_state[key]['selection']['points'],e['duration'])
    previous='handled_'+key
    # Plotly may re-emit its retained selection when the cursor line changes.
    # Replaying that event would jump back and pause on every refresh.
    if selected==st.session_state.get(previous):return
    st.session_state[previous]=selected
    if selected:
        ts,instant=selected
        st.session_state['temporal_ts_'+e['id']]=ts
        action(e,'seek',instant);action(e,'pause')


def go_explorer():
    st.session_state.expert_mode=True
    st.session_state.experiment='r3_10'
    st.session_state.navigation=5


def _table(rows,T):
    if rows:
        theme.table(pd.DataFrame(rows),T)
    else:
        st.caption(T('Aucun événement atteint pour cette sélection.','No event reached for this selection.'))


def _render(e,T,dark):
    if not e.get('receiver_e1'):
        st.info(T('Ce corpus statistique ne contient pas de multiplex E1 à rejouer.','This statistical corpus contains no E1 multiplex to replay.'));return
    identifier=e['id'];p=clock(e);p.tick(time.monotonic())
    st.subheader(T('Explorer les voies dans le temps','Explore timeslots over time'))
    st.caption(T('Rejeu enregistré · cliquez sur une case ou un losange pour sélectionner une voie et un instant. Le clic met en pause.','Recorded replay · click a cell or diamond to select a timeslot and time. Clicking pauses playback.'))
    st.caption(e['label']+' · AB / BA · '+T('Aucun nouveau calcul du modem','No new modem computation'))
    if identifier=='voice_38':
        st.info(T('Corpus vocal distinct : six segments, avec redémarrage d’acquisition à 7,5 / 15 / 22,5 / 30 / 37,5 s. Aucun SMS ni trafic IP dans ce corpus.','Separate voice corpus: six segments, with acquisition restarts at 7.5 / 15 / 22.5 / 30 / 37.5 s. This corpus contains no SMS or IP traffic.'))
    controls=st.columns([1,1,1,1,1,1.4])
    for col,(name,fr,en) in zip(controls,[('play','Lecture','Play'),('pause','Pause','Pause'),('resume','Reprise','Resume'),('stop','Arrêt','Stop'),('reset','Début','Beginning')]):
        col.button(T(fr,en),key='temporal_'+name,on_click=action,args=(e,name))
    speed_key='temporal_speed_'+identifier
    controls[5].selectbox(T('Vitesse','Speed'),[.25,.5,1.,2.,4.,8.],index=2,key=speed_key,
        on_change=lambda:action(e,'speed',st.session_state[speed_key]),format_func=lambda x:f'×{x:g}')
    seek_key='temporal_seek_'+identifier
    # Keep the user's seek target independent from the running playback clock.
    # Updating a live range widget on every tick creates browser change events.
    st.session_state.setdefault(seek_key,round(p.position*8000)/8000)
    st.slider(T('Aller à (s)','Go to (s)'),0.,float(e['duration']),step=.000125,format='%.3f',key=seek_key)
    st.button(T('Aller à cet instant','Go to this time'),key='temporal_apply_seek',
              on_click=lambda:(action(e,'seek',st.session_state[seek_key]),action(e,'pause')))
    st.progress(min(1.,p.position/p.duration))
    states={'playing':T('Lecture','Playing'),'paused':T('En pause','Paused'),'stopped':T('Arrêté','Stopped'),'ended':T('Terminé','Ended')}
    st.caption(f"{states[p.state]} · {p.position:.6f} / {p.duration:g} s")
    c=st.columns([1,2,1]);direction=c[0].radio(T('Sens inspecté','Inspected direction'),['ab','ba'],format_func=str.upper,horizontal=True,key='temporal_direction')
    ts=c[1].selectbox(T('Voie sélectionnée','Selected timeslot'),range(32),key='temporal_ts_'+identifier,
                      format_func=lambda i:f'TS{i:02d} · {temporal.role(i,T)}')
    widths=sorted(set([min(float(e['duration']),v) for v in (1,5,10,30,float(e['duration']))]))
    width=c[2].selectbox(T('Fenêtre d’activité','Activity window'),widths,index=min(2,len(widths)-1),
                         format_func=lambda x:f'{x:g} s',key='temporal_width_'+identifier)
    fig,resolution=temporal.overview_figure(identifier,direction,width,p.position,ts,T,dark)
    key='temporal_map_'+identifier+'_'+direction
    st.plotly_chart(fig,width='stretch',theme=None,key=key,on_select=lambda chart_key=key:choose_point(e,chart_key),selection_mode='points',
        config={'displaylogo':False,'scrollZoom':True,'toImageButtonOptions':{'format':'svg'},'locale':T.language.lower()})
    st.caption(T('Couleur : fraction d’octets voisins différents, calculée sur 10 ms puis moyennée pour cet affichage. Résolution affichée : ',
                 'Colour: fraction of differing adjacent bytes, computed over 10 ms then averaged for display. Display resolution: ')+f'{resolution*1000:g} ms. '+
               T('Losanges : événements du corpus, y compris après le curseur. Ce n’est ni une détection de protocole ni un taux d’erreur.','Diamonds: corpus events, including after the cursor. This is neither protocol detection nor an error rate.'))
    st.markdown('**'+T('Inspection : ','Inspecting: ')+f'TS{ts:02d} · {temporal.role(ts,T)} · {direction.upper()} · {p.position:.6f} s**')
    raster,start,frames=temporal.raster_figure(identifier,direction,p.position,ts,T,dark)
    st.plotly_chart(raster,width='stretch',theme=None,key='temporal_raster',config={'displaylogo':False,'toImageButtonOptions':{'format':'svg'}})
    st.caption(T('Hellschreiber : bits E1 reconstruits, jusqu’à 64 trames atteintes. Une ligne = 125 µs ; 16 lignes = une multitrame CRC-4. Le cadre indique la voie sélectionnée. Le raster seul n’identifie pas un protocole.',
                 'Hellschreiber: reconstructed E1 bits, up to 64 reached frames. One row = 125 µs; 16 rows = one CRC-4 multiframe. The box marks the selected timeslot. A raster alone does not identify a protocol.'))
    rows=temporal.channel_events(identifier,direction,ts,p.position)
    if ts==0:
        m=temporal.sync_window(frames);cols=st.columns(4)
        for col,label,field in zip(cols,[T('Trames affichées','Displayed frames'),T('Erreurs FAS','FAS errors'),T('Contrôles CRC-4','CRC-4 checks'),T('Erreurs CRC-4','CRC-4 errors')],['frames','fas_errors','crc_checks','crc_errors']):col.metric(label,m[field])
        st.caption(T('Contrôles recalculés sur cette courte fenêtre reçue avec le moteur G.704 existant ; aucun verdict global d’acquisition n’en est déduit.','Checks recomputed on this short received window using the existing G.704 engine; no global acquisition verdict is inferred.'))
        _table([{T('Trame E1','E1 frame'):start+i,T('Temps (s)','Time (s)'):(start+i)/8000,'TS0':f'0x{int(v):02X}',
                 T('Repère attendu','Expected marker'):'FAS' if (start+i)%2==0 else 'NFAS',T('Bit Si / CRC / MFAS','Si / CRC / MFAS bit'):int(v)>>7} for i,v in enumerate(frames[-16:,0],max(0,len(frames)-16))],T)
    elif 1<=ts<=8:
        beginning=max(0.,p.position-.25);pcm,_=temporal.pcm_window(identifier,direction,ts,beginning,min(.25,p.position-beginning+1/8000))
        f=plots.line(T,[(f'TS{ts:02d}',beginning+np.arange(len(pcm))/8000,pcm)],T('Temps enregistré (s)','Recorded time (s)'),T('PCM reconstruit','Reconstructed PCM'),dark=dark)
        st.plotly_chart(theme.plot(f,dark),theme=None,key='temporal_pcm')
        st.caption(T('A-law décodé depuis les octets E1 reçus de ce corpus. Association CIC–TS : convention du laboratoire ; signalisation ci-dessous dans les deux sens.','A-law decoded from this corpus’s received E1 bytes. CIC–TS mapping is a laboratory convention; signaling below covers both directions.'))
        if p.state!='playing' and p.position<p.duration:
            _,wav=temporal.pcm_window(identifier,direction,ts,p.position,min(1.,p.duration-p.position))
            st.caption(T('Écouter jusqu’à 1 s à partir du curseur (commande audio indépendante).','Listen to up to 1 s from the cursor (independent audio control).'))
            st.audio(wav,format='audio/wav')
        else:st.caption(T('Mettez le rejeu en pause pour écouter un extrait stable.','Pause replay to listen to a stable excerpt.'))
    if ts==16 or 1<=ts<=8:
        _table([{T('Temps (s)','Time (s)'):v['time'],T('Sens','Direction'):v['direction'].upper(),T('Événement','Event'):temporal.signal_label(v)} for v in rows[-12:]],T)
        if ts==16:
            st.caption(T('TS16 = CCS. ISUP → MTP3 ; MAP/SMS → TCAP → SCCP → MTP3. Les SMS complets n’apparaissent qu’après le dernier segment.','TS16 = CCS. ISUP → MTP3; MAP/SMS → TCAP → SCCP → MTP3. Complete SMS messages appear only after the last segment.'))
            messages=temporal.messages_at(identifier,direction,p.position)
            _table([{T('Disponible à (s)','Available at (s)'):v['available_time'],T('SMS reconstruit','Reconstructed SMS'):v['text'],T('Encodage','Encoding'):v['encoding'],T('Segments','Segments'):v['segments'],T('Complet','Complete'):T('oui','yes') if v['complete'] else T('non','no'),T('Transactions','Transactions'):str(v['transactions'])} for v in messages[-6:]],T)
    elif 17<=ts<=24:
        st.info(T('PPP/HDLC agrège TS17–TS24 : un paquet n’appartient pas à une seule de ces voies. Les losanges sont placés au centre du groupe. HTTP/TLS sont des étiquettes de ports ; TLS reste chiffré.','PPP/HDLC aggregates TS17–TS24: a packet does not belong to just one of these timeslots. Diamonds are placed at the group centre. HTTP/TLS are port labels; TLS remains encrypted.'))
        _table([{T('Temps (s)','Time (s)'):v['time'],T('Protocole','Protocol'):v['protocol'],T('Source','Source'):v.get('source'),T('Destination','Destination'):v.get('destination'),T('Octets','Bytes'):v['bytes'],'TCP Seq':v.get('sequence','—'),T('Drapeaux','Flags'):v.get('flags','—')} for v in rows[-12:]],T)
    elif ts!=0:
        st.caption(T('Voie réservée dans cette allocation connue. Les octets et leurs variations restent visibles ; aucun service n’est inventé.','Reserved timeslot in this known allocation. Bytes and their variations remain visible; no service is invented.'))
    with st.expander(T('Octets, événements et provenance','Bytes, events and provenance')):
        st.code(frames[:,ts].tobytes().hex(' '),language='text')
        st.download_button(T('Octets de la voie affichée','Displayed timeslot bytes'),frames[:,ts].tobytes(),f'{identifier}_{direction}_ts{ts}_{start}.bin',key='temporal_bytes')
        if rows:st.json(rows[-4:])
        st.caption(T('Sources récepteur : ','Receiver sources: ')+e['receiver_e1'][direction]+f' · gui/data/{identifier}/activity.npz · gui/data/{identifier}/services.json')
        st.caption(T('Allocation connue ; pas de classification aveugle. Aucune vérité terrain utilisée pour combler ou remplacer des données reçues.','Known allocation; not blind classification. No ground truth is used to fill or replace received data.'))
        st.json(records(identifier)['source_hashes'])


def render(e,T,dark):
    """Refresh only during playback; paused charts and audio remain stable."""
    playing=clock(e).state=='playing'
    @st.fragment(run_every=1. if playing else None)
    def refresh():
        # A control callback has changed the clock state. Recreate the fragment
        # with its new interval on a full rerun, without a timer when paused.
        if (clock(e).state=='playing')!=playing:st.rerun()
        _render(e,T,dark)
        if playing and clock(e).state!='playing':st.rerun()
    refresh()
