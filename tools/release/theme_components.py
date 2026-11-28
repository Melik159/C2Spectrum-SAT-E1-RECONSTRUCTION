"""Explicit visual-test fixture; no measurements or scientific jobs are created."""
import streamlit as st
import pandas as pd
from sate1_gui.common import Translator
from sate1_gui import theme, plots

st.set_page_config(page_title='C2Spectrum theme qualification', layout='wide')
lang=st.selectbox('FR / EN',['FR','EN'],key='language',on_change=theme.language_changed);T=Translator(lang)
mode=st.radio(T('Apparence','Appearance'),[T('Sombre','Dark'),T('Clair','Light')],key='theme',horizontal=True)
theme.apply(mode in ('Sombre','Dark'))
st.title(T('Contrôle des composants','Component qualification'))
st.caption(T('Données de test de l’interface uniquement.','Interface test data only.'))
with st.expander(T('En-tête dépliable','Expander header'),expanded=True):
    st.write(T('Texte ordinaire dans un panneau.','Ordinary text inside a panel.'))
    st.code('def example(value):\n    return "synthetic" if value > 0 else None\n',language='python')
    st.json({'label':'synthetic','value':1,'enabled':True,'optional':None})
st.selectbox(T('Sélecteur','Selector'),['Alpha','Beta','Gamma'],help=T('Infobulle du sélecteur','Selector tooltip'))
st.multiselect(T('Choix multiples','Multiple choices'),['Alpha','Beta','Gamma'],default=['Alpha'])
c=st.columns(3)
c[0].text_input(T('Champ texte','Text field'),placeholder=T('Saisir du texte','Enter text'),help=T('Infobulle du champ','Field tooltip'))
c[1].number_input(T('Champ numérique','Number field'),value=12.)
c[2].text_input(T('Champ désactivé','Disabled field'),value=T('Indisponible','Unavailable'),disabled=True)
c=st.columns(3)
c[0].button(T('Bouton principal','Primary button'),type='primary')
c[1].button(T('Bouton secondaire','Secondary button'))
c[2].button(T('Bouton désactivé','Disabled button'),disabled=True)
st.checkbox(T('Case cochée','Checked box'),value=True)
st.toggle(T('Option active','Active option'),value=True)
st.slider(T('Curseur','Slider'),0,10,5)
st.info(T('Message d’information.','Information message.'))
st.warning(T('Message d’avertissement.','Warning message.'))
st.error(T('Exemple de message d’erreur, aucune exécution.','Example error message, no execution.'))
st.markdown(T('[Lien local](#contr-le-des-composants)','[Local link](#component-qualification)'))
theme.table(pd.DataFrame({T('Exemple','Example'):['Alpha','Beta'],T('Valeur','Value'):[2,1]}),T)
fig=plots.line(T,[('Alpha',[0,1,2],[0,1,0]),('Beta',[0,1,2],[1,0,1])],'X','Y',dark=theme.current_dark())
st.plotly_chart(theme.plot(fig),theme=None,key='fixture_plot')
