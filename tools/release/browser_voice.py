"""Exercise each retained synthetic conversation, direction and reference audio."""
import json,os,time,wave
from pathlib import Path
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[2];out=R/'.private/r6/browser';out.mkdir(parents=True,exist_ok=True)
URL=os.getenv('R6_GUI_URL','http://127.0.0.1:8501');checks=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,chromium_sandbox=True);page=b.new_page(viewport={'width':1600,'height':1100});page.goto(URL);page.get_by_test_id('stSidebar').get_by_text('Mode Expert',exact=True).click();page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for(timeout=45000)
 page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(6).click();time.sleep(1)
 for dialog in json.loads((R/'artifacts/r3_voice_extension/dialogues_timing.json').read_text()):
  page.get_by_role('combobox',name='Langue de la conversation',exact=True).click();page.get_by_role('option',name=dialog['language'],exact=True).click();time.sleep(2)
  for ref in (False,True):
   page.get_by_text('Référence A-law décodée' if ref else 'Reconstruction',exact=True).first.click();time.sleep(2)
   expected=[]
   for d in ('ab','ba'):
    name=f"reference_wav/{dialog['id']}_{d}_alaw_decoded.wav" if ref else f"reconstructed_wav/{dialog['id']}_{d}.wav"
    with wave.open(str(R/'artifacts/r3_voice_extension'/name)) as w:expected.append(w.getnframes()/w.getframerate())
   expected.append(max(expected))
   for i,direction in enumerate(('AB','BA','stereo')):
    print(dialog['id'],ref,direction,flush=True)
    a=page.locator('audio').nth(i);a.evaluate('''async(a)=>{a.load(); if(a.readyState<2)await new Promise((resolve,reject)=>{a.addEventListener('loadeddata',resolve,{once:true});a.addEventListener('error',()=>reject(new Error('audio '+a.error?.message)),{once:true});setTimeout(()=>reject(new Error('audio timeout')),15000)});await a.play()}''');time.sleep(.25);v=a.evaluate('(a)=>({time:a.currentTime,duration:a.duration,error:a.error?.message})');a.evaluate('(a)=>a.pause()');assert v['time']>0 and abs(v['duration']-expected[i])<.002 and v['error'] is None,v
    checks.append({'conversation':dialog['id'],'language':dialog['language'],'reference':ref,'direction':direction,**v})
  assert not page.get_by_test_id('stException').count()
 b.close()
(out/'browser_voice.json').write_text(json.dumps({'verdict':'PASS','playback_checks':checks},indent=2))
