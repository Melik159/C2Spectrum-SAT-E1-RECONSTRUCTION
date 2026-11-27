"""Actual Chromium acceptance run against the local Streamlit server."""
import os,json,time,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[2];out=Path(os.getenv('R5_BROWSER_OUTPUT',str(R/'.private/r6/browser-verification')));out.mkdir(parents=True,exist_ok=True);(out/'screenshots').mkdir(exist_ok=True);URL=os.getenv('R5_GUI_URL','http://127.0.0.1:8501');records=[]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,chromium_sandbox=True);page=browser.new_page(viewport={'width':1600,'height':1100});errors=[];external=[]
 page.on('pageerror',lambda error:errors.append(str(error)))
 def route(r):
  if r.request.url.startswith((URL,URL.replace('http:','ws:'),'data:','blob:','about:')):r.continue_()
  else:external.append(r.request.url);r.abort()
 page.route('**/*',route)
 page.goto(URL);page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for(timeout=45000)
 for lang in ('FR','EN'):
  if lang=='EN':
   page.get_by_test_id('stSidebar').get_by_role('combobox').nth(0).click();page.get_by_role('option',name='EN',exact=True).click();page.get_by_role('heading',name='12 · Documentation',exact=True).wait_for();page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(0).locator('label').nth(1).click()
  radios=page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2)
  for i in range(12):
   label=radios.get_by_role('radio').nth(i).get_attribute('aria-label')
   radios.locator('label').nth(i).click();time.sleep(1.2)
   exceptions=page.get_by_test_id('stException').all_text_contents()
   records.append({'language':lang,'section':i+1,'exceptions':exceptions})
   print(lang,i+1,'OK' if not exceptions else exceptions,flush=True)
   if i in (0,2,6,7,10):page.screenshot(path=str(out/f'screenshots/{lang}_{i+1:02d}.png'),full_page=True)
   if i==6 and not exceptions:
    page.locator('audio').first.wait_for();meta=page.locator('audio').first.evaluate('(a)=>({duration:a.duration,ready:a.readyState,src:a.currentSrc})');page.locator('audio').first.evaluate('(a)=>a.play()');time.sleep(.5);played=page.locator('audio').first.evaluate('(a)=>({time:a.currentTime,paused:a.paused,error:a.error?.message})');page.locator('audio').first.evaluate('(a)=>a.pause()');records.append({'language':lang,'audio_metadata':meta,'audio_play':played})
 browser.close()
(out/'browser_navigation.json').write_text(json.dumps({'checks':records,'page_errors':errors,'external_requests_blocked':external},indent=2))
raise SystemExit(any(r.get('exceptions') for r in records) or bool(errors))
