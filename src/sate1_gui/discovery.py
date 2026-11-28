"""Guided, read-only tour of retained evidence. No modem or job execution."""
from dataclasses import dataclass
import time

import numpy as np
import streamlit as st

from .common import ROOT, Translator, read_json
from .data import arrays, e1_window, experiment, records, stereo_wav
from . import plots
from . import theme as appearance

TITLES = (
    ('Du signal au message', 'From signal to message'),
    ('Voir le signal IQ', 'See the IQ signal'),
    ('Retrouver les symboles', 'Recover the symbols'),
    ('Réparer les erreurs', 'Correct the errors'),
    ('Voir les motifs des bits', 'See patterns in the bits'),
    ('Séparer les 32 voies E1', 'Separate the 32 E1 timeslots'),
    ('Retrouver les services', 'Recover the services'),
    ('Écouter le corpus vocal', 'Listen to the voice corpus'),
    ('Comprendre la portée des résultats', 'Understand the scope of the results'),
)


@dataclass
class Tour:
    step: int = 0
    playing: bool = False
    interval: int = 15
    anchor: float = 0.

    def move(self, delta, clock):
        self.step = max(0, min(len(TITLES)-1, self.step+delta))
        self.playing = False
        self.anchor = clock

    def toggle(self, clock):
        if not self.playing and self.step == len(TITLES)-1:
            self.step = 0
        self.playing = not self.playing
        self.anchor = clock

    def tick(self, clock):
        if self.playing and clock-self.anchor >= self.interval:
            self.step = min(len(TITLES)-1, self.step+1)
            self.anchor = clock
            if self.step == len(TITLES)-1:
                self.playing = False
            return True
        return False


def modulation_scope(T):
    return T(
        'La chaîne E1 présentée utilise la QPSK : 4 phases, 2 bits par symbole. La 8PSK (8 phases, 3 bits par symbole) appartient à une étude séparée de classification. Elle n’est pas la modulation de ces campagnes multiservices ou vocales.',
        'The E1 chain shown uses QPSK: 4 phases, 2 bits per symbol. 8PSK (8 phases, 3 bits per symbol) belongs to a separate classification study. It is not the modulation of these multiservice or voice campaigns.')


def state():
    if 'discovery_tour' not in st.session_state:
        st.session_state.discovery_tour = Tour()
    return st.session_state.discovery_tour


def go_expert():
    state().playing = False
    st.session_state.expert_mode = True


def _move(delta):
    state().move(delta, time.monotonic())


def _speed():
    state().interval = st.session_state.discovery_interval
    state().anchor = time.monotonic()


@st.fragment(run_every=1.)
def timer():
    if state().tick(time.monotonic()):
        st.rerun()


def chart(fig, name, T):
    if name in ('rs','rs_separate','fold256','fold259'):
        # These recorded maps contain binary indicators, including all-zero maps.
        fig.update_traces(zmin=0,zmax=1,colorbar_tickvals=[0,1])
    appearance.plot(fig)
    st.plotly_chart(fig, width='stretch', theme=None, key='discovery_'+name,
                    config={'displaylogo':False, 'locale':'fr' if T.language=='FR' else 'en'})


def provenance(T, paths, truth=False):
    with st.expander(T('D’où vient cette vue ?', 'Where does this view come from?')):
        st.caption(T('Fichiers synthétiques conservés :', 'Retained synthetic files:'))
        for path in paths:
            st.code(path, language='text')
        st.write(T('Référence originale utilisée pour cette vue : ', 'Original reference used for this view: ')
                 + T('oui' if truth else 'non', 'yes' if truth else 'no'))


def welcome(T, dark):
    st.write(T(
        'Comment un signal brouillé peut-il redevenir un appel, un message ou un fichier ? Suivez son trajet dans ce laboratoire entièrement synthétique. Aucune connaissance en télécommunications n’est nécessaire.',
        'How can a noisy signal become a call, a message or a file again? Follow its path through this entirely synthetic laboratory. No telecommunications knowledge is needed.'))
    st.markdown(T('**Signal → symboles → bits → trames → services**',
                  '**Signal → symbols → bits → frames → services**'))
    a, b = st.columns(2)
    with a.container(border=True):
        st.subheader(T('1. Le corpus multiservice', '1. The multiservice corpus'))
        st.write(T('La campagne R3 de 10 s sert de fil conducteur : signal IQ, multiplex E1, appels, SMS et données réseau artificiels.',
                   'The 10 s R3 campaign is our main example: IQ signal, E1 multiplex, calls, SMS and artificial network data.'))
    with b.container(border=True):
        st.subheader(T('2. Le corpus vocal distinct', '2. The separate voice corpus'))
        st.write(T('Nous écouterons ensuite huit conversations synthétiques. Cette campagne de 38 s comporte six segments, avec reprise de l’acquisition entre segments.',
                   'We then listen to eight synthetic conversations. This 38 s campaign has six segments, with acquisition restarted between segments.'))
    st.info(T('Tout est déjà enregistré. Suivant ouvre la première étape ; la lecture automatique ne fait que changer de page.',
              'Everything is already recorded. Next opens the first step; autoplay only changes the page.'))


def iq(T, dark):
    st.write(T('Le récepteur commence par deux listes de nombres : I et Q. Ensemble, elles décrivent l’amplitude et la phase du signal. Le bruit rend les variations plus difficiles à interpréter.',
               'The receiver starts with two lists of numbers: I and Q. Together they describe the signal amplitude and phase. Noise makes their changes harder to interpret.'))
    z = arrays('results/r4/diagnostic_arrays.npz')
    chart(plots.iq_series(T, z['noisy_iq'][:4000], 8e6, dark), 'iq', T)
    st.caption(T('Vue de 0,5 ms du premier bloc AB conservé de R3 10 s. Ce signal provient du simulateur ; il ne s’agit pas d’une acquisition radio.',
                 'A 0.5 ms view of the first retained AB burst from R3 10 s. This signal comes from the simulator; it is not a radio capture.'))
    provenance(T, ['results/r4/diagnostic_arrays.npz · noisy_iq'])


def demodulation(T, dark):
    st.write(T('Un symbole est un choix envoyé pendant un bref instant. En QPSK, quatre positions possibles représentent chacune deux bits. Le récepteur ajuste son rythme et sa phase pour retrouver ces positions.',
               'A symbol is a choice sent during a short interval. In QPSK, four possible positions each represent two bits. The receiver adjusts its timing and phase to recover these positions.'))
    z = arrays('results/r4/diagnostic_arrays.npz')
    for col, key, title in zip(st.columns(2), ('symbol_before','symbols'),
                              (T('Avant synchronisation', 'Before synchronization'), T('Après synchronisation', 'After synchronization'))):
        with col:
            chart(plots.scatter(T,z[key],title,dark),key,T)
    st.caption(T('Des points dispersés ou tournants avant synchronisation ne suffisent pas à identifier une 8PSK. Ces deux vues proviennent du même extrait QPSK.',
                 'Scattered or rotating points before synchronization are not enough to identify 8PSK. Both views come from the same QPSK excerpt.'))
    st.info(modulation_scope(T))
    provenance(T, ['results/r4/diagnostic_arrays.npz · symbol_before / symbols'])


def correction(T, dark):
    st.write(T('L’émetteur ajoute des informations de contrôle. Le récepteur les utilise pour corriger certaines erreurs : le décodeur Viterbi travaille sur les bits, puis Reed–Solomon sur des groupes d’octets. Leur capacité est limitée.',
               'The transmitter adds redundancy. The receiver uses it to correct some errors: the Viterbi decoder works on bits, then Reed–Solomon on groups of bytes. Their correction capacity is limited.'))
    z = arrays('figures/r4/rs_corrections.npz')
    st.metric(T('Octets corrigés par RS dans cet extrait IQ', 'Bytes corrected by RS in this IQ excerpt'), int(np.count_nonzero(z['full_iq'])))
    chart(plots.heat(T,z['full_iq'],T('Position de l’octet','Byte position'),T('Bloc RS','RS block'),
                     T('Mesure conservée : extrait IQ R3','Retained measurement: R3 IQ excerpt'),dark=dark,
                     zlabel=T('Correction','Correction')), 'rs', T)
    st.write(T('La carte est vide : RS n’a corrigé aucun octet dans cet extrait après le décodage Viterbi. Cela ne prouve pas que le signal était sans bruit.',
               'The map is empty: RS corrected no bytes in this excerpt after Viterbi decoding. This does not prove that the signal was noise-free.'))
    with st.expander(T('Un exemple enregistré avec des corrections', 'A recorded example with corrections')):
        st.write(T('Essai distinct au domaine symbole : deux octets corrigés. Ce n’est pas le bloc IQ présenté ci-dessus.',
                   'Separate symbol-domain trial: two bytes corrected. This is not the IQ burst shown above.'))
        chart(plots.heat(T,z['symbol_replay'],T('Position de l’octet','Byte position'),T('Bloc RS','RS block'),
                         dark=dark,zlabel=T('Correction','Correction')),'rs_separate',T)
    provenance(T, ['figures/r4/rs_corrections.npz'], truth=True)


def binary(T, dark):
    st.write(T('Pour rendre un train de bits visible, on le coupe en lignes et on colore les 0 et les 1. Cette vue « Hellschreiber-like » aide à repérer des répétitions : avec la bonne longueur de ligne, certains motifs s’alignent.',
               'To make a bitstream visible, we cut it into rows and colour the 0s and 1s. This “Hellschreiber-like” view helps reveal repetition: with the right row length, some patterns line up.'))
    bits = np.unpackbits(e1_window('r3_10','ab',0.,.008))
    for col, period in zip(st.columns(2), (256,259)):
        with col:
            raster = bits[:len(bits)//period*period].reshape(-1,period)
            chart(plots.heat(T,raster,T('Position du bit','Bit position'),T('Ligne','Row'),
                             T('Repliement à ','Folded at ')+str(period)+T(' bits',' bits'),dark=dark,
                             zlabel=T('Valeur du bit','Bit value')), 'fold'+str(period), T)
    st.caption(T('Les deux vues utilisent les mêmes octets E1 reconstruits, sur 8 ms ; la dernière ligne incomplète est omise. Une trame E1 contient 256 bits. Le raster seul ne prouve pas le protocole.',
                 'Both views use the same reconstructed E1 bytes over 8 ms; the incomplete final row is omitted. An E1 frame contains 256 bits. The raster alone does not prove the protocol.'))
    provenance(T, ['gui/data/r3_10/ab.e1.gz · 0–8 ms'])


def multiplex(T, dark):
    from .temporal_view import go_explorer
    st.write(T('E1 partage un même flux entre 32 intervalles de temps, appelés TS. Imaginez des cases qui reviennent dans le même ordre : certaines portent la voix, d’autres la signalisation ou les données.',
               'E1 shares one stream between 32 timeslots, called TS. Think of slots repeating in the same order: some carry voice, others signaling or data.'))
    z=arrays('gui/data/r3_10/activity.npz')['ab']
    chart(plots.heat(T,z,T('Temps enregistré (s)','Recorded time (s)'),T('Intervalle TS','Timeslot TS'),dark=dark,
                     x=np.arange(z.shape[1])/100,y=np.arange(32),zlabel=T('Activité','Activity')),'e1',T)
    st.write(T('TS0 : repères de trame et contrôle CRC-4 · TS1–TS8 : voix · TS16 : signalisation des appels · TS17–TS24 : données IP. Les autres voies sont réservées.',
               'TS0: framing markers and CRC-4 checks · TS1–TS8: voice · TS16: call signaling · TS17–TS24: IP data. Other timeslots are reserved.'))
    st.caption(T('La couleur mesure les changements d’octets sur 10 ms, pas les erreurs. Le débit E1 est 2,048 Mbit/s ; ce n’est pas une largeur de bande radio.',
                 'Colour measures byte changes over 10 ms, not errors. E1 runs at 2.048 Mbit/s; this is not a radio bandwidth.'))
    provenance(T, ['gui/data/r3_10/activity.npz · AB'])
    st.button(T('Explorer les voies dans le temps','Explore timeslots over time'),on_click=go_explorer,key='discovery_temporal',type='primary')


def services(T, dark):
    r=records('r3_10');complete=[m for m in r['messages'] if m['complete']]
    st.write(T('Une fois les voies séparées, le logiciel retrouve des unités de signalisation, des SMS et des paquets réseau. Les exemples ci-dessous sont des données reconstruites et conservées du corpus multiservice.',
               'Once the timeslots are separated, software recovers signaling units, SMS and network packets. The examples below are retained reconstructed data from the multiservice corpus.'))
    c=st.columns(3)
    c[0].metric(T('Unités de signalisation','Signaling units'),len(r['ss7']))
    c[1].metric(T('SMS réassemblés complets','Complete reassembled SMS'),len(complete))
    c[2].metric(T('Paquets IP','IP packets'),len(r['ip']))
    a,b=st.columns(2)
    with a.container(border=True):
        st.subheader(T('Un SMS reconstruit','A reconstructed SMS'))
        st.write(complete[0]['text'])
        st.caption(T('Texte synthétique original, conservé dans sa langue.','Original synthetic text, retained in its own language.'))
    with b.container(border=True):
        st.subheader(T('Un fichier reçu en HTTP','A file received over HTTP'))
        st.code(r['http']['text'],language='json')
        st.caption('SHA-256: '+r['http']['sha256'])
    st.info(T('TLS protège le contenu des échanges. Le laboratoire restitue le transport chiffré et identifie TLS ; il ne déchiffre pas les messages applicatifs.',
              'TLS protects the content of exchanges. The laboratory recovers encrypted transport and identifies TLS; it does not decrypt application messages.'))
    provenance(T, ['gui/data/r3_10/services.json','gui/data/r3_10/http_body.bin'])


def voice(T, dark):
    st.write(T('Nous passons maintenant à un autre corpus : huit conversations créées par synthèse vocale. Les fichiers ci-dessous proviennent des voies reconstruites, dans les deux sens de communication.',
               'We now switch to a different corpus: eight conversations created with speech synthesis. The files below come from the reconstructed timeslots in both communication directions.'))
    st.info(T('38 s par sens, six segments, acquisition redémarrée entre segments. Ce n’est pas une réception continue de 38 s, ni la campagne multiservice de 10 s.',
              '38 s per direction, six segments, with acquisition restarted between segments. This is not a continuous 38 s reception or the 10 s multiservice campaign.'))
    root=ROOT/'artifacts/r3_voice_extension';dialogs=read_json(root/'dialogues_timing.json')
    v=st.selectbox(T('Conversation synthétique','Synthetic conversation'),dialogs,
                   format_func=lambda d:f"TS{d['cic']} · {d['language']}",key='discovery_voice')
    identifier=v['id'];paths={d:root/f'reconstructed_wav/{identifier}_{d}.wav' for d in ('ab','ba')}
    a,b,c=st.columns(3)
    for col,d in ((a,'ab'),(b,'ba')):
        col.caption(T('Voix reconstruite ','Reconstructed voice ')+d.upper());col.audio(paths[d].read_bytes(),format='audio/wav')
    c.caption(T('Stéréo : AB à gauche, BA à droite','Stereo: AB left, BA right'))
    c.audio(stereo_wav(paths['ab'],paths['ba']),format='audio/wav')
    duration=f"{v['dialogue_duration_seconds']:.3f}"
    st.caption(T('Durée de ce dialogue : '+duration.replace('.',',')+' s. La campagne E1 qui transporte les huit conversations dure 38 s.',
                 'This dialogue lasts '+duration+' s. The E1 campaign carrying all eight conversations lasts 38 s.'))
    exact=all((root/f'reference_alaw/{identifier}_{d}.alaw').read_bytes()==
              (root/f'reconstructed_alaw/{identifier}_{d}.alaw').read_bytes() for d in ('ab','ba'))
    st.metric(T('Comparaison des octets A-law, AB et BA','A-law byte comparison, AB and BA'),'PASS' if exact else 'FAIL')
    st.caption(T('La référence sert ici uniquement à vérifier l’intégrité. Les lecteurs audio utilisent les fichiers reconstruits. La lecture automatique du parcours ne lance pas le son.',
                 'The reference is used here only to verify integrity. Audio players use reconstructed files. Tour autoplay does not start audio.'))
    provenance(T, ['artifacts/r3_voice_extension/reconstructed_wav/',
                   'artifacts/r3_voice_extension/reference_alaw/',
                   'artifacts/r3_voice_extension/reconstructed_alaw/'],truth=True)


def scope(T, dark):
    st.write(T('Vous avez parcouru les étapes qui relient un signal synthétique à des services reconstruits. Les vues proviennent de résultats enregistrés ; les ouvrir n’a pas relancé la chaîne de transmission.',
               'You have followed the steps linking a synthetic signal to reconstructed services. These views come from recorded results; opening them did not rerun the transmission chain.'))
    st.info(modulation_scope(T))
    st.write(T('Dans l’étude distincte de classification, le classificateur figé reconnaît 1 des 8 cas 8PSK ; 7 restent indéterminés. Le score 33/40 concerne l’ensemble des classes, pas 40 essais 8PSK.',
               'In the separate classification study, the frozen classifier recognizes 1 of 8 8PSK cases; 7 remain undetermined. The 33/40 score covers all classes, not 40 8PSK trials.'))
    st.write(T('Le mode Expert donne accès aux 12 rubriques scientifiques, au rejeu enregistré et aux nouvelles simulations. Une simulation nécessite une action explicite et peut prendre du temps.',
               'Expert mode provides the 12 scientific sections, recorded replay and new simulations. A simulation requires an explicit action and can take time.'))
    st.caption(T('Qualification scientifique historique : PARTIAL. Les succès dans ces scénarios ne prouvent ni une reconstruction aveugle générale, ni une conformité RF matérielle. Zéro erreur observée ne signifie pas un risque nul.',
                 'Historical scientific qualification: PARTIAL. Success in these scenarios proves neither general blind reconstruction nor hardware RF compliance. Zero observed errors do not mean zero risk.'))
    st.button(T('Ouvrir le mode Expert','Open Expert mode'),on_click=go_expert,key='discovery_expert',type='primary')
    provenance(T, ['results/r3/8psk_analysis.json'],truth=True)


VIEWS=(welcome,iq,demodulation,correction,binary,multiplex,services,voice,scope)


def render(T, dark):
    tour=state()
    st.title(T('Découverte','Discovery'))
    st.caption(T('Une visite guidée, sans nouveau calcul de transmission.','A guided tour with no new transmission computation.'))
    controls=st.columns([1,1,1,1.5])
    controls[0].button(T('Précédent','Previous'),key='discovery_previous',disabled=tour.step==0,on_click=_move,args=(-1,))
    controls[1].button(T('Pause','Pause') if tour.playing else T('Lecture automatique','Autoplay'),key='discovery_play',
                       on_click=lambda:state().toggle(time.monotonic()))
    controls[2].button(T('Suivant','Next'),key='discovery_next',disabled=tour.step==len(TITLES)-1,on_click=_move,args=(1,),type='primary')
    controls[3].selectbox(T('Temps par étape','Time per step'),[8,15,25],index=1,
                         format_func=lambda x:f'{x} s',key='discovery_interval',on_change=_speed)
    st.progress((tour.step+1)/len(TITLES),text=T('Étape','Step')+f' {tour.step+1} / {len(TITLES)}')
    st.subheader(T(*TITLES[tour.step]))
    if tour.step in (1,2,3,4,5,6):
        st.caption(T('Résultats enregistrés · Corpus multiservice R3 de 10 s · QPSK',
                     'Recorded results · 10 s R3 multiservice corpus · QPSK'))
    elif tour.step==7:
        st.caption(T('Résultats enregistrés · Corpus vocal distinct de 38 s · QPSK',
                     'Recorded results · Separate 38 s voice corpus · QPSK'))
    VIEWS[tour.step](T,dark)
    st.divider()
    st.caption(T('Les flèches changent d’étape et suspendent la lecture automatique. Le mode Expert reste accessible dans la barre latérale.',
                 'Previous and Next change the step and pause autoplay. Expert mode remains accessible in the sidebar.'))
    timer()
