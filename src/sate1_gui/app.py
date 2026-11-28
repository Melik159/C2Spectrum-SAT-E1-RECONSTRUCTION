"""Local bilingual laboratory; historical evidence remains read-only."""
from __future__ import annotations
import base64,io,json,time,os,shutil,subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from .common import ROOT,DATA,STATE,Translator,read_json,version,sha256
from .data import catalog,experiment,records,arrays,e1_window,wav_data,stereo_wav,allowed_capture,classifier_matrix
from .replay import Playback
from . import plots,jobs,discovery
from .reports import execution_report
SECTIONS=[('Vue générale','Overview'),('Satellite','Satellite'),('Signal IQ','IQ Signal'),('Codage canal','Channel Coding'),('Hellschreiber','Binary Stream'),('Multiplex E1','E1 Multiplexer'),('Phonie','Voice'),('Signalisation','SS7 Signaling'),('SMS','Short Messages'),('Internet','Internet Services'),('Résultats scientifiques','Scientific Results'),('Documentation','Documentation')]

def chart(fig,key,T):
    st.plotly_chart(fig,width='stretch',theme=None,key=key,config={'displaylogo':False,'scrollZoom':True,'toImageButtonOptions':{'format':'svg','filename':'SAT-E1-'+key},'locale':'fr' if T.language=='FR' else 'en'})
    with st.expander(T('Exporter le graphique et ses données','Export this chart and its data')):
        c=st.columns(2)
        c[0].download_button(T('Graphique interactif hors ligne','Offline interactive chart'),fig.to_html(include_plotlyjs=True).encode(),key+'.html','text/html',key=key+'html')
        c[1].download_button(T('Données CSV','CSV data'),plots.figure_csv(fig),key+'.csv','text/csv',key=key+'csv')
        st.caption(T('La barre du graphique permet le zoom, le retour à la vue initiale et l’export SVG ; le bouton en haut à droite ouvre la vue agrandie.','Use the chart toolbar to zoom, reset and export SVG; the upper-right button expands the view.'))

def table(rows,T,mapping=None):
    frame=pd.DataFrame(rows)
    if frame.empty:st.caption(T('Aucune donnée dans cette sélection.','No data for this selection.'));return
    if mapping:frame=frame.rename(columns=mapping)
    st.dataframe(frame,width='stretch',hide_index=True)

def source(path,T,truth=False,note=''):
    st.caption(T('Provenance : ','Provenance: ')+str(path)+(' · '+note if note else '')+' · '+T('Vérité terrain nécessaire : ','Ground truth required: ')+T('oui' if truth else 'non','yes' if truth else 'no'))

def metric_runs(e):
    runs=e['runs'];rows=[]
    for r in runs:
        rx=r.get('receiver',{})
        rows.append({'direction':r.get('direction','?').upper(),'bits':r.get('reference_bits',0),'errors':r.get('bit_errors_on_received',r.get('bit_errors',None)),'erased':r.get('erased_bits',None),'crc':rx.get('crc_errors',r.get('crc_errors',None)),'wall':r.get('wall_seconds',r.get('wall_seconds_sum',None)),'rss':rx.get('maxrss_kib',None)})
    return rows

def provenance(e,T):
    with st.expander(T('Configuration, version et intégrité','Configuration, version and integrity')):
        p=ROOT/e['source'];st.code(f"ID: {e['id']}\nEngine: {e['revision']}\nSource: {e['source']}\nSHA-256: {sha256(p)}",language='text')
        st.json(e['config']);st.download_button(T('Résultat source','Source result'),p.read_bytes(),p.name,key='source_result')
        st.json(records(e['id']).get('source_hashes',{}))
        if e['id'].startswith('r3_'):
            for d in ('ab','ba'):
                p=ROOT/f"results/r3/long_bursts/{int(e['duration'])}_{d}.jsonl.gz"
                if p.exists():st.download_button(T('Journal des blocs','Burst log')+' '+d.upper(),p.read_bytes(),p.name,key='log'+d)

def overview(e,T,dark):
    st.write(T('Du signal IQ synthétique aux services reconstruits. Les vues conservent les périmètres de qualification propres à chaque expérience.','From synthetic IQ to reconstructed services. Each view retains the qualification scope of its experiment.'))
    c=st.columns(3);c[0].metric(T('Qualification technique globale','Overall technical qualification'),'PARTIAL');c[1].metric(T('Expérience sélectionnée','Selected experiment'),e['verdict']);c[2].metric(T('Durée synthétique','Synthetic duration'),str(e['duration'])+' s' if e['duration'] else '—')
    rows=metric_runs(e)
    if rows:
        total=sum(r['bits'] for r in rows);errors=[r['errors'] for r in rows];c=st.columns(3)
        c[0].metric(T('Bits de référence, deux sens','Reference bits, both directions'),f'{total:,}');c[1].metric(T('Erreurs observées','Observed errors'),sum(errors) if all(v is not None for v in errors) else '—');c[2].metric(T('Effacements (bits)','Erased bits'),sum(r['erased'] for r in rows) if all(r['erased'] is not None for r in rows) else '—')
        table(rows,T,{'direction':T('Sens','Direction'),'bits':T('Bits de référence','Reference bits'),'errors':T('Erreurs binaires','Bit errors'),'erased':T('Bits effacés','Erased bits'),'crc':T('Erreurs CRC-4','CRC-4 errors'),'wall':T('Temps mural (s)','Wall time (s)'),'rss':T('Pic mémoire RX (KiB)','Peak RX memory (KiB)')})
        st.caption(T('Une valeur absente signifie non consignée. Zéro erreur observée ne signifie pas BER théorique nulle.','A missing value means not recorded. Zero observed errors do not imply a theoretical zero BER.'))
        r=records(e['id']);table([{T('Unités SS7','SS7 units'):len(r['ss7']),T('Paquets IP','IP packets'):len(r['ip']),T('Messages SMS complets','Complete SMS messages'):sum(v['complete'] for v in r['messages'])}],T)
    stages=[T('Services','Services'),'E1',T('Encapsulation','Framing'),'Scrambling','RS(204,188)',T('Entrelacement','Interleaving'),T('Code convolutionnel','Convolutional code'),'QPSK / IQ',T('Canal','Channel'),T('Synchronisation','Synchronization'),'Viterbi / RS','E1 / '+T('services','services')]
    f=go.Figure()
    for i,s in enumerate(stages):
        x=i%4;y=2-i//4;f.add_annotation(x=x,y=y,text=s,showarrow=False,bgcolor='#1E2124' if dark else '#E8E8E5',font=dict(size=13),borderpad=15,bordercolor='#D01F26')
    plots.finish(f,T,dark=dark);f.update_xaxes(visible=False,range=[-.6,3.6]);f.update_yaxes(visible=False,range=[-.6,2.6]);chart(f,'architecture',T)
    st.info(T('Profil B expérimental. Les campagnes Monte-Carlo et d’ablation sont réalisées au domaine symbole : elles ne valident pas à elles seules toute la chaîne IQ.','Experimental profile B. Monte-Carlo and ablation campaigns operate in the symbol domain: they do not independently validate the complete IQ chain.'))
    provenance(e,T)

def satellite(e,T,dark):
    st.info(T('Eutelsat 10B est une référence géométrique publique à 10° E. Aucun multiplex, service ou transpondeur réel n’est attribué à cette simulation.','Eutelsat 10B is a public geometric reference at 10° E. This simulation makes no claim about a real multiplex, service or transponder.'))
    p=read_json(ROOT/'results/link_budget.json')
    table([{T('Quantité','Quantity'):label,T('Valeur calculée','Calculated value'):round(p[k],4),T('Unité','Unit'):u} for k,label,u in [('slant_range_km',T('Distance oblique','Slant range'),'km'),('azimuth_deg',T('Azimut','Azimuth'),'°'),('elevation_deg',T('Élévation','Elevation'),'°'),('antenna_gain_dbi',T('Gain d’antenne','Antenna gain'),'dBi'),('gt_db_k','G/T','dB/K'),('fspl_db',T('Perte en espace libre','Free-space loss'),'dB'),('cn0_db_hz','C/N0','dB Hz'),('cn_2p7mhz_db','C/N (2.7 MHz)','dB'),('esn0_2msym_db','Es/N0 (2 Msym/s)','dB')]],T)
    budget=go.Figure(go.Waterfall(x=['EIRP','G/T',T('Espace libre','Free space'),T('Autres pertes','Other losses'),T('Constante de Boltzmann','Boltzmann constant'),'C/N0'],y=[p['eirp_dbw_ASSUMPTION'],p['gt_db_k'],-p['fspl_db'],-p['loss_db_ASSUMPTION'],228.6,0],measure=['relative']*5+['total'],increasing=dict(marker_color='#858B8F'),decreasing=dict(marker_color='#D01F26'),totals=dict(marker_color='#3A3F44')))
    chart(plots.finish(budget,T,T('Terme du bilan','Budget term'),T('Somme logarithmique (dB)','Logarithmic sum (dB)'),dark=dark),'link_budget',T)
    with st.expander(T('Paramètres numériques conservés','Retained numerical parameters')):st.json(p)
    z=arrays('figures/r4/geometry.npz');site=z['site_xyz_km'];sat=z['satellite_xyz_km'];f=go.Figure(go.Scatter3d(x=[0,site[0],sat[0]],y=[0,site[1],sat[1]],z=[0,site[2],sat[2]],mode='lines+markers',name=T('Terre–site–GEO','Earth–site–GEO')))
    plots.finish(f,T,dark=dark);f.update_layout(scene=dict(xaxis_title='X (km)',yaxis_title='Y (km)',zaxis_title='Z (km)',aspectmode='data'));chart(f,'geometry',T)
    st.write(T('Hypothèses de calcul : 12 GHz, EIRP de 48 dBW, température de bruit de 150 K et pertes de 2 dB. Elles ne constituent pas une configuration documentée d’Eutelsat 10B.','Calculation assumptions: 12 GHz, 48 dBW EIRP, 150 K noise temperature and 2 dB losses. They are not a documented Eutelsat 10B configuration.'))
    st.latex(r'L_{\mathrm{FS}}=20\log_{10}(4\pi d/\lambda),\quad C/N_0=\mathrm{EIRP}+G/T-L+228.6')
    st.latex(r'E_s/N_0=C/N_0-10\log_{10}(R_s),\quad E_b/N_0=E_s/N_0-10\log_{10}(mR)')
    source('results/link_budget.json',T,note=T('Modèle calculé, paramètres explicités dans l’article R4','Calculated model; parameters documented in the R4 article'))

def iq_context(T):
    st.caption(discovery.modulation_scope(T))
    st.info(T('Diagnostic conservé R4 : premier bloc AB de la campagne R3 de 10 s (46,875 ms à 8 Méch/s). Ce bloc de référence n’est pas un enregistrement de toutes les expériences du sélecteur.','Retained R4 diagnostic: first AB burst of the R3 10 s campaign (46.875 ms at 8 Msamples/s). This reference burst is not a recording of every experiment in the selector.'))
    source('results/r4/diagnostic_arrays.npz',T,True,T('IQ propre = émetteur/évaluateur ; IQ perturbé et symboles décodés = récepteur','Clean IQ = transmitter/evaluator; impaired IQ and decoded symbols = receiver'))

def iq(e,T,dark):
    iq_context(T);z=arrays('results/r4/diagnostic_arrays.npz')
    kind=st.selectbox(T('Vue du signal','Signal view'),['I / Q / '+T('enveloppe','envelope'),'FFT',T('DSP de Welch','Welch PSD'),'Waterfall',T('Constellations','Constellations'),T('Diagramme de l’œil','Eye diagram'),T('Fréquence et phase','Frequency and phase')])
    signal_kind=st.radio(T('Signal','Signal'),[T('Perturbé','Impaired'),T('Propre (vérité terrain)','Clean (ground truth)')],horizontal=True)
    raw=z['noisy_iq' if signal_kind.startswith(('Perturbé','Impaired')) else 'clean_iq'];a,b=st.slider(T('Fenêtre temporelle (ms)','Time window (ms)'),0.,46.875,(0.,10.),step=.125)
    raw=raw[int(a*8000):max(int(a*8000)+128,int(b*8000))]
    if kind.startswith('I /'):f=plots.iq_series(T,raw,8e6,dark)
    elif kind in ('FFT',T('DSP de Welch','Welch PSD')):f=plots.spectrum(T,raw,8e6,'FFT' if kind=='FFT' else 'Welch',dark)
    elif kind=='Waterfall':
        from scipy.signal import spectrogram
        fr,tm,p=spectrogram(raw,fs=8e6,nperseg=512,noverlap=256,return_onesided=False);f=plots.heat(T,10*np.log10(np.fft.fftshift(p,axes=0)+1e-20),T('Temps (ms)','Time (ms)'),T('Fréquence (MHz)','Frequency (MHz)'),dark=dark,x=(tm+a/1000)*1000,y=np.fft.fftshift(fr)/1e6,zlabel='dB/Hz')
    elif kind==T('Constellations','Constellations'):
        names=[('clean_symbols',T('Référence propre','Clean reference')),('symbol_before',T('Avant synchronisation','Before synchronization')),('symbols',T('Après synchronisation','After synchronization'))]
        for key,title in names:chart(plots.scatter(T,z[key],title,dark),'const_'+key,T)
        return
    elif kind==T('Diagramme de l’œil','Eye diagram'):
        eye=arrays('figures/r4/eye.npz');f=plots.line(T,[(T('Filtre adapté','Matched filter'),np.arange(9)/4,row) for row in eye['recovered'][:60]],T('Temps (symboles)','Time (symbols)'),T('Amplitude I','I amplitude'),dark=dark);f.update_layout(showlegend=False)
    else:
        s=arrays('figures/r4/synchronization.npz');step=20
        chart(plots.line(T,[(T('Erreur résiduelle','Residual error'),s['time_s'][::step]*1000,s['frequency_error_hz'][::step])],T('Temps (ms)','Time (ms)'),T('Erreur de fréquence (Hz)','Frequency error (Hz)'),dark=dark),'frequency',T)
        f=plots.line(T,[(T('Phase estimée','Estimated phase'),s['time_s'][::step]*1000,s['phase_rad'][::step])],T('Temps (ms)','Time (ms)'),T('Phase (rad)','Phase (rad)'),dark=dark)
    chart(f,'iq_plot',T)

def fec(e,T,dark):
    iq_context(T);z=arrays('results/r4/diagnostic_arrays.npz')
    rows=[{T('Étage','Stage'):k,T('Taille','Size'):len(z[k]),T('Unité','Unit'):T('bits','bits') if k in ('PUNCTURED','CONVOLUTIONAL_CODED') else T('octets','bytes')} for k in ('TRANSPORT_FRAMED','SCRAMBLED','RS_CODED','INTERLEAVED','CONVOLUTIONAL_CODED','PUNCTURED')];table(rows,T)
    st.write(T('RS(204,188), I = 12 et M = 17 ; code convolutionnel K = 7, polynômes 171/133 octaux, rendement 3/4. Le transport intégral utilise le profil B expérimental.','RS(204,188), I = 12 and M = 17; K = 7 convolutional code, octal polynomials 171/133, rate 3/4. End-to-end transport uses experimental profile B.'))
    rs=arrays('figures/r4/rs_corrections.npz');choice=st.radio(T('Mesure','Measurement'),[T('Bloc IQ à 12 dB','12 dB IQ burst'),T('Essai symbole à 6 dB','6 dB symbol trial')],horizontal=True)
    key='full_iq' if choice==T('Bloc IQ à 12 dB','12 dB IQ burst') else 'symbol_replay'
    st.metric(T('Symboles RS corrigés dans cette carte','Corrected RS symbols in this map'),int(rs[key].sum()))
    chart(plots.heat(T,rs[key],T('Position de l’octet RS','RS byte position'),T('Mot de code','Codeword'),dark=dark,zlabel=T('Correction','Correction')),'rs_map',T)
    st.caption(T('Les deux cartes correspondent à des expériences distinctes ; la seconde ne représente pas le bloc IQ affiché.','The two maps come from separate experiments; the second does not represent the displayed IQ burst.'))
    provenance(e,T)

def binary(e,T,dark):
    iq_context(T)
    view=st.selectbox(T('Représentation binaire','Binary representation'),[T('Étages','Stages'),T('Périodes 256 / 259','Periods 256 / 259'),'FAS / NFAS / CRC-4',T('Entropie','Entropy'),T('Fiabilité','Reliability'),T('Corrections RS','RS corrections')])
    st.warning(T('Le raster révèle une périodicité ; il ne constitue pas une preuve indépendante d’identification d’un protocole.','A raster reveals periodicity; it is not independent proof of protocol identification.'))
    if view==T('Étages','Stages'):
        z=arrays('figures/r4/raster_stages.npz');k=st.selectbox(T('Étage enregistré','Recorded stage'),list(z));f=plots.heat(T,z[k],T('Position dans la ligne (bit)','Position in row (bit)'),T('Ligne','Row'),k,dark)
        source('figures/r4/raster_stages.npz',T,True)
    elif view==T('Périodes 256 / 259','Periods 256 / 259'):
        z=arrays('figures/r4/raster_period.npz')
        for p in (256,259):chart(plots.heat(T,z['raster_'+str(p)],T('Position (bit)','Position (bit)'),T('Trame repliée','Folded frame'),T('Période','Period')+f' {p}',dark),'period'+str(p),T)
        return
    elif view=='FAS / NFAS / CRC-4':
        z=arrays('figures/r4/fas_crc.npz');f=plots.heat(T,z['ts0_bits'],T('Bit de TS0 (MSB en premier)','TS0 bit (MSB first)'),T('Trame E1','E1 frame'),'TS0 · FAS / NFAS / CRC-4',dark)
        st.write(T('32 trames successives : alternance FAS/NFAS et deux multitrames de 16 trames. La vérification CRC-4 est effectuée par le moteur, indépendamment de l’affichage.','32 consecutive frames: FAS/NFAS alternation and two 16-frame multiframes. CRC-4 is checked by the engine independently of this display.'))
    elif view==T('Entropie','Entropy'):
        z=arrays('figures/r4/entropy.npz');f=plots.line(T,[(T('Toutes','All') if k=='all' else k,np.arange(len(v)),v) for k,v in z.items()],T('Position dans la trame (bit)','Frame position (bit)'),T('Entropie empirique (bit)','Empirical entropy (bit)'),dark=dark)
    elif view==T('Fiabilité','Reliability'):
        z=arrays('figures/r4/reliability.npz');keys=list(z);labels=[T('Décisions binaires','Binary decisions'),T('Fiabilité des métriques','Metric reliability'),T('Erreurs contre la référence','Errors against reference')];i=labels.index(st.selectbox(T('Carte','Map'),labels));f=plots.heat(T,z[keys[i]],T('Position du bit','Bit position'),T('Ligne','Row'),labels[i],dark);source('figures/r4/reliability.npz',T,i==2)
    else:
        z=arrays('figures/r4/rs_corrections.npz');f=plots.heat(T,z['full_iq'],T('Octet RS','RS byte'),T('Bloc','Block'),dark=dark)
    chart(f,'binary',T)

def multiplex(e,T,dark):
    if 'receiver_e1' not in e:st.info(T('Aucun multiplex E1 continu n’est associé à ce corpus au domaine symbole.','No continuous E1 multiplex is associated with this symbol-domain corpus.'));return
    d=st.radio(T('Sens','Direction'),['AB','BA'],horizontal=True).lower();z=arrays(f"gui/data/{e['id']}/activity.npz")[d];stride=max(1,z.shape[1]//2000)
    chart(plots.heat(T,z[:,::stride],T('Temps (s)','Time (s)'),T('Intervalle temporel TS','Timeslot TS'),dark=dark,x=np.arange(0,z.shape[1],stride)/100,y=np.arange(32),zlabel=T('Fraction de changements','Change fraction')),'e1_activity',T)
    st.caption(T('Fraction d’octets adjacents différents par fenêtre de 10 ms ; ce n’est pas un taux d’erreur.','Fraction of different adjacent bytes in each 10 ms window; this is not an error rate.'))
    ts=st.selectbox(T('Intervalle temporel','Timeslot'),list(range(32)),format_func=lambda v:f'TS{v:02d} · '+(T('Synchronisation / CRC-4','Synchronization / CRC-4') if v==0 else T('Phonie','Voice') if 1<=v<=8 else 'SS7 CCS' if v==16 else 'PPP / IP' if 17<=v<=24 else T('Réserve / remplissage','Reserved / fill')))
    start=st.slider(T('Début de fenêtre E1 (s)','E1 window start (s)'),0.,max(.001,float(e['duration'])-.04),0.,step=.001);frames=e1_window(e['id'],d,start,.04)
    chart(plots.line(T,[(f'TS{ts}',start+np.arange(len(frames))/8000,frames[:,ts])],T('Temps (s)','Time (s)'),T('Valeur d’octet','Byte value'),dark=dark),'ts_octets',T)
    st.download_button(T('Octets reconstruits de cette fenêtre','Reconstructed bytes of this window'),frames[:,ts].tobytes(),f"{e['id']}_{d}_ts{ts}.bin")
    source(e['receiver_e1'][d],T);st.caption(T('TS16 porte la signalisation commune CCS, et non CAS. G.704 numérique ; aucune validation électrique G.703/HDB3.','TS16 carries common-channel CCS signaling, not CAS. Digital G.704; no electrical G.703/HDB3 validation.'))

def voice(e,T,dark):
    st.info(T('Corpus vocal indépendant : huit conversations synthétiques, 38 s dans chaque sens, six segments (160/160/160/160/160/11 blocs) avec redémarrage d’acquisition entre segments.','Separate voice corpus: eight synthetic conversations, 38 s per direction, six segments (160/160/160/160/160/11 bursts), with acquisition restarted between segments.'))
    root=ROOT/'artifacts/r3_voice_extension';dialogs=read_json(root/'dialogues_timing.json');langs=[T('Toutes les langues','All languages')]+list(dict.fromkeys(d['language'] for d in dialogs));lang=st.selectbox(T('Langue de la conversation','Conversation language'),langs)
    choices=[d for d in dialogs if lang==langs[0] or d['language']==lang];v=st.selectbox(T('Conversation','Conversation'),choices,format_func=lambda d:f"CIC {d['cic']} / TS{d['cic']} · {d['language']}");identifier=v['id']
    source('artifacts/r3_voice_extension/dialogues_timing.json',T,True,T('Texte original synthétique ; il ne s’agit pas d’une transcription automatique','Original synthetic text, not an automatic transcription'))
    ref={d:root/f'reference_wav/{identifier}_{d}_alaw_decoded.wav' for d in ('ab','ba')};rx={d:root/f'reconstructed_wav/{identifier}_{d}.wav' for d in ('ab','ba')}
    variant=st.radio(T('Écoute','Playback'),[T('Reconstruction','Reconstruction'),T('Référence A-law décodée','Decoded A-law reference')],horizontal=True);paths=rx if variant==T('Reconstruction','Reconstruction') else ref
    cols=st.columns(3)
    for i,d in enumerate(('ab','ba')):cols[i].caption(d.upper());cols[i].audio(paths[d].read_bytes(),format='audio/wav')
    cols[2].caption(T('Stéréo : AB gauche · BA droite','Stereo: AB left · BA right'));cols[2].audio(stereo_wav(paths['ab'],paths['ba']),format='audio/wav')
    d=st.radio(T('Sens du graphique','Plot direction'),['AB','BA'],horizontal=True).lower();rate,x=wav_data(ref[d]);_,y=wav_data(rx[d]);chart(plots.waveform(T,rate,x,y,dark),'voice_waveform',T)
    with st.expander(T('Spectrogrammes référence et reconstruction','Reference and reconstruction spectrograms')):
        chart(plots.spectrogram(T,rate,x,dark,T('Référence A-law','A-law reference')),'voice_reference_spectrum',T);chart(plots.spectrogram(T,rate,y,dark,T('Reconstruction','Reconstruction')),'voice_reconstructed_spectrum',T)
    orig=root/f'reference_alaw/{identifier}_{d}.alaw';rec=root/f'reconstructed_alaw/{identifier}_{d}.alaw'
    a,b=orig.read_bytes(),rec.read_bytes();c=st.columns(3);c[0].metric(T('Échantillonnage','Sample rate'),f'{rate} Hz');c[1].metric(T('Durée WAV','WAV duration'),f'{len(y)/rate:g} s');c[2].metric(T('Intégrité A-law','A-law integrity'),'PASS' if a==b else 'FAIL');st.code('SHA-256 RX: '+sha256(rec),language='text')
    table([{T('Début (s)','Start (s)'):turn['start_seconds'],T('Sens','Direction'):turn['direction'].upper(),T('Texte original','Original text'):turn['text']} for turn in v['turns']],T)
    st.caption(T('L’identité des octets ne constitue pas une mesure de qualité perceptuelle.','Byte equality is not a perceptual quality measurement.'))

def captures(e,T,kind):
    try:p=allowed_capture(e['id'],kind)
    except ValueError:st.info(T('Capture non disponible pour cette sélection.','No capture available for this selection.'));return
    st.download_button(T('Télécharger la capture PCAPNG','Download PCAPNG capture'),p.read_bytes(),e['id']+'_'+p.name,key='capture_download'+kind)
    if st.button(T('Ouvrir dans Wireshark local','Open in local Wireshark'),key='wireshark'+kind):
        if shutil.which('wireshark') and os.getenv('DISPLAY'):
            subprocess.Popen(['wireshark','-r',str(p)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);st.success(T('Capture ouverte sur le bureau du serveur local.','Capture opened on the local server desktop.'))
        else:st.info(T('Wireshark graphique ou bureau local indisponible. Téléchargez le PCAPNG pour l’ouvrir sur votre PC.','Wireshark GUI or local desktop unavailable. Download the PCAPNG to open it on your PC.'))
    with st.expander(T('Sortie TShark authentique','Authentic TShark output')):
        st.code(p.with_name(kind+'_tshark.tsv').read_text()[:60000],language='text');st.caption(T('Sortie native du dissecteur conservée sans traduction ; les champs protocolaires ne sont pas réécrits.','Native dissector output retained without translation; protocol fields are not rewritten.'))
    source(str(p.relative_to(ROOT)),T)

def signaling(e,T,dark):
    events=records(e['id'])['ss7'];call=[dict(time=x['time'],direction=x['direction'].upper(),**x['isup']) for x in events if 'isup' in x]
    if not events:st.info(T('Pas d’unités SS7 reconstruites dans cette sélection.','No reconstructed SS7 units in this selection.'));return
    st.write('ISUP → MTP3 → MTP2 · MAP → TCAP → SCCP → MTP3 → MTP2')
    table(call,T,{'time':T('Temps (s)','Time (s)'),'direction':T('Sens','Direction'),'type':T('Message','Message'),'cic':'CIC / TS'})
    f=go.Figure()
    for kind in ('IAM','ACM','ANM','REL','RLC'):
        rows=[r for r in call if r.get('message',r.get('type'))==kind]
        if rows:f.add_trace(go.Scatter(x=[r['time'] for r in rows],y=[r['cic'] for r in rows],mode='markers',name=kind,marker_size=10))
    chart(plots.finish(f,T,T('Temps enregistré (s)','Recorded time (s)'),'CIC / TS',dark=dark),'calls',T)
    st.caption(T('Association expérimentale CIC 1–8 ↔ TS1–TS8. Les captures de l’extension vocale et les captures R3 restent distinctes.','Experimental mapping CIC 1–8 ↔ TS1–TS8. Voice-extension captures remain separate from R3 captures.'))
    with st.expander(T('Unités MTP2/MTP3 et couches supérieures','MTP2/MTP3 units and upper layers')):st.json(events[:80])
    captures(e,T,'ss7')

def sms(e,T,dark):
    rec=records(e['id']);units=[r for r in rec['ss7'] if 'sms' in r];messages=rec['messages'];c=st.columns(3)
    c[0].metric(T('Segments TPDU','TPDU segments'),len(units));c[1].metric(T('Transactions distinctes','Distinct transactions'),len({(r['direction'],str(r.get('tcap',{}).get('transaction_id'))) for r in units}));c[2].metric(T('Messages complets réassemblés','Complete reassembled messages'),sum(r['complete'] for r in messages))
    st.caption(T('Une répétition textuelle à un autre instant demeure une occurrence distincte. Les segments concaténés ne sont pas comptés comme des messages complets supplémentaires.','Repeated text at another time remains a separate occurrence. Concatenated segments are not counted as additional complete messages.'))
    table([{T('Temps (s)','Time (s)'):r['time'],T('Sens','Direction'):r['direction'].upper(),T('Texte','Text'):r.get('text',''),T('Encodage','Encoding'):r['encoding'],T('Segments','Segments'):r['segments'],T('Complet','Complete'):T('oui','yes') if r['complete'] else T('non','no'),T('Transactions','Transactions'):str(r['transactions'])} for r in messages],T)
    with st.expander(T('Segments et transactions MAP/TCAP','MAP/TCAP segments and transactions')):st.json(units[:80])
    captures(e,T,'ss7')

def internet(e,T,dark):
    r=records(e['id']);table(r['ip'][:300],T,{'time':T('Temps (s)','Time (s)'),'direction':T('Sens','Direction'),'source':T('Source','Source'),'destination':T('Destination','Destination'),'protocol':T('Protocole','Protocol'),'bytes':T('Octets','Bytes'),'frame':T('Trame','Frame'),'payload_bytes':T('Charge utile (octets)','Payload (bytes)'),'sequence':T('Séquence TCP','TCP sequence'),'flags':T('Drapeaux','Flags')})
    st.caption(T('Le classement HTTP/TLS de cette table utilise les ports ; les négociations sont vérifiées dans la sortie TShark. Les numéros de séquence et acquittements proviennent des paquets reconstruits.','HTTP/TLS labels in this table use port numbers; handshakes are verified in the TShark output. Sequence and acknowledgment numbers come from reconstructed packets.'))
    if r['http']:
        st.subheader(T('Fichier HTTP reconstruit','Reconstructed HTTP file'));st.code(r['http']['text'],language='json');st.code('SHA-256: '+r['http']['sha256'],language='text');p=DATA/e['id']/'http_body.bin';st.download_button(T('Contenu HTTP','HTTP content'),p.read_bytes(),'reconstructed_http.json','application/json')
    st.info(T('TLS 1.3 : identification et restitution du transport chiffré uniquement. Le récepteur et cette interface ne proposent aucun accès aux secrets TLS ni aucun déchiffrement.','TLS 1.3: identification and recovery of encrypted transport only. The receiver and this interface provide no access to TLS secrets or decryption.'))
    captures(e,T,'ip');captures(e,T,'ppp')

def science(e,T,dark):
    classification=T('Classification BPSK / QPSK / 8PSK','BPSK / QPSK / 8PSK classification')
    choice=st.selectbox(T('Étude','Study'),['Monte-Carlo',T('Ablation FEC','FEC ablation'),classification,T('Entrelacement','Interleaving'),T('Inter-couches','Cross-layer')])
    if choice=='Monte-Carlo':
        p=ROOT/'results/r3/monte_carlo_replay.csv';df=pd.read_csv(p);metric=st.selectbox(T('Métrique','Metric'),['BER','SER','EVM']);group=df.groupby('esn0_db').mean(numeric_only=True);x=group.index.values
        keys=[('pre_fec_ber',T('Avant FEC','Before FEC')),('post_inner_ber',T('Après Viterbi','After Viterbi')),('post_outer_ber',T('Après RS','After RS'))] if metric=='BER' else [('ser','SER')] if metric=='SER' else [('evm_rms','EVM')]
        chart(plots.line(T,[(label,x,group[k].values) for k,label in keys],r'Es/N0 (dB)',metric,dark=dark),'mc',T)
        st.write(T('576 essais au domaine symbole. À 6 dB : 0/96 échec observé, borne supérieure exacte à 95 % de 3,77 % pour la probabilité d’échec par essai. Aucun point ne démontre ici un risque inférieur à 1 %.','576 symbol-domain trials. At 6 dB: 0/96 observed failures, exact 95% upper bound of 3.77% for per-trial failure probability. No point here demonstrates a risk below 1%.'))
        st.caption(T('BER tracées : moyenne par essai. Les effacements après RS et les intervalles doivent être examinés séparément dans les statistiques.','Plotted BERs are per-trial means. Post-RS erasures and intervals must be considered separately in the statistics.'))
        with st.expander(T('Intervalles de confiance et définitions','Confidence intervals and definitions')):st.json(read_json(ROOT/'results/r3/statistics.json'))
        st.download_button(T('576 essais CSV','576 trials CSV'),p.read_bytes(),p.name,'text/csv')
    elif choice==T('Ablation FEC','FEC ablation'):
        z=arrays('figures/r4/ablation.npz');labels={'none':T('Sans FEC','No FEC'),'conv':T('Convolutionnel seul','Convolutional only'),'rs':T('RS seul','RS only'),'concat':T('Codes combinés','Combined codes'),'concat_interleave':T('Codes et entrelacement','Codes and interleaving')}
        metric=st.selectbox(T('Service','Service'),['E1','IP','TLS']);prefix={'E1':'e1_exact_frames_fraction','IP':'ip_exact_fraction','TLS':'tls_exact_fraction'}[metric]
        chart(plots.line(T,[(label,[0,4,8],z[prefix+'_'+k]) for k,label in labels.items()],T('Eb/N0 information (dB)','Information Eb/N0 (dB)'),T('Fraction exacte','Exact fraction'),dark=dark),'ablation',T)
        st.warning(T('Ablation au domaine symbole : conditions énergétiques équivalentes, sans synchronisation IQ. L’intégrité TLS désigne les octets du transport chiffré.','Symbol-domain ablation: equivalent energy conditions, without IQ synchronization. TLS integrity refers to encrypted transport bytes.'))
    elif choice==classification:
        st.info(discovery.modulation_scope(T))
        labels,matrix=classifier_matrix();display=[T('Indéterminé','Unknown') if label=='UNKNOWN' else label for label in labels];f=plots.heat(T,matrix,T('Classe estimée','Estimated class'),T('Classe réelle (évaluateur)','True class (evaluator)'),dark=dark,x=display,y=display,zlabel=T('Essais','Trials'));chart(f,'confusion',T)
        st.write(T('Corpus de classification indépendant : 8 cas 8PSK, dont 1 reconnu et 7 indéterminés. Le score 33/40 porte sur toutes les classes réunies.','Separate classification corpus: 8 8PSK cases, 1 recognized and 7 undetermined. The 33/40 score covers all classes combined.'))
        st.write(T('Sept échecs 8PSK conservés : 33/40 avec le classificateur figé. L’analyse post hoc atteint 38/40 mais ne constitue pas une validation indépendante ni une correction déployée.','Seven retained 8PSK failures: 33/40 with the frozen classifier. Post hoc analysis reaches 38/40 but is neither independent validation nor a deployed fix.'))
    elif choice==T('Entrelacement','Interleaving'):
        z=arrays('figures/r4/interleaver.npz');keys=[k for k in z if k!='bytes'];chart(plots.line(T,[(T('Sans entrelacement','Without interleaving') if i==0 else T('Avec entrelacement','With interleaving'),z['bytes'],z[k]) for i,k in enumerate(keys)],T('Rafale (octets)','Burst (bytes)'),T('Blocs RS non corrigibles','Uncorrectable RS blocks'),dark=dark),'interleave',T)
    else:
        z=arrays('figures/r4/cross_layer.npz');k=st.selectbox('Eb/N0 (dB)',list(z));chart(plots.heat(T,z[k],T('Service','Service'),T('Architecture','Architecture'),dark=dark,x=['PCM','SS7','SMS','IP','HTTP','TLS'],y=[T('Sans FEC','No FEC'),'Conv.','RS','Conv.+RS','Conv.+RS+I']),'cross_layer',T)
    source('results/r3/ · figures/r4/',T,True,T('Comparaisons effectuées par l’évaluateur','Comparisons made by the evaluator'))

def documentation(e,T,dark):
    docs=[(T('Article scientifique R6','R6 scientific article'),ROOT/f'ARTICLE_{T.language}.pdf'),(T('Guide utilisateur','User guide'),ROOT/f'USER_GUIDE_{T.language}.pdf')]
    docs=[(label,p) for label,p in docs if p.exists()]
    if docs:
        label=st.selectbox(T('Document','Document'),[x[0] for x in docs]);p=next(p for name,p in docs if name==label)
        st.download_button(T('Télécharger le PDF','Download PDF'),p.read_bytes(),p.name,'application/pdf')
        encoded=base64.b64encode(p.read_bytes()).decode();st.components.v1.html(f'<iframe title="PDF" src="data:application/pdf;base64,{encoded}" width="100%" height="850"></iframe>',height=870)
        source(str(p.relative_to(ROOT)),T)
    else:st.info(T('PDF absents de cette copie. Les guides et sources restent consultables ci-dessous.','PDFs are absent from this copy. Guides and editable sources remain available below.'))
    guide=ROOT/f'USER_GUIDE_{T.language}.md'
    if guide.exists():
        st.download_button(T('Télécharger le guide','Download user guide'),guide.read_bytes(),guide.name,'text/markdown')
        st.markdown(guide.read_text())
    article=ROOT/f'ARTICLE_{T.language}.tex'
    if article.exists():st.download_button(T('Source modifiable de l’article','Editable article source'),article.read_bytes(),article.name,'application/x-tex')
    with st.expander(T('Qualification et limites','Qualification and limitations')):
        for name in ('R6_RELEASE_READINESS.md','R6_PLATFORM_QUALIFICATION.csv'):
            p=ROOT/name
            if p.exists():st.download_button(name,p.read_bytes(),name)

def replay_panel(e,language):
    T=Translator(language);key='playback_'+e['id']
    if key not in st.session_state:st.session_state[key]=Playback(float(e['duration']))
    p=st.session_state[key];p.tick(time.monotonic())
    labels=[('play',T('Lecture','Play')),('pause',T('Pause','Pause')),('resume',T('Reprise','Resume')),('stop',T('Arrêt','Stop')),('reset',T('Début','Beginning'))]
    for c,(action,label) in zip(st.columns(5),labels):
        if c.button(label,key='replay_'+action):p.action(action,time.monotonic())
    speed=st.select_slider(T('Vitesse de rejeu','Replay speed'),[.25,.5,1.,2.,4.,8.],value=1.,key='speed'+e['id']);p.action('speed',time.monotonic(),speed)
    pos=st.slider(T('Navigation temporelle (s)','Seek time (s)'),0.,max(.01,float(e['duration'])),0.,step=.01,key='seek'+e['id'])
    previous=st.session_state.get('seek_previous'+e['id'],0.)
    if pos!=previous:p.action('seek',time.monotonic(),pos);st.session_state['seek_previous'+e['id']]=pos
    states={'playing':T('Lecture','Playing'),'paused':T('En pause','Paused'),'stopped':T('Arrêté','Stopped'),'ended':T('Terminé','Ended')}
    st.progress(p.position/max(.01,p.duration),text=f"{states.get(p.state,p.state)} · {p.position:.2f} / {p.duration:g} s")
    rows=records(e['id'])['ss7'];visible=[r for r in rows if r['time']<=p.position and ('isup' in r or 'sms' in r)]
    st.caption(T('Événements enregistrés atteints : ','Recorded events reached: ')+str(len(visible)))
    table([{T('Temps (s)','Time (s)'):r['time'],T('Sens','Direction'):r['direction'].upper(),T('Événement','Event'):str(r.get('isup',r.get('sms',{})))} for r in visible[-8:]],T)
    if 'receiver_e1' in e:
        columns=st.columns(2);direction=columns[0].selectbox(T('Sens du rejeu E1','E1 replay direction'),['ab','ba'],key='replay_direction');ts=columns[1].selectbox(T('Voie du rejeu E1','E1 replay timeslot'),range(32),index=1,key='replay_ts')
        begin=min(p.position,max(0.,p.duration-.04));frames=e1_window(e['id'],direction,begin,.04)
        fig=plots.line(T,[(f'TS{ts}',begin+np.arange(len(frames))/8000,frames[:,ts])],T('Temps enregistré (s)','Recorded time (s)'),T('Octet E1 reconstruit','Reconstructed E1 byte'),dark=st.session_state.get('theme') in ('Sombre','Dark'))
        st.plotly_chart(fig,key='replay_e1_plot',theme=None,config={'displaylogo':False})
        st.caption(T('Fenêtre reconstruite de 40 ms suivant le curseur ; les lecteurs audio de la rubrique Phonie gardent leurs commandes propres.','Reconstructed 40 ms window following the cursor; audio players in Voice retain their own controls.'))

@st.fragment(run_every=1.)
def job_panel(language):
    T=Translator(language);items=jobs.list_jobs()
    if not items:st.info(T('Aucune nouvelle exécution.','No new executions.'));return
    identifier=st.selectbox(T('Tâche locale','Local job'),[r['id'] for r in items],key='selected_job');s=jobs.status(identifier)
    labels={'queued':('En attente','Queued'),'running':('En cours','Running'),'paused':('En pause','Paused'),'stopped':('Arrêtée','Stopped'),'completed':('Terminée','Completed'),'failed':('Échec','Failed'),'stopping':('Arrêt en cours','Stopping')}
    st.progress(s.get('progress',0.),text=T(*labels[s['state']])+f" · {s.get('completed_bursts',0)} / {s.get('total_bursts','?')} "+T('blocs','bursts'))
    for c,(action,fr,en) in zip(st.columns(3),[('pause','Suspendre','Pause job'),('resume','Reprendre','Resume job'),('stop','Arrêter la tâche','Stop job')]):
        if c.button(T(fr,en),key='job_'+action,disabled=s['state'] in ('completed','failed','stopped')):jobs.control(identifier,action)
    st.caption(T('Les commandes prennent effet à la frontière du prochain bloc ; aucun calcul du modem ne s’exécute dans le processus de l’interface.','Commands take effect at the next burst boundary; modem computations do not run inside the interface process.'))
    if s['state']=='failed':st.error(T('L’exécution a échoué. Le diagnostic brut est conservé dans le journal ci-dessous.','Execution failed. The raw diagnostic is retained in the log below.'))
    p=jobs.path(identifier)
    if (p/'result.json').exists():
        result=read_json(p/'result.json');st.download_button(T('Rapport en français','Report in English'),execution_report(identifier,result,T.language),identifier+'_'+T.language+'.md','text/markdown');st.metric(T('Verdict de cette exécution expérimentale','Verdict for this experimental execution'),result['verdict']);st.json(result['runs']);st.download_button(T('Résultat JSON','JSON result'),(p/'result.json').read_bytes(),identifier+'.json')
        with st.expander(T('Artefacts de cette nouvelle reconstruction','Artifacts of this new reconstruction')):
            direction=st.radio(T('Sens des artefacts','Artifact direction'),['ab','ba'],horizontal=True,key='job_artifact_direction')
            candidates=sorted((p/'RECEIVER').glob(direction+'_*'))
            if candidates:
                artifact=st.selectbox(T('Fichier reconstruit','Reconstructed file'),candidates,format_func=lambda v:v.name,key='job_artifact')
                if artifact.suffix=='.wav':st.audio(artifact.read_bytes(),format='audio/wav')
                elif artifact.suffix=='.json':st.json(read_json(artifact))
                st.download_button(T('Télécharger cet artefact','Download this artifact'),artifact.read_bytes(),identifier+'_'+artifact.name,key='job_artifact_download')
            st.caption(T('Les WAV contiennent les voies E1 reçues. Après effacement, le temps est celui des octets survivants : aucune donnée source ne comble les pertes.','WAV files contain received E1 channels. Following an erasure, time follows surviving bytes: source data never fill the gaps.'))
        if st.checkbox(T('Afficher les IQ de cette nouvelle exécution','Show IQ from this new execution'),key='job_show_iq'):
            direction=st.radio(T('Sens IQ de la tâche','Job IQ direction'),['ab','ba'],horizontal=True,key='job_iq_direction')
            with np.load(p/f'first_{direction}.npz',allow_pickle=False) as saved:iq_data=saved['noisy_iq'][:80000]
            st.plotly_chart(plots.iq_series(T,iq_data,8e6,st.session_state.get('theme') in ('Sombre','Dark')),key='new_job_iq',theme=None)
            st.caption(T('Premier bloc réellement perturbé de cette tâche, fenêtre de 10 ms ; aucun remplacement par les IQ historiques R4.','Actual first impaired burst of this job, 10 ms window; historical R4 IQ are not substituted.'))
    with st.expander(T('Configuration et journal technique','Configuration and technical log')):
        st.json(s['config']);st.code((p/'worker.log').read_text(errors='replace')[-12000:] if (p/'worker.log').exists() else '',language='text');st.caption(T('Diagnostic technique natif conservé sans altération.','Native technical diagnostic retained unchanged.'))

def simulation(T):
    st.warning(T('Nouvelle exécution du moteur existant · profil B · configurations expérimentales. Les résultats historiques ne sont pas modifiés.','New execution of the existing engine · profile B · experimental configurations. Historical results remain unchanged.'))
    with st.form('simulation'):
        scenario=st.selectbox(T('Scénario','Scenario'),[T('Multiservice','Multiservice'),T('Corpus vocal de 38 s / six segments','38 s voice corpus / six segments')]);voice_mode=scenario!=T('Multiservice','Multiservice')
        c=st.columns(2);seconds=c[0].number_input(T('Durée multiservice (s)','Multiservice duration (s)'),.05,300.,1.,step=.05);seed=c[1].number_input(T('Graine','Seed'),0,2147483647,4710000)
        c=st.columns(3);es=c[0].number_input('Es/N0 (dB)',-5.,40.,12.);cfo=c[1].number_input(T('Offset fréquentiel (Hz)','Frequency offset (Hz)'),-90000.,90000.,5000.,step=100.);delay=c[2].number_input(T('Offset temporel (échantillons)','Timing offset (samples)'),0.,100.,3.25,step=.25)
        c=st.columns(3);gain=c[0].number_input(T('Déséquilibre IQ','IQ imbalance'),-.3,.3,.02,step=.01);dc=c[1].number_input(T('Offset DC normalisé','Normalized DC offset'),-.3,.3,.002,step=.001,format='%.3f');awgn=c[2].checkbox(T('Bruit AWGN','AWGN noise'),True)
        st.caption(T('Le scénario vocal impose 38 s et six acquisitions ; la durée multiservice est alors ignorée. Aucun réglage n’est attribué à un satellite réel.','The voice scenario fixes 38 s and six acquisitions; multiservice duration is then ignored. No settings are attributed to a real satellite.'))
        st.caption(T('La graine contrôle le canal. L’aléa cryptographique des nouvelles sessions TLS reste indépendant ; le rejeu du corpus vocal utilise ses octets déjà conservés.','The seed controls the channel. Cryptographic randomness in new TLS sessions remains independent; voice corpus execution uses its retained bytes.'))
        if st.form_submit_button(T('Exécuter la simulation','Run simulation')):
            try:
                identifier=jobs.start(dict(scenario='voice' if voice_mode else 'multiservice',seconds=38. if voice_mode else seconds,seed=int(seed),esn0_db=es,cfo_hz=cfo,delay=delay,iq_gain=gain,dc=dc,awgn=awgn));st.session_state['selected_job']=identifier;st.success(T('Tâche lancée : ','Job started: ')+identifier)
            except ValueError:st.error(T('Configuration invalide ou deux tâches déjà actives. Vérifiez les valeurs et les tâches en cours.','Invalid configuration or two jobs already active. Check the values and active jobs.'))
    job_panel(T.language)

def main():
    st.set_page_config(page_title='C2Spectrum · SAT-E1 Laboratory',page_icon='◉',layout='wide',initial_sidebar_state='expanded')
    with st.sidebar:
        language=st.selectbox('FR / EN',['FR','EN'],key='language');T=Translator(language)
        theme=st.radio(T('Apparence','Appearance'),[T('Sombre','Dark'),T('Clair','Light')],horizontal=True,key='theme');dark=theme==T('Sombre','Dark')
        logo=ROOT/'gui/assets'/('logo-white.svg' if dark else 'logo-black.svg')
        if logo.exists():st.image(str(logo),width=205)
        else:st.text('C2Spectrum')
        st.caption('SAT-E1-RECONSTRUCTION · R6')
        expert=st.toggle(T('Mode Expert','Expert mode'),key='expert_mode')
        st.caption(T('Expert : mesures, rejeu et simulations.','Expert: measurements, replay and simulations.') if expert else T('Découverte : parcours guidé des résultats enregistrés.','Discovery: a guided tour of recorded results.'))
        if expert:
            discovery.state().playing=False
            mode=st.radio(T('Mode','Mode'),[T('Consultation','Results Explorer'),T('Rejeu enregistré','Recorded Replay'),T('Simulation','Simulation')],key='mode')
            e=experiment(st.selectbox(T('Expérience historique','Historical experiment'),[v['id'] for v in catalog()],format_func=lambda k:experiment(k)['label'],key='experiment'))
            section=st.radio(T('Navigation','Navigation'),list(range(12)),format_func=lambda i:f'{i+1:02d} · '+T(*SECTIONS[i]),key='navigation')
        st.caption(T('Local · hors ligne · synthétique uniquement','Local · offline · synthetic only'))
    bg='#080C0D' if dark else '#FFFFFF';panel='#1E2124' if dark else '#E8E8E5';fg='#E8E8E5' if dark else '#080C0D'
    st.markdown(f'''<style>:root{{--primary-color:#D01F26;--background-color:{bg};--secondary-background-color:{panel};--text-color:{fg};color-scheme:{'dark' if dark else 'light'};}} .stApp, [data-testid="stHeader"]{{background:{bg};color:{fg};}}[data-testid="stSidebar"]{{background:{panel};color:{fg};}} h1,h2,h3,p,label,[data-testid="stMetricValue"],[data-testid="stMetricLabel"]{{color:{fg};font-family:Inter,"Noto Sans",Arial,sans-serif;}}h1{{font-size:2.1rem!important;letter-spacing:-.04em;}}[data-testid="stMetric"]{{border-left:3px solid #D01F26;padding-left:16px;}} .stButton button,.stDownloadButton button{{background:{panel};color:{fg};border:1px solid #858B8F;}} code{{font-family:"IBM Plex Mono","DejaVu Sans Mono",monospace;}} a{{color:#D01F26;}} [data-testid="stSidebar"] [role="radiogroup"]{{gap:.35rem;}}[data-testid="stMainBlockContainer"]{{max-width:1600px;padding-top:2rem;}} footer{{display:none;}}</style>''',unsafe_allow_html=True)
    st.markdown(f'''<style>[data-testid="stMainBlockContainer"]{{padding-top:4.5rem;}} [data-testid="stAlertContainer"]{{background:{panel}!important;color:{fg}!important;border-left:3px solid #D01F26;}} [data-testid="stAlertContainer"] svg{{color:#858B8F!important;}} [data-baseweb="select"]>div, [data-testid="stNumberInput"] input{{background:{panel}!important;color:{fg}!important;}} [data-testid="stCode"]{{background:{panel}!important;}} [data-testid="stCode"] code{{color:{fg}!important;}} </style>''',unsafe_allow_html=True)
    st.caption(T('C2SPECTRUM / LABORATOIRE DE TÉLÉCOMMUNICATIONS SATELLITAIRES','C2SPECTRUM / SATELLITE COMMUNICATIONS LABORATORY'))
    if not expert:
        discovery.render(T,dark)
        st.caption(T('Laboratoire synthétique · Profil B expérimental · Qualification scientifique historique PARTIAL','Synthetic laboratory · Experimental profile B · Historical scientific qualification PARTIAL'))
        return
    st.title(f'{section+1:02d} · '+T(*SECTIONS[section]))
    st.caption(e['label']+' · '+T('Données synthétiques enregistrées','Recorded synthetic data')+' · '+T('Moteur','Engine')+' '+e['revision'][:7])
    if e['id']=='voice_38':st.warning(T('Campagne vocale : six segments et six acquisitions par sens ; ce n’est pas une réception continue de 38 s.','Voice campaign: six segments and six acquisitions per direction; this is not a continuous 38 s reception.'))
    if mode==T('Simulation','Simulation'):simulation(T);st.divider()
    elif mode==T('Rejeu enregistré','Recorded Replay'):
        st.info(T('Rejeu chronologique d’événements enregistrés. Aucun algorithme de transmission ou de réception n’est relancé.','Chronological playback of recorded events. No transmission or reception algorithm is rerun.'))
        if e['duration']:replay_panel(e,language)
        else:st.info(T('Ce corpus statistique ne possède pas de chronologie de réception continue.','This statistical corpus has no continuous reception timeline.'))
        st.divider()
    views=[overview,satellite,iq,fec,binary,multiplex,voice,signaling,sms,internet,science,documentation]
    views[section](e,T,dark)
    st.divider();st.caption(T('Simulation synthétique • Profil B expérimental • Qualification technique historique PARTIAL • Aucune certification RF matérielle','Synthetic simulation • Experimental profile B • Historical technical qualification PARTIAL • No hardware RF certification'))
