"""Exercise alternative scientific views, records and actual interactive controls."""
import os,json,time,re
from pathlib import Path
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[2];out=Path(os.getenv('R5_BROWSER_OUTPUT',str(R/'.private/r6/browser-verification')));out.mkdir(parents=True,exist_ok=True);(out/'screenshots').mkdir(exist_ok=True);URL=os.getenv('R5_GUI_URL','http://127.0.0.1:8501');checks=[];errors=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,chromium_sandbox=True);page=b.new_page(viewport={'width':1600,'height':1100});page.on('pageerror',lambda e:errors.append(str(e)));page.goto(URL);page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for(timeout=45000)
 def nav(n):page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(n-1).click();time.sleep(.6)
 def choose(label,value):
  page.get_by_role('combobox',name=label,exact=True).click();page.get_by_role('option',name=value,exact=True).click();time.sleep(.8)
 def check(name):
  ex=page.get_by_test_id('stException').all_text_contents();checks.append({'name':name,'exceptions':ex});print(name,'OK' if not ex else ex,flush=True)
 nav(3)
 for value in ['FFT','DSP de Welch','Waterfall','Constellations','Diagramme de l’œil','Fréquence et phase']:
  choose('Vue du signal',value);check('IQ '+value)
 nav(5)
 for value in ['Périodes 256 / 259','FAS / NFAS / CRC-4','Entropie','Fiabilité','Corrections RS']:
  choose('Représentation binaire',value);check('binary '+value)
 nav(11)
 for value in ['Ablation FEC','8PSK','Entrelacement','Inter-couches']:
  choose('Étude',value);check('science '+value)
 nav(1)
 for value in ['R3 · 10 s','R3 · 60 s','R3 · 300 s','VOIX / VOICE · 38 s','Monte-Carlo · 576','Ablation · 90']:
  choose('Expérience historique',value);check('overview '+value)
 choose('Expérience historique','VOIX / VOICE · 38 s');nav(8);check('voice signaling');nav(7)
 choose('Langue de la conversation','pl-PL');check('voice polish')
 page.locator('audio').nth(2).evaluate('(a)=>a.play()');time.sleep(.7);check_audio=page.locator('audio').nth(2).evaluate('(a)=>({time:a.currentTime,paused:a.paused,duration:a.duration,error:a.error?.message})');assert check_audio['time']>0;page.locator('audio').nth(2).evaluate('(a)=>a.pause()');checks.append({'stereo_audio':check_audio})
 nav(8);page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(1).locator('label').nth(1).click();time.sleep(.7)
 page.get_by_role('button',name='Lecture',exact=True).click();time.sleep(1.3)
 page.get_by_role('button',name='Pause',exact=True).click();time.sleep(.5)
 text1=page.get_by_text(re.compile('En pause ·')).inner_text();time.sleep(.8);text2=page.get_by_text(re.compile('En pause ·')).inner_text();assert text1==text2,(text1,text2)
 page.get_by_role('button',name='Reprise',exact=True).click();time.sleep(.6);page.get_by_role('button',name='Arrêt',exact=True).click();time.sleep(.5)
 assert '0.00' in page.get_by_text(re.compile('Arrêté ·')).inner_text();checks.append({'replay':'PASS','paused_position':text1});page.screenshot(path=str(out/'screenshots/FR_replay.png'),full_page=True)
 page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(1).locator('label').nth(2).click();time.sleep(.7)
 page.get_by_role('spinbutton',name='Durée multiservice (s)',exact=True).fill('2');page.get_by_role('button',name='Exécuter la simulation',exact=True).click();time.sleep(1)
 started=page.get_by_text(re.compile('Tâche lancée : R5-')).inner_text().split(' : ')[1];assert started == page.get_by_role('combobox',name='Tâche locale',exact=True).input_value();page.get_by_role('button',name='Suspendre',exact=True).click();page.get_by_text(re.compile('En pause ·')).wait_for(timeout=30000);time.sleep(.3)
 page.get_by_role('button',name='Reprendre',exact=True).click();page.get_by_text(re.compile('En cours ·')).wait_for(timeout=30000);time.sleep(1)
 page.get_by_role('button',name='Arrêter la tâche',exact=True).click();page.get_by_text(re.compile('Arrêtée ·')).wait_for(timeout=30000);checks.append({'browser_job_controls':'PASS'});check('simulation controls');page.screenshot(path=str(out/'screenshots/FR_simulation.png'),full_page=True)
 b.close()
(out/'browser_deep.json').write_text(json.dumps({'checks':checks,'page_errors':errors},indent=2,ensure_ascii=False));assert not errors and not any(v.get('exceptions') for v in checks)
